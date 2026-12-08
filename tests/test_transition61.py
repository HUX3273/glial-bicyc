"""FSCCL-61 Stage 2A runtime data-contract tests; CPU only, no training."""
import os
import sys
import json
import tempfile
import unittest
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, ".."))
SRC = os.path.join(REPO, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)
PIPELINE = os.path.join(REPO, "fsccl61", "pipeline")
if PIPELINE not in sys.path:
    sys.path.insert(0, PIPELINE)

import numpy as np
import torch
from approach.glia61.action_schema import BASE_FULL_VEC, project_layer_scales
from approach.glia61.m07_contract import (
    M07_LAYER_BASIS, m07_stabilized_ipw_weight,
)
from approach.glia61.transition import (
    STATE_DIM, OUTCOME_DIM, TRANSITION_SCHEMA, Transition61,
)
from approach.glia61.signals import (
    signed_hash_sketch, layer_gradient_summaries, class_batch_summaries,
    functional_margin_jacobian_sketch,
)
from approach.glia61.controller import Glia61Controller
from transition_audit import audit_transition_log
import aggregate61


def make_transition(**overrides):
    values = dict(
        state=np.zeros(STATE_DIM),
        action=np.asarray(BASE_FULL_VEC, dtype=np.float64),
        reward=0.0,
        next_state=np.ones(STATE_DIM),
        outcome=np.zeros(OUTCOME_DIM),
        arm="R61-M01",
        info={"outcome_kind": "training_batch_proxy",
              "jacobian_semantics": "current_old_prototype_distance_proxy_wrt_feature_mean_v1",
              "feature_gradient_semantics": "current_batch_total_loss_gradient_wrt_feature_mean_v1",
              "kd_feature_gradient_semantics": "current_batch_kd_gradient_wrt_feature_mean_v1",
              "layer_action_regularizer": 0.0},
        layer_signals={name: {} for name in
                       ("layer1", "layer2", "layer3", "layer4")},
        class_signals={},
        gradient_sketch=np.zeros(128),
    )
    values.update(overrides)
    return Transition61(**values)


class TransitionContractTest(unittest.TestCase):
    def test_transition_uses_exact_32d_state_and_7d_action(self):
        tr = make_transition()
        self.assertEqual(tr.state.shape, (32,))
        self.assertEqual(tr.action.shape, (7,))
        self.assertEqual(tr.next_state.shape, (32,))
        self.assertEqual(tr.outcome.shape, (5,))
        self.assertEqual(tr.action_dict["layer_scales"], [1.0] * 4)
        self.assertEqual(tr.schema, TRANSITION_SCHEMA)

    def test_transition_rejects_wrong_dimensions(self):
        with self.assertRaises(ValueError):
            make_transition(action=np.zeros(3))
        with self.assertRaises(ValueError):
            make_transition(state=np.zeros(31))
        with self.assertRaises(ValueError):
            make_transition(outcome=np.zeros(4))

    def test_transition_rejects_nonfinite_and_copies_inputs(self):
        state = np.zeros(32)
        tr = make_transition(state=state)
        state[0] = 9.0
        self.assertEqual(tr.state[0], 0.0)
        bad = np.zeros(7)
        bad[3] = np.nan
        with self.assertRaises(ValueError):
            make_transition(action=bad)

    def test_record_is_json_safe_and_keeps_proxy_qualification(self):
        tr = make_transition(class_signals={"17": {"count": 3, "ce_mean": 0.5}})
        rec = tr.to_record()
        self.assertEqual(rec["schema"], TRANSITION_SCHEMA)
        self.assertEqual(rec["class_signals"]["17"]["count"], 3.0)
        self.assertEqual(rec["info"]["outcome_kind"], "training_batch_proxy")
        self.assertNotIn("images", rec)


    def test_stage_aggregator_imports_transition_audit_gate(self):
        self.assertTrue(callable(aggregate61.validate_run))

    def test_transition_jsonl_audit_accepts_valid_complete_record(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "transitions61.jsonl")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(json.dumps(make_transition().to_record()) + "\n")
            report = audit_transition_log(path, expected_count=1)
            self.assertTrue(report["all_rows_valid"])
            self.assertEqual(report["transition_count"], 1)

    def test_transition_jsonl_audit_accepts_m07_joint_propensity_contract(self):
        dimension, sign, requested_dose = 1, -1, 0.035
        action = np.asarray(BASE_FULL_VEC, dtype=np.float64)
        for i in range(4):
            action[3 + i] += sign * requested_dose * M07_LAYER_BASIS[i][dimension]
        joint = 0.25 * 0.60
        intervention = {
            "dimension": dimension,
            "sign": sign,
            "propensity": joint,
            "propensity_positive": 0.40,
            "dimension_propensity": 0.25,
            "sign_propensity": 0.60,
            "joint_propensity": joint,
            "propensity_semantics":
                "P(selected_dimension,observed_sign|pre_action_context)",
            "stabilized_ipw_weight": m07_stabilized_ipw_weight(joint),
            "weighting_target": "uniform_three_contrasts_and_two_signs",
            "requested_dose": requested_dose,
            "realised_dose": sign * requested_dose,
            "policy": "contextual_randomized_layer_consequence",
        }
        tr = make_transition(action=action, info={
            "outcome_kind": "training_batch_proxy",
            "jacobian_semantics":
                "current_old_prototype_distance_proxy_wrt_feature_mean_v1",
            "feature_gradient_semantics":
                "current_batch_total_loss_gradient_wrt_feature_mean_v1",
            "kd_feature_gradient_semantics":
                "current_batch_kd_gradient_wrt_feature_mean_v1",
            "layer_action_regularizer": float(np.mean((action[3:] - 1.0) ** 2)),
            "mechanism_intervention": intervention,
        })
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "m07.jsonl")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(json.dumps(tr.to_record()) + "\n")
            report = audit_transition_log(
                path, expected_count=1,
                required_intervention_policy="contextual_randomized_layer_consequence")
            self.assertTrue(report["all_rows_valid"])

    def test_transition_jsonl_audit_rejects_missing_m07_propensity(self):
        intervention = {
            "policy": "contextual_randomized_layer_consequence",
            "dimension": 1,
            "sign": -1,
            "propensity_positive": 0.40,
            "requested_dose": 0.035,
        }
        tr = make_transition(info={
            "outcome_kind": "training_batch_proxy",
            "jacobian_semantics":
                "current_old_prototype_distance_proxy_wrt_feature_mean_v1",
            "feature_gradient_semantics":
                "current_batch_total_loss_gradient_wrt_feature_mean_v1",
            "kd_feature_gradient_semantics":
                "current_batch_kd_gradient_wrt_feature_mean_v1",
            "layer_action_regularizer": 0.0,
            "mechanism_intervention": intervention,
        })
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "m07_missing_propensity.jsonl")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(json.dumps(tr.to_record()) + "\n")
            with self.assertRaisesRegex(ValueError, "invalid M07 causal intervention"):
                audit_transition_log(
                    path, required_intervention_policy=
                    "contextual_randomized_layer_consequence")

    def test_transition_jsonl_audit_rejects_m07_action_or_probability_mismatch(self):
        dimension, sign, requested_dose = 1, -1, 0.035
        action = np.asarray(BASE_FULL_VEC, dtype=np.float64)
        for i in range(4):
            action[3 + i] += sign * requested_dose * M07_LAYER_BASIS[i][dimension]
        joint = 0.25 * 0.60
        intervention = {
            "dimension": dimension, "sign": sign, "propensity": joint,
            "propensity_positive": 0.40, "dimension_propensity": 0.25,
            "sign_propensity": 0.60, "joint_propensity": joint,
            "propensity_semantics":
                "P(selected_dimension,observed_sign|pre_action_context)",
            "stabilized_ipw_weight": m07_stabilized_ipw_weight(joint),
            "weighting_target": "uniform_three_contrasts_and_two_signs",
            "requested_dose": requested_dose,
            "realised_dose": +requested_dose,  # wrong sign: must fail
            "policy": "contextual_randomized_layer_consequence",
        }
        tr = make_transition(action=action, info={
            "outcome_kind": "training_batch_proxy",
            "jacobian_semantics":
                "current_old_prototype_distance_proxy_wrt_feature_mean_v1",
            "feature_gradient_semantics":
                "current_batch_total_loss_gradient_wrt_feature_mean_v1",
            "kd_feature_gradient_semantics":
                "current_batch_kd_gradient_wrt_feature_mean_v1",
            "layer_action_regularizer": float(np.mean((action[3:] - 1.0) ** 2)),
            "mechanism_intervention": intervention,
        })
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "m07_bad_action.jsonl")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(json.dumps(tr.to_record()) + "\\n")
            with self.assertRaisesRegex(ValueError, "realised dose"):
                audit_transition_log(
                    path, required_intervention_policy=
                    "contextual_randomized_layer_consequence")

    def test_transition_jsonl_audit_requires_m07_record_on_every_candidate_row(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "m07_missing_record.jsonl")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(json.dumps(make_transition().to_record()) + "\\n")
            with self.assertRaisesRegex(ValueError, "missing required intervention policy"):
                audit_transition_log(
                    path, required_intervention_policy=
                    "contextual_randomized_layer_consequence")

    def test_transition_jsonl_audit_rejects_forbidden_sample_fields(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "bad.jsonl")
            rec = make_transition().to_record()
            rec["class_signals"]["17"] = {"images": [1, 2, 3]}
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(json.dumps(rec) + "\n")
            with self.assertRaises(ValueError):
                audit_transition_log(path)


    def test_feature_jacobian_and_distinct_total_kd_gradients(self):
        features = torch.randn(4, 64, requires_grad=True)
        means = np.stack([np.zeros(64), np.ones(64)], axis=0)
        jac = functional_margin_jacobian_sketch(features, means)
        self.assertEqual(jac.shape, (64,))
        self.assertTrue(np.isfinite(jac).all())

        controller = object.__new__(Glia61Controller)
        controller.policy = type("Policy", (), {"needs_grad": True})()
        controller.grad_every = 1
        controller.layer_probe = type("Probe", (), {"store": {}, "tag": ""})()
        controller.pending_conflict = {}
        controller.hook_counts = Counter()
        cls_loss = (features ** 2).mean()
        kd_loss = ((features - 1.0) ** 2).mean()
        controller.prepare_gradients(
            None, cls_loss, kd_loss, [], batch_idx=0, features=features)
        self.assertEqual(controller._pending_feature_gradient_sketch.shape, (64,))
        self.assertEqual(controller._pending_kd_feature_gradient_sketch.shape, (64,))
        self.assertFalse(np.allclose(controller._pending_feature_gradient_sketch,
                                     controller._pending_kd_feature_gradient_sketch))
        self.assertEqual(controller.hook_counts["functional_feature_gradient"], 1)
        self.assertEqual(controller.hook_counts["functional_kd_feature_gradient"], 1)

    def test_layer_projection_is_bounded_and_mean_one(self):
        projected = project_layer_scales([0.5, 0.5, 0.5, 1.5])
        self.assertTrue(all(0.5 <= x <= 1.5 for x in projected))
        self.assertAlmostEqual(sum(projected) / 4.0, 1.0, places=10)
        self.assertEqual(project_layer_scales([1.0] * 4), [1.0] * 4)

    def test_hash_sketch_is_deterministic_and_bounded(self):
        x = np.linspace(-1.0, 1.0, 4096)
        a = signed_hash_sketch(x, 16)
        b = signed_hash_sketch(x, 16)
        self.assertEqual(a.shape, (16,))
        np.testing.assert_array_equal(a, b)
        self.assertTrue(np.all(np.isfinite(a)))

    def test_layer_signals_are_four_layer_bounded_summaries(self):
        store = {}
        for i, name in enumerate(("layer1", "layer2", "layer3", "layer4")):
            store[(name, "new")] = np.arange(1, 65, dtype=np.float64) * (i + 1)
            store[(name, "old")] = -np.arange(1, 65, dtype=np.float64)
        result, sketch = layer_gradient_summaries(store, list(
            ("layer1", "layer2", "layer3", "layer4")))
        self.assertEqual(set(result), {"layer1", "layer2", "layer3", "layer4"})
        self.assertEqual(sketch.shape, (128,))
        self.assertTrue(all("cosine" in result[k] for k in result))
        self.assertTrue(all(len(result[k]["new_sketch"]) == 16 for k in result))
        self.assertLess(result["layer1"]["cosine"], 0.0)


    def test_real_controller_factory_emits_transition61_with_applied_7d_action(self):
        # Bypass __init__: this isolates the real production factory without
        # requiring a repository checkout identity or a training runtime.
        controller = object.__new__(Glia61Controller)
        controller.last_action_dict = {
            "distill_mult": 1.1, "apg_blend": 0.2, "lr_mult": 0.9,
            "layer_scales": [1.2, 1.1, 0.9, 0.8],
        }
        controller._pending_layer_signals = {"layer1": {"observed": True}}
        controller._pending_class_signals = {"17": {"count": 2}}
        controller._pending_gradient_sketch = np.ones(128)
        controller.policy = type("Policy", (), {"last_intervention_record": None})()
        controller.hook_counts = Counter()
        controller._pending_margin_proxy_jacobian = np.ones(64)
        controller._pending_feature_gradient_sketch = -np.ones(64)
        controller._pending_kd_feature_gradient_sketch = np.ones(64)
        tr = controller._make_transition(
            state=np.zeros(32), action=np.zeros(3), reward=0.1,
            next_state=np.ones(32), outcome=np.zeros(5),
            arm="R61-M01", info={"stable": False},
        )
        self.assertIsInstance(tr, Transition61)
        np.testing.assert_allclose(tr.action, [1.1, 0.2, 0.9, 1.2, 1.1, 0.9, 0.8])
        self.assertEqual(tr.class_signals["17"]["count"], 2.0)
        self.assertEqual(tr.gradient_sketch.shape, (128,))
        self.assertEqual(tr.jacobian_sketch.shape, (64,))
        self.assertEqual(tr.feature_gradient_sketch.shape, (64,))
        self.assertEqual(tr.kd_feature_gradient_sketch.shape, (64,))
        self.assertAlmostEqual(tr.outcome[3], 0.025, places=8)
        self.assertAlmostEqual(tr.reward, 0.0995, places=8)
        self.assertIn("current_margin_proxy_jacobian_sketch", tr.info)
        self.assertEqual(tr.info["jacobian_semantics"],
                         "current_old_prototype_distance_proxy_wrt_feature_mean_v1")



    def test_controller_binds_m07_realised_dose_to_transition_action(self):
        dimension, sign, dose = 2, 1, 0.035
        full = np.asarray(BASE_FULL_VEC, dtype=np.float64)
        for i in range(4):
            full[3 + i] += sign * dose * M07_LAYER_BASIS[i][dimension]
        controller = object.__new__(Glia61Controller)
        controller.last_action_dict = {
            "distill_mult": float(full[0]),
            "apg_blend": float(full[1]),
            "lr_mult": float(full[2]),
            "layer_scales": full[3:].tolist(),
        }
        controller._pending_layer_signals = {}
        controller._pending_class_signals = {}
        controller._pending_gradient_sketch = None
        controller._pending_margin_proxy_jacobian = None
        controller._pending_feature_gradient_sketch = None
        controller._pending_kd_feature_gradient_sketch = None
        controller.policy = type("Policy", (), {
            "last_intervention_record": {
                "policy": "contextual_randomized_layer_consequence",
                "dimension": dimension,
            }
        })()
        tr = controller._make_transition(
            state=np.zeros(32), action=np.zeros(3), reward=0.0,
            next_state=np.ones(32), outcome=np.zeros(5),
            arm="R61-M07", info={},
        )
        self.assertAlmostEqual(
            tr.info["mechanism_intervention"]["realised_dose"], sign * dose,
            places=9)

    def test_unsampled_batch_clears_previous_gradient_probe_state(self):
        controller = object.__new__(Glia61Controller)
        controller.layer_probe = type("Probe", (), {
            "store": {("layer1", "new"): np.ones(4)}
        })()
        controller.pending_conflict = {"grad_conflict_cos": 0.9}
        controller.policy = type("Policy", (), {"needs_grad": False})()
        controller.grad_every = 4
        controller.prepare_gradients(None, None, None, [], batch_idx=1)
        self.assertEqual(controller.layer_probe.store, {})
        self.assertEqual(controller.pending_conflict["grad_conflict_cos"], 0.0)
        self.assertEqual(controller.pending_conflict["layer_norm_ratio"], 1.0)

    def test_realised_per_layer_parameter_updates_are_sampled_without_rng(self):
        import torch
        class TinyBackbone(torch.nn.Module):
            def __init__(self):
                super().__init__()
                for name in ("layer1", "layer2", "layer3", "layer4"):
                    setattr(self, name, torch.nn.Linear(4, 4, bias=True))
        model = TinyBackbone()
        controller = object.__new__(Glia61Controller)
        controller._pre_step_layer_samples = {}
        controller.hook_counts = Counter()
        controller.before_optimizer_step(type("A", (), {"model": model})(),
                                         samples_per_parameter=4)
        with torch.no_grad():
            for p in model.parameters():
                p.add_(0.01)
        controller.after_optimizer_step(type("A", (), {"model": model})())
        signals = controller._pending_layer_update_signals
        self.assertEqual(set(signals), {"layer1", "layer2", "layer3", "layer4"})
        for layer in signals:
            self.assertGreater(signals[layer]["sampled_parameter_update_count"], 0)
            self.assertGreater(signals[layer]["sampled_parameter_update_norm"], 0.0)
            self.assertEqual(len(signals[layer]["parameter_update_sketch"]), 16)

    def test_missing_layer_gradient_is_absent_not_fabricated(self):
        result, sketch = layer_gradient_summaries({}, [])
        self.assertIsNone(sketch)
        self.assertTrue(all(not result[k]["observed"] for k in result))

    def test_class_summaries_use_global_class_ids_and_current_batch_only(self):
        import torch
        logits = torch.tensor([[3.0, 0.0], [0.0, 2.0], [0.5, 1.0]])
        local = torch.tensor([0, 1, 0])
        global_ids = torch.tensor([17, 42, 17])
        features = torch.tensor([[1.0, 0.0], [0.0, 1.0], [0.5, 0.5]])
        result = class_batch_summaries(logits, local, global_ids, features)
        self.assertEqual(set(result), {"17", "42"})
        self.assertEqual(result["17"]["count"], 2)
        self.assertEqual(result["42"]["count"], 1)
        self.assertEqual(len(result["17"]["feature_mean_sketch"]), 16)
        self.assertNotIn("labels", result["17"])
        self.assertNotIn("samples", result["17"])


if __name__ == "__main__":
    unittest.main()

"""Behavior tests for M07-M09 and M13-M20 independent learner drafts."""
import os
import sys
import unittest
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from approach.glia61.action_schema import action_to_full_vec, BASE_FULL_VEC
from approach.glia61.transition import Transition61
from approach.glia61.m07_contract import (
    M07_TARGET_JOINT_PROPENSITY, m07_stabilized_ipw_weight,
)
from approach.glia61.mechanisms import build_mechanism61
from approach.glia61.mechanism_advanced import (
    M07CausalMicroIntervention, M08ClassFunctionalHazard,
    M09SparseFunctionalCollisionRepair, M13AcquisitionPlateauPredictor,
    M14ClassAcquisitionElasticity, M15FunctionalGradientNovelty,
    M16RetentionAcquisitionPareto, M17PredictiveFunctionalMPC,
    M10FunctionalJacobianDamagePredictor, M11FunctionalNullspaceProtection,
    M12LayerwiseFunctionalConsequence, M18StateConditionedMetaplasticity,
    M19LEBTAPGChannelArbitration, M20CrossStateFunctionalTransfer,
)


def make_tr(i, action=None, good=True, conflict=False, class_id="17",
            gradient=True, offset=0.0):
    x = np.sin(np.arange(32, dtype=np.float64) * 0.11 + i * 0.13) + offset
    xn = x + 0.015 * np.cos(np.arange(32, dtype=np.float64) * 0.17 + i)
    a = np.asarray(BASE_FULL_VEC if action is None else action, dtype=np.float64)
    y = np.asarray([0.12 if good else -0.10,
                    0.10 if good else -0.20, 0.2, 0.01, 0.0])
    layers = {}
    for name in ("layer1", "layer2", "layer3", "layer4"):
        layer_conflict = bool(conflict and name == "layer1")
        layers[name] = {
            "cosine": -0.8 if layer_conflict else 0.1,
            "negative_projection": 0.5 if layer_conflict else 0.0,
            "new_norm": 1.0, "old_norm": 1.0,
            "new_sketch": [0.1] * 16, "old_sketch": [0.2] * 16,
            "observed": True, "registered": True,
            "sampled_parameter_update_norm": 0.01,
            "sampled_parameter_update_rms": 0.001,
            "sampled_parameter_update_count": 32,
            "parameter_update_sketch": [0.01] * 16,
            "parameter_update_observed": True,
        }
    return Transition61(
        state=x, action=a, reward=float(y[0] + y[1]),
        next_state=xn, outcome=y, arm="R61-M-DRAFT",
        info={"outcome_kind": "training_batch_proxy",
              "jacobian_semantics": "current_old_prototype_distance_proxy_wrt_feature_mean_v1",
              "feature_gradient_semantics": "current_batch_total_loss_gradient_wrt_feature_mean_v1",
              "kd_feature_gradient_semantics": "current_batch_kd_gradient_wrt_feature_mean_v1",
              "layer_action_regularizer": float(np.mean((a[3:] - 1.0) ** 2)),
              "old_margin": 0.5 - 0.01 * i},
        layer_signals=layers,
        class_signals={str(class_id): {
            "count": 4, "ce_mean": 0.8 - 0.01 * i,
            "accuracy": 0.8 if good else 0.5,
            "logit_margin_mean": 0.5 - 0.01 * i,
            "feature_mean_sketch": [0.1] * 16,
            "feature_mean_norm": 1.0,
        }},
        gradient_sketch=(np.linspace(-1, 1, 128) if gradient else None),
        jacobian_sketch=(np.ones(64) / 8.0 if gradient else None),
        feature_gradient_sketch=(-np.ones(64) / 8.0 if gradient else None),
        kd_feature_gradient_sketch=(-np.ones(64) / 8.0 if gradient else None),
    )


class AdvancedMechanismDraftTest(unittest.TestCase):
    def test_independent_builder_constructs_all_twenty_mechanisms(self):
        for i in range(1, 21):
            arm = "R61-M%02d" % i
            policy = build_mechanism61(arm, seed=17)
            self.assertEqual(policy.mechanism_id, "M%02d" % i)
            self.assertNotEqual(policy.__class__.__module__,
                                "approach.glia61.policies")

    def test_m07_records_contextual_randomized_layer_dose(self):
        p = M07CausalMicroIntervention(seed=7)
        for i in range(48):
            state = make_tr(i).state
            action = p.act(state)
            full = action_to_full_vec(action)
            self.assertAlmostEqual(full[0], 1.0, places=12)
            self.assertAlmostEqual(full[1], 0.10, places=12)
            self.assertAlmostEqual(full[2], 1.0, places=12)
            self.assertAlmostEqual(float(np.asarray(full[3:], dtype=np.float64).mean()), 1.0, places=10)
            record = p.last_intervention_record
            self.assertEqual(record["policy"],
                             "contextual_randomized_layer_consequence")
            self.assertGreaterEqual(record["propensity_positive"], 0.25)
            self.assertLessEqual(record["propensity_positive"], 0.75)
            expected_sign_propensity = (
                record["propensity_positive"] if record["sign"] == 1
                else 1.0 - record["propensity_positive"]
            )
            self.assertAlmostEqual(record["sign_propensity"],
                                   expected_sign_propensity)
            self.assertAlmostEqual(record["propensity"],
                                   record["dimension_propensity"] *
                                   record["sign_propensity"])
            self.assertAlmostEqual(record["propensity"],
                                   record["joint_propensity"])
            self.assertGreater(record["propensity"], 0.0)
            self.assertLessEqual(record["propensity"], 1.0)
            self.assertAlmostEqual(
                record["stabilized_ipw_weight"],
                m07_stabilized_ipw_weight(record["propensity"]))
            self.assertAlmostEqual(
                record["stabilized_ipw_weight"],
                M07_TARGET_JOINT_PROPENSITY / record["propensity"])
            p.observe(make_tr(i, action=full, good=(i % 2 == 0)))
            self.assertAlmostEqual(
                p.last_applied_probe["realised_dose"],
                record["sign"] * p.DOSE, places=8)
            self.assertAlmostEqual(
                p.last_applied_probe["stabilized_ipw_weight"],
                record["stabilized_ipw_weight"])
        self.assertEqual(int(p.counts.sum()), 47)
        self.assertEqual(p.credit_updates, 47)
        self.assertEqual(p.credit_queued, 48)
        diagnostics = p.diagnostics()
        accounting = diagnostics["credit_accounting"]
        self.assertEqual(accounting["queued_actions"], 48)
        self.assertEqual(accounting["credited_actions"], 47)
        self.assertEqual(accounting["right_censored_actions"], 1)
        self.assertTrue(accounting["accounting_valid"])
        calibration = diagnostics["response_model"]["prequential_calibration"]
        self.assertEqual(
            calibration["all_contrasts"]["acquisition_training_proxy"]["n"], 47)
        self.assertEqual(
            calibration["all_contrasts"]["old_prototype_retention_training_proxy"]["n"], 47)
        self.assertEqual(
            sum(diagnostics["response_model"]["credited_samples_by_contrast"].values()),
            47)
        self.assertEqual(p.last_hooks, [
            "causal_micro_intervention",
            "contextual_functional_consequence_model",
        ])

    def test_m07_rls_uses_stabilized_joint_propensity_weight(self):
        p = M07CausalMicroIntervention(seed=31)
        context = np.linspace(-0.2, 0.2, 11)
        dose = -p.DOSE
        phi = p._features(context, dose)
        target = np.asarray([0.12, 0.10], dtype=np.float64)
        weight = 2.75
        p.last_applied_probe = {
            "dim": 1,
            "context": context.copy(),
            "realised_dose": dose,
            "stabilized_ipw_weight": weight,
        }
        tr = make_tr(1, good=True)
        model = p.models[1]
        prior_precision = np.eye(22, dtype=np.float64) * 8.0
        prior_phi = prior_precision @ phi
        expected_gain = weight * prior_phi / (
            p.FORGETTING + weight * float(phi @ prior_phi))
        expected_theta = np.outer(expected_gain, target)
        p.observe(tr)
        np.testing.assert_allclose(model["theta"], expected_theta, rtol=1e-10, atol=1e-12)
        self.assertEqual(p.credit_updates, 1)
        self.assertEqual(int(p.counts[1]), 1)
        calibration = p.diagnostics()["response_model"]["prequential_calibration"]
        first = calibration["by_contrast"]["1"]["acquisition_training_proxy"]
        self.assertEqual(first["n"], 1)
        self.assertAlmostEqual(first["mean_prediction"], 0.0)
        self.assertAlmostEqual(first["mean_target"], target[0])
        self.assertAlmostEqual(first["mae"], abs(target[0]))

    def test_m08_learns_class_specific_hazard(self):
        p = M08ClassFunctionalHazard(seed=1)
        p.observe(make_tr(0, good=True))
        p.observe(make_tr(1, good=False))
        self.assertGreater(p.classes["17"]["hazard"], 0.0)
        a = p.act(make_tr(2).state)
        self.assertGreaterEqual(a["distill_mult"], 1.0)

    def test_m09_sparse_dictionary_changes_only_retrieved_layers(self):
        p = M09SparseFunctionalCollisionRepair(seed=2)
        tr = make_tr(0, good=False, conflict=True)
        p.observe(tr)
        self.assertGreater(len(p.atoms["layer1"]), 0)
        a = p.act(tr.state)
        self.assertLess(a["layer_scales"][0], 1.0)
        self.assertTrue(np.allclose(a["layer_scales"][1:],
                                    [1.0, 1.0, 1.0], atol=0.3))


    def test_m10_predicts_proxy_damage_from_jacobian_gradient_pair(self):
        p = M10FunctionalJacobianDamagePredictor(seed=3)
        for i in range(8):
            p.observe(make_tr(i, gradient=True))
        self.assertEqual(len(p.history), 8)
        self.assertGreater(p.predicted_damage, 0.0)
        action = p.act(make_tr(9).state)
        self.assertGreater(action["distill_mult"], 1.0)

    def test_m11_builds_historical_jacobian_basis_and_attenuates_layer4(self):
        p = M11FunctionalNullspaceProtection(seed=4)
        p.observe(make_tr(0, gradient=True))
        action = p.act(make_tr(1).state)
        self.assertEqual(len(p.basis_memory), 1)
        self.assertGreater(p.latest_leakage, 0.9)
        self.assertLess(action["layer_scales"][3], 1.0)

    def test_m12_learns_four_independent_layer_consequence_models(self):
        p = M12LayerwiseFunctionalConsequence(seed=5, eps=0.02)
        for i in range(16):
            action = p.act(make_tr(i).state)
            full = action_to_full_vec(action)
            p.observe(make_tr(i, action=full, good=(i % 2 == 0)))
        self.assertEqual([m["count"] for m in p.models], [16] * 4)
        action = p.act(make_tr(20).state)
        self.assertEqual(len(action["layer_scales"]), 4)
        self.assertAlmostEqual(float(np.mean(action["layer_scales"])), 1.0, places=8)

    def test_m20_requires_target_evidence_before_cross_state_transfer(self):
        p = M20CrossStateFunctionalTransfer(seed=23)
        seq = [
            (-2.5, 1.10), (2.5, 0.95), (-2.5, 1.10), (2.5, 0.95),
        ]
        for i, (offset, distill) in enumerate(seq):
            action = np.asarray(BASE_FULL_VEC, dtype=np.float64).copy()
            action[0] = distill
            p.observe(make_tr(i, action=action, offset=offset))
        self.assertGreaterEqual(len(p.nodes), 2)
        self.assertIn((0, 1), p.maps)

        target = make_tr(10, offset=2.5).state
        rejected = p.act(target)
        self.assertTrue(np.allclose(action_to_full_vec(rejected), BASE_FULL_VEC))
        self.assertEqual(p.last_transfer_audit["status"], "rejected_or_unsupported")

        candidate_delta = np.asarray([0.10, 0, 0, 0, 0, 0, 0], dtype=np.float64)
        samples = []
        for i in range(16):
            jitter = (i - 7.5) * 0.0002
            good = candidate_delta.copy()
            good[0] += jitter
            neutral = np.zeros(7, dtype=np.float64)
            neutral[0] += jitter
            samples.append((good, np.asarray([0.20, 0.20])))
            samples.append((neutral, np.asarray([-0.10, -0.10])))
        p.nodes[1]["samples"] = samples
        p.maps[(0, 1)]["T"] = np.eye(7)
        p.maps[(0, 1)]["count"] = 8

        accepted = p.act(target)
        full = action_to_full_vec(accepted)
        self.assertGreater(np.linalg.norm(full - np.asarray(BASE_FULL_VEC)), 0.0)
        self.assertEqual(p.last_transfer_audit["status"], "accepted")
        self.assertGreater(p.last_transfer_audit["margin"], 0.0)
        self.assertIn("cross_state_target_outcome_validation", p.last_hooks)

        # Functional relation and consequence memory survive task boundaries.
        remembered = len(p.nodes[1]["samples"])
        p.on_task_boundary()
        self.assertEqual(len(p.nodes[1]["samples"]), remembered)

        # Reverse the target-local evidence: neutral must now win.
        p.nodes[1]["samples"] = [
            (delta.copy(), np.asarray([-0.10, -0.10]) if delta[0] > 0.05
             else np.asarray([0.20, 0.20]))
            for delta, _ in samples
        ]
        rejected_again = p.act(target)
        self.assertTrue(np.allclose(action_to_full_vec(rejected_again), BASE_FULL_VEC))
        self.assertEqual(p.last_transfer_audit["status"], "rejected_or_unsupported")

    def test_m13_m14_m15_m16_m17_m18_m19_m20_learn_and_act(self):
        classes = [
            M13AcquisitionPlateauPredictor, M14ClassAcquisitionElasticity,
            M15FunctionalGradientNovelty, M16RetentionAcquisitionPareto,
            M17PredictiveFunctionalMPC, M18StateConditionedMetaplasticity,
            M19LEBTAPGChannelArbitration, M20CrossStateFunctionalTransfer,
        ]
        for cls in classes:
            with self.subTest(mechanism=cls.mechanism_id):
                p = cls(seed=11, lr=0.02, eps=0.02)
                for i in range(20):
                    action = p.act(make_tr(i, offset=(i % 4) * 0.3).state)
                    full = action_to_full_vec(action)
                    self.assertTrue(np.isfinite(full).all())
                    self.assertTrue(0.10 <= full[0] <= 1.50)
                    self.assertTrue(0.0 <= full[1] <= 1.0)
                    self.assertTrue(0.50 <= full[2] <= 1.50)
                    p.observe(make_tr(i, action=full, good=(i % 2 == 0),
                                      offset=(i % 4) * 0.3))
                self.assertEqual(len(p.memory.slow), 20)
                if cls is M14ClassAcquisitionElasticity:
                    self.assertIn("17", p.class_models)
                elif cls is M15FunctionalGradientNovelty:
                    self.assertIsNotNone(p.latest_gradient)
                elif cls is M16RetentionAcquisitionPareto:
                    self.assertEqual(len(p.experiences), 20)
                elif cls is M17PredictiveFunctionalMPC:
                    self.assertGreater(np.linalg.norm(p.ensemble[0]["theta"]), 0.0)
                elif cls is M18StateConditionedMetaplasticity:
                    self.assertGreater(np.linalg.norm(p.model), 0.0)
                elif cls is M19LEBTAPGChannelArbitration:
                    self.assertGreater(len(p.contexts), 0)
                elif cls is M20CrossStateFunctionalTransfer:
                    self.assertGreater(len(p.nodes), 0)


if __name__ == "__main__":
    unittest.main()

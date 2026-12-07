"""FSCCL-61 Stage 2A runtime data-contract tests; CPU only, no training."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, ".."))
SRC = os.path.join(REPO, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import numpy as np
from approach.glia61.action_schema import BASE_FULL_VEC
from approach.glia61.transition import (
    STATE_DIM, OUTCOME_DIM, TRANSITION_SCHEMA, Transition61,
)
from approach.glia61.signals import (
    signed_hash_sketch, layer_gradient_summaries, class_batch_summaries,
)


def make_transition(**overrides):
    values = dict(
        state=np.zeros(STATE_DIM),
        action=np.asarray(BASE_FULL_VEC, dtype=np.float64),
        reward=0.0,
        next_state=np.ones(STATE_DIM),
        outcome=np.zeros(OUTCOME_DIM),
        arm="R61-M01",
        info={"outcome_kind": "training_batch_proxy"},
        layer_signals={},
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

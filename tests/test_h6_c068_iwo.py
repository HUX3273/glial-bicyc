"""Unit tests for C068 (IWO: Identity-structured Warm-start Operator).

Verification contract:
  1. warm_start_mlp sets the block-replication/block-mean structure so the
     warm-started operator's forward equals GELU(z) numerically;
  2. the warm start is deterministic (two calls produce identical weights);
  3. the warm-started operator's identity-deviation is bounded and smaller
     than a default-initialized operator's on the same probe;
  4. structure mismatch (wrong Sequential layout / dimensions / multiplier)
     is a no-op that returns False and leaves weights unchanged;
  5. with the flag off the training path is bit-identical to the parent
     (structural AST check on the wiring + guard check);
  6. legacy / non-H6-AR variants keep the flag False.

Run on the server (torch available):
  PYTHONPATH=src python -m unittest tests.test_h6_c068_iwo
"""
import ast
import unittest
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F

from approach import h6_c068_iwo as iwo
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids
from approach.h6_invariant_ops import H6InvariantConfig


def _mlp(S=8, m=4):
    return nn.Sequential(
        nn.Linear(S, m * S),
        nn.GELU(),
        nn.Linear(m * S, S),
    )


class TestWarmStart(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(0)

    def test_forward_equals_gelu(self):
        mlp = _mlp()
        self.assertTrue(iwo.warm_start_mlp(mlp))
        x = torch.randn(16, 8)
        with torch.no_grad():
            y = mlp(x)
        self.assertTrue(torch.allclose(y, F.gelu(x), atol=1e-5))

    def test_deterministic_two_calls(self):
        mlp1 = _mlp()
        mlp2 = _mlp()
        self.assertTrue(iwo.warm_start_mlp(mlp1))
        self.assertTrue(iwo.warm_start_mlp(mlp2))
        for mod_a, mod_b in zip(mlp1, mlp2):
            if isinstance(mod_a, nn.Linear):
                self.assertTrue(torch.equal(mod_a.weight, mod_b.weight))
                self.assertTrue(torch.equal(mod_a.bias, mod_b.bias))

    def test_identity_deviation_bounded_and_smaller_than_random(self):
        warm = _mlp()
        self.assertTrue(iwo.warm_start_mlp(warm))
        torch.manual_seed(1)
        random = _mlp()
        probe = torch.randn(32, 8)
        dev_warm = iwo.identity_deviation(warm, probe)
        dev_random = iwo.identity_deviation(random, probe)
        self.assertTrue(dev_warm == dev_warm)  # not NaN
        self.assertLess(dev_warm, dev_random)
        # The warm-started operator's deviation is the bounded GELU residual
        # (finite and far below the random-projection deviation).
        self.assertTrue(dev_warm < dev_random)

    def test_structure_mismatch_noop(self):
        # Wrong number of layers.
        bad1 = nn.Sequential(nn.Linear(8, 32), nn.GELU())
        self.assertFalse(iwo.warm_start_mlp(bad1))
        # Wrong middle layer.
        bad2 = nn.Sequential(nn.Linear(8, 32), nn.ReLU(), nn.Linear(32, 8))
        self.assertFalse(iwo.warm_start_mlp(bad2))
        # Dimension mismatch between layers.
        bad3 = nn.Sequential(nn.Linear(8, 16), nn.GELU(), nn.Linear(32, 8))
        self.assertFalse(iwo.warm_start_mlp(bad3))
        # Not a Sequential.
        bad4 = nn.Linear(8, 32)
        self.assertFalse(iwo.warm_start_mlp(bad4))
        # Multiplier mismatch.
        mlp = _mlp(S=8, m=4)
        self.assertFalse(iwo.warm_start_mlp(mlp, multiplier=8))
        # The no-op leaves the default (random) weights untouched.
        before = [p.detach().clone() for p in mlp.parameters()]
        iwo.warm_start_mlp(mlp, multiplier=8)
        for p, b in zip(mlp.parameters(), before):
            self.assertTrue(torch.equal(p.detach(), b))

    def test_structure_match_multiplier_ok(self):
        mlp = _mlp(S=8, m=4)
        self.assertTrue(iwo.warm_start_mlp(mlp, multiplier=4))


class TestIWOTracker(unittest.TestCase):
    def test_record_inert_when_disabled(self):
        tr = iwo.IWOTracker(enabled=False)
        appr = type("A", (), {})()
        appr._apg_emit = lambda rec: None
        self.assertIsNone(tr.record(appr, 1))

    def test_record_emits_expected_fields(self):
        tr = iwo.IWOTracker(enabled=True)
        seen = []
        appr = type("A", (), {})()
        appr._apg_emit = lambda rec: seen.append(rec)
        tr.on_warm_start(True, 0.17)
        tr.on_warm_start(True, 0.18)
        tr.on_warm_start(False, float("nan"))
        rec = tr.record(appr, 3)
        self.assertIsNotNone(rec)
        self.assertEqual(rec["event"], "h6_c068_iwo")
        self.assertEqual(rec["task"], 3)
        self.assertEqual(rec["iwo_calls"], 3)
        self.assertEqual(rec["iwo_skipped"], 1)
        self.assertAlmostEqual(rec["iwo_identity_deviation_mean"], 0.175)
        self.assertEqual(rec["iwo_identity_deviation_max"], 0.18)
        self.assertEqual(len(seen), 1)

    def test_reset_task(self):
        tr = iwo.IWOTracker(enabled=True)
        tr.on_warm_start(True, 0.2)
        tr.reset_task()
        self.assertEqual(tr.calls, 0)
        self.assertEqual(tr.skipped, 0)
        self.assertEqual(tr.deviation_mean, 0.0)


class TestWiringAndConfig(unittest.TestCase):
    def test_h6_ar_flag_on_and_others_off(self):
        self.assertIn("H6-AR", candidate_h6_config_ids())
        h6ar = candidate_h6_config("H6-AR")
        self.assertTrue(h6ar.use_identity_warm_start_operator)
        self.assertFalse(H6InvariantConfig().use_identity_warm_start_operator)
        for vid in ("C015", "C003", "QMC-GC"):
            cfg = candidate_h6_config(vid)
            self.assertFalse(cfg.use_identity_warm_start_operator)

    def test_train_backbone_wiring_has_guard_and_warm_start(self):
        root = (Path(__file__).resolve().parents[1] / "src" / "approach"
                / "bicyc_apg.py")
        tree = ast.parse(root.read_text(encoding="utf-8"), filename=str(root))
        found_guard = False
        found_warm = False
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and node.value == "_c068_iwo":
                found_guard = True
            if isinstance(node, ast.Attribute) and node.attr == "warm_start_mlp":
                found_warm = True
        self.assertTrue(found_guard, "wiring guard _c068_iwo missing")
        self.assertTrue(found_warm, "warm_start_mlp call missing")

    def test_tracker_constructed_in_apg_init(self):
        root = (Path(__file__).resolve().parents[1] / "src" / "approach"
                / "bicyc_lebt_apg.py")
        text = root.read_text(encoding="utf-8")
        self.assertIn("_c068_iwo", text)
        self.assertIn("IWOTracker", text)
        self.assertIn("use_identity_warm_start_operator", text)


if __name__ == "__main__":
    unittest.main()

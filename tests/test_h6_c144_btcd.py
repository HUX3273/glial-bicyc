# -*- coding: utf-8 -*-
"""Unit tests for C144 BTCD (boundary transport competition damping)."""
import ast
import json
import math
import os
import pathlib
import unittest

import torch

from approach import h6_c144_btcd
from approach.glia61.config import candidate_h6_config
from approach.h6_invariant_ops import H6InvariantConfig

ROOT = pathlib.Path(__file__).resolve().parents[1]


class _LinearMap(torch.nn.Module):
    def __init__(self, W):
        super().__init__()
        self.W = torch.nn.Parameter(W.clone())

    def forward(self, x):
        return x @ self.W.t()


class TestFlag(unittest.TestCase):
    def test_flag_only_on_h6_ar(self):
        ar = candidate_h6_config("H6-AR")
        self.assertTrue(getattr(ar, "use_c144_transport_competition_damping", False))
        default = H6InvariantConfig()
        self.assertFalse(default.use_c144_transport_competition_damping)
        other = candidate_h6_config("QMC-GC")
        self.assertFalse(getattr(other, "use_c144_transport_competition_damping", False))

    def test_env_disable(self):
        ar = candidate_h6_config("H6-AR")
        old = os.environ.get("GLIA_H6_C144_BTCD")
        os.environ["GLIA_H6_C144_BTCD"] = "0"
        try:
            self.assertFalse(h6_c144_btcd.flag_enabled(ar))
        finally:
            if old is None:
                os.environ.pop("GLIA_H6_C144_BTCD", None)
            else:
                os.environ["GLIA_H6_C144_BTCD"] = old
        self.assertTrue(h6_c144_btcd.flag_enabled(ar))


class TestPenalty(unittest.TestCase):
    def test_gain_formula(self):
        S = 4
        old_means = torch.tensor([[1.0, 0.0, 0.0, 0.0]])
        M_old = h6_c144_btcd.old_prototype_directions(old_means)
        targets = torch.tensor([0, 0])
        z_old = torch.tensor([[0.0, 1.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]])
        z_new = torch.tensor([[0.0, 1.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]])
        W = torch.tensor([[0.0, 1.0, 0.0, 0.0],
                          [1.0, 0.0, 0.0, 0.0],
                          [0.0, 0.0, 1.0, 0.0],
                          [0.0, 0.0, 0.0, 1.0]])
        A_g = _LinearMap(W)
        loss, stats = h6_c144_btcd.penalty(A_g, M_old, z_old, z_new, targets, old_means)
        self.assertAlmostEqual(float(loss), 1.0, places=5)
        self.assertAlmostEqual(stats["btcd_align_old"], 0.0, places=5)
        self.assertAlmostEqual(stats["btcd_align_new"], 1.0, places=5)
        self.assertAlmostEqual(stats["btcd_gain"], 1.0, places=5)
        self.assertAlmostEqual(stats["btcd_hinge"], 1.0, places=5)
        self.assertEqual(stats["btcd_pairs"], 1.0)

    def test_identity_same_space_is_exact_zero(self):
        torch.manual_seed(0)
        S = 6
        old_means = torch.randn(3, S)
        M_old = h6_c144_btcd.old_prototype_directions(old_means)
        z = torch.randn(6, S)
        targets = torch.tensor([0, 0, 0, 1, 1, 1])
        A_g = _LinearMap(torch.eye(S))
        loss, stats = h6_c144_btcd.penalty(A_g, M_old, z, z.clone(), targets, old_means)
        self.assertEqual(float(loss), 0.0)
        self.assertEqual(stats["btcd_hinge"], 0.0)
        self.assertAlmostEqual(stats["btcd_align_old"], stats["btcd_align_new"], places=6)

    def test_gradient_flows_only_to_adapter(self):
        S = 4
        old_means = torch.tensor([[1.0, 0.0, 0.0, 0.0]])
        M_old = h6_c144_btcd.old_prototype_directions(old_means)
        targets = torch.tensor([0, 0, 0])
        z_old = torch.tensor([[0.0, 1.0, 0.0, 0.0]] * 3, requires_grad=True)
        z_new = torch.tensor([[0.0, 1.0, 0.0, 0.0]] * 3, requires_grad=True)
        W = torch.tensor([[0.0, 0.0, 0.0, 0.0],
                          [0.6, 1.0, 0.0, 0.0],
                          [0.8, 0.0, 1.0, 0.0],
                          [0.0, 0.0, 0.0, 1.0]])
        A_g = _LinearMap(W)
        loss, stats = h6_c144_btcd.penalty(A_g, M_old, z_old, z_new, targets, old_means)
        self.assertGreater(float(loss), 0.0)
        loss = loss * 1.0
        loss.backward()
        self.assertIsNotNone(A_g.W.grad)
        self.assertGreater(float(A_g.W.grad.abs().sum()), 0.0)
        self.assertIsNone(z_old.grad)
        self.assertIsNone(z_new.grad)

    def test_degenerate_batch_zero(self):
        S = 4
        z = torch.randn(3, S)
        targets = torch.tensor([0, 1, 2])
        # 1) empty old prototype set
        empty_means = torch.zeros(0, S)
        M_empty = h6_c144_btcd.old_prototype_directions(empty_means)
        self.assertIsNone(M_empty)
        loss, stats = h6_c144_btcd.penalty(
            _LinearMap(torch.eye(S)), M_empty, z, z, targets, empty_means)
        self.assertEqual(float(loss), 0.0)
        self.assertEqual(stats["btcd_batches"], 0.0)
        # 2) no class with >= 2 samples in the batch
        old_means = torch.randn(2, S)
        M_old = h6_c144_btcd.old_prototype_directions(old_means)
        loss2, stats2 = h6_c144_btcd.penalty(
            _LinearMap(torch.eye(S)), M_old, z, z, targets, old_means)
        self.assertEqual(float(loss2), 0.0)
        self.assertEqual(stats2["btcd_batches"], 0.0)
        self.assertEqual(stats2["btcd_pairs"], 0.0)


class TestTelemetryAndWiring(unittest.TestCase):
    def test_accumulate_and_record(self):
        state = h6_c144_btcd.new_state()
        s1 = {"btcd_valid": 1.0, "btcd_batches": 1.0, "btcd_pairs": 4.0,
              "btcd_align_old": 0.4, "btcd_align_new": 0.5,
              "btcd_gain": 0.1, "btcd_hinge": 0.1}
        s2 = {"btcd_valid": 1.0, "btcd_batches": 1.0, "btcd_pairs": 6.0,
              "btcd_align_old": 0.6, "btcd_align_new": 0.7,
              "btcd_gain": 0.1, "btcd_hinge": 0.2}
        h6_c144_btcd.accumulate(state, s1)
        h6_c144_btcd.accumulate(state, s2)
        h6_c144_btcd.accumulate(state, {"btcd_batches": 0.0})
        rec = h6_c144_btcd.telemetry_record(state, task=5)
        self.assertEqual(rec["event"], "h6_c144_btcd")
        self.assertEqual(int(rec["task"]), 5)
        self.assertEqual(rec["btcd_active"], 1.0)
        self.assertEqual(rec["btcd_batches"], 2.0)
        self.assertAlmostEqual(rec["btcd_pairs"], 10.0, places=6)
        self.assertAlmostEqual(rec["btcd_align_old"], 0.5, places=6)
        self.assertAlmostEqual(rec["btcd_align_new"], 0.6, places=6)
        self.assertAlmostEqual(rec["btcd_gain"], 0.1, places=6)
        self.assertAlmostEqual(rec["btcd_hinge"], 0.15, places=6)
        self.assertAlmostEqual(rec["btcd_hinge_max"], 0.2, places=6)
        for k in h6_c144_btcd._TELEMETRY_KEYS:
            self.assertIn(k, rec)
            self.assertIsInstance(rec[k], (int, float))
            self.assertTrue(math.isfinite(float(rec[k])))
        json.dumps(rec)
        # empty accumulator must still emit numeric zeros
        rec0 = h6_c144_btcd.telemetry_record(h6_c144_btcd.new_state(), task=0)
        self.assertEqual(rec0["btcd_batches"], 0.0)
        self.assertEqual(rec0["btcd_hinge"], 0.0)

    def test_source_wiring(self):
        src = (ROOT / "src/approach/bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("h6_c144_btcd", src)
        self.assertEqual(src.count("h6_c144_btcd.penalty("), 2)
        self.assertEqual(src.count("h6_c144_btcd.telemetry_record("), 2)
        # both refit loops contain a penalty call and a telemetry block
        i_r = src.index("def _adapt_routed")
        i_u = src.index("def _adapt_unrouted_quadrature")
        self.assertLess(i_u, i_r)
        p_u = src.index("h6_c144_btcd.penalty(", i_u)
        p_r = src.index("h6_c144_btcd.penalty(", i_r)
        self.assertTrue(i_u < p_u < i_r)
        self.assertGreater(p_r, i_r)
        self.assertIn("h6_c144_btcd.telemetry_record(", src[i_u:i_r])
        self.assertIn("h6_c144_btcd.telemetry_record(", src[i_r:])
        self.assertIn("use_c144_transport_competition_damping",
                      (ROOT / "src/approach/glia61/config.py").read_text(encoding="utf-8"))
        self.assertIn("use_c144_transport_competition_damping",
                      (ROOT / "src/approach/h6_invariant_ops.py").read_text(encoding="utf-8"))
        ast.parse(src)


if __name__ == "__main__":
    unittest.main()

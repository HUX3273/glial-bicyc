"""C120 VPL: variable-projection last-layer closure of the boundary refit.

CPU contract tests (no GPU, no training).  Covers:
  V1  flag exists only on H6-AR (H6InvariantConfig.use_refit_last_layer_varpro),
      honours GLIA_H6_VPL=0, default/None/legacy are False;
  V2  accumulate_normal_equations equals the explicit float64 normal equations
      built from the concatenated hidden features, and mse_before equals the
      direct pair-MSE of the current last layer;
  V3  solve_ridge_last_layer matches the explicit ridge closed form and the
      scale-free ridge formula lam = ridge_rel * trace(HH) / dim;
  V4  mse_from_normal_equations equals the direct pair-MSE of the solution;
  V5  varpro_close_last_layer applies a monotone improvement on synthetic
      linear-target pairs, is deterministic, and reports telemetry fields;
  V6  fail-closed paths (unsupported arch, non-finite features, empty data)
      leave the adapter untouched and set fallback=1;
  V7  telemetry_record fields;
  V8  source wiring: both refit loops in bicyc_lebt call
      varpro_close_last_layer under flag_enabled; glia61/config.py enables the
      flag on H6-AR only; h6_invariant_ops declares it.
"""
import math
import os
import sys
import unittest
from pathlib import Path

import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c120_vpl as VPL  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _tiny_adapter(seed=0, s=4, h=16):
    torch.manual_seed(seed)
    return nn.Sequential(nn.Linear(s, h), nn.GELU(), nn.Linear(h, s))


class _VecDataset(torch.utils.data.Dataset):
    def __init__(self, xs):
        self.xs = xs

    def __len__(self):
        return int(self.xs.shape[0])

    def __getitem__(self, i):
        return self.xs[i], 0


class _Lin(nn.Module):
    def __init__(self, w):
        super().__init__()
        self.w = w

    def forward(self, x):
        return x @ self.w


class TestFlag(unittest.TestCase):
    def test_v1_flag_h6ar_only(self):
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(bool(cfg.use_refit_last_layer_varpro))
        for name in ("legacy", "C015", "QMC-GC"):
            c = candidate_h6_config(name)
            if c is not None:
                self.assertFalse(bool(c.use_refit_last_layer_varpro), name)
        self.assertFalse(VPL.flag_enabled(None))
        self.assertFalse(VPL.flag_enabled(H6InvariantConfig()))
        old = os.environ.get("GLIA_H6_VPL")
        try:
            os.environ["GLIA_H6_VPL"] = "0"
            self.assertFalse(VPL.flag_enabled(cfg))
            os.environ["GLIA_H6_VPL"] = "1"
            self.assertTrue(VPL.flag_enabled(cfg))
        finally:
            if old is None:
                os.environ.pop("GLIA_H6_VPL", None)
            else:
                os.environ["GLIA_H6_VPL"] = old


class TestNormalEquations(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(3)
        self.adapter = _tiny_adapter(0, 4, 16)
        self.trunk, self.last = VPL.last_linear(self.adapter)
        self.zo = torch.randn(20, 4)
        self.zn = torch.randn(20, 4)
        self.pairs = [(self.zo[:8], self.zn[:8]), (self.zo[8:], self.zn[8:])]

    def test_v2_accumulate_matches_explicit(self):
        acc = VPL.accumulate_normal_equations(self.trunk, self.last, self.pairs, "cpu")
        h = self.trunk(self.zo).double()
        ha = torch.cat([h, torch.ones(20, 1, dtype=torch.float64)], dim=1)
        y = self.zn.double()
        HH = ha.t() @ ha
        HY = ha.t() @ y
        self.assertEqual(acc["n"], 20)
        self.assertEqual(acc["dim"], 17)
        self.assertEqual(acc["hidden"], 16)
        self.assertTrue(torch.allclose(acc["HH"], HH, atol=1e-8))
        self.assertTrue(torch.allclose(acc["HY"], HY, atol=1e-8))
        self.assertAlmostEqual(acc["yy"], float((y * y).sum()), places=6)
        pred = self.last(h.float()).double()
        self.assertAlmostEqual(VPL.mse_before(acc),
                               float(((pred - y) ** 2).mean()), places=6)

    def test_v3_solve_ridge_matches_closed_form(self):
        acc = VPL.accumulate_normal_equations(self.trunk, self.last, self.pairs, "cpu")
        W, lam = VPL.solve_ridge_last_layer(acc["HH"], acc["HY"], ridge_rel=1e-3)
        d = acc["dim"]
        expected_lam = 1e-3 * float(torch.diagonal(acc["HH"]).sum()) / d
        self.assertAlmostEqual(lam, expected_lam, places=10)
        A = acc["HH"] + lam * torch.eye(d, dtype=torch.float64)
        W_ref = torch.linalg.solve(A, acc["HY"])
        self.assertTrue(torch.allclose(W, W_ref, atol=1e-10))
        # ridge minimises the penalised objective
        obj = lambda W_: float(((A @ W_ - acc["HY"]) ** 2).sum())
        self.assertLessEqual(obj(W), obj(W + 0.01))

    def test_v4_mse_from_normal_equations(self):
        acc = VPL.accumulate_normal_equations(self.trunk, self.last, self.pairs, "cpu")
        W, _ = VPL.solve_ridge_last_layer(acc["HH"], acc["HY"], ridge_rel=1e-3)
        mse_ne = VPL.mse_from_normal_equations(acc["HH"], acc["HY"], acc["yy"], W, acc["n"])
        h = self.trunk(self.zo)
        pred = (torch.cat([h, torch.ones(20, 1)], dim=1).double() @ W).float()
        mse_direct = float(((pred - self.zn) ** 2).mean())
        self.assertAlmostEqual(mse_ne, mse_direct, places=5)


class TestVarPro(unittest.TestCase):
    def _fixture(self):
        torch.manual_seed(11)
        s, h = 4, 16
        adapter = _tiny_adapter(5, s, h)
        w_old = torch.randn(s, s) * 0.5
        w_new = torch.randn(s, s) * 0.5
        xs = torch.randn(64, s)
        old_model = _Lin(w_old)
        model = _Lin(w_new)
        loader = torch.utils.data.DataLoader(_VecDataset(xs), batch_size=16,
                                             shuffle=False, num_workers=0)
        return adapter, old_model, model, loader

    def test_v5_apply_monotone_and_deterministic(self):
        adapter, om, m, loader = self._fixture()
        before = adapter[-1].weight.detach().clone()
        st = VPL.varpro_close_last_layer(adapter, om, m, loader, "cpu")
        self.assertEqual(st["applied"], 1)
        self.assertEqual(st["fallback"], 0)
        self.assertEqual(st["reason"], "ok")
        self.assertEqual(st["n_samples"], 64)
        self.assertEqual(st["dim"], 17)
        self.assertLessEqual(st["mse_after"], st["mse_before"] + 1e-12)
        self.assertGreater(st["rel_improve"], 0.0)
        self.assertGreater(st["delta_w_norm"], 0.0)
        self.assertFalse(torch.allclose(before, adapter[-1].weight))
        # determinism: a second adapter from the same seed gets identical weights
        adapter2, om2, m2, loader2 = self._fixture()
        st2 = VPL.varpro_close_last_layer(adapter2, om2, m2, loader2, "cpu")
        self.assertEqual(st2["applied"], 1)
        self.assertTrue(torch.equal(adapter[-1].weight, adapter2[-1].weight))
        self.assertTrue(torch.equal(adapter[-1].bias, adapter2[-1].bias))
        rec = VPL.telemetry_record(st, task=3)
        self.assertEqual(rec["event"], "h6_c120_vpl")
        self.assertEqual(rec["vpl_active"], 1)
        self.assertEqual(rec["vpl_applied"], 1)
        self.assertEqual(rec["vpl_fallback"], 0)
        self.assertEqual(rec["vpl_samples"], 64)
        self.assertEqual(rec["task"], 3)

    def test_v6_fail_closed(self):
        # unsupported architecture
        plain = nn.Linear(4, 4)
        st = VPL.varpro_close_last_layer(plain, _Lin(torch.eye(4)), _Lin(torch.eye(4)),
                                         None, "cpu")
        self.assertEqual(st["fallback"], 1)
        self.assertEqual(st["applied"], 0)
        self.assertEqual(st["reason"], "unsupported_arch")
        # non-finite features
        adapter, om, m, loader = self._fixture()
        w0 = adapter[-1].weight.detach().clone()
        class _Bad(nn.Module):
            def forward(self, x):
                return torch.full((x.shape[0], 4), float("nan"))
        st2 = VPL.varpro_close_last_layer(adapter, _Bad(), m, loader, "cpu")
        self.assertEqual(st2["fallback"], 1)
        self.assertEqual(st2["applied"], 0)
        self.assertTrue(torch.equal(w0, adapter[-1].weight))
        # empty dataset
        adapter3, om3, m3, _ = self._fixture()
        empty = torch.utils.data.DataLoader(_VecDataset(torch.zeros(0, 4)), batch_size=8)
        st3 = VPL.varpro_close_last_layer(adapter3, om3, m3, empty, "cpu")
        self.assertEqual(st3["fallback"], 1)
        self.assertEqual(st3["applied"], 0)
        rec = VPL.telemetry_record(st3, task=1)
        self.assertEqual(rec["vpl_fallback"], 1)


class TestWiring(unittest.TestCase):
    def test_v8_source_wiring(self):
        lebt = (ROOT / "src/approach/bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c120_vpl", lebt)
        self.assertEqual(lebt.count("h6_c120_vpl.varpro_close_last_layer("), 2)
        self.assertEqual(lebt.count("h6_c120_vpl.flag_enabled(_vpl_cfg)"), 2)
        cfg = (ROOT / "src/approach/glia61/config.py").read_text(encoding="utf-8")
        self.assertEqual(cfg.count("use_refit_last_layer_varpro=True"), 1)
        ops = (ROOT / "src/approach/h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertEqual(ops.count("use_refit_last_layer_varpro: bool = False"), 1)
        mod = (ROOT / "src/approach/h6_c120_vpl.py").read_text(encoding="utf-8")
        self.assertIn('"event": "h6_c120_vpl"', mod)


if __name__ == "__main__":
    unittest.main()

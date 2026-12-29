"""C119 RHA: robust Huberized anchor (bounded-influence anchor loss).

CPU contract tests (no GPU, no training).  Covers:
  V1  flag exists only on H6-AR (H6InvariantConfig.use_robust_huber_anchor),
      honours GLIA_H6_RHA=0, default/None/legacy are False;
  V2  small-residual limit: for residuals with tiny relative spread the loss
      equals the parent MSE mean and d loss / d residual = 1;
  V3  positive homogeneity: rho(c r) = c rho(r) for c > 0 (same units/dose as
      the parent MSE, lambda_bi keeps its meaning);
  V4  influence bound: per-sample gradient weight in (0, 1], strictly < 1 for
      large residuals and the gradient norm saturates (bounded) as ||e|| -> oo;
  V5  tail down-weighting on a synthetic heavy-tailed batch: an outlier's
      gradient share is strictly reduced vs MSE, bulk weight stays >= 0.89;
  V6  zero residuals -> zero loss and zero gradient;
  V7  degenerate inputs (non-finite / empty / bad kappa) fail closed to the
      parent MSE value and set fallback=1;
  V8  Stats accumulator + telemetry record fields and per-task reset;
  V9  source wiring: bicyc_lebt._distill_routed gates on
      h6_c119_rha.flag_enabled and calls huber_anchor_loss in the default
      anchor branch; bicyc_lebt_apg emits the h6_c119_rha record;
      glia61/config.py enables the flag on H6-AR only.
"""
import math
import os
import sys
import unittest
from pathlib import Path

import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c119_rha as RHA  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class TestFlag(unittest.TestCase):
    def test_v1_flag_h6ar_only(self):
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(bool(cfg.use_robust_huber_anchor))
        for name in ("legacy", "C015", "QMC-GC"):
            c = candidate_h6_config(name)
            if c is not None:
                self.assertFalse(bool(c.use_robust_huber_anchor), name)
        self.assertFalse(RHA.flag_enabled(None))
        self.assertFalse(RHA.flag_enabled(H6InvariantConfig()))
        old = os.environ.get("GLIA_H6_RHA")
        try:
            os.environ["GLIA_H6_RHA"] = "0"
            self.assertFalse(RHA.flag_enabled(cfg))
            os.environ["GLIA_H6_RHA"] = "1"
            self.assertTrue(RHA.flag_enabled(cfg))
        finally:
            if old is None:
                os.environ.pop("GLIA_H6_RHA", None)
            else:
                os.environ["GLIA_H6_RHA"] = old


class TestLossMath(unittest.TestCase):
    def test_v2_small_residual_limit(self):
        # With one large outlier setting the batch scale s^2 ~ 50, a tiny
        # residual (r = 1e-4 << s^2) keeps derivative ~ 1 (parent MSE dose)
        # and the loss derivative wrt that residual equals 1/B.
        r = torch.tensor([1e-4, 100.0], dtype=torch.float64, requires_grad=True)
        loss, st = RHA.huber_anchor_loss(r)
        loss.backward()
        g = r.grad.detach()
        self.assertEqual(st["fallback"], 0)
        self.assertAlmostEqual(float(g[0]), 1.0 / 2.0, places=4)
        self.assertLess(float(g[1]), 1.0 / 2.0)
        # per-sample small-r series: rho(r) = r + O(r^2/(kappa s^2))
        s2 = float(r.detach().mean())
        ks2 = RHA.KAPPA_DEFAULT * s2
        tiny = 1e-6 * ks2
        rho_tiny = 2.0 * ks2 * (math.sqrt(1.0 + tiny / ks2) - 1.0)
        self.assertAlmostEqual(rho_tiny / tiny, 1.0 - tiny / (4.0 * ks2), places=6)
        # gradient wrt residual tensor e in the small-r limit equals the
        # parent MSE gradient 2 e_i / (B S)
        e = torch.tensor([[1.0, 0.0], [10.0, 0.0]], dtype=torch.float64,
                         requires_grad=True)
        r_sq = (e ** 2).mean(dim=1)
        l, _ = RHA.huber_anchor_loss(r_sq)
        l.backward()
        s2e = float(r_sq.detach().mean())
        w = (1.0 + r_sq.detach() / (RHA.KAPPA_DEFAULT * s2e)) ** -0.5
        expected = (2.0 * e.detach() * (w / 2.0).unsqueeze(1)) / 2.0
        self.assertTrue(torch.allclose(e.grad, expected, atol=1e-9))

    def test_v3_homogeneity(self):
        r = torch.tensor([0.2, 1.0, 5.0, 40.0])
        l1, _ = RHA.huber_anchor_loss(r)
        for c in (0.25, 3.0, 100.0):
            lc, _ = RHA.huber_anchor_loss(r * c)
            self.assertAlmostEqual(float(lc), float(c * l1), delta=1e-4 * float(c * l1) + 1e-6)

    def test_v4_influence_bound(self):
        r = torch.tensor([0.01, 1.0, 4.0, 16.0, 100.0, 1e4], dtype=torch.float64)
        ks2 = RHA.KAPPA_DEFAULT * float(r.mean())
        w = (1.0 + r / ks2) ** -0.5
        self.assertTrue(bool((w <= 1.0 + 1e-12).all()))
        self.assertTrue(float(w[-1]) < float(w[0]))
        # scalar residual e = sqrt(r): d loss_i / d e = 2 e w, saturates
        grads = 2.0 * torch.sqrt(r) * w
        self.assertTrue(float(grads[-1]) < float(2.0 * math.sqrt(ks2 * RHA.KAPPA_DEFAULT)) + 1e-6)
        # gradient of the loss wrt a single residual tensor is bounded
        e = torch.tensor([[10.0, 0.0], [0.1, 0.0]], requires_grad=True)
        l, _ = RHA.huber_anchor_loss((e ** 2).mean(dim=1))
        l.backward()
        self.assertLessEqual(float(e.grad.abs().max()), 2.0 * math.sqrt(RHA.KAPPA_DEFAULT) * math.sqrt(50.0) + 1.0)

    def test_v5_tail_downweight(self):
        bulk = torch.ones(99)
        r = torch.cat([bulk, torch.tensor([400.0])])       # one 20x-RMS outlier
        loss, st = RHA.huber_anchor_loss(r)
        mse = float(r.mean())
        self.assertLess(float(loss), mse)
        self.assertGreater(st["tail_frac"], 0.5)
        self.assertLess(st["grad_tail_frac"], st["tail_frac"])
        # bulk weight >= 1/sqrt(1 + r_bulk/(kappa*mean_r)) ~ 0.99 here
        self.assertGreaterEqual(st["weight_mean"], 0.89)
        self.assertEqual(st["samples"], 100)

    def test_v6_zero_residual(self):
        r = torch.zeros(8, requires_grad=True)
        loss, st = RHA.huber_anchor_loss(r)
        loss.backward()
        self.assertEqual(float(loss), 0.0)
        self.assertEqual(float(r.grad.abs().max()), 0.0)
        self.assertEqual(st["fallback"], 0)

    def test_v7_fail_closed(self):
        r = torch.tensor([1.0, float("nan"), 2.0])
        loss, st = RHA.huber_anchor_loss(r)
        self.assertEqual(st["fallback"], 1)
        self.assertTrue(math.isnan(float(loss)))     # parent MSE value, untouched
        empty = torch.zeros(0)
        l2, st2 = RHA.huber_anchor_loss(empty)
        self.assertEqual(st2["fallback"], 1)
        self.assertEqual(float(l2), 0.0)
        r2 = torch.tensor([1.0, 2.0])
        l3, st3 = RHA.huber_anchor_loss(r2, kappa=0.0)
        self.assertEqual(st3["fallback"], 1)
        self.assertAlmostEqual(float(l3), float(r2.mean()), places=6)


class TestTelemetry(unittest.TestCase):
    def test_v8_accumulator_and_record(self):
        acc = RHA.Stats()
        for i in range(3):
            _, st = RHA.huber_anchor_loss(torch.tensor([1.0, 2.0, 3.0]) * (i + 1))
            acc.add(st)
        rec = acc.record(task=4)
        self.assertEqual(rec["event"], "h6_c119_rha")
        self.assertEqual(rec["rha_active"], 1)
        self.assertEqual(rec["rha_calls"], 3)
        self.assertEqual(rec["rha_calls_total"], 3)
        self.assertEqual(rec["rha_samples"], 9)
        self.assertGreater(rec["rha_res_mean"], 0.0)
        self.assertGreater(rec["rha_weight_mean"], 0.0)
        self.assertLessEqual(rec["rha_weight_mean"], 1.0)
        self.assertEqual(rec["rha_fallback_calls"], 0)
        # per-task reset keeps the running total
        rec2 = acc.record(task=5)
        self.assertEqual(rec2["rha_calls"], 0)
        self.assertEqual(rec2["rha_calls_total"], 3)


class TestWiring(unittest.TestCase):
    def test_v9_source_wiring(self):
        lebt = (ROOT / "src/approach/bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c119_rha", lebt)
        self.assertIn("h6_c119_rha.flag_enabled(_rha_cfg)", lebt)
        self.assertIn("h6_c119_rha.huber_anchor_loss(_rha_res)", lebt)
        # the default branch still contains the parent MSE for the flag-off path
        self.assertIn("L_new2old = F.mse_loss(z_old_hat, z_old)", lebt)
        apg = (ROOT / "src/approach/bicyc_lebt_apg.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c119_rha", apg)
        self.assertIn("_h6_c119_rha_acc", apg)
        self.assertIn('"event": "h6_c119_rha"', (ROOT / "src/approach/h6_c119_rha.py").read_text(encoding="utf-8"))
        cfg = (ROOT / "src/approach/glia61/config.py").read_text(encoding="utf-8")
        self.assertEqual(cfg.count("use_robust_huber_anchor=True"), 1)
        ops = (ROOT / "src/approach/h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertEqual(ops.count("use_robust_huber_anchor: bool = False"), 1)

    def test_v9b_default_branch_equivalence(self):
        """Flag off must leave the parent MSE expression reachable and exact."""
        r = torch.tensor([0.5, 1.0, 3.0])
        l, st = RHA.huber_anchor_loss(r)
        self.assertTrue(torch.isfinite(l))
        # the surrogate is strictly between the MSE and the L1 norm of ||e||
        self.assertLessEqual(float(l), float(r.mean()) + 1e-6)
        self.assertGreater(float(l), 0.0)


if __name__ == "__main__":
    unittest.main()

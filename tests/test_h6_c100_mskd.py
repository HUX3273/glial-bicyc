import os
import sys
import unittest

import torch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from approach.h6_c100_mskd import (
    MomentAnchorStats,
    bures_wasserstein_anchor,
    flag_enabled,
)
from approach.glia61.config import (
    FROZEN_H6_EFF,
    candidate_h6_config,
    config_hash,
)


class TestMomentSufficientAnchor(unittest.TestCase):
    def test_identity_is_exact_zero(self):
        torch.manual_seed(0)
        z = torch.randn(32, 8, dtype=torch.float64)
        loss, stats = bures_wasserstein_anchor(z, z.clone())
        self.assertLess(abs(float(loss)), 1e-9)
        self.assertLess(abs(stats["c100_w2_total"]), 1e-9)
        self.assertLess(abs(stats["c100_w2_cov_term"]), 1e-9)
        self.assertGreaterEqual(stats["c100_feature_power"], 0.0)

    def test_translation_only_changes_mean_term(self):
        torch.manual_seed(1)
        B, S = 24, 6
        z_old = torch.randn(B, S, dtype=torch.float64)
        delta = torch.linspace(-1.0, 1.0, S, dtype=torch.float64)
        loss, stats = bures_wasserstein_anchor(z_old + delta, z_old)
        expected_mean = float((delta ** 2).sum() / S)
        self.assertAlmostEqual(float(stats["c100_w2_mean_term"]), expected_mean, places=10)
        self.assertAlmostEqual(float(stats["c100_w2_cov_term"]), 0.0, places=9)
        self.assertAlmostEqual(float(loss), expected_mean, places=10)

    def test_covariance_scaling_has_bures_formula(self):
        torch.manual_seed(2)
        B, S = 64, 5
        z_old = torch.randn(B, S, dtype=torch.float64)
        z_old = z_old - z_old.mean(0)
        alpha = 2.0
        z_hat = alpha * z_old
        loss, stats = bures_wasserstein_anchor(z_hat, z_old)
        cov = (z_old.T @ z_old) / B
        expected = ((alpha - 1.0) ** 2) * float(torch.trace(cov) / S)
        self.assertAlmostEqual(float(stats["c100_w2_mean_term"]), 0.0, places=10)
        self.assertAlmostEqual(float(stats["c100_w2_cov_term"]), expected, places=5)
        self.assertAlmostEqual(float(loss), expected, places=5)

    def test_gauge_homogeneity_degree_two(self):
        torch.manual_seed(3)
        B, S = 16, 4
        z_old = torch.randn(B, S, dtype=torch.float64)
        z_hat = torch.randn(B, S, dtype=torch.float64)
        loss1, _ = bures_wasserstein_anchor(z_hat, z_old)
        loss2, _ = bures_wasserstein_anchor(3.0 * z_hat, 3.0 * z_old)
        self.assertAlmostEqual(float(loss2), 9.0 * float(loss1), places=8)

    def test_permutation_invariance_discards_pairing(self):
        torch.manual_seed(4)
        B, S = 16, 4
        z_old = torch.randn(B, S, dtype=torch.float64)
        z_hat = torch.randn(B, S, dtype=torch.float64, requires_grad=True)
        loss, _ = bures_wasserstein_anchor(z_hat, z_old)
        perm = torch.randperm(B)
        loss_p, _ = bures_wasserstein_anchor(z_hat[perm], z_old)
        self.assertAlmostEqual(float(loss), float(loss_p), places=10)
        g1 = torch.autograd.grad(loss, z_hat, retain_graph=True)[0]
        g2 = torch.autograd.grad(loss_p, z_hat, retain_graph=True)[0]
        # The moment loss is invariant as a function of the batch rows, so
        # permuting the rows of the input leaves the gradient field unchanged.
        self.assertTrue(torch.allclose(g1, g2, atol=1e-8, rtol=1e-8))
        # The counterfactual parent MSE is NOT permutation invariant.
        p1 = torch.nn.functional.mse_loss(z_hat.detach(), z_old)
        p2 = torch.nn.functional.mse_loss(z_hat.detach()[perm], z_old)
        self.assertGreater(abs(float(p1 - p2)), 1e-4)

    def test_gradient_finite_and_matches_finite_difference(self):
        torch.manual_seed(5)
        B, S = 10, 4
        z_old = torch.randn(B, S, dtype=torch.float64)
        base = torch.randn(B, S, dtype=torch.float64)
        z = base.clone().requires_grad_(True)
        loss, _ = bures_wasserstein_anchor(z, z_old)
        self.assertTrue(bool(torch.isfinite(loss)))
        g = torch.autograd.grad(loss, z, retain_graph=True)[0]
        self.assertTrue(bool(torch.isfinite(g).all()))
        self.assertGreater(float(g.norm()), 0.0)
        h = 1e-6
        idx = [(0, 0), (3, 2), (7, 1)]
        for b, s in idx:
            zp = base.clone()
            zp[b, s] += h
            lp, _ = bures_wasserstein_anchor(zp, z_old)
            fd = (float(lp) - float(loss)) / h
            self.assertAlmostEqual(float(g[b, s]), fd, delta=2e-4 * (1.0 + abs(fd)))

    def test_fail_closed_validation(self):
        with self.assertRaises(ValueError):
            bures_wasserstein_anchor(torch.zeros(4, 3), torch.zeros(4, 4))
        with self.assertRaises(ValueError):
            bures_wasserstein_anchor(torch.zeros(1, 3), torch.zeros(1, 3))
        with self.assertRaises(ValueError):
            bures_wasserstein_anchor(torch.zeros(4, 3, 1), torch.zeros(4, 3, 1))
        bad = torch.ones(4, 3)
        bad[0, 0] = float("nan")
        with self.assertRaises(FloatingPointError):
            bures_wasserstein_anchor(bad, torch.zeros(4, 3))

    def test_autograd_through_companion_map(self):
        torch.manual_seed(6)
        B, S = 32, 5
        z_old = torch.randn(B, S)
        z_feat = torch.randn(B, S, requires_grad=True)
        w = torch.randn(S, S, requires_grad=True)
        z_hat = torch.tanh(z_feat @ w)
        loss, stats = bures_wasserstein_anchor(z_hat, z_old)
        loss.backward()
        self.assertTrue(bool(torch.isfinite(z_feat.grad).all()))
        self.assertTrue(bool(torch.isfinite(w.grad).all()))
        self.assertGreater(float(z_feat.grad.norm()), 0.0)
        self.assertGreater(float(w.grad.norm()), 0.0)
        self.assertGreaterEqual(stats["c100_pairing_excess"], -1e-6)

    def test_config_flag_kill_switch_and_stats(self):
        h6 = candidate_h6_config("H6-AR")
        ref = candidate_h6_config("REF_PROBE")
        self.assertTrue(h6.use_moment_sufficient_anchor)
        self.assertFalse(ref.use_moment_sufficient_anchor)
        self.assertTrue(flag_enabled(h6))
        old = os.environ.get("GLIA_H6_MSKD")
        try:
            os.environ["GLIA_H6_MSKD"] = "0"
            self.assertFalse(flag_enabled(h6))
        finally:
            if old is None:
                os.environ.pop("GLIA_H6_MSKD", None)
            else:
                os.environ["GLIA_H6_MSKD"] = old
        self.assertEqual(
            config_hash(FROZEN_H6_EFF),
            "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287")
        acc = MomentAnchorStats()
        acc.update({"c100_w2_total": 1.0, "c100_w2_mean_term": 0.2,
                    "c100_w2_cov_term": 0.8, "c100_parent_mse": 2.0,
                    "c100_pairing_excess": 1.0, "c100_feature_power": 4.0})
        acc.update({"c100_w2_total": 3.0, "c100_w2_mean_term": 0.4,
                    "c100_w2_cov_term": 2.6, "c100_parent_mse": 4.0,
                    "c100_pairing_excess": 1.0, "c100_feature_power": 8.0})
        rec = acc.task_record(7)
        self.assertEqual(rec["event"], "h6_c100_mskd")
        self.assertEqual(rec["task"], 7)
        self.assertEqual(rec["c100_mskd_active"], 1.0)
        self.assertEqual(rec["c100_mskd_batches"], 2.0)
        self.assertAlmostEqual(rec["c100_w2_total_mean"], 2.0)
        self.assertAlmostEqual(rec["c100_w2_ratio_mean"], 4.0 / 6.0)
        acc.reset()
        self.assertEqual(acc.batches, 0)
        self.assertEqual(acc.task_record(8)["c100_mskd_active"], 0.0)

    def test_production_wiring_source(self):
        with open(os.path.join(ROOT, "src", "approach", "bicyc_lebt.py"),
                  "r", encoding="utf-8") as fh:
            src = fh.read()
        self.assertIn("h6_c100_mskd.bures_wasserstein_anchor", src)
        self.assertIn("h6_c100_mskd.flag_enabled", src)
        self.assertIn("L_new2old, _mskd_stats", src)
        with open(os.path.join(ROOT, "src", "approach", "bicyc_lebt_apg.py"),
                  "r", encoding="utf-8") as fh:
            src2 = fh.read()
        self.assertIn("MomentAnchorStats", src2)
        self.assertIn("h6_c100_mskd", src2)
        self.assertIn("_apg_emit(_c100_acc.task_record", src2)
        with open(os.path.join(ROOT, "src", "approach", "h6_invariant_ops.py"),
                  "r", encoding="utf-8") as fh:
            src3 = fh.read()
        self.assertIn("use_moment_sufficient_anchor", src3)


if __name__ == "__main__":
    unittest.main()

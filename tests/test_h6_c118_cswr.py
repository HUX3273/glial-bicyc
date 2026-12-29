"""C118 CSWR: old-support covariate-shift weighting of the boundary refit.

CPU contract tests (no GPU, no training).  Covers:
  V1  flag exists on H6-AR config only, defaults off, honours GLIA_H6_C118=0;
  V2  OldSupportModel weights equal the exact p/(p+q) responsibility computed
      from torch.distributions.MultivariateNormal densities, are strictly in
      (0,1), and match 0.5 when the mixture and batch coincide;
  V3  weighted_mse reduces to F.mse_loss under uniform weights and equals the
      manual self-normalized weighted mean otherwise;
  V4  covariate-shift synthetic: weighted refit regression has lower target
      (old-support) MSE than unweighted regression on the same current-task
      pairs;
  V5  degenerate weights fail closed to uniform (fallback True, finite);
  V6  accumulator/telemetry numeric fields and event prefix h6_c118;
  V7  source wiring: both bicyc_lebt refit loops build the support model and
      call weighted_mse/telemetry, H6-AR enables the flag, default is False.
"""
import math
import os
import sys
import unittest
from pathlib import Path

import torch
import torch.nn.functional as F
from torch.distributions import MultivariateNormal

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c118_cswr as CSWR  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _gauss_params(seed, n_classes=2, dim=3):
    g = torch.Generator().manual_seed(int(seed))
    means = torch.randn(n_classes, dim, generator=g) * 0.5
    covs = []
    for _ in range(n_classes):
        a = torch.randn(dim, dim, generator=g)
        covs.append(a @ a.t() / dim + 0.5 * torch.eye(dim))
    return means, torch.stack(covs, 0)


def _bandwidth_logdet(cov):
    # replicate the module's stored-statistics jitter convention for manual oracle
    c = 0.5 * (cov + cov.t())
    dg = torch.diagonal(c).mean().clamp_min(1e-8)
    eye = torch.eye(c.shape[0])
    return c + (1e-4 * dg + 1e-8) * eye


class TestC118CSWR(unittest.TestCase):
    def test_v1_flag_config(self):
        cfg_ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(cfg_ar.use_old_support_weighted_refit))
        self.assertFalse(bool(candidate_h6_config("C015").use_old_support_weighted_refit))
        self.assertFalse(bool(H6InvariantConfig().use_old_support_weighted_refit))
        old = os.environ.get(CSWR.ENV_FLAG)
        try:
            os.environ.pop(CSWR.ENV_FLAG, None)
            self.assertTrue(CSWR.flag_enabled(cfg_ar))
            os.environ[CSWR.ENV_FLAG] = "0"
            self.assertFalse(CSWR.flag_enabled(cfg_ar))
            self.assertFalse(CSWR.flag_enabled(None))
            os.environ[CSWR.ENV_FLAG] = "1"
            self.assertTrue(CSWR.flag_enabled(cfg_ar))
            self.assertFalse(CSWR.flag_enabled(H6InvariantConfig()))
        finally:
            if old is None:
                os.environ.pop(CSWR.ENV_FLAG, None)
            else:
                os.environ[CSWR.ENV_FLAG] = old

    def test_v2_weights_exact_oracle(self):
        means, covs = _gauss_params(11)
        model = CSWR.OldSupportModel(means, covs)
        g = torch.Generator().manual_seed(12)
        z = torch.randn(24, 3, generator=g) * 0.9 + means.mean(0, keepdim=True)
        w, stats = model.weights(z)
        self.assertEqual(tuple(w.shape), (24,))
        self.assertTrue(bool(torch.isfinite(w).all()))
        self.assertTrue(bool((w > 0).all()) and bool((w < 1).all()))
        # manual log p_old (with the model's stored-cov jitter)
        comps = []
        for c in range(means.shape[0]):
            mvn = MultivariateNormal(means[c], covariance_matrix=_bandwidth_logdet(covs[c]))
            comps.append(mvn.log_prob(z))
        log_p = torch.logsumexp(torch.stack(comps, 0), dim=0) - math.log(means.shape[0])
        mq = z.mean(0, keepdim=True)
        zc = z - mq
        covq = (zc.t() @ zc) / (z.shape[0] - 1)
        covq = _bandwidth_logdet(covq)
        log_q = MultivariateNormal(mq.squeeze(0), covariance_matrix=covq).log_prob(z)
        exp_w = torch.sigmoid(log_p - log_q)
        self.assertTrue(torch.allclose(w, exp_w, atol=2e-5), msg=str((w - exp_w).abs().max()))
        self.assertAlmostEqual(stats["weight_mean"], float(w.mean()), places=6)
        self.assertAlmostEqual(stats["weight_max"], float(w.max()), places=6)
        ess = float(w.sum().pow(2) / (w.numel() * w.pow(2).sum()))
        self.assertAlmostEqual(stats["weight_ess_frac"], ess, places=6)
        self.assertFalse(stats["fallback"])
        # coincident single component: p_old == q_batch model density, w ~ 0.5
        means1 = torch.zeros(1, 3)
        covs1 = (torch.eye(3) * 1.5).unsqueeze(0)
        m1 = CSWR.OldSupportModel(means1, covs1)
        z1 = torch.randn(600, 3, generator=torch.Generator().manual_seed(13)) * 1.2
        w1, _ = m1.weights(z1)
        self.assertAlmostEqual(float(w1.mean()), 0.5, delta=0.05)

    def test_v3_weighted_mse_oracle(self):
        pred = torch.arange(12, dtype=torch.float32).reshape(6, 2)
        target = torch.zeros(6, 2)
        ones = torch.ones(6)
        self.assertAlmostEqual(
            float(CSWR.weighted_mse(pred, target, ones)), float(F.mse_loss(pred, target)), places=7)
        w = torch.tensor([0.1, 0.2, 0.3, 0.4, 0.5, 0.6])
        exp = (w * (pred - target).pow(2).mean(1)).sum() / w.sum()
        self.assertAlmostEqual(float(CSWR.weighted_mse(pred, target, w)), float(exp), places=7)
        with self.assertRaises(ValueError):
            CSWR.weighted_mse(torch.zeros(2, 2), torch.zeros(3, 2), torch.ones(2))

    def test_v4_covariate_shift_benefit(self):
        # Source q: 80% N(0, 1) + 20% N(2.5, 0.7^2); target old support p: N(2.5, 0.7^2).
        # Model f(x)=a+b*x is misspecified for y=sin(2x); weighting toward the old
        # support should lower target MSE relative to unweighted OLS on the same pairs.
        g = torch.Generator().manual_seed(21)
        n = 400
        is_target_like = (torch.rand(n, generator=g) < 0.2).float()
        x = torch.where(is_target_like > 0,
                        torch.randn(n, generator=g) * 0.7 + 2.5,
                        torch.randn(n, generator=g))
        x = x.reshape(-1, 1)
        y = torch.sin(2.0 * x) + 0.02 * torch.randn(n, 1, generator=g)
        means = torch.tensor([[2.5]])
        covs = torch.tensor([[[0.49]]])
        model = CSWR.OldSupportModel(means, covs)
        w, stats = model.weights(x)
        X = torch.cat([torch.ones(n, 1), x], dim=1)

        def wls(weights):
            W = weights.reshape(-1, 1)
            return torch.linalg.lstsq(X * W.sqrt(), y * W.sqrt()).solution

        coef_u = wls(torch.ones(n))
        coef_w = wls(w)
        xt = (torch.randn(300, 1, generator=g) * 0.7 + 2.5)
        yt = torch.sin(2.0 * xt)
        Xt = torch.cat([torch.ones(300, 1), xt], dim=1)
        mse_u = float((Xt @ coef_u - yt).pow(2).mean())
        mse_w = float((Xt @ coef_w - yt).pow(2).mean())
        self.assertLess(mse_w, mse_u * 0.9,
                        msg=f"weighted {mse_w:.4g} vs unweighted {mse_u:.4g}")
        self.assertFalse(stats["fallback"])

    def test_v5_degenerate_fallback(self):
        means = torch.tensor([[500.0, 500.0]])
        covs = (torch.eye(2) * 1e-4).unsqueeze(0)
        model = CSWR.OldSupportModel(means, covs)
        z = torch.zeros(16, 2)
        w, stats = model.weights(z)
        self.assertTrue(stats["fallback"])
        self.assertTrue(bool(torch.isfinite(w).all()))
        self.assertTrue(bool(torch.allclose(w, torch.ones_like(w))))
        self.assertIsNone(CSWR.build_old_support_model(torch.zeros(2, 3), torch.zeros(2, 2, 2)))
        self.assertIsNone(CSWR.build_old_support_model(
            torch.tensor([[float("nan"), 0.0]]), torch.eye(2).unsqueeze(0)))

    def test_v6_accumulator_telemetry(self):
        acc = CSWR.WeightStatsAccumulator()
        acc.update({"weight_mean": 0.4, "weight_max": 0.9, "weight_ess_frac": 0.5,
                    "logp_gap_mean": -1.2, "fallback": False}, 0.25)
        acc.update({"weight_mean": 0.6, "weight_max": 0.8, "weight_ess_frac": 0.7,
                    "logp_gap_mean": -0.8, "fallback": True}, 0.35)
        rec = CSWR.telemetry_record(acc, task=4)
        self.assertEqual(rec["event"], "h6_c118_cswr")
        self.assertEqual(rec["c118_active"], 1)
        self.assertEqual(rec["c118_batches"], 2)
        self.assertEqual(rec["c118_fallback_batches"], 1)
        self.assertAlmostEqual(rec["c118_weight_mean"], 0.5, places=6)
        self.assertAlmostEqual(rec["c118_weight_max"], 0.9, places=6)
        self.assertAlmostEqual(rec["c118_weight_ess_frac"], 0.6, places=6)
        self.assertAlmostEqual(rec["c118_weighted_loss_mean"], 0.3, places=6)
        for k, v in rec.items():
            if k in ("event", "phase"):
                continue
            self.assertIsInstance(v, (int, float), msg=k)

    def test_v7_source_wiring(self):
        lebt_src = (ROOT / "src" / "approach" / "bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertEqual(lebt_src.count("h6_c118_cswr.build_old_support_model"), 2)
        self.assertEqual(lebt_src.count("h6_c118_cswr.weighted_mse"), 2)
        self.assertEqual(lebt_src.count("h6_c118_cswr.telemetry_record"), 2)
        self.assertEqual(lebt_src.count("_c118_model.weights(z_old)"), 2)
        cfg_src = (ROOT / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_old_support_weighted_refit=True", cfg_src)
        ops_src = (ROOT / "src" / "approach" / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_old_support_weighted_refit: bool = False", ops_src)


if __name__ == "__main__":
    unittest.main()

"""C082 GBLS: gauge-balanced LEBT sufficient statistics.

CPU contract tests (no GPU, no training).  Covers:
  V1  the flag exists only on the H6-AR H6InvariantConfig entry (default False
      everywhere else) and honours the GLIA_H6_GBLS=0 environment override;
  V2  gauge_normalize_covs rescales each class covariance to unit mean
      diagonal (trace -> S) and is invariant to a common scalar rescaling;
  V3  gauge_balanced_mean_cov equals the explicit mean of gauge-normalised
      class covariances, and is invariant to per-class scalar gauges
      (gauge_balanced_mean_cov(diag(c_c) . Sigma_c) == gauge_balanced_mean_cov(Sigma_c));
  V4  the H6-AR active build basis (build_full_discriminative_basis with
      whitened_centers_fisher and grad_z=None, i.e. the class-centre scatter)
      is independent of covariances and therefore unchanged by the flag
      (documents that the gauge flag does not touch the mean-only basis);
  V5  apg_support_confidence(gauge_normalize=True) equals the explicit
      confidence computed on gauge-normalised covariances, differs from the
      raw confidence under heterogeneous gauges, and the default argument
      keeps the parent arithmetic bit-for-bit; _install_apg_support_prior
      passes the flag through and increments the site counter only when on;
  V6  gauge_cv / sw_relative_change / subspace_overlap exact on constructed
      inputs (zero for degenerate/empty inputs);
  V7  source wiring: apg_support_confidence gates the within-term gauge fix;
      lebt_controller.build uses gauge_balanced_mean_cov; bicyc_lebt_apg
      passes gauge_normalize and emits the h6_c082_gbls record;
      glia61/config.py enables the flag on H6-AR only.
"""
import os
import sys
import unittest
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c082_gbls as GBLS  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import (  # noqa: E402
    DiscriminativeSpectralRouter, H6InvariantConfig, apg_support_confidence,
)


def _rand_covs(C, S, seed, scales=None):
    g = torch.Generator().manual_seed(int(seed))
    out = []
    for c in range(C):
        a = torch.randn(S, S, generator=g)
        cov = a @ a.T / S + 0.25 * torch.eye(S)
        if scales is not None:
            cov = cov * float(scales[c])
        out.append(cov)
    return torch.stack(out, 0)


class TestC082GBLS(unittest.TestCase):
    def test_config_flag_only_on_h6_ar(self):
        self.assertFalse(bool(H6InvariantConfig().use_gauge_balanced_lebt_stats))
        self.assertIsNone(candidate_h6_config("legacy"))
        for cid in ["C001", "C015", "QMC-GC", "REF_PROBE"]:
            cfg = candidate_h6_config(cid)
            self.assertFalse(
                bool(getattr(cfg, "use_gauge_balanced_lebt_stats", False)),
                f"{cid} must not enable the C082 flag")
        self.assertTrue(bool(candidate_h6_config("H6-AR").use_gauge_balanced_lebt_stats))

    def test_flag_enabled_respects_env_override(self):
        cfg = candidate_h6_config("H6-AR")
        os.environ.pop(GBLS.ENV_FLAG, None)
        self.assertTrue(GBLS.flag_enabled(cfg))
        self.assertFalse(GBLS.flag_enabled(None))
        os.environ[GBLS.ENV_FLAG] = "0"
        try:
            self.assertFalse(GBLS.flag_enabled(cfg))
        finally:
            os.environ.pop(GBLS.ENV_FLAG, None)

    def test_gauge_normalize_covs_exact(self):
        covs = _rand_covs(4, 5, seed=0, scales=[1.0, 2.0, 4.0, 0.5])
        n = GBLS.gauge_normalize_covs(covs)
        self.assertEqual(n.shape, covs.shape)
        md = torch.diagonal(n, dim1=-2, dim2=-1).mean(dim=-1)
        self.assertTrue(torch.allclose(md, torch.ones(4), atol=1e-5))
        # common scalar rescaling is null
        n2 = GBLS.gauge_normalize_covs(3.7 * covs)
        self.assertTrue(torch.allclose(n, n2, atol=1e-5))
        # per-class rescaling is null (each class is normalised on its own)
        perm = torch.diagonal(covs, dim1=-2, dim2=-1).mean(dim=-1)
        n3 = GBLS.gauge_normalize_covs(covs * perm[:, None, None])
        self.assertTrue(torch.allclose(n, n3, atol=1e-5))
        with self.assertRaises(ValueError):
            GBLS.gauge_normalize_covs(torch.zeros(4, 5))

    def test_gauge_balanced_mean_cov_exact_and_gauge_invariant(self):
        covs = _rand_covs(3, 6, seed=1, scales=[1.0, 3.0, 9.0])
        bal = GBLS.gauge_balanced_mean_cov(covs)
        manual = GBLS.gauge_normalize_covs(covs).mean(0)
        self.assertTrue(torch.allclose(bal, manual, atol=1e-6))
        # invariant to arbitrary per-class gauges
        gauges = torch.tensor([2.0, 0.3, 7.0])
        covs2 = covs * gauges[:, None, None]
        bal2 = GBLS.gauge_balanced_mean_cov(covs2)
        self.assertTrue(torch.allclose(bal, bal2, atol=1e-5))
        # raw mean is NOT gauge invariant
        self.assertFalse(torch.allclose(covs.mean(0), covs2.mean(0), atol=1e-4))

    def test_active_build_basis_is_covariance_gauge_free(self):
        # Source fact: H6-AR's active build path calls
        # build_full_discriminative_basis(centres, covs=...) with grad_z=None,
        # which uses the class-centre scatter (means only).  The gauge flag
        # must therefore not (and does not) alter that basis; the two active
        # GBLS sites are the slow-Ca mean covariance and the APG support
        # confidence within term.
        C, S = 12, 16
        g = torch.Generator().manual_seed(2)
        centres = torch.randn(C, S, generator=g)
        covs = _rand_covs(C, S, seed=3, scales=[1.0 + 0.5 * i for i in range(C)])
        cfg_on = H6InvariantConfig(
            spectral_basis_mode="whitened_centers_fisher", fisher_reg_rel=0.05,
            fisher_cover=0.90, use_adaptive_rank=True, min_rank=2, max_rank=12,
            use_soft_spectral_mask=True, use_gauge_balanced_lebt_stats=True)
        cfg_off = H6InvariantConfig(
            spectral_basis_mode="whitened_centers_fisher", fisher_reg_rel=0.05,
            fisher_cover=0.90, use_adaptive_rank=True, min_rank=2, max_rank=12,
            use_soft_spectral_mask=True, use_gauge_balanced_lebt_stats=False)
        U_on, e_on = DiscriminativeSpectralRouter(cfg_on).build_full_discriminative_basis(
            centres, covs=covs)
        U_off, e_off = DiscriminativeSpectralRouter(cfg_off).build_full_discriminative_basis(
            centres, covs=covs)
        self.assertTrue(torch.allclose(U_on, U_off, atol=1e-6))
        self.assertTrue(torch.allclose(e_on, e_off, atol=1e-7))
        covs_g = covs * torch.tensor([2.0, 0.3, 7.0, 1.0] * 3)[:, None, None]
        U_g, _ = DiscriminativeSpectralRouter(cfg_on).build_full_discriminative_basis(
            centres, covs=covs_g)
        self.assertTrue(torch.allclose(U_on, U_g, atol=1e-6))

    def test_install_apg_support_prior_gauge_flag_on_vs_off(self):
        import types
        from approach.bicyc_lebt_apg import Appr

        class _DummyAPG:
            def __init__(self):
                self.prior = None
                self.refresh_count = 4

            def set_support_prior(self, basis, confidence):
                self.prior = (basis, confidence)

        C, S = 4, 6
        g = torch.Generator().manual_seed(11)
        means = torch.randn(C, S, generator=g)
        covs = _rand_covs(C, S, seed=12, scales=[1.0, 1.0, 8.0, 24.0])
        basis = torch.randn(S, 3, generator=g)
        outs = {}
        for flag_on in (False, True):
            obj = Appr.__new__(Appr)
            obj._h6_hooks = types.SimpleNamespace(cfg=types.SimpleNamespace(
                use_apg_support_refresh=True,
                use_gauge_balanced_lebt_stats=flag_on))
            obj._apg = _DummyAPG()
            obj._h6_apg_support_install_attempts = 0
            obj._h6_apg_support_install_events = 0
            obj._apg_old_q = basis
            obj.means = means
            obj.covs = covs
            obj._h6_apg_support_conf = None
            obj._h6_apg_pold_weights = None
            records = []
            obj._apg_emit = records.append
            obj._install_apg_support_prior(1)
            outs[flag_on] = {
                "conf": obj._h6_apg_support_conf.copy(),
                "pold": obj._h6_apg_pold_weights.copy(),
                "calls": int(getattr(obj, "_g082_conf_calls", 0)),
            }
        manual = apg_support_confidence(means, GBLS.gauge_normalize_covs(covs), basis)
        self.assertTrue(torch.allclose(torch.from_numpy(outs[True]["conf"]),
                                       manual.detach().double(), atol=1e-6))
        self.assertEqual(outs[False]["calls"], 0)
        self.assertEqual(outs[True]["calls"], 1)
        self.assertFalse(torch.allclose(torch.from_numpy(outs[False]["conf"]).float(),
                                        torch.from_numpy(outs[True]["conf"]).float(),
                                        atol=1e-4))

    def test_apg_support_confidence_gauge_balanced(self):
        C, S = 3, 5
        g = torch.Generator().manual_seed(4)
        means = torch.randn(C, S, generator=g)
        covs = _rand_covs(C, S, seed=5, scales=[1.0, 1.0, 25.0])
        basis = torch.randn(S, 3, generator=g)
        raw = apg_support_confidence(means, covs, basis)
        bal = apg_support_confidence(means, covs, basis, gauge_normalize=True)
        manual = apg_support_confidence(means, GBLS.gauge_normalize_covs(covs), basis)
        self.assertTrue(torch.allclose(bal, manual, atol=1e-6))
        # default argument keeps the parent arithmetic bit-for-bit
        self.assertTrue(torch.equal(raw, apg_support_confidence(means, covs, basis)))
        # heterogeneous gauge actually changes the confidence
        self.assertFalse(torch.allclose(raw, bal, atol=1e-4))

    def test_stats_helpers_exact(self):
        covs = torch.stack([
            torch.eye(4) * 1.0,
            torch.eye(4) * 2.0,
            torch.eye(4) * 4.0,
        ], 0)
        m = torch.tensor([1.0, 2.0, 4.0])
        cv = float(m.std(unbiased=False) / m.mean())
        self.assertAlmostEqual(GBLS.gauge_cv(covs), cv, places=6)
        self.assertEqual(GBLS.gauge_cv(torch.eye(4).unsqueeze(0)), 0.0)
        same = torch.stack([torch.eye(4), torch.eye(4)], 0)
        self.assertAlmostEqual(GBLS.sw_relative_change(same), 0.0, places=7)
        self.assertGreaterEqual(GBLS.sw_relative_change(covs), 0.0)
        self.assertAlmostEqual(GBLS.subspace_overlap(torch.eye(4), torch.eye(4), rank=2), 1.0, places=6)
        self.assertEqual(GBLS.subspace_overlap(None, torch.eye(4), rank=2), 0.0)

    def test_source_wiring(self):
        ops = (ROOT / "src" / "approach" / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_gauge_balanced_lebt_stats: bool = False", ops)
        self.assertIn("gauge_normalize=False", ops)
        self.assertIn("h6_c082_gbls.gauge_normalize_covs(cov_sym)", ops)
        lc = (ROOT / "src" / "approach" / "lebt_controller.py").read_text(encoding="utf-8")
        self.assertIn("h6_c082_gbls.flag_enabled", lc)
        self.assertIn("h6_c082_gbls.gauge_balanced_mean_cov(appr.covs_raw[:n_old])", lc)
        apg = (ROOT / "src" / "approach" / "bicyc_lebt_apg.py").read_text(encoding="utf-8")
        self.assertIn("h6_c082_gbls.flag_enabled", apg)
        self.assertIn("gauge_normalize=_gbls_on", apg)
        self.assertIn('"event": "h6_c082_gbls"', apg)
        cfg = (ROOT / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_gauge_balanced_lebt_stats=True", cfg)
        self.assertIn("import h6_c082_gbls", lc)


if __name__ == "__main__":
    unittest.main()

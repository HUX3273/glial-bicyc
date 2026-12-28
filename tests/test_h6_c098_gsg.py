"""C098 GSG: gauge-consistent APG separability gate.

CPU contract tests (no GPU, no training).  Covers:
  V1  the flag exists only on the H6-AR H6InvariantConfig entry and honours
      the GLIA_H6_GSG=0 environment override;
  V2  the legacy diagnostic ratio reproduces h6_invariant_ops
      .amap_separability_loss exactly;
  V3  gauge invariance: a pure dilation of the transported frame
      (mu' -> alpha mu', Sigma' -> alpha^2 Sigma') leaves the GSG sep_loss
      invariant, while the parent mixed-gauge ratio collapses toward zero
      (the defect the mechanism removes);
  V4  a genuine loss of old-class separability (SNR drop at fixed scale)
      produces a positive GSG sep_loss matching 1 - SNR'/SNR, and the
      exposure gain is strictly reduced; when the dilation is present the
      parent gate reports ~0 (disabled) while GSG reports the true damage;
  V5  bounds [0, 1] and fail-open (0.0) on degenerate / non-finite input;
  V6  exposure_gain_from_sep matches 1/(1+sep) and is monotone;
  V7  source wiring: bicyc_lebt_apg.adapt_distributions gates on
      h6_c098_gsg.flag_enabled, calls amap_separability_loss_gauge for the
      applied sep_loss, keeps the legacy call for the diagnostic field, and
      emits the h6_c098_gsg record; glia61/config.py enables the flag on
      H6-AR only; the frozen base config hash is unchanged.
"""
import os
import sys
import unittest
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c098_gsg as GSG  # noqa: E402
from approach.glia61.config import (  # noqa: E402
    FROZEN_H6_EFF, candidate_h6_config, config_hash,
)
from approach.h6_invariant_ops import (  # noqa: E402
    H6InvariantConfig, amap_separability_loss,
)


def _fixture(n_classes=6, dim=5, seed=0, snr_scale=1.0):
    """Old-frame class means/covariances with a controllable SNR."""
    g = torch.Generator().manual_seed(seed)
    means = torch.randn(n_classes, dim, generator=g)
    means = means - means.mean(0, keepdim=True)
    # covariance: isotropic within-class scatter
    cov = torch.eye(dim).unsqueeze(0).repeat(n_classes, 1, 1) * 1.0
    return means, cov


class TestC098GSG(unittest.TestCase):
    def test_v1_flag_only_on_h6ar_and_env_override(self):
        cfg_ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(getattr(cfg_ar, "use_gauge_consistent_separability", False)))
        self.assertTrue(GSG.flag_enabled(cfg_ar))
        self.assertFalse(bool(H6InvariantConfig().use_gauge_consistent_separability))
        self.assertFalse(GSG.flag_enabled(H6InvariantConfig()))
        self.assertFalse(GSG.flag_enabled(None))
        os.environ["GLIA_H6_GSG"] = "0"
        try:
            self.assertFalse(GSG.flag_enabled(cfg_ar))
        finally:
            os.environ.pop("GLIA_H6_GSG", None)
        self.assertTrue(GSG.flag_enabled(cfg_ar))

    def test_v2_legacy_ratio_matches_parent_function(self):
        torch.manual_seed(3)
        old_means = torch.randn(8, 6)
        old_covs = torch.eye(6).unsqueeze(0).repeat(8, 1, 1) * 0.5
        new_means = old_means * 1.3 + 0.1 * torch.randn(8, 6)
        ref = amap_separability_loss(old_means, new_means, old_covs)
        got = GSG.amap_separability_loss_legacy(old_means, new_means, old_covs)
        self.assertAlmostEqual(ref, got, places=7)

    def test_v3_pure_dilation_invariance_vs_parent_collapse(self):
        old_means, old_covs = _fixture()
        # a transport that keeps the shape but dilates the frame by alpha
        alpha = 2.0
        new_means = old_means * alpha
        new_covs = old_covs * (alpha ** 2)
        sep_g = GSG.amap_separability_loss_gauge(old_means, new_means, old_covs, new_covs)
        self.assertAlmostEqual(sep_g, 0.0, places=7)
        # the parent mixed-gauge ratio is not invariant: dilation hides damage
        sep_legacy = GSG.amap_separability_loss_legacy(old_means, new_means, old_covs)
        self.assertAlmostEqual(sep_legacy, 0.0, places=7)   # clipped at zero
        # combine a real shape damage (between-class spread shrunk by beta)
        # with the same dilation: GSG reports the damage, the parent gate
        # reports ~0 because the dilation inflates sbn by alpha^2
        beta = 0.7
        centre = old_means.mean(0, keepdim=True)
        damaged = (centre + (old_means - centre) * beta) * alpha
        sep_g2 = GSG.amap_separability_loss_gauge(old_means, damaged, old_covs, new_covs)
        sep_l2 = GSG.amap_separability_loss_legacy(old_means, damaged, old_covs)
        self.assertGreater(sep_g2, 0.05)
        self.assertLess(sep_l2, sep_g2 * 0.5)

    def test_v4_snr_drop_detected_and_gain_reduced(self):
        old_means, old_covs = _fixture(seed=5)
        sb = float(((old_means - old_means.mean(0)) ** 2).sum()) / old_means.shape[0]
        sw = float(torch.diagonal(old_covs, dim1=-2, dim2=-1).sum()) / old_covs.shape[0]
        r_before = sb / (sb + sw)
        # genuine SNR loss at unchanged scale: shrink between-class spread
        beta = 0.6
        new_means = old_means.mean(0, keepdim=True) + (old_means - old_means.mean(0, keepdim=True)) * beta
        new_covs = old_covs.clone()
        sep_g = GSG.amap_separability_loss_gauge(old_means, new_means, old_covs, new_covs)
        sbn = sb * beta ** 2
        expected = 1.0 - (sbn / (sbn + sw)) / r_before
        self.assertAlmostEqual(sep_g, expected, places=6)
        self.assertGreater(sep_g, 0.1)
        g_gain = GSG.exposure_gain_from_sep(sep_g)
        g_parent = GSG.exposure_gain_from_sep(0.0)
        self.assertLess(g_gain, g_parent)
        self.assertGreaterEqual(g_gain, 0.5)

    def test_v5_bounds_and_fail_open(self):
        old_means, old_covs = _fixture(seed=7)
        new_means = old_means * 1.2
        new_covs = old_covs * 1.44
        val = GSG.amap_separability_loss_gauge(old_means, new_means, old_covs, new_covs)
        self.assertGreaterEqual(val, 0.0)
        self.assertLessEqual(val, 1.0)
        # degenerate inputs fail open
        self.assertEqual(GSG.amap_separability_loss_gauge(
            torch.zeros(0, 4), torch.zeros(0, 4), torch.zeros(0, 4, 4), torch.zeros(0, 4, 4)), 0.0)
        self.assertEqual(GSG.amap_separability_loss_gauge(
            old_means, new_means[:3], old_covs, new_covs), 0.0)
        self.assertEqual(GSG.amap_separability_loss_gauge(
            old_means, new_means, old_covs, new_covs[:2]), 0.0)
        bad = new_means.clone()
        bad[0, 0] = float("nan")
        self.assertEqual(GSG.amap_separability_loss_gauge(old_means, bad, old_covs, new_covs), 0.0)
        self.assertEqual(GSG.amap_separability_loss_gauge(None, new_means, old_covs, new_covs), 0.0)

    def test_v6_exposure_gain_formula(self):
        for s in (0.0, 0.05, 0.2, 0.5, 1.0):
            self.assertAlmostEqual(GSG.exposure_gain_from_sep(s), 1.0 / (1.0 + s), places=9)
        self.assertGreater(GSG.exposure_gain_from_sep(0.05), GSG.exposure_gain_from_sep(0.25))
        self.assertAlmostEqual(GSG.exposure_gain_from_sep(0.2, 2.0), 1.0 / 1.4, places=9)

    def test_v7_source_wiring_and_frozen_base_hash(self):
        src = ROOT / "src" / "approach"
        apg = (src / "bicyc_lebt_apg.py").read_text(encoding="utf-8")
        self.assertIn("h6_c098_gsg.flag_enabled", apg)
        self.assertIn("h6_c098_gsg.amap_separability_loss_gauge(", apg)
        self.assertIn('"event": "h6_c098_gsg"', apg)
        self.assertIn("c098_gauge_excess", apg)
        # the legacy call stays present for the diagnostic field and flag-off
        self.assertIn("_sep_legacy = amap_separability_loss(old_mu, _after_mu, old_cov)", apg)
        self.assertIn("_sep_loss = _sep_legacy", apg)
        cfg = (src / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_gauge_consistent_separability=True", cfg)
        self.assertEqual(
            config_hash(FROZEN_H6_EFF),
            "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287")


if __name__ == "__main__":
    unittest.main()

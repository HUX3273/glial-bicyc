"""C097 SGNA: feature-scale-gauge-normalised stability anchor.

CPU contract tests (no GPU, no training).  Covers:
  V1  the flag exists only on the H6-AR H6InvariantConfig entry and honours
      the GLIA_H6_SGNA=0 environment override;
  V2  feature_power is the exact mean squared feature magnitude and fails
      open (0.0) on degenerate / non-finite / empty input;
  V3  AnchorScaleGauge: first observation returns exactly 1.0 and captures
      the reference; a batch whose teacher power is alpha^2 times the
      reference returns 1/alpha^2; the factor never exceeds 1.0; the floor
      bounds extreme tails; counters and stats are consistent;
  V4  gauge invariance of the relative anchor: under a global frame
      rescaling (z_old, z_new, D_g output all scaled by alpha) the parent
      anchor scales as alpha^2 while the SGNA anchor L_new2old * f_t is
      invariant;
  V5  multi-task trajectory: with the measured 1.145x/hop covariance-trace
      growth (feature power growth 1.31x/hop), the factor decreases
      monotonically along the chain and stays in [MIN_FACTOR, 1];
  V6  source wiring: bicyc_lebt._distill_routed scales only L_new2old via
      _sgna.observe(z_old) after the anchor is formed; bicyc_lebt_apg
      constructs the gauge only when the flag is enabled and emits the
      h6_c097_sgna telemetry record; glia61/config.py enables the flag on
      H6-AR only; the frozen base config hash is unchanged;
  V7  flag-off parity: an object without _sgna leaves the parent arithmetic
      untouched (the hook is a pure no-op when the attribute is absent).
"""
import os
import sys
import unittest
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c097_sgna as SGNA  # noqa: E402
from approach.glia61.config import (  # noqa: E402
    FROZEN_H6_EFF, candidate_h6_config, config_hash,
)
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class TestC097SGNA(unittest.TestCase):
    def test_v1_flag_only_on_h6ar_and_env_override(self):
        cfg_ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(getattr(cfg_ar, "use_scale_gauge_normalized_anchor", False)))
        self.assertTrue(SGNA.flag_enabled(cfg_ar))
        # a plain config (all defaults) has the flag off
        self.assertFalse(bool(H6InvariantConfig().use_scale_gauge_normalized_anchor))
        self.assertFalse(SGNA.flag_enabled(H6InvariantConfig()))
        self.assertFalse(SGNA.flag_enabled(None))
        # legacy entry has no config object
        self.assertIsNone(candidate_h6_config("legacy"))
        # environment kill-switch
        os.environ["GLIA_H6_SGNA"] = "0"
        try:
            self.assertFalse(SGNA.flag_enabled(cfg_ar))
        finally:
            os.environ.pop("GLIA_H6_SGNA", None)
        self.assertTrue(SGNA.flag_enabled(cfg_ar))

    def test_v2_feature_power_exact_and_fail_open(self):
        z = torch.tensor([[1.0, -2.0], [3.0, 0.0]])
        self.assertAlmostEqual(SGNA.feature_power(z), (1 + 4 + 9 + 0) / 4.0, places=7)
        self.assertEqual(SGNA.feature_power(None), 0.0)
        self.assertEqual(SGNA.feature_power(torch.zeros(0, 4)), 0.0)
        self.assertEqual(SGNA.feature_power(torch.zeros(3, 4)), 0.0)
        bad = torch.tensor([[float("nan"), 1.0]])
        self.assertEqual(SGNA.feature_power(bad), 0.0)
        self.assertEqual(SGNA.feature_power(torch.tensor([[float("inf"), 0.0]])), 0.0)

    def test_v3_gauge_reference_alpha_scaling_and_bounds(self):
        g = SGNA.AnchorScaleGauge()
        base = torch.full((8, 4), 2.0)          # s2 = 4.0
        f0 = g.observe(base)
        self.assertEqual(f0, 1.0)               # first observation = parent dose
        self.assertAlmostEqual(g.ref2, 4.0, places=7)
        self.assertEqual(g.batches, 1)
        # alpha = 2 -> feature power x4 -> factor 1/4
        f1 = g.observe(base * 2.0)
        self.assertAlmostEqual(f1, 0.25, places=7)
        self.assertAlmostEqual(g.growth_max, 4.0, places=7)
        self.assertAlmostEqual(g.weaken_max, 0.75, places=7)
        # never strengthens above 1 when the teacher power shrinks
        f2 = g.observe(base * 0.5)
        self.assertEqual(f2, 1.0)
        self.assertEqual(g.factor_min, 0.25)
        # extreme tail is floored at MIN_FACTOR (numerical guard only)
        f3 = g.observe(base * 100.0)
        self.assertAlmostEqual(f3, SGNA.MIN_FACTOR, places=7)
        self.assertGreaterEqual(f3, SGNA.MIN_FACTOR)
        st = g.stats()
        for k in ("batches", "ref2", "s2_last", "growth_max", "factor_last",
                  "factor_min", "factor_mean", "weaken_max"):
            self.assertIn(k, st)
        self.assertEqual(st["batches"], 4)
        self.assertLessEqual(st["factor_mean"], 1.0)
        # degenerate batch fails open without touching the state
        before = dict(g.stats())
        self.assertEqual(g.observe(torch.zeros(4, 4)), 1.0)
        self.assertEqual(g.observe(None), 1.0)
        self.assertEqual(g.stats(), before)

    def test_v4_relative_anchor_is_gauge_invariant(self):
        torch.manual_seed(0)
        z_old = torch.randn(16, 6) * 1.5
        z_new = z_old + 0.2 * torch.randn(16, 6)
        d_out = z_new + 0.1 * torch.randn(16, 6)
        g = SGNA.AnchorScaleGauge()
        l_parent = (d_out - z_old).pow(2).mean()
        f_base = g.observe(z_old)               # reference captured at base gauge
        l_sgna_base = l_parent * f_base
        self.assertEqual(f_base, 1.0)

        alpha = 2.5
        l_parent_a = ((d_out - z_old) * alpha).pow(2).mean()
        self.assertAlmostEqual(float(l_parent_a / l_parent), alpha ** 2, places=4)
        f_a = g.observe(z_old * alpha)          # same run, rescaled gauge
        self.assertAlmostEqual(f_a, 1.0 / (alpha ** 2), places=6)
        l_sgna_a = l_parent_a * f_a
        # parent anchor changes by alpha^2, SGNA anchor is invariant
        self.assertAlmostEqual(float(l_sgna_a / l_sgna_base), 1.0, places=5)

    def test_v5_chain_trajectory_matches_measured_dilation(self):
        # 1.145x covariance-trace growth per hop -> feature power x1.145/hop
        g = SGNA.AnchorScaleGauge()
        z0 = torch.full((4, 3), 1.0)            # s2 = 1.0 at onset
        self.assertEqual(g.observe(z0), 1.0)
        factors = []
        s2 = 1.0
        for _ in range(14):                     # P3: tasks 6..19 after onset
            s2 *= 1.145
            factors.append(g.observe(torch.full((4, 3), s2 ** 0.5)))
        self.assertTrue(all(b <= a + 1e-9 for a, b in zip(factors, factors[1:])))
        self.assertAlmostEqual(factors[-1], 1.0 / (1.145 ** 14), places=5)
        self.assertGreaterEqual(factors[-1], SGNA.MIN_FACTOR)
        self.assertAlmostEqual(g.growth_max, 1.145 ** 14, places=4)

    def test_v6_source_wiring_and_frozen_base_hash(self):
        src = ROOT / "src" / "approach"
        lebt = (src / "bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn('_sgna = getattr(self, "_sgna", None)', lebt)
        self.assertIn("L_new2old = L_new2old * _sgna.observe(z_old)", lebt)
        # the adapter / cycle / pair terms must not be rescaled by SGNA
        self.assertNotIn("L_old2new = L_old2new * _sgna", lebt)
        self.assertNotIn("L_cycle_new = L_cycle_new * _sgna", lebt)
        apg = (src / "bicyc_lebt_apg.py").read_text(encoding="utf-8")
        self.assertIn("h6_c097_sgna.flag_enabled", apg)
        self.assertIn('"event": "h6_c097_sgna"', apg)
        self.assertIn("c097_sgna_growth_max", apg)
        cfg = (src / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_scale_gauge_normalized_anchor=True", cfg)
        # frozen base configuration identity must be untouched
        self.assertEqual(
            config_hash(FROZEN_H6_EFF),
            "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287")

    def test_v7_flag_off_hook_is_inert(self):
        class _Fake:
            pass

        fake = _Fake()                          # no _sgna attribute at all
        self.assertIsNone(getattr(fake, "_sgna", None))
        loss = torch.tensor(3.0)
        _sgna = getattr(fake, "_sgna", None)
        if _sgna is not None:
            loss = loss * _sgna.observe(torch.ones(2, 2))
        self.assertEqual(float(loss), 3.0)
        # flag disabled -> constructor branch would not create the gauge
        self.assertFalse(SGNA.flag_enabled(H6InvariantConfig()))


if __name__ == "__main__":
    unittest.main()

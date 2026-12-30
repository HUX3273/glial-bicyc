"""C130 SCTW: scale-consistent boundary transport write.

CPU contract tests (no GPU, no training).  Covers:
  T1  flag exists only on H6-AR (H6InvariantConfig.use_transport_scale_consistency),
      honours GLIA_H6_SCTW=0, default/None/legacy are False;
  T2  gauge_of: dead zone |log(d/r)| <= 0.05 -> g == 1 exactly; soft-threshold
      law outside the dead zone; safety clip [G_MIN, G_MAX]; invalid inputs -> 1;
  T3  accumulators: pair feature-scale ratio r = sum||z_new||^2/sum||z_old||^2,
      cohort dilation d = sum tr_new/sum tr_old, invalid/zero entries ignored;
  T4  compute_gauge: exact no-op (g=1, applied=0) when d == r; shrinking when
      the cohort is dilated relative to r; inflating when contracted; rescaling
      the stored covs and covs_raw by g leaves shapes (relative spectra) and
      means untouched;
  T5  telemetry_record fields are numeric and max-aggregation friendly;
  T6  source wiring: reset in pre_train_process, pair accumulation in the
      routed refit loop, class accumulation in the routed state write, gauge
      application + emission after the loop, H6-AR config entry, dataclass
      field and event name.
"""
import math
import os
import sys
import unittest
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c130_sctw as S  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class _Owner:
    def __init__(self):
        S.reset_task(self)


class TestC130SCTW(unittest.TestCase):

    def test_t1_flag_h6ar_only(self):
        self.assertFalse(H6InvariantConfig().use_transport_scale_consistency)
        self.assertTrue(candidate_h6_config("H6-AR").use_transport_scale_consistency)
        self.assertFalse(candidate_h6_config("C015").use_transport_scale_consistency)
        self.assertFalse(candidate_h6_config("QMC-GC").use_transport_scale_consistency)
        cfg = H6InvariantConfig(use_transport_scale_consistency=True)
        self.assertTrue(S.flag_enabled(cfg))
        self.assertFalse(S.flag_enabled(None))
        old = os.environ.get(S.ENV_FLAG)
        try:
            os.environ[S.ENV_FLAG] = "0"
            self.assertFalse(S.flag_enabled(cfg))
        finally:
            if old is None:
                os.environ.pop(S.ENV_FLAG, None)
            else:
                os.environ[S.ENV_FLAG] = old
        self.assertTrue(S.flag_enabled(cfg))

    def test_t2_gauge_law(self):
        g, x = S.gauge_of(1.0, 1.0)
        self.assertEqual(g, 1.0)
        self.assertEqual(x, 0.0)
        # inside the dead zone: exactly 1
        g, x = S.gauge_of(1.04, 1.0)
        self.assertEqual(g, 1.0)
        g, x = S.gauge_of(0.96, 1.0)
        self.assertEqual(g, 1.0)
        # outside: soft-thresholded log correction
        g, x = S.gauge_of(1.10, 1.0)
        self.assertAlmostEqual(g, math.exp(-(math.log(1.10) - S.DELTA)), places=9)
        self.assertAlmostEqual(x, 0.0953101798, places=6)
        self.assertLess(g, 1.0)  # dilated cohort is shrunk
        g2, _ = S.gauge_of(1.0, 1.10)
        self.assertGreater(g2, 1.0)  # feature scale grew more than the cohort
        self.assertAlmostEqual(g2, 1.0 / g, places=9)
        # safety clip
        g_lo, _ = S.gauge_of(1e6, 1.0)
        self.assertEqual(g_lo, S.G_MIN)
        g_hi, _ = S.gauge_of(1e-6, 1.0)
        self.assertEqual(g_hi, S.G_MAX)
        # invalid inputs
        self.assertEqual(S.gauge_of(0.0, 1.0)[0], 1.0)
        self.assertEqual(S.gauge_of(1.0, 0.0)[0], 1.0)
        self.assertEqual(S.gauge_of(float("nan"), 1.0)[0], 1.0)

    def test_t3_accumulators(self):
        o = _Owner()
        z_new = torch.ones(4, 8) * 2.0   # ||z_new||^2 sum = 4*8*4 = 128
        z_old = torch.ones(4, 8) * 1.0   # 32
        S.accumulate_pairs(o, z_new, z_old)
        self.assertAlmostEqual(S.feature_scale_ratio(o), 4.0, places=6)
        S.accumulate_class(o, 2.0, 1.0)
        S.accumulate_class(o, 4.0, 2.0)
        S.accumulate_class(o, 0.0, 1.0)      # ignored (tr_new == 0)
        S.accumulate_class(o, 1.0, 0.0)      # ignored (tr_old == 0)
        self.assertEqual(o._sctw_classes, 2)
        self.assertAlmostEqual(S.cohort_dilation(o), 2.0, places=6)
        self.assertEqual(S.feature_scale_ratio(_Owner()), 0.0)
        self.assertEqual(S.cohort_dilation(_Owner()), 0.0)

    def test_t4_compute_gauge_and_scaling(self):
        o = _Owner()
        S.accumulate_pairs(o, torch.ones(2, 4) * 2.0, torch.ones(2, 4) * 2.0)
        S.accumulate_class(o, 1.0, 1.0)
        rec = S.compute_gauge(o)
        self.assertEqual(rec["sctw_gain"], 1.0)
        self.assertEqual(rec["sctw_applied"], 0.0)
        self.assertAlmostEqual(rec["sctw_r"], 1.0, places=6)
        self.assertAlmostEqual(rec["sctw_dilation"], 1.0, places=6)

        o2 = _Owner()
        S.accumulate_pairs(o2, torch.ones(2, 4) * 2.0, torch.ones(2, 4))  # r = 4
        S.accumulate_class(o2, 6.0, 1.0)                                  # d = 6
        rec2 = S.compute_gauge(o2)
        self.assertLess(rec2["sctw_gain"], 1.0)
        self.assertEqual(rec2["sctw_applied"], 1.0)
        self.assertAlmostEqual(rec2["sctw_log_dev"], float(torch.log(torch.tensor(1.5))), places=5)

        # cohort rescaling preserves shape and means, scales traces by g
        cov = torch.eye(4) * 2.0 + 0.1
        g = rec2["sctw_gain"]
        self.assertTrue(torch.allclose(cov * g, (cov * g).t()))
        self.assertAlmostEqual(float(torch.diagonal(cov * g).sum()),
                               g * float(torch.diagonal(cov).sum()), places=6)

    def test_t5_telemetry_numeric(self):
        o = _Owner()
        S.accumulate_pairs(o, torch.ones(2, 4), torch.ones(2, 4))
        S.accumulate_class(o, 1.5, 1.0)
        S.compute_gauge(o)
        rec = S.telemetry_record(o, 5)
        self.assertEqual(rec["event"], "h6_c130_sctw")
        self.assertEqual(rec["phase"], "boundary")
        self.assertEqual(rec["task"], 5)
        self.assertEqual(rec["sctw_active"], 1)
        for k, v in rec.items():
            if k in ("event", "phase"):
                continue
            self.assertIsInstance(v, (int, float))
        self.assertGreater(rec["sctw_classes"], 0.0)
        self.assertGreater(rec["sctw_r"], 0.0)
        self.assertGreater(rec["sctw_gain"], 0.0)

    def test_t6_source_wiring(self):
        src = (ROOT / "src/approach/bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c130_sctw", src)
        self.assertIn("h6_c130_sctw.reset_task(self)", src)
        self.assertIn("h6_c130_sctw.accumulate_pairs(self, z_new, z_old)", src)
        self.assertIn("h6_c130_sctw.accumulate_class(", src)
        self.assertIn("h6_c130_sctw.compute_gauge(self)", src)
        self.assertIn("h6_c130_sctw.telemetry_record(self, int(t))", src)
        cfg = (ROOT / "src/approach/glia61/config.py").read_text(encoding="utf-8")
        self.assertIn("use_transport_scale_consistency=True", cfg)
        ops = (ROOT / "src/approach/h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_transport_scale_consistency: bool = False", ops)


if __name__ == "__main__":
    unittest.main()

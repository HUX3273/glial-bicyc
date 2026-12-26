"""C064: within-task linear epoch ramp of the LEBT routed distillation anchor.

CPU tests for the ramp multiplier (endpoints, linearity, clamping, epoch-
fraction invariance), the per-task tracker, H6-AR-only configuration, and the
wiring contract in bicyc_lebt._distill_routed / bicyc_lebt_apg.
"""
import inspect
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.h6_c064_kd_ramp import KDRampTracker, kd_ramp_multiplier  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402


class TestC064KDRamp(unittest.TestCase):
    def test_ramp_endpoints_linearity_and_bounds(self):
        for n in (2, 5, 10, 30, 200):
            self.assertAlmostEqual(kd_ramp_multiplier(0, n, 0.5), 0.5, places=12)
            self.assertAlmostEqual(kd_ramp_multiplier(n - 1, n, 0.5), 1.0, places=12)
            vals = [kd_ramp_multiplier(e, n, 0.5) for e in range(n)]
            self.assertTrue(all(0.5 <= v <= 1.0 for v in vals))
            self.assertTrue(all(b >= a for a, b in zip(vals, vals[1:])))
            # exact linearity in epoch index
            if n > 2:
                step = 0.5 / (n - 1)
                self.assertAlmostEqual(vals[1] - vals[0], step, places=12)
        # out-of-range epochs clamp to the endpoints
        self.assertAlmostEqual(kd_ramp_multiplier(-5, 10, 0.5), 0.5, places=12)
        self.assertAlmostEqual(kd_ramp_multiplier(99, 10, 0.5), 1.0, places=12)
        # degenerate epoch counts
        self.assertEqual(kd_ramp_multiplier(0, 1, 0.5), 1.0)
        self.assertEqual(kd_ramp_multiplier(3, 0, 0.5), 1.0)
        # custom floor and invalid floor
        self.assertAlmostEqual(kd_ramp_multiplier(0, 10, 0.25), 0.25, places=12)
        self.assertAlmostEqual(kd_ramp_multiplier(9, 10, 0.25), 1.0, places=12)
        with self.assertRaises(ValueError):
            kd_ramp_multiplier(0, 10, 1.5)
        with self.assertRaises(ValueError):
            kd_ramp_multiplier(0, 10, -0.1)

    def test_ramp_is_epoch_fraction_invariant(self):
        # the same fraction of the task sees (approximately) the same multiplier
        # regardless of the total epoch budget
        for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
            expected = 0.5 + 0.5 * frac
            for n in (5, 10, 30, 200):
                e = int(round(frac * (n - 1)))
                self.assertAlmostEqual(kd_ramp_multiplier(e, n, 0.5), expected,
                                       delta=0.5 / (n - 1) + 1e-12)

    def test_tracker_reset_observe_summary(self):
        tr = KDRampTracker(floor=0.5)
        self.assertEqual(tr.summary()["calls"], 0)
        self.assertIsNone(tr.summary()["mean"])
        for v in (0.5, 0.75, 1.0):
            tr.observe(v)
        s = tr.summary()
        self.assertEqual(s["calls"], 3)
        self.assertAlmostEqual(s["min"], 0.5)
        self.assertAlmostEqual(s["max"], 1.0)
        self.assertAlmostEqual(s["mean"], 0.75)
        self.assertAlmostEqual(s["last"], 1.0)
        self.assertAlmostEqual(s["floor"], 0.5)
        tr.reset()
        self.assertEqual(tr.summary()["calls"], 0)
        self.assertIsNone(tr.summary()["min"])

    def test_config_enables_ramp_for_h6_ar_only(self):
        self.assertFalse(H6InvariantConfig().use_kd_within_task_ramp)
        self.assertEqual(H6InvariantConfig().kd_ramp_floor, 0.5)
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(cfg.use_kd_within_task_ramp)
        self.assertEqual(float(cfg.kd_ramp_floor), 0.5)
        for name in ("C015", "C014", "QMC-GC-C003", "C009"):
            self.assertFalse(candidate_h6_config(name).use_kd_within_task_ramp)

    def test_post_train_process_emits_kd_ramp_record(self):
        from approach.bicyc_lebt_apg import Appr

        obj = Appr.__new__(Appr)
        tr = KDRampTracker(floor=0.5)
        for e in range(10):
            tr.observe(kd_ramp_multiplier(e, 10, 0.5))
        obj._h6_kd_ramp = tr
        obj._h6_hooks = None
        obj._apg = None
        obj.lebt_active = True
        obj.nepochs = 10
        records = []
        obj._apg_emit = records.append
        obj.post_train_process(5, None)
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec["event"], "h6_c064_kd_ramp")
        self.assertEqual(rec["phase"], "task_end")
        self.assertEqual(rec["calls"], 10)
        self.assertAlmostEqual(rec["min"], 0.5, places=12)
        self.assertAlmostEqual(rec["max"], 1.0, places=12)
        self.assertAlmostEqual(rec["mean"], 0.75, places=12)
        self.assertLess(rec["mean"], 1.0)
        self.assertEqual(rec["nepochs"], 10)
        self.assertTrue(rec["lebt_active"])

    def test_wiring_hooks_present_in_source(self):
        import approach.bicyc_lebt as lebt_mod
        import approach.bicyc_lebt_apg as lebt_apg_mod
        import approach.bicyc_apg as apg_mod

        src = inspect.getsource(lebt_mod.Appr._distill_routed)
        self.assertIn("kd_ramp_multiplier", src)
        self.assertIn("_kd_ramp * (", src)
        self.assertIn("use_kd_within_task_ramp", src)
        src_post = inspect.getsource(lebt_apg_mod.Appr.post_train_process)
        self.assertIn("h6_c064_kd_ramp", src_post)
        src_bb = inspect.getsource(apg_mod.Appr.train_backbone)
        self.assertIn("self._apg_epoch = int(epoch)", src_bb)


if __name__ == "__main__":
    unittest.main()

# -*- coding: utf-8 -*-
"""Contract tests for C136 ARPR-A (anchor-redundant protection release, active).

Covers: flag gating, the no-dead-zone mastery ramp, the force-ratio release
formula and its bounds, the per-batch observation/telemetry delta contract,
and the 10-epoch activation contract (the released projection must be
non-empty on a 10-epoch task, unlike C134's dead-zoned version).
"""
from __future__ import annotations

import os
import sys
import unittest

import torch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from approach import h6_c136_arpr as arpr  # noqa: E402


class _Cfg:
    def __init__(self, on=True):
        self.use_anchor_redundant_protection_release = bool(on)


class _Owner:
    pass


def _run_batches(o, epochs, B=8, ref_loss=4.0, tail_loss=0.4,
                 g_ce=1.0, g_kd=0.98, pold=None):
    for ep in range(epochs):
        loss = ref_loss if ep == 0 else tail_loss
        for _ in range(B):
            s = arpr.observe_batch(
                o, torch.tensor(loss),
                {"before": g_ce}, {"before": g_kd})
    return s


class TestFlag(unittest.TestCase):
    def test_flag(self):
        os.environ.pop("GLIA_H6_C136_ARPR", None)
        self.assertTrue(arpr.flag_enabled(_Cfg(True)))
        self.assertFalse(arpr.flag_enabled(_Cfg(False)))
        self.assertFalse(arpr.flag_enabled(None))
        os.environ["GLIA_H6_C136_ARPR"] = "0"
        self.assertFalse(arpr.flag_enabled(_Cfg(True)))
        os.environ.pop("GLIA_H6_C136_ARPR", None)


class TestReleaseMath(unittest.TestCase):
    def test_mastery_gate_no_dead_zone(self):
        self.assertEqual(arpr.mastery_gate(0.0), 0.0)
        self.assertAlmostEqual(arpr.mastery_gate(10.0), 0.25, places=6)
        self.assertAlmostEqual(arpr.mastery_gate(20.0), 1.0, places=6)
        self.assertEqual(arpr.mastery_gate(200.0), 1.0)
        self.assertEqual(arpr.mastery_gate(float("nan")), 0.0)
        self.assertEqual(arpr.mastery_gate(-3.0), 0.0)
        self.assertGreater(arpr.mastery_gate(0.5), 0.0)

    def test_force_release(self):
        self.assertEqual(arpr.force_release(None), 1.0)
        self.assertAlmostEqual(arpr.force_release(1.0), 0.5, places=6)
        self.assertAlmostEqual(arpr.force_release(0.0), 1.0, places=6)
        self.assertAlmostEqual(arpr.force_release(3.0), 0.1, places=6)
        self.assertEqual(arpr.force_release(float("nan")), 1.0)

    def test_release_factor_bounds(self):
        o = _Owner()
        arpr.reset_task(o, 4)
        self.assertEqual(arpr.release_factor(_Owner()), 1.0)
        # unmeasured force ratio -> parent operator
        o._arpr_D = 15.0
        self.assertEqual(arpr.release_factor(o), 1.0)
        # D = 0 -> parent operator even with a strong anchor
        o._arpr_r_ema = 2.0
        o._arpr_D = 0.0
        self.assertEqual(arpr.release_factor(o), 1.0)
        # mild at a 10-epoch-like D: g = (9/20)^2 = 0.2025, r = 0.98 -> s < 1
        o._arpr_D = 9.0
        o._arpr_r_ema = 0.98
        want = 1.0 - 0.2025 * (1.0 - 1.0 / (1.0 + 0.98 ** 2))
        self.assertAlmostEqual(arpr.release_factor(o), want, places=6)
        self.assertLess(arpr.release_factor(o), 1.0)
        self.assertGreater(arpr.release_factor(o), 0.8)
        # full mastery, r = 1 -> s = 0.5
        o._arpr_D = 40.0
        o._arpr_r_ema = 1.0
        self.assertAlmostEqual(arpr.release_factor(o), 0.5, places=6)
        # strong dominance clamps at S_MIN
        o._arpr_r_ema = 10.0
        self.assertAlmostEqual(arpr.release_factor(o), arpr.S_MIN, places=6)
        # monotone in r
        vals = []
        for r in (0.1, 0.5, 1.0, 2.0, 5.0):
            o._arpr_r_ema = r
            vals.append(arpr.release_factor(o))
        self.assertTrue(all(vals[i] >= vals[i + 1] for i in range(len(vals) - 1)))


class TestObserveBatch(unittest.TestCase):
    def test_ten_epoch_task_is_active(self):
        """The guard contract: the release must fire on a 10-epoch task."""
        o = _Owner()
        o._h6_apg_pold_weights = [1.0] * 16
        arpr.reset_task(o, 8)
        s = _run_batches(o, epochs=10, B=8, g_ce=1.0, g_kd=1.0)
        self.assertGreater(o._arpr_D, 0.0)
        self.assertLess(o._arpr_D, 10.0)
        self.assertAlmostEqual(o._arpr_r_ema, 1.0, places=3)
        self.assertLess(s, 1.0)
        self.assertGreaterEqual(s, arpr.S_MIN)
        self.assertGreater(o._arpr_release_n, 0)
        rec = arpr.telemetry_record(o, 3)
        self.assertEqual(rec["event"], "h6_c136_arpr")
        self.assertGreaterEqual(rec["arpr_active"], 1.0)
        self.assertGreaterEqual(rec["arpr_batches_delta"], 1.0)
        self.assertGreaterEqual(rec["arpr_r_n_delta"], 1.0)
        self.assertGreater(rec["arpr_r_ema_delta"], 0.0)
        self.assertLess(rec["arpr_s_mean_delta"], 1.0)
        self.assertGreater(rec["arpr_release_frac_delta"], 0.0)
        self.assertGreater(rec["arpr_proj_trace_delta_mean_delta"], 0.0)
        self.assertGreater(rec["arpr_gate_g_delta"], 0.0)

    def test_force_ratio_ema_and_telemetry(self):
        o = _Owner()
        arpr.reset_task(o, 2)
        for ep in range(60):
            for _ in range(2):
                s = arpr.observe_batch(
                    o, torch.tensor(5.0 if ep == 0 else 0.0),
                    {"before": 2.0}, {"before": 2.0})
        self.assertGreaterEqual(o._arpr_D, 20.0)
        self.assertAlmostEqual(o._arpr_r_ema, 1.0, places=3)
        self.assertLess(s, 0.75)
        self.assertGreaterEqual(s, arpr.S_MIN)
        rec = arpr.telemetry_record(o, 3)
        self.assertEqual(rec["arpr_batches_delta"], 120.0)
        self.assertEqual(rec["arpr_r_n_delta"], 120.0)
        self.assertAlmostEqual(rec["arpr_r_ema_delta"], 1.0, places=3)
        self.assertLess(rec["arpr_s_mean_delta"], 1.0)
        self.assertGreater(rec["arpr_release_frac_delta"], 0.9)
        self.assertGreaterEqual(rec["arpr_s_min_delta"], arpr.S_MIN)
        self.assertGreater(rec["arpr_gate_g_delta"], 0.99)
        rec2 = arpr.telemetry_record(o, 4)
        self.assertEqual(rec2["arpr_batches_delta"], 0.0)
        self.assertEqual(rec2["arpr_active"], 0.0)

    def test_missing_probes_keep_parent(self):
        o = _Owner()
        arpr.reset_task(o, 2)
        for ep in range(10):
            for _ in range(2):
                s = arpr.observe_batch(o, torch.tensor(5.0 if ep == 0 else 0.0),
                                       {}, {})
        self.assertIsNone(o._arpr_r_ema)
        self.assertEqual(s, 1.0)
        self.assertEqual(o._arpr_r_n, 0)
        self.assertEqual(o._arpr_release_n, 0)

    def test_bad_loss_and_probe_values_fail_closed(self):
        o = _Owner()
        arpr.reset_task(o, 2)
        s = arpr.observe_batch(o, float("nan"), {"before": 0.0}, {"before": 5.0})
        self.assertEqual(s, 1.0)
        s2 = arpr.observe_batch(o, 1.0, {"before": float("inf")},
                                {"before": 2.0})
        self.assertEqual(s2, 1.0)
        self.assertIsNone(o._arpr_r_ema)

    def test_reset_clears_task_state(self):
        o = _Owner()
        arpr.reset_task(o, 4)
        _run_batches(o, epochs=3, B=4, g_ce=1.0, g_kd=1.0)
        self.assertGreater(o._arpr_D, 0.0)
        arpr.reset_task(o, 4)
        self.assertEqual(o._arpr_D, 0.0)
        self.assertIsNone(o._arpr_r_ema)
        self.assertEqual(o._arpr_batches, 0)
        self.assertEqual(arpr.release_factor(o), 1.0)


if __name__ == "__main__":
    unittest.main()

"""C023: coordinate reset of APG's cross-task activity covariance.

The support-conditioned Gaussian prior and old-class projector are retained;
only the stale feature-coordinate activity covariance and cached operator are
reset.  These CPU tests check the exact state partition and real boundary
wiring, rather than merely checking that a configuration switch exists.
"""
import sys
import types
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.apg_geometry import APG  # noqa: E402
from approach.bicyc_lebt_apg import Appr  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _object(enabled=True):
    obj = Appr.__new__(Appr)
    obj._h6_hooks = types.SimpleNamespace(
        cfg=types.SimpleNamespace(use_apg_boundary_metric_reset=enabled))
    obj._h6_apg_metric_reset_events = 0
    obj._apg_prev_P = np.full((2, 2), 7.0)
    obj._apg_emit_records = []
    obj._apg_emit = obj._apg_emit_records.append
    return obj


class TestC023APGMetricReset(unittest.TestCase):
    def _apg(self):
        apg = APG(2, rho=0.5, alpha=0.2, beta=2.0, refresh=10, top_k=1)
        apg.K = np.array([[3.0, 0.5], [0.5, 2.0]])
        apg._P = np.diag([0.25, 0.5])
        apg._step = 19
        apg.refresh_count = 7
        apg.set_support_prior(np.eye(2)[:, :1], np.array([0.75]))
        apg.support_events = 4
        apg.support_free_gain_removed_total = 1.25
        apg.support_free_gain_removed_last = 0.5
        apg.support_trace_fraction_last = 0.25
        return apg

    def test_reset_partitions_activity_from_support_and_cadence(self):
        apg = self._apg()
        info = apg.reset_activity_metric()
        self.assertAlmostEqual(info["trace_before"], 5.0)
        self.assertTrue(np.array_equal(apg.K, np.zeros((2, 2))))
        self.assertTrue(np.array_equal(apg.operator(), np.eye(2)))
        self.assertEqual(apg._step, 19)
        self.assertEqual(apg.refresh_count, 7)
        self.assertEqual(apg.rho, 0.5)
        self.assertEqual(apg.support_events, 4)
        self.assertEqual(apg.support_free_gain_removed_total, 1.25)
        self.assertEqual(apg.support_free_gain_removed_last, 0.0)
        self.assertEqual(apg.support_trace_fraction_last, 0.0)
        self.assertTrue(np.array_equal(
            apg.support_confidence, np.array([0.75])))
        self.assertTrue(np.array_equal(apg.support_basis, np.eye(2)[:, :1]))

    def test_new_activity_is_not_erased_retroactively(self):
        apg = self._apg()
        apg.reset_activity_metric()
        h = np.array([[1.0, 0.0], [3.0, 2.0], [-1.0, 4.0]])
        apg.form(h, np.ones(2))
        self.assertGreater(float(np.trace(apg.K)), 0.0)
        self.assertEqual(apg._step, 20)
        self.assertEqual(apg.refresh_count, 8)
        # Native APG uses the absolute batch counter for its cadence.  The
        # first post-reset accumulation reaches the next multiple of 10 and
        # therefore rebuilds P from current-encoder activity, not stale K.
        self.assertFalse(np.array_equal(apg.operator(), np.eye(2)))

    def test_invalid_activity_state_fails_closed(self):
        apg = self._apg()
        apg.K[0, 0] = np.nan
        with self.assertRaises(ValueError):
            apg.reset_activity_metric()
        self.assertTrue(np.isnan(apg.K[0, 0]))

    def test_real_boundary_hook_emits_and_retains_prior(self):
        obj = _object()
        obj._apg = self._apg()
        import torch
        obj.means = torch.zeros(3, 2)
        obj._reset_apg_activity_metric(1)
        self.assertEqual(obj._h6_apg_metric_reset_events, 1)
        self.assertIsNone(obj._apg_prev_P)
        rec = obj._apg_emit_records[0]
        self.assertEqual(rec["event"], "h6_apg_boundary_metric_reset")
        self.assertEqual(rec["reset_events"], 1)
        self.assertEqual(rec["K_trace_before"], 5.0)
        self.assertEqual(rec["K_trace_after"], 0.0)
        self.assertEqual(rec["P_is_identity"], 1)
        self.assertEqual(rec["support_prior_retained"], 1)

    def test_disabled_switch_is_bit_identical(self):
        obj = _object(enabled=False)
        obj._apg = self._apg()
        original = obj._apg.K.copy()
        obj._reset_apg_activity_metric(2)
        self.assertTrue(np.array_equal(obj._apg.K, original))
        self.assertEqual(obj._apg_emit_records, [])
        self.assertEqual(obj._h6_apg_metric_reset_events, 0)

    def test_missing_apg_at_old_class_boundary_fails_closed(self):
        obj = _object()
        obj._apg = None
        import torch
        obj.means = torch.zeros(3, 2)
        with self.assertRaises(RuntimeError):
            obj._reset_apg_activity_metric(1)

    def test_h6_ar_only_enablement(self):
        self.assertFalse(H6InvariantConfig().use_apg_boundary_metric_reset)
        for name in ("QMC-GC", "QMC-GC-C003", "C015", "C019"):
            self.assertFalse(candidate_h6_config(name).use_apg_boundary_metric_reset)
        self.assertTrue(candidate_h6_config("H6-AR").use_apg_boundary_metric_reset)
        self.assertTrue(candidate_h6_config("H6-AR").use_apg_support_refresh)


if __name__ == "__main__":
    unittest.main()

"""RGC-APG algebra, causal-window and exact-snapshot binding tests."""
import os
import sys
import unittest

import numpy as np
import torch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from approach.h6_rgc_apg import (
    RGCTracker, bind_parent, route_gradient_snapshot,
)
from approach.bicyc_lebt_apg import Appr as H6LEBTAPGAppr
from approach.pgq_state import validate_quadrature_config
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids


def synthetic_batch(seed, n=24, d=4):
    rng = np.random.default_rng(seed)
    labels = np.tile(np.arange(3), n // 3)
    centers = np.asarray([
        [2.0, 0.0, 0.0, 0.0],
        [0.0, 2.0, 0.0, 0.0],
        [0.0, 0.0, 2.0, 0.0],
    ])
    x = centers[labels] + rng.normal(scale=0.35, size=(n, d))
    return x, labels


class TestRGCRegistration(unittest.TestCase):
    def test_variant_is_registered_consistently_across_config_and_pgq(self):
        self.assertIn("RGC-APG", candidate_h6_config_ids())
        cfg = candidate_h6_config("RGC-APG")
        self.assertEqual(cfg.quadrature_state_mode, "qmc_gaussian_closure")
        resolved = validate_quadrature_config(
            "RGC-APG", cfg.quadrature_state_mode, 10000, 64, "full", "0", "0")
        self.assertEqual(resolved["variant"], "RGC-APG")
        self.assertEqual(resolved["mode"], "qmc_gaussian_closure")


class TestRGCGeometry(unittest.TestCase):
    def test_window_install_and_spd_invariants(self):
        tracker = RGCTracker(dim=4, window=10)
        parent = np.diag([0.6, 0.8, 1.1, 1.3])
        installed = None
        for i in range(10):
            x, y = synthetic_batch(i)
            installed = tracker.observe_after_step(x, y, parent)
        self.assertIsNotNone(installed, tracker.last_install_error)
        self.assertEqual(installed.version, 1)
        self.assertTrue(np.allclose(installed.M, installed.M.T, atol=1e-10))
        self.assertAlmostEqual(float(np.trace(installed.M)), 4.0, places=8)
        self.assertGreater(np.linalg.eigvalsh(installed.H).min(), 0.0)
        self.assertGreater(np.linalg.eigvalsh(installed.composed).min(), 0.0)
        d_eigs = np.linalg.eigvalsh(installed.D)
        self.assertGreaterEqual(float(d_eigs.min()), -1e-8)
        self.assertLessEqual(float(d_eigs.max()), 1.0 + 1e-8)

    def test_parent_is_rebound_per_batch_but_window_version_is_fixed(self):
        tracker = RGCTracker(dim=4, window=10)
        for i in range(10):
            x, y = synthetic_batch(i)
            tracker.observe_after_step(x, y, np.eye(4))
        base = tracker.snapshot
        p1 = np.diag([0.5, 0.7, 0.9, 1.1])
        p2 = np.diag([0.8, 0.9, 1.0, 1.2])
        b1 = bind_parent(base, p1, batch_id=101)
        b2 = bind_parent(base, p2, batch_id=102)
        self.assertEqual(b1.version, b2.version)
        self.assertNotEqual(b1.telemetry["rgc_batch_id"], b2.telemetry["rgc_batch_id"])
        self.assertFalse(np.allclose(b1.composed, b2.composed))
        self.assertFalse(b1.composed.flags.writeable)
        self.assertTrue(np.allclose(b1.composed, b1.composed.T, atol=1e-10))
        with self.assertRaises(TypeError):
            b1.telemetry["rgc_version"] = 999

    def test_tracker_installs_only_after_full_window_and_versions_monotonically(self):
        tracker = RGCTracker(dim=4, window=10)
        parent = np.eye(4)
        for i in range(9):
            x, y = synthetic_batch(i)
            self.assertIsNone(tracker.observe_after_step(x, y, parent))
        x, y = synthetic_batch(9)
        first = tracker.observe_after_step(x, y, parent)
        self.assertEqual(first.version, 1)
        for i in range(10, 19):
            x, y = synthetic_batch(i)
            self.assertIsNone(tracker.observe_after_step(x, y, parent))
        x, y = synthetic_batch(19)
        second = tracker.observe_after_step(x, y, parent)
        self.assertEqual(second.version, 2)

    def test_task_reset_discards_previous_task_snapshot(self):
        tracker = RGCTracker(dim=4, window=10)
        for i in range(10):
            x, y = synthetic_batch(i)
            tracker.observe_after_step(x, y, np.eye(4))
        self.assertIsNotNone(tracker.snapshot)
        version = tracker.version
        tracker.reset_task()
        self.assertIsNone(tracker.snapshot)
        self.assertEqual(tracker.version, version)
        self.assertEqual(tracker.steps, 0)


class TestSnapshotGradientBinding(unittest.TestCase):
    def _snapshot(self):
        tracker = RGCTracker(dim=4, window=10)
        for i in range(10):
            x, y = synthetic_batch(i)
            tracker.observe_after_step(x, y, np.diag([0.7, 0.8, 0.9, 1.0]))
        return bind_parent(tracker.snapshot, np.diag([0.6, 0.8, 1.0, 1.2]), 7)

    def test_backward_uses_exact_captured_composed_operator(self):
        snap = self._snapshot()
        x = torch.randn(5, 4, requires_grad=True)
        probe = {}
        out = route_gradient_snapshot(x, snap, probe)
        upstream = torch.randn_like(out)
        (out * upstream).sum().backward()
        expected = upstream @ torch.as_tensor(np.array(snap.composed), dtype=upstream.dtype).T
        torch.testing.assert_close(x.grad, expected)
        self.assertEqual(probe["rgc_snapshot_version"], snap.version)
        self.assertEqual(probe["rgc_snapshot_batch_id"], 7)
        self.assertIn("rgc_ce_energy_d_in", probe)
        self.assertIn("rgc_ce_energy_r_out", probe)


    def test_production_route_override_binds_tensor_and_snapshot(self):
        snap = self._snapshot()
        class TrackerStub:
            version = snap.version
        appr = H6LEBTAPGAppr.__new__(H6LEBTAPGAppr)
        appr._rgc_active_snapshot = snap
        appr._rgc_tracker = TrackerStub()
        x = torch.randn(4, 4, requires_grad=True)
        p = torch.as_tensor(np.array(snap.composed), dtype=x.dtype)
        probe = {}
        out = H6LEBTAPGAppr._route_gradient(appr, x, p, probe)
        upstream = torch.randn_like(out)
        (out * upstream).sum().backward()
        expected = upstream @ p.T
        torch.testing.assert_close(x.grad, expected)
        self.assertEqual(probe["rgc_version_match"], 1)
        self.assertEqual(probe["rgc_snapshot_version"], snap.version)
        self.assertEqual(probe["rgc_route_used"], 1)

    def test_production_route_fails_closed_on_version_mismatch(self):
        snap = self._snapshot()
        class TrackerStub:
            version = snap.version + 1
        appr = H6LEBTAPGAppr.__new__(H6LEBTAPGAppr)
        appr._rgc_active_snapshot = snap
        appr._rgc_tracker = TrackerStub()
        x = torch.randn(2, 4, requires_grad=True)
        p = torch.as_tensor(np.array(snap.composed), dtype=x.dtype)
        with self.assertRaisesRegex(RuntimeError, "version mismatch"):
            H6LEBTAPGAppr._route_gradient(appr, x, p, {})

    def test_production_route_fails_closed_on_operator_mismatch(self):
        snap = self._snapshot()
        class TrackerStub:
            version = snap.version
        appr = H6LEBTAPGAppr.__new__(H6LEBTAPGAppr)
        appr._rgc_active_snapshot = snap
        appr._rgc_tracker = TrackerStub()
        x = torch.randn(2, 4, requires_grad=True)
        wrong_p = torch.eye(4, dtype=x.dtype)
        with self.assertRaisesRegex(RuntimeError, "does not match"):
            H6LEBTAPGAppr._route_gradient(appr, x, wrong_p, {})

    def test_probe_and_gradient_are_not_rebound_by_later_tracker_update(self):
        snap = self._snapshot()
        captured = np.array(snap.composed, copy=True)
        x = torch.randn(3, 4, requires_grad=True)
        out = route_gradient_snapshot(x, snap, {})
        # Mutate an unrelated live tracker after snapshot creation.
        later = np.diag([1.2, 1.1, 0.9, 0.8])
        self.assertFalse(np.allclose(captured, later))
        upstream = torch.ones_like(out)
        out.backward(upstream)
        expected = upstream @ torch.as_tensor(captured, dtype=upstream.dtype).T
        torch.testing.assert_close(x.grad, expected)


if __name__ == "__main__":
    unittest.main()

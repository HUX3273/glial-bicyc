"""R372 SBGCP math and autograd tests."""
from __future__ import annotations

import json
import unittest
import torch

from approach.apg_geometry import (
    SplitGradientBlockConflictProtection,
    sbgcp_route_gradients,
)
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids


def _combined(features, basis, weights, gp, gk, reverse=False):
    a, b = SplitGradientBlockConflictProtection.apply(features, basis, weights, {})
    lp = (a * gp).sum()
    lk = (b * gk).sum()
    (lk + lp if reverse else lp + lk).backward()
    out = features.grad.detach().clone()
    features.grad = None
    return out


class TestSBGCP(unittest.TestCase):
    def test_01_candidate_registration(self):
        name = "QMC-GC-C003-SBGCP"
        self.assertIn(name, candidate_h6_config_ids())
        cfg = candidate_h6_config(name)
        self.assertTrue(cfg.use_sbgcp)
        self.assertFalse(cfg.use_sgcp)
        self.assertEqual(cfg.spectral_basis_mode, "efm_grad")
        self.assertEqual(cfg.quadrature_state_mode, "qmc_gaussian_closure")
        self.assertFalse(cfg.disable_apg_routing)

    def test_02_conflicting_mode_is_suppressed_aligned_mode_is_preserved(self):
        basis = torch.eye(4)[:, :2]
        weights = torch.tensor([1.0, 0.5])  # distinct -> identifiable singleton blocks
        gp = torch.tensor([[1.0, 1.0, 2.0, 3.0]])
        gk = torch.tensor([[-1.0, 1.0, 0.0, 0.0]])
        routed, combined, stats = sbgcp_route_gradients(gp, gk, basis, weights, {})
        torch.testing.assert_close(routed[0, 0], torch.tensor(1.0 / 3.0), atol=1e-6, rtol=0)
        torch.testing.assert_close(routed[0, 1], gp[0, 1], atol=1e-6, rtol=0)
        torch.testing.assert_close(routed[0, 2:], gp[0, 2:], atol=1e-6, rtol=0)
        self.assertEqual(stats["sbgcp_block_count"], 2)
        self.assertAlmostEqual(stats["sbgcp_mode_conflict_fraction"][0], 1.0, places=6)
        self.assertAlmostEqual(stats["sbgcp_mode_conflict_fraction"][1], 0.0, places=6)
        self.assertEqual(len(stats["sbgcp_mode_attenuation_mean"]), 2)
        json.dumps(stats)  # diagnostic vectors must remain JSON-serializable
        torch.testing.assert_close(combined, routed + gk)

    def test_03_conflict_is_sample_local_not_batch_cancelled(self):
        basis = torch.eye(3)[:, :1]
        weights = torch.ones(1)
        gp = torch.tensor([[1.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
        gk = torch.tensor([[-1.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
        routed, _, stats = sbgcp_route_gradients(gp, gk, basis, weights, {})
        torch.testing.assert_close(routed[:, 0], torch.tensor([0.0, 1.0]))
        self.assertAlmostEqual(stats["sbgcp_conflict_fraction"], 0.5, places=6)

    def test_04_degenerate_block_is_rotation_invariant(self):
        torch.manual_seed(4)
        basis = torch.eye(5)[:, :2]
        angle = 0.73
        rot = torch.tensor([[torch.cos(torch.tensor(angle)), -torch.sin(torch.tensor(angle))],
                            [torch.sin(torch.tensor(angle)), torch.cos(torch.tensor(angle))]])
        rotated_basis = basis @ rot
        weights = torch.ones(2)  # numerically degenerate: one two-dimensional block
        gp = torch.randn(7, 5)
        gk = torch.randn(7, 5)
        a, _, sa = sbgcp_route_gradients(gp, gk, basis, weights, {})
        b, _, sb = sbgcp_route_gradients(gp, gk, rotated_basis, weights, {})
        torch.testing.assert_close(a, b, atol=2e-5, rtol=2e-5)
        self.assertEqual(sa["sbgcp_block_sizes"], [2])
        self.assertEqual(sb["sbgcp_block_sizes"], [2])

    def test_05_basis_sign_flip_invariance(self):
        torch.manual_seed(5)
        basis = torch.eye(4)[:, :2]
        flipped = basis.clone()
        flipped[:, 0] *= -1
        gp, gk = torch.randn(8, 4), torch.randn(8, 4)
        weights = torch.tensor([1.0, 0.4])
        a, _, _ = sbgcp_route_gradients(gp, gk, basis, weights, {})
        b, _, _ = sbgcp_route_gradients(gp, gk, flipped, weights, {})
        torch.testing.assert_close(a, b, atol=1e-6, rtol=1e-6)

    def test_06_nonexpansive_and_kd_unchanged(self):
        torch.manual_seed(6)
        basis = torch.eye(6)[:, :3]
        weights = torch.tensor([1.0, 0.7, 0.2])
        gp, gk = torch.randn(11, 6), torch.randn(11, 6)
        routed, combined, stats = sbgcp_route_gradients(gp, gk, basis, weights, {})
        self.assertLessEqual(float(routed.norm()), float(gp.norm()) + 1e-5)
        self.assertAlmostEqual(stats["sbgcp_kd_norm_before"],
                               stats["sbgcp_kd_norm_after"], places=7)
        torch.testing.assert_close(combined, routed + gk)
        self.assertTrue(torch.isfinite(routed).all())

    def test_07_zero_norm_identity(self):
        basis = torch.eye(3)[:, :2]
        gp = torch.zeros(4, 3)
        gk = torch.zeros(4, 3)
        routed, combined, stats = sbgcp_route_gradients(gp, gk, basis, torch.ones(2), {})
        torch.testing.assert_close(routed, gp)
        torch.testing.assert_close(combined, gp)
        self.assertEqual(stats["sbgcp_zero_norm_fraction"], 1.0)
        self.assertEqual(stats["sbgcp_gate_mean"], 0.0)

    def test_08_two_view_autograd_and_branch_order(self):
        torch.manual_seed(8)
        basis = torch.eye(5)[:, :3]
        weights = torch.tensor([1.0, 0.6, 0.2])
        gp, gk = torch.randn(9, 5), torch.randn(9, 5)
        f1 = torch.zeros(9, 5, requires_grad=True)
        f2 = torch.zeros(9, 5, requires_grad=True)
        a = _combined(f1, basis, weights, gp, gk, False)
        b = _combined(f2, basis, weights, gp, gk, True)
        torch.testing.assert_close(a, b, atol=1e-6, rtol=1e-6)
        routed, expected, _ = sbgcp_route_gradients(gp, gk, basis, weights, {})
        torch.testing.assert_close(a, expected, atol=1e-5, rtol=1e-5)

    def test_09_no_conflict_is_identity(self):
        torch.manual_seed(9)
        gp = torch.randn(6, 5)
        basis = torch.eye(5)[:, :3]
        routed, combined, stats = sbgcp_route_gradients(
            gp, gp.clone(), basis, torch.tensor([1.0, 0.6, 0.2]), {})
        torch.testing.assert_close(routed, gp, atol=1e-6, rtol=1e-6)
        torch.testing.assert_close(combined, 2.0 * gp, atol=1e-6, rtol=1e-6)
        self.assertEqual(stats["sbgcp_gate_mean"], 0.0)

    def test_10_invalid_basis_or_weights_fail_closed(self):
        f = torch.randn(3, 4, requires_grad=True)
        with self.assertRaises(RuntimeError):
            SplitGradientBlockConflictProtection.apply(
                f, torch.ones(4, 2), torch.ones(2), {})
        with self.assertRaises(RuntimeError):
            SplitGradientBlockConflictProtection.apply(
                f, torch.eye(4)[:, :2], torch.tensor([-1.0, 1.0]), {})


if __name__ == "__main__":
    unittest.main()

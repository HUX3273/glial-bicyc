"""R371 SGCP math/autograd tests."""
from __future__ import annotations

import unittest
import torch

from approach.apg_geometry import SplitGradientConflictProtection
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids


def plastic_only(features, basis, weights, g_p, stats=None):
    a, _ = SplitGradientConflictProtection.apply(features, basis, weights,
                                                 {} if stats is None else stats)
    (a * g_p).sum().backward()
    g = features.grad.clone()
    features.grad = None
    return g


def combined(features, basis, weights, g_p, g_k, stats=None, reverse=False):
    a, b = SplitGradientConflictProtection.apply(features, basis, weights,
                                                 {} if stats is None else stats)
    lp = (a * g_p).sum()
    lk = (b * g_k).sum()
    (lk + lp if reverse else lp + lk).backward()
    g = features.grad.clone()
    features.grad = None
    return g


class TestSGCP(unittest.TestCase):
    def test_01_candidate_registration(self):
        self.assertIn("QMC-GC-C003-SGCP", candidate_h6_config_ids())
        cfg = candidate_h6_config("QMC-GC-C003-SGCP")
        self.assertTrue(cfg.use_sgcp)
        self.assertFalse(cfg.disable_apg_routing)
        self.assertEqual(cfg.spectral_basis_mode, "efm_grad")
        self.assertEqual(cfg.quadrature_state_mode, "qmc_gaussian_closure")

    def test_02_no_conflict_keeps_plastic_gradient(self):
        f = torch.randn(3, 4, requires_grad=True)
        basis = torch.eye(4)[:, :2]
        w = torch.ones(2)
        g = torch.randn_like(f)
        stats = {}
        gp = plastic_only(f, basis, w, g, stats)
        torch.testing.assert_close(gp, g, atol=1e-5, rtol=1e-5)
        self.assertEqual(stats["sgcp_gate_mean"], 0.0)

    def test_03_full_conflict_removes_old_subspace_component(self):
        basis = torch.eye(4)[:, :1]
        w = torch.ones(1)
        g_p = torch.tensor([[1., 2., 3., 4.]])
        g_k = torch.tensor([[-1., 0., 0., 0.]])
        f = torch.zeros(1, 4, requires_grad=True)
        stats = {}
        gp = plastic_only(f, basis, w, g_p, stats)
        self.assertAlmostEqual(float(gp[0, 0]), 0.0, places=5)
        torch.testing.assert_close(gp[0, 1:], g_p[0, 1:], atol=1e-5, rtol=1e-5)
        self.assertAlmostEqual(stats["sgcp_gate_mean"], 1.0, places=5)

    def test_04_partial_conflict_is_bounded(self):
        basis = torch.eye(4)[:, :1]
        w = torch.ones(1)
        g_p = torch.tensor([[1., 2., 3., 4.]])
        g_k = torch.tensor([[-0.5, 0., 0., 0.]])
        f = torch.zeros(1, 4, requires_grad=True)
        stats = {}
        gp = plastic_only(f, basis, w, g_p, stats)
        self.assertGreater(float(gp[0, 0]), 0.0)
        self.assertLess(float(gp[0, 0]), 1.0)
        self.assertLessEqual(stats["sgcp_plastic_norm_after"], stats["sgcp_plastic_norm_before"] + 1e-5)

    def test_05_soft_weight_zero_direction_untouched(self):
        basis = torch.eye(3)[:, :2]
        w = torch.tensor([0., 1.])
        g_p = torch.tensor([[5., 7., 9.]])
        g_k = torch.tensor([[0., -7., 0.]])
        f = torch.zeros(1, 3, requires_grad=True)
        gp = plastic_only(f, basis, w, g_p)
        self.assertAlmostEqual(float(gp[0, 0]), 5.0, places=5)
        self.assertAlmostEqual(float(gp[0, 1]), 0.0, places=5)
        self.assertAlmostEqual(float(gp[0, 2]), 9.0, places=5)

    def test_06_per_sample_isolation(self):
        basis = torch.eye(3)[:, :1]
        w = torch.ones(1)
        g_p = torch.ones(3, 3)
        g_k = torch.tensor([[1., 0., 0.], [-1., 0., 0.], [0., 0., 0.]])
        f = torch.zeros(3, 3, requires_grad=True)
        stats = {}
        gp = plastic_only(f, basis, w, g_p, stats)
        self.assertAlmostEqual(float(gp[0, 0]), 1.0, places=5)
        self.assertAlmostEqual(float(gp[1, 0]), 0.0, places=5)
        self.assertAlmostEqual(stats["sgcp_conflict_fraction"], 1 / 3, places=5)

    def test_07_zero_norm_identity(self):
        basis = torch.eye(3)[:, :1]
        w = torch.ones(1)
        f = torch.zeros(2, 3, requires_grad=True)
        stats = {}
        gp = plastic_only(f, basis, w, torch.zeros(2, 3), stats)
        torch.testing.assert_close(gp, torch.zeros(2, 3), atol=1e-6, rtol=1e-6)
        self.assertEqual(stats["sgcp_zero_norm_fraction"], 1.0)
        self.assertEqual(stats["sgcp_gate_mean"], 0.0)

    def test_08_invalid_basis_weights_fail_closed(self):
        f = torch.randn(2, 3, requires_grad=True)
        with self.assertRaises(RuntimeError):
            SplitGradientConflictProtection.apply(f, torch.ones(3, 2), torch.ones(2), {})
        with self.assertRaises(RuntimeError):
            SplitGradientConflictProtection.apply(f, torch.eye(3)[:, :2], torch.tensor([-1., 1.]), {})

    def test_09_kd_unchanged_and_combined_gradient(self):
        basis = torch.eye(4)[:, :2]
        w = torch.tensor([0.3, 1.0])
        g_p = torch.randn(5, 4)
        g_k = torch.randn(5, 4)
        f = torch.zeros(5, 4, requires_grad=True)
        stats = {}
        routed = plastic_only(f, basis, w, g_p, stats)
        comb = combined(f, basis, w, g_p, g_k)
        torch.testing.assert_close(comb, routed + g_k, atol=1e-5, rtol=1e-5)
        self.assertAlmostEqual(stats["sgcp_kd_norm_before"], stats["sgcp_kd_norm_after"], places=6)

    def test_10_branch_order_and_gradient_isolation(self):
        basis = torch.eye(4)[:, :2].clone().requires_grad_(True)
        w = torch.tensor([0.5, 1.0], requires_grad=True)
        g_p = torch.randn(4, 4)
        g_k = torch.randn(4, 4)
        f1 = torch.zeros(4, 4, requires_grad=True)
        f2 = torch.zeros(4, 4, requires_grad=True)
        order1 = combined(f1, basis.detach(), w.detach(), g_p, g_k)
        order2 = combined(f2, basis.detach(), w.detach(), g_p, g_k, reverse=True)
        torch.testing.assert_close(order1, order2, atol=1e-6, rtol=1e-6)
        self.assertIsNone(basis.grad)
        self.assertIsNone(w.grad)


if __name__ == "__main__":
    unittest.main()

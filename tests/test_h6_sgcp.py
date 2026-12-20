"""R371 SGCP math/autograd tests."""
from __future__ import annotations

import unittest
import torch

from approach.apg_geometry import SplitGradientConflictProtection
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids


def run_split(features, basis, weights, plastic_loss_fn, kd_loss_fn):
    stats = {}
    a, b = SplitGradientConflictProtection.apply(features, basis, weights, stats)
    plastic_loss_fn(a).backward(retain_graph=True)
    g_plastic = features.grad.clone()
    features.grad = None
    kd_loss_fn(b).backward()
    g_combined = features.grad.clone()
    return g_plastic, g_combined, stats


class TestSGCP(unittest.TestCase):
    def test_01_candidate_registration(self):
        self.assertIn("QMC-GC-C003-SGCP", candidate_h6_config_ids())
        cfg = candidate_h6_config("QMC-GC-C003-SGCP")
        self.assertTrue(cfg.use_sgcp)
        self.assertTrue(cfg.use_qmc_joint_decision_loss is False if hasattr(cfg, "use_qmc_joint_decision_loss") else True)
        self.assertFalse(cfg.disable_apg_routing)
        self.assertEqual(cfg.spectral_basis_mode, "efm_grad")
        self.assertEqual(cfg.quadrature_state_mode, "qmc_gaussian_closure")

    def test_02_no_conflict_keeps_plastic_gradient(self):
        f = torch.randn(3, 4, requires_grad=True)
        basis = torch.eye(4)[:, :2]
        w = torch.ones(2)
        g = torch.randn_like(f)
        gp, comb, stats = run_split(f, basis, w,
                                    lambda a: (a * g).sum(),
                                    lambda b: (b * g).sum())
        torch.testing.assert_close(gp, g, atol=1e-5, rtol=1e-5)
        self.assertEqual(stats["sgcp_gate_mean"], 0.0)

    def test_03_full_conflict_removes_old_subspace_component(self):
        basis = torch.eye(4)[:, :1]
        w = torch.ones(1)
        g_p = torch.tensor([[1., 2., 3., 4.]])
        g_k = torch.tensor([[-1., 0., 0., 0.]])
        f = torch.zeros(1, 4, requires_grad=True)
        gp, comb, stats = run_split(f, basis, w,
                                    lambda a: (a * g_p).sum(),
                                    lambda b: (b * g_k).sum())
        self.assertAlmostEqual(float(gp[0, 0]), 0.0, places=5)
        torch.testing.assert_close(gp[0, 1:], g_p[0, 1:], atol=1e-5, rtol=1e-5)
        self.assertAlmostEqual(stats["sgcp_gate_mean"], 1.0, places=5)

    def test_04_partial_conflict_is_bounded(self):
        basis = torch.eye(4)[:, :1]
        w = torch.ones(1)
        g_p = torch.tensor([[1., 2., 3., 4.]])
        g_k = torch.tensor([[-0.5, 0., 0., 0.]])
        f = torch.zeros(1, 4, requires_grad=True)
        gp, comb, stats = run_split(f, basis, w,
                                    lambda a: (a * g_p).sum(),
                                    lambda b: (b * g_k).sum())
        self.assertGreater(float(gp[0, 0]), 0.0)
        self.assertLess(float(gp[0, 0]), 1.0)
        self.assertLessEqual(stats["sgcp_plastic_norm_after"], stats["sgcp_plastic_norm_before"] + 1e-5)

    def test_05_soft_weight_zero_direction_untouched(self):
        basis = torch.eye(3)[:, :2]
        w = torch.tensor([0., 1.])
        g_p = torch.tensor([[5., 7., 9.]])
        g_k = torch.tensor([[0., -7., 0.]])
        f = torch.zeros(1, 3, requires_grad=True)
        gp, comb, stats = run_split(f, basis, w,
                                    lambda a: (a * g_p).sum(),
                                    lambda b: (b * g_k).sum())
        self.assertAlmostEqual(float(gp[0, 0]), 5.0, places=5)
        self.assertAlmostEqual(float(gp[0, 1]), 0.0, places=5)
        self.assertAlmostEqual(float(gp[0, 2]), 9.0, places=5)

    def test_06_per_sample_isolation(self):
        basis = torch.eye(3)[:, :1]
        w = torch.ones(1)
        g_p = torch.ones(3, 3)
        g_k = torch.tensor([[1., 0., 0.], [-1., 0., 0.], [0., 0., 0.]])
        f = torch.zeros(3, 3, requires_grad=True)
        gp, comb, stats = run_split(f, basis, w,
                                    lambda a: (a * g_p).sum(),
                                    lambda b: (b * g_k).sum())
        self.assertAlmostEqual(float(gp[0, 0]), 1.0, places=5)
        self.assertAlmostEqual(float(gp[1, 0]), 0.0, places=5)
        self.assertAlmostEqual(stats["sgcp_conflict_fraction"], 1 / 3, places=5)

    def test_07_zero_norm_identity(self):
        basis = torch.eye(3)[:, :1]
        w = torch.ones(1)
        f = torch.zeros(2, 3, requires_grad=True)
        gp, comb, stats = run_split(f, basis, w,
                                    lambda a: a.sum() * 0.0,
                                    lambda b: b.sum() * 0.0)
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
        gp, comb, stats = run_split(f, basis, w,
                                    lambda a: (a * g_p).sum(),
                                    lambda b: (b * g_k).sum())
        # Recompute plastic-only view to get routed g separately.
        f2 = torch.zeros(5, 4, requires_grad=True)
        gp2, gcomb2, _ = run_split(f2, basis, w,
                                   lambda a: (a * g_p).sum(),
                                   lambda b: (b * g_k).sum())
        torch.testing.assert_close(comb, gp2 + g_k, atol=1e-5, rtol=1e-5)
        self.assertAlmostEqual(stats["sgcp_kd_norm_before"], stats["sgcp_kd_norm_after"], places=6)

    def test_10_branch_order_and_gradient_isolation(self):
        basis = torch.eye(4)[:, :2].clone().requires_grad_(True)
        w = torch.tensor([0.5, 1.0], requires_grad=True)
        g_p = torch.randn(4, 4)
        g_k = torch.randn(4, 4)
        f = torch.zeros(4, 4, requires_grad=True)
        a, b = SplitGradientConflictProtection.apply(f, basis.detach(), w.detach(), {})
        (a * g_p).sum().backward(retain_graph=True)
        first = f.grad.clone(); f.grad = None
        (b * g_k).sum().backward()
        order1 = f.grad.clone(); f.grad = None
        (b * g_k).sum().backward(retain_graph=True)
        (a * g_p).sum().backward()
        order2 = f.grad.clone()
        torch.testing.assert_close(order1, order2, atol=1e-6, rtol=1e-6)
        self.assertIsNone(basis.grad)
        self.assertIsNone(w.grad)


if __name__ == "__main__":
    unittest.main()

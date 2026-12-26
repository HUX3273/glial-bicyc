"""C056 CCFG contract tests: closed cycle gradient, fixed-point property, gating."""
import unittest

import torch
import torch.nn as nn

from approach.glia61.config import candidate_h6_config
from approach.h6_c056_ccfg import (
    ccfg_enabled,
    cycle_relative_residual,
    new_space_cycle_loss,
    new_space_cycle_residual,
)


class AffineMap(nn.Module):
    def __init__(self, d, scale=0.15, bias=False):
        super().__init__()
        self.lin = nn.Linear(d, d, bias=bias)
        with torch.no_grad():
            self.lin.weight.copy_(torch.eye(d) + scale * torch.randn(d, d))
            if self.lin.bias is not None:
                self.lin.bias.zero_()

    def forward(self, x):
        return self.lin(x)


class TestC056Ccfg(unittest.TestCase):
    def test_forward_bit_identical_open_vs_closed(self):
        torch.manual_seed(0)
        b, d = 12, 5
        dmod, amod = AffineMap(d), AffineMap(d)
        u_mat, _ = torch.linalg.qr(torch.randn(d, d))
        w = torch.linspace(0.5, 1.5, d)
        z = torch.randn(b, d)
        with torch.no_grad():
            u = z + dmod(z)
        r_open = new_space_cycle_residual(z, u, amod, False)
        r_closed = new_space_cycle_residual(z, u, amod, True)
        self.assertTrue(torch.equal(r_open, r_closed))
        l_open = new_space_cycle_loss(r_open, u_mat, w)
        l_closed = new_space_cycle_loss(r_closed, u_mat, w)
        self.assertTrue(torch.equal(l_open, l_closed))
        manual = ((((amod(u.detach()) - z.detach()) @ u_mat) ** 2) * w).mean()
        self.assertTrue(torch.equal(l_open, manual))

    def test_parent_cycle_zero_backbone_and_inner_grad(self):
        torch.manual_seed(1)
        b, d = 8, 4
        dmod, amod = AffineMap(d), AffineMap(d)
        z = torch.randn(b, d, requires_grad=True)
        u = z + dmod(z)
        u_mat, w = torch.eye(d), torch.ones(d)
        loss = new_space_cycle_loss(new_space_cycle_residual(z, u, amod, False), u_mat, w)
        g_z, g_d, g_a = torch.autograd.grad(
            loss, [z, dmod.lin.weight, amod.lin.weight], allow_unused=True)
        self.assertIsNone(g_z)
        self.assertIsNone(g_d)
        self.assertIsNotNone(g_a)
        self.assertGreater(float(g_a.norm()), 0.0)

    def test_closed_cycle_nonzero_three_way_grads_same_A_grad(self):
        torch.manual_seed(2)
        b, d = 8, 4
        z0 = torch.randn(b, d)
        u_mat, _ = torch.linalg.qr(torch.randn(d, d))
        w = torch.linspace(0.5, 1.5, d)
        torch.manual_seed(3)
        dmod1, amod1 = AffineMap(d), AffineMap(d)
        z1 = z0.clone().requires_grad_(True)
        u1 = z1 + dmod1(z1)
        l_open = new_space_cycle_loss(new_space_cycle_residual(z1, u1, amod1, False), u_mat, w)
        g_a_open = torch.autograd.grad(l_open, amod1.lin.weight)[0]
        torch.manual_seed(3)
        dmod2, amod2 = AffineMap(d), AffineMap(d)
        z2 = z0.clone().requires_grad_(True)
        u2 = z2 + dmod2(z2)
        l_closed = new_space_cycle_loss(new_space_cycle_residual(z2, u2, amod2, True), u_mat, w)
        # production pattern: retain_graph probe first, then the full backward graph
        g_probe = torch.autograd.grad(
            l_closed, z2, retain_graph=True, allow_unused=True)[0]
        self.assertIsNotNone(g_probe)
        self.assertGreater(float(g_probe.norm()), 0.0)
        g_z, g_d, g_a = torch.autograd.grad(
            l_closed, [z2, dmod2.lin.weight, amod2.lin.weight])
        self.assertIsNotNone(g_z)
        self.assertIsNotNone(g_d)
        self.assertGreater(float(g_z.norm()), 0.0)
        self.assertGreater(float(g_d.norm()), 0.0)
        self.assertGreater(float(g_a.norm()), 0.0)
        self.assertTrue(torch.equal(g_a_open, g_a))

    def test_analytic_grad_matches_finite_difference(self):
        torch.manual_seed(4)
        b, d = 4, 3
        dmod = nn.Linear(d, d, bias=False).double()
        amod = nn.Linear(d, d, bias=False).double()
        with torch.no_grad():
            dmod.weight.copy_(torch.eye(d, dtype=torch.float64) + 0.2 * torch.randn(d, d, dtype=torch.float64))
            amod.weight.copy_(torch.eye(d, dtype=torch.float64) + 0.2 * torch.randn(d, d, dtype=torch.float64))
        z = torch.randn(b, d, dtype=torch.float64, requires_grad=True)
        u_mat = torch.eye(d, dtype=torch.float64)
        w = torch.linspace(0.5, 1.5, d, dtype=torch.float64)

        def loss_fn(zv):
            u = zv + dmod(zv)
            r = amod(u) - z.detach()
            return (((r @ u_mat) ** 2) * w).mean()

        loss = loss_fn(z)
        g = torch.autograd.grad(loss, z)[0]
        eps = 1e-6
        g_fd = torch.zeros_like(z)
        for i in range(b):
            for j in range(d):
                zp = z.detach().clone(); zp[i, j] += eps
                zm = z.detach().clone(); zm[i, j] -= eps
                g_fd[i, j] = (loss_fn(zp) - loss_fn(zm)) / (2.0 * eps)
        self.assertLess(float((g - g_fd).detach().abs().max()), 1e-6)

    def test_exact_fixed_point_zero_loss_zero_grad_and_Lnew2old_contrast(self):
        torch.manual_seed(5)
        b, d = 6, 4
        # Build D_g(x) = x @ L^T and A_g(u) = u @ L^{-T} as exact linear inverses:
        # nn.Linear weight W_D = L gives D_g(x)=x @ L^T; W_A = L^{-1} gives A_g(u)=u @ L^{-T}.
        l_mat = torch.eye(d) + 0.2 * torch.randn(d, d)
        dmod = nn.Linear(d, d, bias=False)
        amod = nn.Linear(d, d, bias=False)
        with torch.no_grad():
            dmod.weight.copy_(l_mat)
            amod.weight.copy_(torch.linalg.inv(l_mat))
        z = torch.randn(b, d, requires_grad=True)
        u_mat, w = torch.eye(d), torch.ones(d)
        loss2 = new_space_cycle_loss(
            new_space_cycle_residual(z, dmod(z), amod, True), u_mat, w)
        g_z, g_d, g_a = torch.autograd.grad(
            loss2, [z, dmod.weight, amod.weight])
        self.assertLess(float(loss2.detach().abs()), 1e-8)
        self.assertLess(float(g_z.abs().max()), 1e-6)
        self.assertLess(float(g_d.abs().max()), 1e-6)
        self.assertLess(float(g_a.abs().max()), 1e-6)
        # Contrast: L_new2old is non-zero at the same cycle-consistent z for a different z_old.
        z_old = torch.randn(b, d)
        l_n2o = torch.nn.functional.mse_loss(dmod(z), z_old)
        self.assertGreater(float(l_n2o.detach()), 0.0)
        g_n2o = torch.autograd.grad(l_n2o, z, retain_graph=True)[0]
        self.assertGreater(float(g_n2o.norm()), 0.0)

    def test_gradient_linear_in_residual_scale(self):
        torch.manual_seed(6)
        b, d = 8, 4
        dmod = AffineMap(d)
        amod = AffineMap(d)
        z = torch.randn(b, d)
        u_mat, _ = torch.linalg.qr(torch.randn(d, d))
        w = torch.linspace(0.5, 1.5, d)

        class Shifted(nn.Module):
            def __init__(self, base, offset):
                super().__init__()
                self.base = base
                self.offset = offset

            def forward(self, x):
                return self.base(x) + self.offset

        with torch.no_grad():
            base_res = amod(dmod(z)) - z
        amod2 = Shifted(amod, base_res.detach())
        z1 = z.clone().requires_grad_(True)
        l1 = new_space_cycle_loss(new_space_cycle_residual(z1, dmod(z1), amod, True), u_mat, w)
        g1 = torch.autograd.grad(l1, z1)[0]
        z2 = z.clone().requires_grad_(True)
        l2 = new_space_cycle_loss(new_space_cycle_residual(z2, dmod(z2), amod2, True), u_mat, w)
        g2 = torch.autograd.grad(l2, z2)[0]
        ratio = float(g2.norm() / g1.norm())
        self.assertAlmostEqual(ratio, 2.0, delta=0.05)

    def test_metric_quadratic_form_and_basis_sign_invariance(self):
        torch.manual_seed(7)
        b, d = 10, 5
        r = torch.randn(b, d)
        u_mat, _ = torch.linalg.qr(torch.randn(d, d))
        w = torch.linspace(0.5, 1.5, d)
        val = new_space_cycle_loss(r, u_mat, w)
        manual = (((r @ u_mat) ** 2) * w).mean()
        self.assertTrue(torch.equal(val, manual))
        signs = torch.tensor([1.0, -1.0, 1.0, -1.0, 1.0])
        val_signed = new_space_cycle_loss(r, u_mat * signs.unsqueeze(0), w)
        self.assertAlmostEqual(float(val), float(val_signed), places=6)

    def test_relative_residual_and_gating(self):
        r = torch.ones(4, 3) * 3.0
        z = torch.ones(4, 3) * 4.0
        self.assertAlmostEqual(cycle_relative_residual(r, z), 0.75, places=6)
        ar = candidate_h6_config("H6-AR")
        self.assertTrue(ar.use_cycle_closed_feature_grad)
        self.assertFalse(candidate_h6_config("QMC-GC-C003").use_cycle_closed_feature_grad)
        self.assertFalse(candidate_h6_config("C015").use_cycle_closed_feature_grad)
        self.assertIsNone(candidate_h6_config("legacy"))
        self.assertFalse(ccfg_enabled(None))
        self.assertTrue(ccfg_enabled(ar))
        self.assertFalse(ccfg_enabled(candidate_h6_config("QMC-GC-C003")))


if __name__ == "__main__":
    unittest.main()

"""C055 USIA contract tests: rotation/scale invariance, degenerate safety, gating."""
import math
import unittest

import torch

from approach.glia61.config import candidate_h6_config
from approach.h6_c055_usia import (
    backbone_ac_term,
    unit_sphere_spectral_ac,
    unit_sphere_spectral_stats,
    usia_enabled,
)


def parent_loss_ac_ref(features, beta=1.0):
    cov = torch.cov(features.T)
    chol = torch.linalg.cholesky(cov + 1e-6 * torch.eye(cov.shape[0]))
    ch_diag = torch.diag(chol)
    return -torch.clamp(ch_diag, max=beta).mean(), torch.det(cov)


class TestC055Usia(unittest.TestCase):
    def test_rotation_equivariance_vs_parent(self):
        torch.manual_seed(0)
        d = 16
        x = torch.randn(256, d) @ torch.diag(torch.linspace(0.2, 2.0, d)) + torch.randn(256, d) * 0.05
        q, _ = torch.linalg.qr(torch.randn(d, d))
        l0 = unit_sphere_spectral_ac(x, gain=3.0)
        lq = unit_sphere_spectral_ac(x @ q, gain=3.0)
        self.assertLess(abs(float(l0.detach()) - float(lq.detach())), 1e-5)
        p0, _ = parent_loss_ac_ref(x)
        pq, _ = parent_loss_ac_ref(x @ q)
        self.assertGreater(abs(float(p0.detach()) - float(pq.detach())), 1e-3)

    def test_scale_invariance_value_and_gradient_homogeneity(self):
        torch.manual_seed(1)
        base = torch.randn(128, 16) * 0.4
        x1 = base.clone().requires_grad_(True)
        l1 = unit_sphere_spectral_ac(x1, gain=3.0)
        g1 = torch.autograd.grad(l1, x1)[0]
        c = 3.0
        x2 = (c * base).clone().requires_grad_(True)
        l2 = unit_sphere_spectral_ac(x2, gain=3.0)
        g2 = torch.autograd.grad(l2, x2)[0]
        self.assertLess(abs(float(l1.detach()) - float(l2.detach())), 1e-5)
        self.assertLess(float((c * g2 - g1).abs().max()), 1e-4)
        p1, _ = parent_loss_ac_ref(base)
        p2, _ = parent_loss_ac_ref(c * base)
        self.assertGreater(abs(float(p1) - float(p2)), 1e-2)

    def test_degenerate_inputs_finite(self):
        torch.manual_seed(2)
        zero = torch.zeros(32, 16, requires_grad=True)
        lz = unit_sphere_spectral_ac(zero, gain=3.0)
        gz = torch.autograd.grad(lz, zero)[0]
        self.assertTrue(torch.isfinite(lz))
        self.assertLess(abs(float(lz.detach())), 1e-6)
        self.assertLess(float(gz.abs().max()), 1e-6)

        const = (torch.ones(32, 16) * 2.3).requires_grad_(True)
        lc = unit_sphere_spectral_ac(const, gain=3.0)
        gc = torch.autograd.grad(lc, const)[0]
        self.assertTrue(torch.isfinite(lc))
        self.assertLess(abs(float(lc.detach())), 1e-4)
        self.assertLess(float(gc.abs().max()), 1e-4)

        rank1 = (torch.randn(64, 1) @ torch.randn(1, 16)).requires_grad_(True)
        lr = unit_sphere_spectral_ac(rank1, gain=3.0)
        gr = torch.autograd.grad(lr, rank1)[0]
        self.assertTrue(bool(torch.isfinite(lr)))
        self.assertTrue(bool(torch.isfinite(gr).all()))

        one = (torch.randn(1, 16)).requires_grad_(True)
        lo = unit_sphere_spectral_ac(one, gain=3.0)
        go = torch.autograd.grad(lo, one)[0]
        self.assertEqual(float(lo.detach()), 0.0)
        self.assertEqual(float(go.abs().max()), 0.0)

    def test_isotropic_whitened_cloud_is_stationary(self):
        torch.manual_seed(3)
        b = 33
        d = 16
        xc = torch.randn(b, d)
        xc = xc - xc.mean(dim=0, keepdim=True)
        q, _ = torch.linalg.qr(xc)          # columns orthonormal and zero-mean
        feats = (q * math.sqrt(b - 1)).detach().requires_grad_(True)  # Cov(feats) = I
        gain = 3.0
        loss = unit_sphere_spectral_ac(feats, gain=gain)
        grad = torch.autograd.grad(loss, feats)[0]
        self.assertAlmostEqual(float(loss.detach()), -gain * math.log(2.0), places=4)
        self.assertLess(float(grad.norm()), 1e-4)

    def test_gain_calibration_and_nonzero_above_beta(self):
        torch.manual_seed(4)
        d = 64
        x = torch.randn(5, d).repeat_interleave(50, dim=0) * 1.0 + torch.randn(250, d) * 1.0
        xp = x.clone().requires_grad_(True)
        lp, _ = parent_loss_ac_ref(xp)
        gp = torch.autograd.grad(lp, xp)[0]
        xu = x.clone().requires_grad_(True)
        lu = unit_sphere_spectral_ac(xu, gain=3.0)
        gu = torch.autograd.grad(lu, xu)[0]
        ratio = float(gu.norm() / gp.norm().clamp_min(1e-12))
        self.assertGreater(ratio, 0.4)
        self.assertLess(ratio, 2.5)
        # Above beta: parent loss_ac gradient is exactly zero, USIA remains active.
        xs = (4.0 * x).detach().requires_grad_(True)
        lps, _ = parent_loss_ac_ref(xs)
        gps = torch.autograd.grad(lps, xs)[0]
        self.assertLess(float(gps.norm()), 1e-9)
        xus = (4.0 * x).detach().requires_grad_(True)
        lus = unit_sphere_spectral_ac(xus, gain=3.0)
        g_probe = torch.autograd.grad(lus, xus, retain_graph=True, allow_unused=True)[0]
        self.assertIsNotNone(g_probe)
        self.assertGreater(float(g_probe.norm()), 1e-6)
        # retain_graph probe must not break the subsequent full backward (production pattern).
        (lus + 0.1 * xus.pow(2).mean()).backward()
        self.assertTrue(bool(torch.isfinite(xus.grad).all()))
        self.assertGreater(float(xus.grad.norm()), 0.0)

    def test_backbone_ac_term_flag_off_is_parent_identical(self):
        torch.manual_seed(5)
        f = torch.randn(32, 8)
        ref, _ = parent_loss_ac_ref(f, 1.0)
        cfg_off = candidate_h6_config("QMC-GC-C003")
        ac, used = backbone_ac_term(f, 1.0, cfg_off, True, parent_loss_ac_ref)
        self.assertFalse(used)
        self.assertTrue(torch.equal(ac, ref))
        ac2, used2 = backbone_ac_term(f, 1.0, None, True, parent_loss_ac_ref)
        self.assertFalse(used2)
        self.assertTrue(torch.equal(ac2, ref))
        cfg_on = candidate_h6_config("H6-AR")
        ac3, used3 = backbone_ac_term(f, 1.0, cfg_on, False, parent_loss_ac_ref)
        self.assertFalse(used3)
        self.assertTrue(torch.equal(ac3, ref))

    def test_backbone_ac_term_flag_on_uses_usia(self):
        torch.manual_seed(6)
        f = torch.randn(32, 8)
        cfg_on = candidate_h6_config("H6-AR")
        ac, used = backbone_ac_term(f, 1.0, cfg_on, True, parent_loss_ac_ref)
        self.assertTrue(used)
        self.assertTrue(torch.allclose(ac, unit_sphere_spectral_ac(f, gain=3.0)))

    def test_config_gating_h6_ar_only(self):
        ar = candidate_h6_config("H6-AR")
        self.assertTrue(ar.use_unit_sphere_spectral_ac)
        self.assertEqual(ar.unit_sphere_ac_gain, 3.0)
        self.assertFalse(candidate_h6_config("QMC-GC-C003").use_unit_sphere_spectral_ac)
        self.assertIsNone(candidate_h6_config("legacy"))
        self.assertFalse(usia_enabled(None, True))
        self.assertFalse(usia_enabled(ar, False))
        self.assertTrue(usia_enabled(ar, True))

    def test_stats_and_validation(self):
        torch.manual_seed(7)
        x = torch.randn(64, 16)
        st = unit_sphere_spectral_stats(x)
        self.assertGreater(st["rms_scale"], 0.0)
        self.assertGreater(st["trace_s"], 0.0)
        self.assertLessEqual(st["trace_s"], 16.0 + 1e-4)
        self.assertLessEqual(st["trace_s_over_d"], 1.0 + 1e-4)
        self.assertGreaterEqual(st["eig_min"], -1e-5)
        self.assertGreater(st["eig_max"], 0.0)
        self.assertTrue(math.isfinite(st["eig_cv"]))
        with self.assertRaises(ValueError):
            unit_sphere_spectral_ac(torch.randn(16))
        with self.assertRaises(FloatingPointError):
            unit_sphere_spectral_ac(torch.tensor([[float("nan"), 1.0], [1.0, 2.0]]))


if __name__ == "__main__":
    unittest.main()

"""R351 Stage 0 tests: differentiable covariance path, margin math, inertness core."""
import os
import sys
import unittest

import torch

from approach import h6_margin as M


class TestR351Margin(unittest.TestCase):

    def test_diff_shrink_norm_value_parity(self):
        torch.manual_seed(0)
        covs = torch.randn(5, 6, 6)
        covs = covs @ covs.transpose(1, 2) + 0.5 * torch.eye(6)
        # official-style scalar loop reference (no grad)
        def off_shrink(c, a1=1.0, a2=0.0):
            d = torch.mean(torch.diagonal(c))
            I = torch.eye(c.shape[0])
            mask = I == 0.0
            off = torch.mean(c[mask]) if mask.any() else torch.tensor(0.0)
            return c + a1 * d * I + a2 * off * (1 - I) + 1e-8 * I
        got = M.diff_shrink_cov(covs, alpha1=3.0)
        for i in range(5):
            want = off_shrink(covs[i], 3.0)
            self.assertTrue(torch.allclose(got[i], want, atol=1e-6), (i, (got[i]-want).abs().max()))
        # diag-only + norm parity
        gd = M.diff_norm_cov(got)
        for i in range(5):
            std = torch.sqrt(torch.diagonal(got[i]) + 1e-12)
            want = got[i] / (std.unsqueeze(1) @ std.unsqueeze(0) + 1e-12)
            self.assertTrue(torch.allclose(gd[i], want, atol=1e-6))

    def test_diff_precision_gradient_flows(self):
        torch.manual_seed(1)
        raw = torch.randn(4, 8, 8, requires_grad=True)
        cov = raw @ raw.transpose(1, 2) + torch.eye(8)
        prec, proc = M.diff_precision(cov.unsqueeze(0).repeat(4, 1, 1), 0.0, True, False)
        loss = prec.diagonal(dim1=1, dim2=2).sum()
        g = torch.autograd.grad(loss, [raw])[0]
        self.assertIsNotNone(g)
        self.assertTrue(torch.isfinite(g).all())
        self.assertGreater(float(g.abs().sum()), 0.0)

    def test_arm_validation(self):
        old = os.environ.get(M.ENV_ARM)
        try:
            os.environ[M.ENV_ARM] = "off"
            self.assertFalse(M.enabled())
            os.environ[M.ENV_ARM] = "M1"
            self.assertTrue(M.enabled())
            self.assertEqual(M.arm(), "M1")
            os.environ[M.ENV_ARM] = "M3"
            with self.assertRaises(RuntimeError):
                M.arm()
        finally:
            if old is None:
                os.environ.pop(M.ENV_ARM, None)
            else:
                os.environ[M.ENV_ARM] = old

    def test_centered_profile_scale_invariant(self):
        torch.manual_seed(2)
        s = torch.randn(20, 6)
        q1 = M.centered_profile(s)
        q2 = M.centered_profile(s * 9.0)
        self.assertTrue(torch.allclose(q1, q2, atol=1e-5))

    def test_make_nodes_deterministic(self):
        torch.manual_seed(0)
        means = torch.randn(3, 4)
        covs = torch.eye(4).unsqueeze(0).repeat(3, 1, 1)
        n1, z1, _ = M.make_nodes(means, covs, 16, 7, 4, "fit", torch.device("cpu"))
        n2, z2, _ = M.make_nodes(means, covs, 16, 7, 4, "fit", torch.device("cpu"))
        self.assertTrue(torch.equal(n1, n2))
        self.assertTrue(torch.equal(z1, z2))
        n3, z3, _ = M.make_nodes(means, covs, 16, 7, 4, "query", torch.device("cpu"))
        self.assertFalse(torch.equal(z1, z3))  # disjoint streams


if __name__ == "__main__":
    unittest.main(verbosity=2)

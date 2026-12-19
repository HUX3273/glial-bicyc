"""R354 Stage 0: RAPG geometry parity with official Appr.eval distance + input gradients."""
import os
import unittest

import torch
import torch.nn as nn
import torch.nn.functional as F

from approach import h6_support_probes as ASP


def _official_dist(features, means, covs_inverted, is_normalization=True):
    """Exact copy of the official Appr.eval() distance formula."""
    if is_normalization:
        diff = (F.normalize(features.unsqueeze(1), p=2, dim=-1)
                - F.normalize(means.unsqueeze(0), p=2, dim=-1))
    else:
        diff = features.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ covs_inverted.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    return res.squeeze(2).squeeze(2)


def _rand_prec(C, S, seed=0):
    g = torch.Generator().manual_seed(seed)
    A = torch.randn(C, S, S, generator=g)
    P = A @ A.transpose(1, 2) + 0.5 * torch.eye(S)
    return P


class TestR354RAPGGeometry(unittest.TestCase):

    def test_distance_parity_batch_normalized(self):
        torch.manual_seed(0)
        N, C, S = 37, 5, 16
        z = torch.randn(N, S)
        mu = torch.randn(C, S)
        prec = _rand_prec(C, S, 1)
        ref = _official_dist(z, mu, prec, True)
        got = ASP._maha_dist2_batch(z, mu, prec, True)
        self.assertEqual(got.shape, ref.shape)
        self.assertTrue(torch.allclose(got, ref, atol=1e-5, rtol=1e-4),
                        (got - ref).abs().max().item())

    def test_distance_parity_loop_normalized(self):
        torch.manual_seed(0)
        N, C, S = 37, 5, 16
        z = torch.randn(N, S)
        mu = torch.randn(C, S)
        prec = _rand_prec(C, S, 2)
        ref = _official_dist(z, mu, prec, True)
        got = ASP._maha_dist2(z, mu, prec, True)
        self.assertTrue(torch.allclose(got, ref, atol=1e-5, rtol=1e-4),
                        (got - ref).abs().max().item())

    def test_distance_parity_raw(self):
        torch.manual_seed(0)
        N, C, S = 21, 4, 12
        z = torch.randn(N, S)
        mu = torch.randn(C, S)
        prec = _rand_prec(C, S, 3)
        ref = _official_dist(z, mu, prec, False)
        got = ASP._maha_dist2_batch(z, mu, prec, False)
        self.assertTrue(torch.allclose(got, ref, atol=1e-5, rtol=1e-4))

    def test_ncm_predict_maha_matches_argmin(self):
        torch.manual_seed(0)
        C, S = 4, 10
        u = torch.randn(9, S)
        mu = torch.randn(C, S)
        prec = _rand_prec(C, S, 4)
        ref = _official_dist(u, mu, prec, True).argmin(dim=1)
        got = ASP._ncm_predict_maha(u, mu, prec, True)
        self.assertEqual(got.tolist(), ref.tolist())

    def test_targeted_steps_maha_gradient_finite_nonzero(self):
        torch.manual_seed(0)
        S = 6
        enc = nn.Sequential(nn.Flatten(), nn.Linear(3 * 32 * 32, S))
        enc.eval()
        for p in enc.parameters():
            p.requires_grad_(False)
        x = torch.rand(4, 3, 32, 32)
        mu_c = torch.randn(1, S)
        P_c = _rand_prec(1, S, 5)[0]
        x3 = ASP._targeted_steps_maha(x, mu_c, P_c, enc, torch.device("cpu"),
                                      steps=3, is_normalization=True)
        self.assertEqual(x3.shape, x.shape)
        self.assertTrue(torch.isfinite(x3).all())
        self.assertGreaterEqual(float(x3.min()), 0.0)
        self.assertLessEqual(float(x3.max()), 1.0)
        self.assertFalse(torch.allclose(x, x3))
        for p in enc.parameters():
            self.assertIsNone(p.grad)
        # explicit input-gradient check at the initial point
        xg = x.clone().detach().requires_grad_(True)
        feat = enc(ASP._normalize(xg, torch.device("cpu")))
        nf = F.normalize(feat, p=2, dim=-1)
        nmu = F.normalize(mu_c, p=2, dim=-1)
        diff = nf - nmu
        loss = 0.5 * ((diff @ P_c) * diff).sum(dim=1)
        g = torch.autograd.grad(loss.sum(), xg)[0]
        self.assertTrue(torch.isfinite(g).all())
        self.assertTrue((g.flatten(1).norm(dim=1) > 0).all())

    def test_geometry_env_default_euclidean(self):
        old = os.environ.pop(ASP.ENV_GEOM, None)
        try:
            self.assertEqual(ASP.geometry(), ASP.GEOM_EUCLIDEAN)
            os.environ[ASP.ENV_GEOM] = "mahalanobis"
            self.assertEqual(ASP.geometry(), ASP.GEOM_MAHALANOBIS)
            os.environ[ASP.ENV_GEOM] = "bogus"
            with self.assertRaises(RuntimeError):
                ASP.geometry()
        finally:
            if old is None:
                os.environ.pop(ASP.ENV_GEOM, None)
            else:
                os.environ[ASP.ENV_GEOM] = old


if __name__ == "__main__":
    unittest.main(verbosity=2)

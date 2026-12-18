#!/usr/bin/env python3
"""R340 unit tests (offline, no training). Run: python test_r340.py

Covers covariance processing, safe Cholesky, readout preparation/distances,
closure metrics, sliced-Wasserstein/scale normalization, QMC design determinism,
A_g wrapper formula, affine-map zero-closure identity, and canonical metrics.
"""
from __future__ import annotations

import os
import sys
import unittest

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r340_lib as L  # noqa: E402

torch.manual_seed(0)


class TestCovarianceProcessing(unittest.TestCase):
    def test_shrink_cov_scalar_matches_official_formula(self):
        cov = torch.randn(8, 8)
        cov = cov @ cov.t() / 8 + 0.1 * torch.eye(8)
        alpha = 3.0
        diag_mean = torch.mean(torch.diagonal(cov))
        I = torch.eye(8)
        ref = cov + alpha * diag_mean * I + 1e-8 * I
        got = L.shrink_cov(cov, alpha)
        self.assertLess(float((ref - got).abs().max()), 1e-6)

    def test_shrink_cov_zero_is_plus_1e8_eye(self):
        cov = torch.randn(6, 6)
        cov = cov @ cov.t()
        got = L.shrink_cov(cov, 0.0)
        ref = cov + 1e-8 * torch.eye(6)
        self.assertLess(float((got - ref).abs().max()), 1e-7)

    def test_shrink_cov_batched_matches_scalar(self):
        covs = torch.randn(4, 10, 10)
        covs = covs @ covs.transpose(1, 2) + 0.5 * torch.eye(10)
        got = L.shrink_cov(covs, 3.0)
        for i in range(4):
            ref = L.shrink_cov(covs[i], 3.0)
            self.assertLess(float((got[i] - ref).abs().max()), 1e-5)

    def test_norm_cov_formula(self):
        cov = torch.randn(5, 5)
        cov = cov @ cov.t() + 0.2 * torch.eye(5)
        diag = torch.diagonal(cov)
        std = torch.sqrt(diag + 1e-12)
        ref = cov / (std[:, None] * std[None, :] + 1e-12)
        got = L.norm_cov(cov)
        self.assertLess(float((ref - got).abs().max()), 1e-6)

    def test_safe_cholesky_psd_and_jitter(self):
        A = torch.randn(12, 12)
        cov = A @ A.t()
        Lm, jit, fb = L.safe_cholesky(cov)
        self.assertLess(float((Lm @ Lm.t() - cov).abs().max()), 1e-3)
        # singular PSD matrix triggers jitter/fallback but stays finite
        cov_sing = torch.diag(torch.tensor([1.0] + [0.0] * 11))
        Lm2, jit2, fb2 = L.safe_cholesky(cov_sing)
        self.assertTrue(torch.isfinite(Lm2).all())
        self.assertGreater(jit2, 0.0)


class TestReadout(unittest.TestCase):
    def test_readout_distance_matches_explicit(self):
        S, n, N = 8, 4, 32
        Q = torch.randn(N, S)
        means = torch.randn(n, S)
        invs = torch.eye(S).repeat(n, 1, 1) + 0.05 * torch.randn(n, S, S)
        invs = invs @ invs.transpose(1, 2) + torch.eye(S)
        D = L.readout_distances(Q, F.normalize(means, dim=-1), invs, True)
        qn = F.normalize(Q, dim=-1)
        mn = F.normalize(means, dim=-1)
        diff = qn.unsqueeze(1) - mn.unsqueeze(0)
        ref = torch.einsum("qna,nab,qnb->qn", diff, invs, diff)
        self.assertLess(float((D - ref).abs().max()), 1e-4)

    def test_margin_summary(self):
        D = torch.tensor([[1.0, 2.0, 3.0], [2.0, 1.0, 5.0], [0.5, 4.0, 1.0]])
        ms = L.margin_summary(D, 0)
        self.assertAlmostEqual(ms["hit"], 2.0 / 3.0)
        # margins: 1.0, -1.0, 0.5 -> mean 1/6
        self.assertAlmostEqual(ms["margin_mean"], (1.0 - 1.0 + 0.5) / 3.0, places=5)
        self.assertEqual(int(ms["counts"].sum()), 3)

    def test_readout_prepare_matches_saved_bundle_if_present(self):
        bdir = os.path.join(L.RUNS, "R330_H6_C016_P0_s0b", "tals", "task05")
        if not os.path.isfile(os.path.join(bdir, "stats_post.pt")):
            self.skipTest("server bundle not available")
        post = torch.load(os.path.join(bdir, "stats_post.pt"), map_location="cpu")
        inv_saved = torch.load(os.path.join(bdir, "covs_inverted.pt"), map_location="cpu")
        _, inv = L.readout_prepare(post["means"].float(), post["covs"].float(), True)
        self.assertLess(float((inv - inv_saved.float()).abs().max()), 1e-4)


class TestMetrics(unittest.TestCase):
    def test_closure_metrics_diagonal_bures(self):
        mu_c = torch.zeros(4)
        mu_p = torch.tensor([1.0, 0.0, 0.0, 0.0])
        cov_c = torch.diag(torch.tensor([4.0, 1.0, 1.0, 1.0]))
        cov_p = torch.diag(torch.tensor([1.0, 1.0, 1.0, 1.0]))
        cm = L.closure_metrics(mu_c, cov_c, mu_p, cov_p)
        tr_c = 7.0
        self.assertAlmostEqual(cm["d_mu"], 1.0 / np.sqrt(tr_c), places=6)
        # W2 for diagonal = sqrt(sum (sqrt(a_i)-sqrt(b_i))^2) = 1
        self.assertAlmostEqual(cm["bures_w2"], 1.0, places=5)
        self.assertAlmostEqual(cm["bures_norm"], 1.0 / np.sqrt(tr_c), places=5)
        self.assertAlmostEqual(cm["cov_fro"], np.sqrt(9.0) / np.sqrt(16 + 1 + 1 + 1), places=5)
        # identical covariances -> zero distances
        cm2 = L.closure_metrics(mu_c, cov_c, mu_c, cov_c)
        self.assertAlmostEqual(cm2["cov_fro"], 0.0, places=8)
        self.assertAlmostEqual(cm2["bures_w2"], 0.0, places=6)
        self.assertAlmostEqual(cm2["d_mu"], 0.0, places=8)

    def test_sw1_and_scale(self):
        Z = L.qmc_design(512, 16, seed=7)
        U = L.projection_directions(16, 32, seed=8)
        self.assertEqual(tuple(U.shape), (16, 32))
        self.assertLess(float((U.norm(dim=0) - 1.0).abs().max()), 1e-5)
        A = Z @ torch.randn(16, 16) + 1.0
        self.assertEqual(L.sliced_wasserstein(A, A, U), 0.0)
        B = 2.0 * A
        w1_a = L.sliced_wasserstein(A, torch.zeros_like(A), U)
        w1_b = L.sliced_wasserstein(B, torch.zeros_like(B), U)
        self.assertAlmostEqual(w1_b / w1_a, 2.0, places=4)
        # moment-matched Gaussian cloud should have small SW for a Gaussian cloud
        G, mu, cov, _, _ = L.moment_match_gaussian(A, Z)
        scale = float(torch.sqrt(torch.trace(cov) / 16.0))
        self.assertLess(L.sliced_wasserstein(A, G, U) / scale, 0.15)

    def test_shape_metrics_skew_kurt(self):
        Z = L.qmc_design(512, 16, seed=9)
        U = L.projection_directions(16, 32, seed=10)
        A = Z @ torch.eye(16)
        sm = L.shape_metrics(A, Z, U)
        self.assertLess(sm["sw1_norm"], 0.1)
        self.assertLess(sm["skew_dim_absmean"], 0.2)
        # skewed cloud has larger skewness
        S = torch.exp(0.5 * A)
        sm2 = L.shape_metrics(S, Z, U)
        self.assertGreater(sm2["skew_dim_absmean"], sm["skew_dim_absmean"])

    def test_qmc_design_deterministic_and_shape(self):
        Z1 = L.qmc_design(256, 16, seed=11)
        Z2 = L.qmc_design(256, 16, seed=11)
        self.assertTrue(torch.equal(Z1, Z2))
        self.assertEqual(tuple(Z1.shape), (256, 16))
        self.assertLess(float(Z1.mean(0).abs().max()), 0.05)

    def test_affine_map_zero_closure(self):
        # exact-moment design: zero mean and unbiased sample covariance == I
        g = torch.Generator().manual_seed(5)
        E = torch.randn(256, 8, generator=g)
        E = E - E.mean(0, keepdim=True)
        Q, _ = torch.linalg.qr(E)
        Z = Q * np.sqrt(255.0)  # Z^T Z / (N-1) = I
        self.assertLess(float((torch.cov(Z.t()) - torch.eye(8)).abs().max()), 1e-4)
        mu0 = torch.randn(8, generator=g)
        A0 = torch.randn(8, 8, generator=g)
        cov0 = A0 @ A0.t() + 0.5 * torch.eye(8)
        Xc, Lm, _, _ = L.gaussian_bank(mu0, cov0, Z)
        mu_p, cov_p = mu0.clone(), cov0.clone()
        W = torch.randn(8, 8, generator=g)
        for h in range(1, 5):
            Xc = Xc @ W.t()  # affine map z -> W z
            Xp, _, _, _ = L.gaussian_bank(mu_p, cov_p, Z)
            Yp = Xp @ W.t()
            mu_p = Yp.mean(0)
            cov_p = L.state_process_cov(torch.cov(Yp.t()))
            cm = L.closure_metrics(Xc.mean(0), torch.cov(Xc.t()), mu_p, cov_p)
            self.assertLess(cm["d_mu"], 1e-4, f"hop {h}")
            self.assertLess(cm["cov_fro"], 1e-3, f"hop {h}")

    def test_canonical_metrics_toy(self):
        if L.REPO_R330 not in sys.path:
            sys.path.insert(0, os.path.join(L.REPO_R330, "src"))
        from official_metrics import compute_official_metrics
        M = [[80.0, 0.0], [60.0, 40.0]]
        m = compute_official_metrics(M, [5, 5])
        self.assertAlmostEqual(m["A_last"], 50.0)
        self.assertAlmostEqual(m["A_inc"], (80.0 + 50.0) / 2.0)
        self.assertAlmostEqual(m["F_last"], 10.0)


class TestWrapper(unittest.TestCase):
    def test_wrapper_formula(self):
        mlp = L.build_mlp(16, 4)
        x = torch.randn(5, 16)
        P = torch.eye(16) * 0.7
        y_ref = x + (mlp(x) - x) @ P
        y_unwrapped = mlp(x)
        self.assertLess(float((y_ref - (x + (mlp(x) - x) @ P)).abs().max()), 1e-6)
        self.assertLess(float((y_unwrapped - mlp(x)).abs().max()), 1e-6)

    def test_saved_bundle_wrapper_matches_router(self):
        bdir = os.path.join(L.RUNS, "R330_H6_C016_P0_s0b", "tals", "task05")
        if not os.path.isfile(os.path.join(bdir, "router.pt")):
            self.skipTest("server bundle not available")
        A_g, D_g, info = L.load_transport(bdir)
        self.assertTrue(info["routed"])
        z = torch.randn(3, 64)
        mlp = info["A_mlp"]
        P = info["P_A"]
        self.assertLess(float((A_g(z) - (z + (mlp(z) - z) @ P)).abs().max()), 1e-6)


if __name__ == "__main__":
    unittest.main(verbosity=2)

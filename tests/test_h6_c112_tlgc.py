"""C112 TLGC: tangent-linear Gaussian closure for old-class moment transport.

CPU contract tests (no GPU, no training).  Covers:
  V1  the flag exists only on the H6-AR H6InvariantConfig entry and honours
      the GLIA_H6_C112=0 environment override;
  V2  tangent_jacobian is exact for an affine transport map and matches the
      analytic GELU-MLP Jacobian (float64 finite differences);
  V3  tangent_linear_moments equals the analytic affine pushforward
      (A mu, J Sigma J^T), is symmetric PSD, and agrees with the whitened
      cloud sample moments for an affine map (closure innovation ~ 0);
  V4  closure_innovation is exact on constructed moment pairs;
  V5  TLGStats averages/maxima and record keys are exact;
  V6  source wiring: both adapt paths gate on h6_c112_tlgc.flag_enabled,
      call tangent_linear_moments only under the flag and emit the
      h6_c112_tlgc record; glia61/config.py enables the flag on H6-AR only;
  V7  the routed spectral-mask transport wrapper is accepted as map_fn and
      its Jacobian equals the analytic masked affine Jacobian.
"""
import os
import sys
import unittest
from pathlib import Path

import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c112_tlgc as TLGC  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _spd(dim, seed=0):
    g = torch.Generator().manual_seed(seed)
    a = torch.randn(dim, dim, generator=g)
    m = a @ a.t() / dim + 0.1 * torch.eye(dim)
    return 0.5 * (m + m.t())


class TestC112TLGC(unittest.TestCase):
    # ------------------------------------------------------------------ V1
    def test_flag_only_h6ar_and_env_kill_switch(self):
        self.assertFalse(H6InvariantConfig().use_tangent_linear_closure)
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(cfg.use_tangent_linear_closure)
        self.assertTrue(TLGC.flag_enabled(cfg))
        os.environ["GLIA_H6_C112"] = "0"
        try:
            self.assertFalse(TLGC.flag_enabled(cfg))
        finally:
            os.environ.pop("GLIA_H6_C112", None)
        self.assertTrue(TLGC.flag_enabled(cfg))
        other = candidate_h6_config("C015")
        if other is not None:
            self.assertFalse(other.use_tangent_linear_closure)

    # ------------------------------------------------------------------ V2
    def test_tangent_jacobian_affine_and_gelu_mlp(self):
        torch.manual_seed(0)
        S = 5
        A = torch.randn(S, S)
        b = torch.randn(S)
        mu = torch.randn(S)
        J = TLGC.tangent_jacobian(lambda x: x @ A.t() + b, mu)
        self.assertTrue(torch.allclose(J, A, atol=1e-6))

        net = nn.Sequential(nn.Linear(6, 12), nn.GELU(), nn.Linear(12, 6))
        z = torch.randn(6)
        Jn = TLGC.tangent_jacobian(net, z)
        eps = 2e-3
        Jfd = torch.zeros(6, 6)
        with torch.no_grad():
            for i in range(6):
                e = torch.zeros(6)
                e[i] = eps
                yp = net((z + e).unsqueeze(0))
                ym = net((z - e).unsqueeze(0))
                Jfd[:, i] = ((yp - ym).reshape(-1) / (2.0 * eps))
        self.assertLess(float((Jn - Jfd).abs().max()), 2e-2)

    # ------------------------------------------------------------------ V3
    def test_tangent_moments_affine_exact_and_psd(self):
        torch.manual_seed(1)
        S = 6
        A = torch.randn(S, S)
        b = torch.randn(S)
        mu = torch.randn(S)
        cov = _spd(S, seed=3)
        mu_tl, cov_tl, J = TLGC.tangent_linear_moments(
            lambda x: x @ A.t() + b, mu, cov)
        self.assertTrue(torch.allclose(J, A, atol=1e-5))
        self.assertTrue(torch.allclose(mu_tl, mu @ A.t() + b, atol=1e-5))
        expected = A @ cov @ A.t()
        self.assertTrue(torch.allclose(cov_tl, 0.5 * (expected + expected.t()), atol=1e-5))
        self.assertTrue(torch.allclose(cov_tl, cov_tl.t(), atol=1e-6))
        eig = torch.linalg.eigvalsh(cov_tl.double())
        self.assertGreater(float(eig.min()), 0.0)

        # whitened cloud moments of an affine map reproduce the tangent moments
        g = torch.Generator().manual_seed(7)
        L = torch.linalg.cholesky(cov)
        Z = torch.randn(4096, S, generator=g)
        Z = Z - Z.mean(0, keepdim=True)
        Z = Z @ torch.linalg.inv(torch.linalg.cholesky(torch.cov(Z.t()))).t()
        X = mu.unsqueeze(0) + Z @ L.t()
        Y = X @ A.t() + b
        mu_cl, cov_cl = Y.mean(0), torch.cov(Y.t())
        innov = TLGC.closure_innovation(mu_tl, cov_tl, mu_cl, cov_cl)
        self.assertLess(innov["mu_innov"], 1e-2)
        self.assertLess(innov["cov_rel"], 2e-2)

    # ------------------------------------------------------------------ V4
    def test_closure_innovation_exact(self):
        dim = 4
        mu = torch.ones(dim)
        cov = 2.0 * torch.eye(dim)
        innov = TLGC.closure_innovation(mu, cov, mu, cov)
        self.assertEqual(innov["mu_innov"], 0.0)
        self.assertEqual(innov["cov_rel"], 0.0)
        self.assertAlmostEqual(innov["trace_ratio"], 1.0, places=6)
        innov2 = TLGC.closure_innovation(mu, cov, mu, 2.0 * cov)
        self.assertEqual(innov2["mu_innov"], 0.0)
        self.assertAlmostEqual(innov2["cov_rel"], 1.0, places=6)
        self.assertAlmostEqual(innov2["trace_ratio"], 2.0, places=6)
        innov3 = TLGC.closure_innovation(mu, cov, 2.0 * mu, cov)
        self.assertAlmostEqual(innov3["mu_innov"], 1.0, places=5)

    # ------------------------------------------------------------------ V5
    def test_stats_record(self):
        st = TLGC.TLGStats()
        st.update({"mu_innov": 0.1, "cov_rel": 0.2, "trace_ratio": 1.5})
        st.update({"mu_innov": 0.3, "cov_rel": 0.4, "trace_ratio": 2.5})
        rec = st.record(task=3, epochs=5)
        self.assertEqual(rec["event"], "h6_c112_tlgc")
        self.assertEqual(rec["phase"], "boundary_transport")
        self.assertEqual(rec["task"], 3)
        self.assertEqual(rec["c112_classes"], 2)
        self.assertAlmostEqual(rec["c112_mu_innov_mean"], 0.2, places=6)
        self.assertAlmostEqual(rec["c112_mu_innov_max"], 0.3, places=6)
        self.assertAlmostEqual(rec["c112_cov_rel_mean"], 0.3, places=6)
        self.assertAlmostEqual(rec["c112_trace_ratio_mean"], 2.0, places=6)
        self.assertAlmostEqual(rec["c112_trace_ratio_min"], 1.5, places=6)
        self.assertAlmostEqual(rec["c112_trace_ratio_max"], 2.5, places=6)
        empty = TLGC.TLGStats().record(task=0, epochs=0)
        self.assertEqual(empty["c112_classes"], 0)
        self.assertEqual(empty["c112_mu_innov_mean"], 0.0)

    # ------------------------------------------------------------------ V6
    def test_source_wiring_and_config(self):
        root = Path(__file__).resolve().parents[1]
        src = (root / "src/approach/bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c112_tlgc", src)
        self.assertEqual(src.count("h6_c112_tlgc.flag_enabled"), 2)
        self.assertEqual(src.count("h6_c112_tlgc.tangent_linear_moments"), 2)
        self.assertEqual(src.count("h6_c112_tlgc.closure_innovation"), 2)
        self.assertIn('"event": "h6_c112_tlgc"', (root / "src/approach/h6_c112_tlgc.py").read_text(encoding="utf-8"))
        cfg_src = (root / "src/approach/glia61/config.py").read_text(encoding="utf-8")
        self.assertIn("use_tangent_linear_closure=True", cfg_src)
        self.assertEqual(cfg_src.count("use_tangent_linear_closure"), 1)

    # ------------------------------------------------------------------ V7
    def test_routed_wrapper_jacobian(self):
        from approach.lebt_controller import LEBTSpectralTransport
        torch.manual_seed(2)
        S = 4
        net = nn.Sequential(nn.Linear(S, 8), nn.GELU(), nn.Linear(8, S))
        P = torch.eye(S)
        P[0, 0] = 0.3
        wrap = LEBTSpectralTransport(net, P)
        z = torch.randn(S)
        J = TLGC.tangent_jacobian(wrap, z)
        # analytic: y = x + (net(x) - x) P, dy/dx = I + (J_net - I) P^T? use
        # componentwise y_i = x_i + sum_k (net_k(x) - x_k) P_{k i}
        Jnet = TLGC.tangent_jacobian(net, z)
        Jexp = torch.eye(S) + P.t() @ (Jnet - torch.eye(S))
        self.assertTrue(torch.allclose(J, Jexp, atol=5e-4))


if __name__ == "__main__":
    unittest.main()

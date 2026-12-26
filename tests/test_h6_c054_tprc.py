"""C054 TPRC: tangent-projected readout covariance (CPU contract tests).

The canonical readout compares L2-normalised features with L2-normalised
prototypes, so its quadratic form only evaluates the tangent block of the
precision matrix.  For the raw-feature covariance that block is the Schur
complement (conditional on the discarded radial coordinate); the tangent
projection Pi Sigma Pi yields the marginal tangent precision and is exactly
invariant to radial covariance inflation.  These tests cover the projection,
the Schur identity (un-normalised metric), radial-inflation invariance (full
normalised pipeline), the fail-open guards, the readout rebuild and the
H6-AR-only enablement.
"""
import sys
import unittest
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_c054_tprc import (  # noqa: E402
    tangent_project_covariance,
    tprc_enabled,
)
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _parent_precision(cov, alpha=3.0, normalize=True):
    """Exact copy of the parent readout construction (train_loop)."""
    c = 0.5 * (cov + cov.T)
    eye = torch.eye(c.shape[0], dtype=c.dtype)
    c = c + alpha * torch.mean(torch.diagonal(c)) * eye + 1e-8 * eye
    if normalize:
        diag = torch.diagonal(c)
        std = torch.sqrt(diag + 1e-12)
        c = c / (std.unsqueeze(1) * std.unsqueeze(0) + 1e-12)
    return torch.linalg.inv(c)


def _spd(dim, seed=0):
    g = torch.Generator().manual_seed(seed)
    a = torch.randn(dim, dim, generator=g)
    return a @ a.T / dim + 0.5 * torch.eye(dim)


class TestC054TPRC(unittest.TestCase):
    def test_projection_kills_radial_direction_and_preserves_tangent_form(self):
        torch.manual_seed(0)
        dim = 8
        mu = torch.randn(dim)
        mu[0] += 3.0
        cov = _spd(dim, seed=1)
        c_t, meta = tangent_project_covariance(mu, cov)
        u = mu / mu.norm()
        self.assertFalse(meta["fallback"])
        self.assertTrue(bool(torch.allclose(c_t, c_t.T, atol=1e-7)))
        self.assertLess(float((c_t @ u).abs().max()), 1e-6)
        # tangent quadratic form is unchanged by the projection
        d = torch.randn(dim)
        d = d - (d @ u) * u
        self.assertAlmostEqual(float(d @ c_t @ d), float(d @ cov @ d), places=5)
        # trace decomposition: trace(c_t) = trace(cov) - u^T cov u
        tr = float(torch.diagonal(cov).sum())
        rad = float(u @ cov @ u)
        self.assertAlmostEqual(meta["radial_fraction"], rad / tr, places=6)
        self.assertAlmostEqual(meta["trace_ratio"], 1.0 - rad / tr, places=6)
        self.assertAlmostEqual(float(torch.diagonal(c_t).sum()), tr - rad, places=4)

    def test_un_normalised_schur_complement_identity(self):
        torch.manual_seed(1)
        dim = 10
        mu = torch.randn(dim)
        mu[0] += 2.5
        cov = _spd(dim, seed=2)
        c_t, meta = tangent_project_covariance(mu, cov)
        self.assertFalse(meta["fallback"])
        u = mu / mu.norm()
        t = torch.eye(dim) - torch.outer(u, u)
        evals, evecs = torch.linalg.eigh(t)
        T = evecs[:, evals > 0.5]  # orthonormal tangent basis (dim x dim-1)
        eye = torch.eye(dim)
        alpha = 3.0
        # parent raw metric (normalize=False): Sigma + alpha*mean_diag*I
        c_raw = 0.5 * (cov + cov.T)
        P_raw = torch.linalg.inv(c_raw + alpha * torch.mean(torch.diagonal(c_raw)) * eye
                                 + 1e-8 * eye)
        P_raw_tt = T.T @ P_raw @ T
        R_tt = T.T @ c_raw @ T
        R_tr = T.T @ c_raw @ u
        R_rr = float(u @ c_raw @ u) + alpha * float(torch.mean(torch.diagonal(c_raw)))
        P_schur = torch.linalg.inv(R_tt + alpha * float(torch.mean(torch.diagonal(c_raw)))
                                   * torch.eye(dim - 1) - torch.outer(R_tr, R_tr) / R_rr)
        self.assertTrue(bool(torch.allclose(P_raw_tt, P_schur, atol=1e-4, rtol=1e-4)))
        # tangent-projected raw metric: block diagonal -> marginal tangent precision
        P_tan = _parent_precision(c_t, alpha=alpha, normalize=False)
        P_tan_tt = T.T @ P_tan @ T
        mu_t = float(torch.mean(torch.diagonal(c_t)))
        self.assertTrue(bool(torch.allclose(
            P_tan_tt, torch.linalg.inv(R_tt + alpha * mu_t * torch.eye(dim - 1)),
            atol=1e-4, rtol=1e-4)))
        # radial-tangent covariance makes the two metrics differ
        self.assertGreater(float((P_raw_tt - P_tan_tt).abs().max()), 1e-3)

    def test_normalised_tangent_precision_is_invariant_to_radial_modification(self):
        torch.manual_seed(2)
        dim = 8
        mu = torch.randn(dim)
        mu[0] += 2.0
        cov = _spd(dim, seed=3)
        u = mu / mu.norm()
        v = torch.randn(dim)
        cov_mod = cov + 25.0 * torch.outer(u, u) + torch.outer(u, v) + torch.outer(v, u)
        c_t, _ = tangent_project_covariance(mu, cov)
        c_t_mod, _ = tangent_project_covariance(mu, cov_mod)
        self.assertTrue(bool(torch.allclose(c_t, c_t_mod, atol=1e-5)))
        P_tan = _parent_precision(c_t)
        P_tan_mod = _parent_precision(c_t_mod)
        self.assertTrue(bool(torch.allclose(P_tan, P_tan_mod, atol=1e-5)))
        # the parent metric is NOT invariant to the same radial modification
        rel = float((_parent_precision(cov_mod) - _parent_precision(cov)).norm()
                    / _parent_precision(cov).norm())
        self.assertGreater(rel, 1e-3)

    def test_degenerate_mean_falls_back_and_nonfinite_raises(self):
        cov = _spd(4, seed=4)
        c0, meta0 = tangent_project_covariance(torch.zeros(4), cov)
        self.assertTrue(meta0["fallback"])
        self.assertEqual(meta0["reason"], "degenerate_mean")
        self.assertTrue(bool(torch.allclose(c0, 0.5 * (cov + cov.T))))
        bad = cov.clone()
        bad[0, 0] = float("nan")
        with self.assertRaises(FloatingPointError):
            tangent_project_covariance(torch.ones(4), bad)
        with self.assertRaises(FloatingPointError):
            tangent_project_covariance(torch.tensor([float("inf"), 1.0, 0.0, 0.0]), cov)
        with self.assertRaises(ValueError):
            tangent_project_covariance(torch.ones(3), cov)

    def test_covariance_orthogonal_to_mean_is_fixed_point(self):
        torch.manual_seed(3)
        dim = 6
        mu = torch.zeros(dim)
        mu[0] = 2.0
        u = mu / mu.norm()
        cov = _spd(dim, seed=5)
        eye = torch.eye(dim)
        Pi = eye - torch.outer(u, u)
        cov = Pi @ cov @ Pi  # already tangent-projected
        c_t, meta = tangent_project_covariance(mu, cov)
        self.assertFalse(meta["fallback"])
        self.assertTrue(bool(torch.allclose(c_t, cov, atol=1e-6)))
        self.assertTrue(bool(torch.allclose(_parent_precision(c_t), _parent_precision(cov),
                                            atol=1e-6)))

    def test_tprc_enabled_only_on_h6_ar_with_legacy_off(self):
        cfg_ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(cfg_ar.use_tangent_readout_covariance))
        self.assertTrue(tprc_enabled(cfg_ar, True))
        self.assertFalse(tprc_enabled(cfg_ar, False))
        self.assertFalse(tprc_enabled(None, True))
        self.assertFalse(bool(H6InvariantConfig().use_tangent_readout_covariance))
        for other in ("C015", "C016", "C019", "QMC-GC", "REF_PROBE"):
            cfg = candidate_h6_config(other)
            self.assertFalse(bool(getattr(cfg, "use_tangent_readout_covariance", False)),
                             f"{other} must not enable TPRC")
            self.assertFalse(tprc_enabled(cfg, True))

    def test_readout_precision_rebuild_rewrites_only_covs_inverted(self):
        try:
            from approach.bicyc_lebt_apg import Appr
        except Exception as exc:  # torchmetrics etc. missing locally
            self.skipTest(f"bicyc_lebt_apg unavailable: {exc!r}")
        torch.manual_seed(4)
        dim, n = 6, 3
        means = torch.randn(n, dim) + 1.0
        covs = torch.stack([_spd(dim, seed=10 + i) for i in range(n)])

        class _Stub:
            pass

        s = _Stub()
        s.device = torch.device("cpu")
        s.is_normalization = True
        s.means = means.clone()
        s.covs = covs.clone()
        s.covs_inverted = torch.stack([_parent_precision(covs[i]) for i in range(n)])
        s._symmetrize = lambda c: 0.5 * (c + c.T)

        def _shrink(c, alpha1=1.0, alpha2=0.0):
            c = 0.5 * (c + c.T)
            dmean = torch.mean(torch.diagonal(c))
            I = torch.eye(c.shape[0], dtype=c.dtype)
            return c + alpha1 * dmean * I + 1e-8 * I

        def _norm_cov(c):
            diag = torch.diagonal(c, dim1=1, dim2=2)
            std = torch.sqrt(diag + 1e-12)
            return c / (std.unsqueeze(2) * std.unsqueeze(1) + 1e-12)

        s.shrink_cov = _shrink
        s.norm_cov = _norm_cov
        covs_before = s.covs.clone()
        stats = Appr._c054_recompute_readout_precision(s)
        self.assertEqual(stats["n_classes"], n)
        self.assertEqual(stats["fallbacks"], 0)
        self.assertGreater(stats["radial_fraction_mean"], 0.0)
        self.assertGreater(stats["precision_rel_change"], 1e-4)
        # only covs_inverted changed; covs and means stay parent-identical
        self.assertTrue(bool(torch.equal(s.covs, covs_before)))
        self.assertTrue(bool(torch.equal(s.means, means)))
        # rebuilt precision equals the explicit tangent construction
        for i in range(n):
            c_t, _ = tangent_project_covariance(means[i], covs[i])
            ref = _parent_precision(c_t)
            self.assertTrue(bool(torch.allclose(s.covs_inverted[i], ref, atol=1e-4, rtol=1e-4)))


if __name__ == "__main__":
    unittest.main()

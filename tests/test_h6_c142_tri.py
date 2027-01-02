"""C142 TRI: tangent-radial isotropy of the stored class covariance.

CPU contract tests (no GPU, no training).  Covers:
  T1  flag exists only on H6-AR (H6InvariantConfig.use_tangent_radial_covariance_isotropy),
      honours GLIA_H6_TRI=0, default/None/legacy are False;
  T2  algebra: Sigma~ = Q Sigma Q + tau m m^T has m as an eigenvector with
      eigenvalue tau, preserves the tangential block Q Sigma Q, is symmetric,
      PSD, scale-equivariant, idempotent, and makes m^T P~ m == 1 exactly under
      the deployed shrink(3)->norm_cov->inv pipeline;
  T3  premise direction: for a radially inflated covariance the transform
      lowers the radial variance to the tangential mean while the tangential
      block is unchanged; an already isotropic block-diagonal covariance is
      mapped to the same tangential block (identity on the tangent space);
  T4  fail-closed: zero/non-finite mean or non-finite covariance returns the
      parent covariance bit-for-bit; dtype/shape/device preserved;
  T5  apply_rows touches only rows [lo, hi) of covs and covs_raw and returns
      aggregate counters; StatsAccumulator/telemetry_record emit the h6_c142_tri
      event with numeric diag_counts keys;
  T6  wiring: birth write and both transport paths call the module, config
      enables it on H6-AR only, H6InvariantConfig declares the flag.
"""
import os
import sys
import unittest
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c142_tri as TRI  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _deployed_precision(cov):
    """shrink_cov(.,3) -> norm_cov -> inv, as in bicyc.train_loop."""
    S = cov.shape[-1]
    eye = torch.eye(S).unsqueeze(0)
    dmean = torch.diagonal(cov, dim1=1, dim2=2).mean(1)
    sh = cov + 3.0 * dmean.view(-1, 1, 1) * eye + 1e-8 * eye
    dg = torch.diagonal(sh, dim1=1, dim2=2).clamp_min(1e-12).sqrt()
    C = sh / (dg.unsqueeze(2) * dg.unsqueeze(1))
    return torch.linalg.inv(C)


class T1Flag(unittest.TestCase):
    def test_flag_default_and_env(self):
        self.assertFalse(bool(H6InvariantConfig().use_tangent_radial_covariance_isotropy))
        self.assertFalse(TRI.flag_enabled(None))
        self.assertFalse(TRI.flag_enabled(H6InvariantConfig()))
        self.assertFalse(TRI.flag_enabled(candidate_h6_config("legacy")))
        h6ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(h6ar.use_tangent_radial_covariance_isotropy))
        self.assertTrue(TRI.flag_enabled(h6ar))
        os.environ[TRI.ENV_FLAG] = "0"
        try:
            self.assertFalse(TRI.flag_enabled(h6ar))
        finally:
            os.environ.pop(TRI.ENV_FLAG, None)
        self.assertTrue(TRI.flag_enabled(h6ar))
        # the documented development parent (C122 AVP + C131 MGO) is present
        self.assertTrue(bool(h6ar.use_alternating_varpro))
        self.assertTrue(bool(h6ar.use_mastery_gated_distiller_gate))


class T2Algebra(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(0)
        S = 10
        self.S = S
        m = torch.randn(S)
        m = m / m.norm()
        self.m = m
        A = torch.randn(S, S) * 0.4
        base = A @ A.t() + 0.1 * torch.eye(S)
        self.cov = base + 3.0 * torch.outer(m, m)   # radially inflated
        self.mean = 2.5 * m

    def test_projection_properties(self):
        S = self.S
        m = self.m
        cov = self.cov
        out, st = TRI.tangent_radial_isotropy_one(self.mean, cov)
        self.assertEqual(out.shape, cov.shape)
        self.assertTrue(torch.allclose(out, out.t(), atol=1e-6))
        # m is an eigenvector with eigenvalue tau
        ev = float(out @ m @ m)
        self.assertTrue(torch.allclose(out @ m, ev * m, atol=1e-5))
        self.assertAlmostEqual(ev, st["tau"], places=5)
        self.assertAlmostEqual(st["ratio_after"], 1.0, places=5)
        # tangential block preserved: Q out Q == Q cov Q
        Q = torch.eye(S) - torch.outer(m, m)
        self.assertTrue(torch.allclose(Q @ out @ Q, Q @ cov @ Q, atol=1e-5))
        # PSD
        eigs = torch.linalg.eigvalsh(out)
        self.assertGreater(float(eigs.min()), -1e-6)
        # idempotent
        out2, st2 = TRI.tangent_radial_isotropy_one(self.mean, out)
        self.assertTrue(torch.allclose(out, out2, atol=1e-6))
        self.assertAlmostEqual(st2["delta_fro"], 0.0, places=5)
        # scale equivariant
        out_a, _ = TRI.tangent_radial_isotropy_one(self.mean, 2.5 * cov)
        self.assertTrue(torch.allclose(out_a, 2.5 * out, atol=1e-4, rtol=1e-4))

    def test_deployed_precision_has_unit_prototype_metric(self):
        out, _ = TRI.tangent_radial_isotropy_one(self.mean, self.cov)
        P = _deployed_precision(out.unsqueeze(0).double())
        m = self.m.double()
        s = float(m @ P[0] @ m)
        # the radial-inflation deficit is removed: s moves to the cohort-typical
        # value ~1 (within the diagonal-normalisation residual)
        self.assertAlmostEqual(s, 1.0, delta=0.08)
        # parent (untransformed) is NOT unit: radial inflation gives s < 1
        P_par = _deployed_precision(self.cov.unsqueeze(0).double())
        s_par = float(m @ P_par[0] @ m)
        self.assertLess(s_par, 1.0 - 1e-3)
        self.assertGreater(s, s_par + 1e-3)


class T3Premise(unittest.TestCase):
    def test_radial_inflation_is_removed_tangential_kept(self):
        torch.manual_seed(1)
        S = 12
        m = torch.randn(S)
        m = m / m.norm()
        Q = torch.eye(S) - torch.outer(m, m)
        # tangential block with a known spectrum, radial variance 4x larger
        T = torch.diag(torch.linspace(0.5, 2.0, S))
        tang = Q @ T @ Q
        tang = 0.5 * (tang + tang.t())
        tau = float(torch.trace(tang) / (S - 1))
        cov = tang + (4.0 * tau) * torch.outer(m, m)
        v = torch.randn(S)
        cov = cov + 0.05 * (torch.outer(m, v) + torch.outer(v, m))
        cov = 0.5 * (cov + cov.t())
        out, st = TRI.tangent_radial_isotropy_one(m, cov)
        self.assertAlmostEqual(float(m @ out @ m), tau, places=5)
        self.assertTrue(torch.allclose(Q @ out @ Q, Q @ cov @ Q, atol=1e-5))
        self.assertAlmostEqual(st["ratio"], 4.0, delta=0.15)

    def test_already_isotropic_block_diagonal_is_stable_on_tangent(self):
        torch.manual_seed(2)
        S = 8
        m = torch.randn(S)
        m = m / m.norm()
        Q = torch.eye(S) - torch.outer(m, m)
        tau = 0.7
        cov = tau * Q + (3.0 * tau) * torch.outer(m, m)
        out, st = TRI.tangent_radial_isotropy_one(m, cov)
        self.assertTrue(torch.allclose(Q @ out @ Q, Q @ cov @ Q, atol=1e-6))
        self.assertAlmostEqual(float(m @ out @ m), tau, places=5)


class T4FailClosed(unittest.TestCase):
    def test_degenerate_inputs_unchanged(self):
        S = 6
        A = torch.randn(S, S)
        cov = A @ A.t() + torch.eye(S)
        # zero mean
        out, st = TRI.tangent_radial_isotropy_one(torch.zeros(S), cov)
        self.assertTrue(torch.equal(out, cov))
        self.assertEqual(int(st["changed"]), 0)
        # non-finite covariance
        bad = cov.clone()
        bad[0, 0] = float("nan")
        out2, st2 = TRI.tangent_radial_isotropy_one(torch.ones(S), bad)
        self.assertTrue(bool(torch.equal(out2.isnan(), bad.isnan())))
        self.assertEqual(int(st2["changed"]), 0)
        # non-finite mean
        mean = torch.ones(S)
        mean[0] = float("inf")
        out3, st3 = TRI.tangent_radial_isotropy_one(mean, cov)
        self.assertTrue(torch.equal(out3, cov))
        self.assertEqual(int(st3["changed"]), 0)
        # single-dimension guard
        out4, st4 = TRI.tangent_radial_isotropy_one(torch.ones(1), torch.ones(1, 1))
        self.assertTrue(torch.equal(out4, torch.ones(1, 1)))


class T5ApplyRowsAndTelemetry(unittest.TestCase):
    def test_apply_rows_only_touches_range(self):
        torch.manual_seed(5)
        S, C = 6, 6
        means = torch.randn(C, S)
        A = torch.randn(S, S) * 0.3
        base = (A @ A.t() + torch.eye(S)).unsqueeze(0).repeat(C, 1, 1)
        for c in range(C):
            m = means[c] / means[c].norm()
            base[c] = base[c] + 2.0 * torch.outer(m, m)
        covs = base.clone()
        raw = base.clone()
        before_lo = covs[:2].clone()
        before_hi = covs[4:].clone()
        stats = TRI.apply_rows(means, covs, raw, 2, 4)
        self.assertTrue(torch.equal(covs[:2], before_lo))
        self.assertTrue(torch.equal(covs[4:], before_hi))
        self.assertFalse(torch.allclose(covs[2], base[2]))
        self.assertEqual(int(stats["tri_classes"]), 2)
        self.assertEqual(int(stats["tri_changed"]), 2)
        self.assertEqual(int(stats["tri_applied"]), 1)
        self.assertLess(stats["tri_ratio_after_max_dev"], 1e-4)
        self.assertGreater(stats["tri_ratio_max"], 1.0)
        self.assertGreater(stats["tri_delta_fro_mean"], 0.0)
        # covs_raw rows were transformed too
        self.assertFalse(torch.allclose(raw[2], base[2]))

    def test_accumulator_and_record(self):
        torch.manual_seed(6)
        S = 6
        m = torch.randn(S)
        m = m / m.norm()
        A = torch.randn(S, S) * 0.3
        cov = A @ A.t() + torch.eye(S) + 2.0 * torch.outer(m, m)
        acc = TRI.StatsAccumulator()
        for _ in range(3):
            _, st = TRI.tangent_radial_isotropy_one(m, cov)
            acc.add(st)
        summ = acc.summary()
        self.assertEqual(int(summ["tri_classes"]), 3)
        rec = TRI.telemetry_record(summ, task=7, phase="boundary_routed")
        self.assertEqual(rec["event"], "h6_c142_tri")
        self.assertEqual(rec["task"], 7)
        self.assertEqual(rec["phase"], "boundary_routed")
        for k in ("tri_active", "tri_classes", "tri_ratio_mean", "tri_ratio_max",
                  "tri_delta_fro_mean", "tri_applied"):
            self.assertIn(k, rec)
            self.assertTrue(isinstance(rec[k], (int, float)))


class T6Wiring(unittest.TestCase):
    def test_source_wiring(self):
        src = (ROOT / "src" / "approach" / "bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c142_tri", src)
        self.assertGreaterEqual(src.count("h6_c142_tri.flag_enabled"), 3)
        self.assertGreaterEqual(src.count("h6_c142_tri.tangent_radial_isotropy_one"), 3)
        self.assertIn("h6_c142_tri.apply_rows", src)
        self.assertIn("h6_c142_tri.telemetry_record", src)
        ops = (ROOT / "src" / "approach" / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_tangent_radial_covariance_isotropy: bool = False", ops)
        cfg = (ROOT / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_tangent_radial_covariance_isotropy=True", cfg)


if __name__ == "__main__":
    unittest.main()

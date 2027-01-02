# -*- coding: utf-8 -*-
"""Unit tests for C143 CRB (cohort-referenced radial birth parity)."""
import ast
import json
import math
import os
import pathlib
import unittest

import torch

from approach import h6_c143_crb
from approach.glia61.config import candidate_h6_config
from approach.h6_invariant_ops import H6InvariantConfig

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _radial_cov(S, mean, rho, tau=1.0):
    m = mean / mean.norm()
    eye = torch.eye(S, dtype=torch.float32)
    return tau * (eye + (float(rho) - 1.0) * torch.outer(m, m))


def _random_cov_with_cross(S, mean, rho, seed, w_scale=0.15):
    g = torch.Generator().manual_seed(seed)
    m = mean / mean.norm()
    Q = torch.eye(S) - torch.outer(m, m)
    w = Q @ torch.randn(S, generator=g)
    w = w / w.norm().clamp_min(1e-6) * float(w_scale)
    Sigma = Q @ Q + 0.2 * Q  # placeholder replaced below
    # tangential SPD block
    A = torch.randn(S, S, generator=g) / math.sqrt(S)
    tang = A @ A.t()
    C = Q @ tang @ Q + 0.5 * (torch.outer(m, w) + torch.outer(w, m))
    Sigma = C + float(rho) * torch.outer(m, m)
    Sigma = 0.5 * (Sigma + Sigma.t())
    return Sigma, m, Q


class TestFlag(unittest.TestCase):
    def test_flag_only_on_h6_ar(self):
        ar = candidate_h6_config("H6-AR")
        self.assertTrue(getattr(ar, "use_c143_cohort_radial_parity", False))
        default = H6InvariantConfig()
        self.assertFalse(default.use_c143_cohort_radial_parity)
        other = candidate_h6_config("QMC-GC")
        self.assertFalse(getattr(other, "use_c143_cohort_radial_parity", False))

    def test_env_disable(self):
        ar = candidate_h6_config("H6-AR")
        old = os.environ.get("GLIA_H6_C143_CRB")
        os.environ["GLIA_H6_C143_CRB"] = "0"
        try:
            self.assertFalse(h6_c143_crb.flag_enabled(ar))
        finally:
            if old is None:
                os.environ.pop("GLIA_H6_C143_CRB", None)
            else:
                os.environ["GLIA_H6_C143_CRB"] = old
        self.assertTrue(h6_c143_crb.flag_enabled(ar))


class TestRadialMath(unittest.TestCase):
    def test_radial_stats_identity(self):
        S = 6
        mean = torch.zeros(S)
        mean[0] = 2.0
        iso = 3.0 * torch.eye(S)
        m, rad, tau, rho = h6_c143_crb.radial_stats(mean, iso)
        self.assertAlmostEqual(rad, 3.0, places=5)
        self.assertAlmostEqual(tau, 3.0, places=5)
        self.assertAlmostEqual(rho, 1.0, places=5)
        cov = _radial_cov(S, mean, rho=2.5, tau=1.0)
        m, rad, tau, rho = h6_c143_crb.radial_stats(mean, cov)
        self.assertAlmostEqual(rad, 2.5, places=5)
        self.assertAlmostEqual(tau, 1.0, places=5)
        self.assertAlmostEqual(rho, 2.5, places=5)
        self.assertAlmostEqual(float(m[0]), 1.0, places=6)

    def test_tangential_block_and_trace_preserved(self):
        S = 8
        means = torch.stack([
            torch.tensor([1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]),
            torch.tensor([0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]),
            torch.tensor([0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0]),
        ])
        c0, m0, Q0 = _random_cov_with_cross(S, means[0], 2.0, 11)
        c1, m1, Q1 = _random_cov_with_cross(S, means[1], 2.6, 12)
        c2, m2, Q2 = _random_cov_with_cross(S, means[2], 1.1, 13)
        covs = torch.stack([c0, c1, c2])
        raw = covs.clone()
        orig0 = covs[0].clone()
        orig1 = covs[1].clone()
        orig_Q2 = Q2 @ covs[2] @ Q2
        stats = h6_c143_crb.apply_cohort_radial_parity(means, covs, raw, 1)
        # aged rows bit-identical
        self.assertTrue(torch.equal(covs[0], orig0))
        self.assertTrue(torch.equal(covs[1], orig1))
        self.assertEqual(int(stats["crb_applied"]), 1)
        # tangential block and its trace preserved on the newborn row
        new_Q2 = Q2 @ covs[2] @ Q2
        self.assertTrue(torch.allclose(new_Q2, orig_Q2, atol=1e-5, rtol=1e-5))
        self.assertAlmostEqual(float(torch.trace(new_Q2)), float(torch.trace(orig_Q2)), places=5)
        # symmetry and PSD
        self.assertTrue(torch.allclose(covs[2], covs[2].t(), atol=1e-6))
        self.assertGreater(float(torch.linalg.eigvalsh(0.5 * (covs[2] + covs[2].t())).min()), 0.0)
        # raw row received the same rank-one update (raw started equal to covs)
        self.assertTrue(torch.allclose(raw[2], covs[2], atol=1e-5, rtol=1e-5))
        self.assertFalse(torch.allclose(raw[2], orig0, atol=1e-6))


class TestCohortParity(unittest.TestCase):
    def test_noop_no_new(self):
        S = 4
        means = torch.eye(S)[:2]
        covs = torch.stack([torch.eye(S), 2.0 * torch.eye(S)])
        raw = covs.clone()
        before = covs.clone()
        rec = h6_c143_crb.apply_cohort_radial_parity(means, covs, raw, 0)
        self.assertEqual(int(rec["crb_applied"]), 0)
        self.assertTrue(torch.equal(covs, before))

    def test_noop_few_old(self):
        S = 4
        means = torch.eye(S)[:2]
        covs = torch.stack([torch.eye(S), 2.0 * torch.eye(S)])
        raw = covs.clone()
        before = covs.clone()
        for n_new in (1, 2):
            rec = h6_c143_crb.apply_cohort_radial_parity(means, covs, raw, n_new)
            self.assertEqual(int(rec["crb_applied"]), 0)
            self.assertTrue(torch.equal(covs, before))

    def test_newborn_ratio_matches_aged_median(self):
        S = 6
        means = torch.zeros(6, S)
        for i in range(6):
            means[i, i] = 1.0
        rhos = [1.5, 2.0, 2.5, 3.0, 0.7, 1.2]
        covs = torch.stack([_radial_cov(S, means[i], rhos[i]) for i in range(6)])
        raw = covs.clone()
        old = covs.clone()
        rec = h6_c143_crb.apply_cohort_radial_parity(means, covs, raw, 2)
        rho_ref = float(rec["crb_rho_ref"])
        self.assertAlmostEqual(rho_ref, 2.25, places=5)
        for c in range(4):
            self.assertTrue(torch.equal(covs[c], old[c]))
        for c in (4, 5):
            _m, _rad, _tau, rho = h6_c143_crb.radial_stats(means[c], covs[c])
            self.assertAlmostEqual(rho, rho_ref, places=4)
        self.assertAlmostEqual(float(rec["crb_ratio_after_mean"]), rho_ref, places=4)
        self.assertEqual(int(rec["crb_applied"]), 2)

    def test_sc_parity(self):
        S = 6
        # identical uniform mean direction (components across coordinates so
        # the correlation-normalised precision depends on the radial ratio);
        # aged tau=1, rho 2.0/2.1/2.2 -> median class constant equals the
        # constant of rho=2.1; newborn starts at rho 0.6.
        m = torch.ones(S) / math.sqrt(S)
        mean = 3.0 * m
        means = mean.unsqueeze(0).repeat(4, 1)
        covs = torch.stack([
            _radial_cov(S, mean, 2.0),
            _radial_cov(S, mean, 2.1),
            _radial_cov(S, mean, 2.2),
            _radial_cov(S, mean, 0.6),
        ])
        raw = covs.clone()
        sc_before = h6_c143_crb.class_constant(means[3], covs[3])
        rec = h6_c143_crb.apply_cohort_radial_parity(means, covs, raw, 1)
        sc_after = h6_c143_crb.class_constant(means[3], covs[3])
        aged_consts = [h6_c143_crb.class_constant(means[i], covs[i]) for i in range(3)]
        sc_old_median = sorted(aged_consts)[1]
        self.assertAlmostEqual(float(rec["crb_sc_old_median"]), sc_old_median, places=4)
        self.assertLess(abs(sc_after - sc_old_median), 2e-3)
        self.assertLess(abs(sc_after - sc_old_median), abs(sc_before - sc_old_median))


class TestTelemetryAndWiring(unittest.TestCase):
    def test_telemetry_numeric(self):
        S = 4
        means = torch.eye(S)[:3]
        covs = torch.stack([
            _radial_cov(S, means[0], 2.0),
            _radial_cov(S, means[1], 2.4),
            _radial_cov(S, means[2], 1.0),
        ])
        raw = covs.clone()
        stats = h6_c143_crb.apply_cohort_radial_parity(means, covs, raw, 1)
        rec = h6_c143_crb.telemetry_record(stats, task=3)
        self.assertEqual(rec["event"], "h6_c143_crb")
        self.assertEqual(int(rec["task"]), 3)
        for k in h6_c143_crb._TELEMETRY_KEYS:
            self.assertIn(k, rec)
            self.assertIsInstance(rec[k], (int, float))
            self.assertTrue(math.isfinite(float(rec[k])))
        json.dumps(rec)

    def test_source_wiring(self):
        src = (ROOT / "src/approach/bicyc_lebt.py").read_text(encoding="utf-8")
        self.assertIn("h6_c143_crb", src)
        self.assertIn("apply_cohort_radial_parity", src)
        self.assertIn("flag_enabled(_crb_cfg)", src)
        src_cfg = (ROOT / "src/approach/glia61/config.py").read_text(encoding="utf-8")
        self.assertIn("use_c143_cohort_radial_parity=True", src_cfg)
        src_ops = (ROOT / "src/approach/h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_c143_cohort_radial_parity", src_ops)
        # wiring must happen before the PGQ cloud birth and only when flag on
        idx_call = src.index("apply_cohort_radial_parity")
        idx_pgq = src.index("_pgq.on_birth")
        self.assertLess(idx_call, idx_pgq)
        ast.parse(src)


if __name__ == "__main__":
    unittest.main()

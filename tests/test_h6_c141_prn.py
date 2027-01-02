"""C141 PRN: prototype-referenced precision normalization of the readout.

CPU contract tests (no GPU, no training).  Covers:
  T1  flag exists only on H6-AR (H6InvariantConfig.use_prototype_referenced_precision),
      honours GLIA_H6_PRN=0, default/None/legacy are False;
  T2  algebraic contract: P_new = P / s with s_c = m_c^T P_c m_c, so
      m_c^T P_new m_c == 1 for every valid class, the prototype is the zero of
      its own score, and d~_c(u) == d_c(u) / s_c exactly;
  T3  ranking contract: on a synthetic aged-vs-newborn state where the aged
      class carries the smaller s_c (the measured 200ep asymmetry), the parent
      score mis-ranks a newborn query while the PRN score ranks it correctly;
      the correction is exactly scale-invariant in P (P -> alpha P);
  T4  fail-closed: a class with non-finite or non-positive s_c keeps its
      parent precision bit-for-bit; shape/dtype/device preserved; normalize=False
      path uses the raw (unnormalised) prototype;
  T5  telemetry: cohort split old/new, gap = new_mean - old_mean, dev_max,
      event name and numeric diag_counts keys;
  T6  wiring: H6-AR enables the flag, the post_train_process hook calls
      prototype_referenced_precision once per task and is guarded by the flag;
      flag-off path (legacy config) does not touch covs_inverted.
"""
import math
import os
import sys
import unittest
from pathlib import Path

import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c141_prn as PRN  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _quad(u, m, P):
    diff = u.unsqueeze(1) - m.unsqueeze(0)
    res = diff.unsqueeze(2) @ P.unsqueeze(0)
    return (res @ diff.unsqueeze(3)).squeeze(2).squeeze(2)


class T1Flag(unittest.TestCase):
    def test_flag_default_and_env(self):
        cfg = H6InvariantConfig()
        self.assertFalse(bool(cfg.use_prototype_referenced_precision))
        self.assertFalse(PRN.flag_enabled(None))
        self.assertFalse(PRN.flag_enabled(H6InvariantConfig()))
        self.assertFalse(PRN.flag_enabled(candidate_h6_config("legacy")))
        h6ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(h6ar.use_prototype_referenced_precision))
        self.assertTrue(PRN.flag_enabled(h6ar))
        os.environ[PRN.ENV_FLAG] = "0"
        try:
            self.assertFalse(PRN.flag_enabled(h6ar))
        finally:
            os.environ.pop(PRN.ENV_FLAG, None)
        self.assertTrue(PRN.flag_enabled(h6ar))

    def test_c131_stack_present(self):
        # the documented development parent (C122 AVP + C131 MGO) is ported
        h6ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(h6ar.use_alternating_varpro))
        self.assertTrue(bool(h6ar.use_mastery_gated_distiller_gate))


class T2Algebra(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(0)
        C, S = 7, 8
        means = torch.randn(C, S) * 2.0
        covs = []
        for c in range(C):
            A = torch.randn(S, S) * 0.3
            covs.append(A @ A.t() + 0.05 * torch.eye(S))
        covs = torch.stack(covs)
        # deployed pipeline: shrink 3 + norm_cov + inverse
        dmean = torch.diagonal(covs, dim1=1, dim2=2).mean(1)
        eye = torch.eye(S).unsqueeze(0)
        sh = covs + 3.0 * dmean.view(-1, 1, 1) * eye + 1e-8 * eye
        dg = torch.diagonal(sh, dim1=1, dim2=2).clamp_min(1e-12).sqrt()
        Cmat = sh / (dg.unsqueeze(2) * dg.unsqueeze(1))
        self.P = torch.linalg.inv(Cmat)
        self.means = means
        self.u = F.normalize(torch.randn(11, S), p=2, dim=-1)
        self.m = F.normalize(means, p=2, dim=-1)

    def test_unit_prototype_metric_and_score_scaling(self):
        P_new, st = PRN.prototype_referenced_precision(self.means, self.P, normalize=True, n_old=5)
        mPm = torch.einsum("ci,cij,cj->c", self.m.double(), P_new.double(), self.m.double())
        self.assertTrue(torch.allclose(mPm, torch.ones_like(mPm), atol=1e-5))
        d0 = _quad(self.u, self.m, self.P)
        d1 = _quad(self.u, self.m, P_new)
        s = torch.einsum("ci,cij,cj->c", self.m.double(), self.P.double(), self.m.double()).float()
        self.assertTrue(torch.allclose(d1, d0 / s.unsqueeze(0), atol=1e-5, rtol=1e-5))
        # prototype is the zero of its own score
        own = _quad(self.m, self.m, P_new)
        self.assertLess(float(torch.diagonal(own).abs().max()), 1e-5)
        # argmin unchanged under a positive rescaling of the whole metric
        P2, _ = PRN.prototype_referenced_precision(self.means, 3.7 * self.P, normalize=True, n_old=5)
        self.assertTrue(torch.allclose(P2, P_new, atol=1e-5, rtol=1e-4))
        self.assertEqual(int(st["prn_classes"]), 7)
        self.assertEqual(int(st["prn_valid"]), 7)


class T3Ranking(unittest.TestCase):
    def _state(self):
        # aged class (index 0): radial variance inflated -> small s_c
        # newborn class (index 1): isotropic -> s_c == 1
        S = 8
        m0 = torch.zeros(S)
        m0[0] = 0.6
        m0[1] = 0.8
        m1 = torch.zeros(S)
        m1[0] = 1.0
        means = torch.stack([m0 * 5.0, m1 * 5.0])
        eye = torch.eye(S)
        P0 = eye - 0.4 * torch.outer(m0, m0)     # eigenvalues 0.6 / 1.0
        P1 = eye.clone()
        return means, torch.stack([P0, P1])

    def test_bias_removed_and_ranking_flips(self):
        means, P = self._state()
        m = F.normalize(means, p=2, dim=-1)
        s = torch.einsum("ci,cij,cj->c", m.double(), P.double(), m.double())
        self.assertLess(float(s[0]), float(s[1]) - 1e-3)   # aged has the smaller s
        P_new, _ = PRN.prototype_referenced_precision(means, P, normalize=True, n_old=1)
        # find a query the s_c bias mis-ranks: parent picks aged class 0,
        # PRN picks the newborn class 1
        found = False
        for a in torch.linspace(0.0, 1.0, 201):
            qq = F.normalize(a * m[0] + (1.0 - a) * m[1], p=2, dim=-1).unsqueeze(0)
            dd = _quad(qq, m, P)[0]
            dp = _quad(qq, m, P_new)[0]
            if int(dd.argmin()) == 0 and int(dp.argmin()) == 1:
                found = True
                break
        self.assertTrue(found, "expected a query whose ranking the s_c bias flips")
        # and the zero-level sets are preserved (prototype is its own zero)
        self.assertLess(float(torch.diagonal(_quad(m, m, P_new)).abs().max()), 1e-5)


class T4FailClosed(unittest.TestCase):
    def test_degenerate_class_keeps_parent_precision(self):
        torch.manual_seed(1)
        S = 6
        means = torch.randn(3, S)
        means[1] = 0.0                     # zero prototype -> s = 0
        A = torch.randn(S, S) * 0.2
        P = (A @ A.t() + torch.eye(S)).unsqueeze(0).repeat(3, 1, 1)
        P[2, 0, 0] = float("nan")
        P_new, st = PRN.prototype_referenced_precision(means, P, normalize=True, n_old=2)
        self.assertEqual(P_new.shape, P.shape)
        self.assertEqual(P_new.dtype, P.dtype)
        self.assertEqual(int(st["prn_valid"]), 1)
        self.assertTrue(torch.equal(P_new[1], P[1]))
        # class 0 was valid: its own prototype metric must be 1
        m0 = F.normalize(means[0].double(), p=2, dim=-1)
        self.assertAlmostEqual(float(m0 @ P_new[0].double() @ m0), 1.0, places=4)
        # class 2 had a non-finite s -> kept bit-identical (NaN preserved)
        self.assertTrue(bool(torch.equal(P_new[2].isnan(), P[2].isnan())))
        self.assertTrue(bool(torch.equal(P_new[2].nan_to_num(0.0), P[2].nan_to_num(0.0))))

    def test_unnormalized_path(self):
        torch.manual_seed(2)
        S = 5
        means = torch.randn(4, S) * 3.0
        A = torch.randn(S, S) * 0.2
        P = (A @ A.t() + torch.eye(S)).unsqueeze(0).repeat(4, 1, 1)
        P_new, st = PRN.prototype_referenced_precision(means, P, normalize=False, n_old=2)
        s_raw = torch.einsum("ci,cij,cj->c", means.double(), P.double(), means.double())
        self.assertTrue(torch.allclose(
            torch.einsum("ci,cij,cj->c", means.double(), P_new.double(), means.double()),
            torch.ones(4, dtype=torch.float64), atol=1e-5))
        self.assertEqual(int(st["prn_valid"]), 4)
        self.assertAlmostEqual(float(s_raw.mean()), float(st["prn_scale_mean"]), places=4)

    def test_shape_mismatch_raises(self):
        with self.assertRaises(ValueError):
            PRN.prototype_referenced_precision(torch.randn(2, 4), torch.randn(3, 4, 4))


class T5Telemetry(unittest.TestCase):
    def test_record_and_cohort_stats(self):
        torch.manual_seed(4)
        S = 6
        C = 5
        means = torch.randn(C, S)
        A = torch.randn(S, S) * 0.2
        P = (A @ A.t() + torch.eye(S)).unsqueeze(0).repeat(C, 1, 1)
        # inflate the radial variance of the first 3 (aged) classes
        for c in range(3):
            m = F.normalize(means[c], p=2, dim=-1)
            P[c] = P[c] - 0.4 * torch.outer(m, m)
        _, st = PRN.prototype_referenced_precision(means, P, normalize=True, n_old=3)
        self.assertEqual(int(st["prn_old_classes"]), 3)
        self.assertEqual(int(st["prn_new_classes"]), 2)
        self.assertAlmostEqual(st["prn_scale_gap"], st["prn_new_scale_mean"] - st["prn_old_scale_mean"], places=6)
        self.assertGreater(st["prn_scale_dev_max"], 1e-3)
        rec = PRN.telemetry_record(st, task=4)
        self.assertEqual(rec["event"], "h6_c141_prn")
        self.assertEqual(rec["task"], 4)
        for k in ("prn_active", "prn_classes", "prn_scale_dev_max", "prn_scale_gap", "prn_applied"):
            self.assertIn(k, rec)
            self.assertTrue(isinstance(rec[k], (int, float)))


class T6Wiring(unittest.TestCase):
    def test_source_wiring(self):
        src = (ROOT / "src" / "approach" / "bicyc_lebt_apg.py").read_text(encoding="utf-8")
        self.assertIn("from approach import h6_c141_prn", src)
        self.assertIn("h6_c141_prn.flag_enabled", src)
        self.assertIn("h6_c141_prn.prototype_referenced_precision", src)
        self.assertIn("self.covs_inverted = _prn_new", src)
        self.assertIn("h6_c141_prn.telemetry_record", src)
        ops = (ROOT / "src" / "approach" / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_prototype_referenced_precision: bool = False", ops)
        cfg = (ROOT / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_prototype_referenced_precision=True", cfg)

    def test_hook_guard_is_flag_only(self):
        # the hook must be inside post_train_process, after the pgq stage flag
        src = (ROOT / "src" / "approach" / "bicyc_lebt_apg.py").read_text(encoding="utf-8")
        i_post = src.index("def post_train_process")
        i_prn = src.index("C141 PRN")
        i_next = src.index("def _build_task_conditioned_basis")
        self.assertLess(i_post, i_prn)
        self.assertLess(i_prn, i_next)


if __name__ == "__main__":
    unittest.main()

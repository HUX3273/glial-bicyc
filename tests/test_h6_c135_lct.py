# -*- coding: utf-8 -*-
"""Contract tests for C135 LCT-A (linearized covariance transport, active).

Covers: flag gating, the no-dead-zone mastery ramp (g(D) > 0 for any D > 0,
g = 1 by D_RAMP), the affine-regression covariance estimator (exact on affine
maps, PSD and Loewner-bounded on nonlinear maps, shape preservation), the
blended boundary write, fail-closed paths and the telemetry delta contract
(activation + effect counters non-zero on a 10-epoch task).
"""
from __future__ import annotations

import os
import sys
import unittest

import torch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from approach import h6_c135_lct as lct  # noqa: E402


class _Cfg:
    def __init__(self, on=True):
        self.use_linearized_cov_transport = bool(on)


class _Owner:
    pass


class _FakePGQ:
    """Deterministic Gaussian cloud generator with the same contract."""

    def __init__(self, mode="qmc_gaussian_closure", n=4096, seed=7):
        self.mode = mode
        self.n = int(n)
        g = torch.Generator().manual_seed(int(seed))
        z = torch.randn(self.n, 8, generator=g)
        z = z - z.mean(0, keepdim=True)
        c = (z.t() @ z) / float(self.n - 1)
        ev, V = torch.linalg.eigh(c)
        z = z @ (V * (1.0 / ev.sqrt())) @ V.t()
        z = z - z.mean(0, keepdim=True)
        self.Z = z.float()

    def cloud_from_gaussian(self, mu, cov):
        mu = mu.detach().float()
        cov = cov.detach().float()
        cov = 0.5 * (cov + cov.t())
        L = torch.linalg.cholesky(cov + 1e-8 * torch.eye(cov.shape[0]))
        X = mu.unsqueeze(0) + self.Z @ L.t()
        return X, {"mode": self.mode}


def _rand_cov(dim=8, scale=1.0, seed=0, aniso=None):
    g = torch.Generator().manual_seed(seed)
    A = torch.randn(dim, dim, generator=g)
    if aniso is None:
        M = A @ A.t() / dim + 0.1 * torch.eye(dim)
    else:
        d = torch.logspace(0.0, aniso, dim)
        Q, _ = torch.linalg.qr(A)
        M = (Q * d) @ Q.t()
    return scale * 0.5 * (M + M.t())


def _run_task(o, epochs=10, B=17, ref_loss=4.0, tail_loss=0.4):
    """Simulate a task's CE trajectory: epoch 0 is the reference epoch."""
    for ep in range(epochs):
        loss = ref_loss if ep == 0 else tail_loss
        for _ in range(B):
            lct.observe_mastery(o, torch.tensor(loss))
    return float(o._lct_D)


class TestFlag(unittest.TestCase):
    def test_flag(self):
        os.environ.pop("GLIA_H6_C135_LCT", None)
        self.assertTrue(lct.flag_enabled(_Cfg(True)))
        self.assertFalse(lct.flag_enabled(_Cfg(False)))
        self.assertFalse(lct.flag_enabled(None))
        os.environ["GLIA_H6_C135_LCT"] = "0"
        self.assertFalse(lct.flag_enabled(_Cfg(True)))
        os.environ.pop("GLIA_H6_C135_LCT", None)


class TestMastery(unittest.TestCase):
    def test_no_dead_zone_positive_for_any_D(self):
        o = _Owner()
        lct.reset_task(o, 4)
        self.assertEqual(lct.mastery_blend(o), 0.0)
        for D, want in ((0.001, (0.001 / 20.0) ** 2),
                        (4.0, (4.0 / 20.0) ** 2),
                        (10.0, 0.25),
                        (20.0, 1.0),
                        (200.0, 1.0)):
            o._lct_D = D
            self.assertAlmostEqual(lct.mastery_blend(o), want, places=8)
        o._lct_D = float("nan")
        self.assertEqual(lct.mastery_blend(o), 0.0)

    def test_ten_epoch_task_is_active(self):
        # The guard contract: on a 10-epoch task the mechanism must fire.
        o = _Owner()
        lct.reset_task(o, 17)
        D = _run_task(o, epochs=10, B=17)
        self.assertGreater(D, 0.0)
        self.assertLess(D, 10.0)
        g = lct.mastery_blend(o)
        self.assertGreater(g, 0.0)
        self.assertLess(g, 1.0)

    def test_ramp_reaches_one_at_long_horizon(self):
        o = _Owner()
        lct.reset_task(o, 8)
        D = _run_task(o, epochs=30, B=8)
        self.assertGreaterEqual(D, 20.0)
        self.assertEqual(lct.mastery_blend(o), 1.0)

    def test_observe_mastery_handles_bad_values(self):
        o = _Owner()
        lct.reset_task(o, 2)
        lct.observe_mastery(o, float("nan"))
        lct.observe_mastery(o, -3.0)
        D = lct.observe_mastery(o, 1.0)
        self.assertTrue(0.0 <= D <= 10.0)


class TestLinearCovariance(unittest.TestCase):
    def test_affine_map_is_exact(self):
        pg = _FakePGQ(n=8192)
        cov = _rand_cov(8, seed=1, aniso=1.5)
        mu = torch.randn(8)
        X, _ = pg.cloud_from_gaussian(mu, cov)
        g = torch.Generator().manual_seed(3)
        A = torch.randn(8, 8, generator=g) / 2.0
        b = torch.randn(8, generator=g)
        Y = X @ A.t() + b
        cov_lin, st = lct.linear_covariance(X, Y)
        self.assertIsNotNone(cov_lin)
        Yc = Y.double() - Y.double().mean(0, keepdim=True)
        cov_mc = (Yc.t() @ Yc) / float(Y.shape[0] - 1)
        rel = float(torch.linalg.matrix_norm(cov_lin - cov_mc, ord="fro")
                    / torch.linalg.matrix_norm(cov_mc, ord="fro"))
        self.assertLess(rel, 2e-3)
        self.assertLess(abs(st["resid_frac"]), 2e-3)

    def test_loewner_and_psd_on_nonlinear_map(self):
        pg = _FakePGQ(n=8192)
        cov = _rand_cov(8, seed=2, aniso=1.8)
        mu = torch.randn(8)
        X, _ = pg.cloud_from_gaussian(mu, cov)
        Y = torch.tanh(X @ (0.7 * torch.eye(8))) + 0.3 * torch.sin(X)
        cov_lin, st = lct.linear_covariance(X, Y)
        self.assertIsNotNone(cov_lin)
        self.assertTrue(bool(torch.isfinite(cov_lin).all()))
        ev = torch.linalg.eigvalsh(0.5 * (cov_lin + cov_lin.t()))
        self.assertGreaterEqual(float(ev.min()), -1e-9)
        Yc = Y.double() - Y.double().mean(0, keepdim=True)
        cov_mc = (Yc.t() @ Yc) / float(Y.shape[0] - 1)
        resid = cov_mc - cov_lin
        resid = 0.5 * (resid + resid.t())
        evr = torch.linalg.eigvalsh(resid)
        self.assertGreaterEqual(float(evr.min()), -1e-6)
        self.assertLessEqual(st["tr_lin"], st["tr_mc"] + 1e-8)
        self.assertGreater(st["resid_frac"], 0.0)
        self.assertLess(st["resid_frac"], 1.0)

    def test_shape_preservation_under_isotropic_blur(self):
        pg = _FakePGQ(n=16384)
        cov = _rand_cov(8, seed=4, aniso=2.0)
        mu = torch.zeros(8)
        X, _ = pg.cloud_from_gaussian(mu, cov)
        g = torch.Generator().manual_seed(5)
        Q, _ = torch.linalg.qr(torch.randn(8, 8, generator=g))
        Y = X @ Q.t() + 0.35 * torch.sin(2.0 * X)
        cov_lin, st = lct.linear_covariance(X, Y)
        Yc = Y.double() - Y.double().mean(0, keepdim=True)
        cov_mc = (Yc.t() @ Yc) / float(Y.shape[0] - 1)
        c_mc = lct.corr_cond(cov_mc)
        c_lin = lct.corr_cond(cov_lin)
        c_old = lct.corr_cond(cov)
        self.assertTrue(all(x == x for x in (c_mc, c_lin, c_old)))
        self.assertLess(abs(torch.log(torch.tensor(c_lin / c_old))),
                        abs(torch.log(torch.tensor(c_mc / c_old))))
        self.assertGreater(lct.corr_shape_fro(cov_mc, cov_lin), 0.0)

    def test_degenerate_fail_closed(self):
        X = torch.zeros(64, 4)
        Y = torch.zeros(64, 4)
        cov_lin, st = lct.linear_covariance(X, Y)
        self.assertTrue(cov_lin is None or bool(torch.isfinite(cov_lin).all()))
        Xn = torch.randn(64, 4)
        Yn = torch.full((64, 4), float("nan"))
        cov_lin2, _ = lct.linear_covariance(Xn, Yn)
        self.assertIsNone(cov_lin2)


class TestTransportedCovariance(unittest.TestCase):
    def _setup(self):
        pg = _FakePGQ(n=4096)
        cov = _rand_cov(8, seed=6, aniso=1.2)
        mu = torch.randn(8)
        X, _ = pg.cloud_from_gaussian(mu, cov)
        Y = torch.tanh(X) + 0.2 * X
        return pg, mu, cov, Y

    def test_blend_zero_is_none(self):
        pg, mu, cov, Y = self._setup()
        out, st = lct.transported_covariance(pg, mu, cov, Y, 0.0)
        self.assertIsNone(out)
        self.assertEqual(st, {})

    def test_blend_one_matches_linear(self):
        pg, mu, cov, Y = self._setup()
        out, st = lct.transported_covariance(pg, mu, cov, Y, 1.0)
        self.assertIsNotNone(out)
        self.assertEqual(out.dtype, torch.float32)
        X, _ = pg.cloud_from_gaussian(mu, cov)
        cov_lin, _ = lct.linear_covariance(X, Y)
        rel = float(torch.linalg.matrix_norm(out.double() - cov_lin, ord="fro")
                    / torch.linalg.matrix_norm(cov_lin, ord="fro"))
        self.assertLess(rel, 1e-4)
        for k in ("resid_frac", "cond_mc", "cond_lin", "cond_old", "blend"):
            self.assertIn(k, st)

    def test_deterministic_and_half_blend(self):
        pg, mu, cov, Y = self._setup()
        a, _ = lct.transported_covariance(pg, mu, cov, Y, 0.5)
        b, _ = lct.transported_covariance(pg, mu, cov, Y, 0.5)
        c, _ = lct.transported_covariance(pg, mu, cov, Y, 1.0)
        self.assertTrue(torch.equal(a, b))
        Yc = Y.double() - Y.double().mean(0, keepdim=True)
        cov_mc = ((Yc.t() @ Yc) / float(Y.shape[0] - 1)).float()
        mid = 0.5 * cov_mc + 0.5 * c
        rel = float(torch.linalg.matrix_norm(a - mid, ord="fro")
                    / torch.linalg.matrix_norm(mid, ord="fro"))
        self.assertLess(rel, 1e-5)

    def test_wrong_mode_and_none_fail_closed(self):
        pg, mu, cov, Y = self._setup()
        pg.mode = "persistent"
        out, st = lct.transported_covariance(pg, mu, cov, Y, 1.0)
        self.assertIsNone(out)
        out2, _ = lct.transported_covariance(None, mu, cov, Y, 1.0)
        self.assertIsNone(out2)

    def test_small_blend_moves_covariance_toward_linear(self):
        pg, mu, cov, Y = self._setup()
        X, _ = pg.cloud_from_gaussian(mu, cov)
        cov_lin, _ = lct.linear_covariance(X, Y)
        Yc = Y.double() - Y.double().mean(0, keepdim=True)
        cov_mc = ((Yc.t() @ Yc) / float(Y.shape[0] - 1)).float()
        g = 0.15  # ~10ep dose with D ~ 7.7
        out, st = lct.transported_covariance(pg, mu, cov, Y, g)
        want = (1.0 - g) * cov_mc + g * cov_lin.float()
        rel = float(torch.linalg.matrix_norm(out - want, ord="fro")
                    / torch.linalg.matrix_norm(want, ord="fro"))
        self.assertLess(rel, 1e-4)
        d_before = float(torch.linalg.matrix_norm(cov_mc - cov_lin, ord="fro"))
        d_after = float(torch.linalg.matrix_norm(out - cov_lin, ord="fro"))
        self.assertLess(d_after, d_before)


class TestTelemetry(unittest.TestCase):
    def test_record_and_emit(self):
        o = _Owner()
        lct.reset_task(o, 4)
        st = [{"resid_frac": 0.1, "tr_ratio": 0.9, "cond_mc": 50.0,
               "cond_lin": 120.0, "cond_old": 200.0, "shape_fro_mc_lin": 0.4},
              {"resid_frac": 0.2, "tr_ratio": 0.8, "cond_mc": 60.0,
               "cond_lin": 100.0, "cond_old": 180.0, "shape_fro_mc_lin": 0.6}]
        lct.record_boundary(o, st, 0.25)
        rec = lct.telemetry_record(o, 3)
        self.assertEqual(rec["event"], "h6_c135_lct")
        self.assertEqual(rec["lct_active"], 1.0)
        self.assertEqual(rec["lct_boundaries_delta"], 1.0)
        self.assertEqual(rec["lct_classes_delta"], 2.0)
        self.assertAlmostEqual(rec["lct_resid_frac_mean_delta"], 0.15, places=6)
        self.assertAlmostEqual(rec["lct_cond_lin_mean_delta"], 110.0, places=6)
        self.assertAlmostEqual(rec["lct_shape_fro_mean_delta"], 0.5, places=6)
        self.assertAlmostEqual(rec["lct_blend_last_delta"], 0.25, places=6)
        # second emission with no new boundary has zero deltas
        rec2 = lct.telemetry_record(o, 4)
        self.assertEqual(rec2["lct_classes_delta"], 0.0)
        self.assertEqual(rec2["lct_active"], 0.0)
        self.assertEqual(rec2["lct_resid_frac_mean_delta"], 0.0)
        # reset clears accumulators
        lct.reset_task(o, 4)
        rec3 = lct.telemetry_record(o, 5)
        self.assertEqual(rec3["lct_classes_delta"], 0.0)

    def test_nan_stats_are_skipped(self):
        o = _Owner()
        lct.reset_task(o, 4)
        lct.record_boundary(o, [{"resid_frac": 0.1, "tr_ratio": 0.9,
                                 "cond_mc": float("nan"), "cond_lin": 10.0,
                                 "cond_old": 20.0, "shape_fro_mc_lin": 0.2}], 1.0)
        rec = lct.telemetry_record(o, 1)
        self.assertEqual(rec["lct_cond_mc_mean_delta"], 0.0)
        self.assertAlmostEqual(rec["lct_cond_lin_mean_delta"], 10.0, places=6)

    def test_ten_epoch_sequence_emits_nonzero_effect_counters(self):
        """End-to-end the declared effect counters are non-zero at 10ep."""
        o = _Owner()
        lct.reset_task(o, 17)
        _run_task(o, epochs=10, B=17)
        g = lct.mastery_blend(o)
        self.assertGreater(g, 0.001)
        pg = _FakePGQ(n=2048)
        cov = _rand_cov(8, seed=8, aniso=1.4)
        mu = torch.randn(8)
        X, _ = pg.cloud_from_gaussian(mu, cov)
        Y = torch.tanh(0.8 * X) + 0.1 * X
        stats = []
        for _ in range(3):
            out, st = lct.transported_covariance(pg, mu, cov, Y, g)
            self.assertIsNotNone(out)
            stats.append(st)
        lct.record_boundary(o, stats, g)
        rec = lct.telemetry_record(o, 9)
        self.assertGreaterEqual(rec["lct_active"], 1.0)
        self.assertGreaterEqual(rec["lct_boundaries_delta"], 1.0)
        self.assertGreaterEqual(rec["lct_classes_delta"], 1.0)
        self.assertGreaterEqual(rec["lct_blend_last_delta"], 0.001)
        self.assertGreater(rec["lct_resid_frac_mean_delta"], 0.0)


if __name__ == "__main__":
    unittest.main()

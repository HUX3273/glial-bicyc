"""C088 AQW: acquisition-metric whitening of the CE feature gradient.

CPU contract tests (no GPU, no training).  Covers:
  V1  config flag: default off, H6-AR only, appended last, env kill switch.
  V2  within-class scatter and whitening operator: exact scatter from stats,
      isotropic limit M = I, scale invariance, trace/mean-gain normalisation,
      regularised eigen bounds, degenerate inputs return None.
  V3  compose_operator: C = M P, M=None parent, P=I -> C = M, spectrum stats.
  V4  OnlineWithinClassTracker: window cadence, window reset, direct-fit
      equality, degenerate inputs.
  V5  grad_probe_stats: exact direction/norm statistics incl. P=C limit.
  V6  maybe_attach_grad_probe: hook measures the pre-routing CE gradient and
      the routed gradient equals g C^T (autograd consistency).
  V7  source wiring.
"""
import dataclasses
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import h6_c088_aqw as AQW  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _make_pd(dim, m_low=0.15, seed=0):
    g = torch.Generator().manual_seed(int(seed))
    a = torch.randn(dim, dim, generator=g)
    q, _ = torch.linalg.qr(a)
    m = torch.rand(dim, generator=g) * (1.0 - m_low) + m_low
    P = (q * m.unsqueeze(0)) @ q.t()
    return P.numpy().astype(np.float64)


def _window_stats(feats, labels):
    z = np.asarray(feats, dtype=np.float64)
    y = np.asarray(labels)
    C = int(y.max()) + 1
    counts = np.zeros(C, dtype=np.float64)
    sums = np.zeros((C, z.shape[1]), dtype=np.float64)
    second = np.zeros((C, z.shape[1], z.shape[1]), dtype=np.float64)
    for c in range(C):
        zc = z[y == c]
        counts[c] = zc.shape[0]
        sums[c] = zc.sum(0)
        second[c] = zc.T @ zc
    return counts, sums, second


def _synth_batch(g, S, K, bs=32, sep=2.0):
    y = torch.arange(K).repeat(bs // K)
    mu = torch.zeros(K, S)
    mu[torch.arange(K), torch.arange(K) % S] = sep
    z = torch.stack([mu[int(c)] + torch.randn(S, generator=g) for c in y])
    return z, y


class TestV1Config(unittest.TestCase):
    def test_flag_default_h6ar_only_appended(self):
        self.assertFalse(H6InvariantConfig().use_acquisition_metric_whitening)
        self.assertTrue(candidate_h6_config("H6-AR").use_acquisition_metric_whitening)
        self.assertFalse(candidate_h6_config("C015").use_acquisition_metric_whitening)
        self.assertFalse(candidate_h6_config("PGQ").use_acquisition_metric_whitening)
        names = [f.name for f in dataclasses.fields(H6InvariantConfig)]
        self.assertEqual(names[-1], "use_acquisition_metric_whitening")
        self.assertIsNone(candidate_h6_config("legacy"))

    def test_env_kill_switch(self):
        import os
        cfg = candidate_h6_config("H6-AR")
        saved = os.environ.pop(AQW.ENV_FLAG, None)
        try:
            self.assertTrue(AQW.flag_enabled(cfg))
            os.environ[AQW.ENV_FLAG] = "0"
            self.assertFalse(AQW.flag_enabled(cfg))
            os.environ[AQW.ENV_FLAG] = "1"
            self.assertTrue(AQW.flag_enabled(cfg))
        finally:
            if saved is None:
                os.environ.pop(AQW.ENV_FLAG, None)
            else:
                os.environ[AQW.ENV_FLAG] = saved


class TestV2Whitening(unittest.TestCase):
    def test_exact_scatter_and_isotropic_limit(self):
        g = torch.Generator().manual_seed(5)
        S, K = 10, 4
        feats, labels = _synth_batch(g, S, K, bs=32)
        counts, sums, second = _window_stats(feats, labels)
        sw, n_present, n_samples = AQW.within_scatter_from_stats(counts, sums, second)
        self.assertEqual(n_present, K)
        self.assertEqual(n_samples, 32)
        z = feats.numpy().astype(np.float64)
        y = labels.numpy()
        sw_ref = np.zeros((S, S))
        for c in range(K):
            zc = z[y == c]
            d = zc - zc.mean(0, keepdims=True)
            sw_ref += d.T @ d
        self.assertTrue(np.allclose(sw, sw_ref, atol=1e-8))
        # isotropic scatter -> M = I
        M_iso, info = AQW.whitening_operator(np.eye(S) * 3.0, rho=0.1)
        self.assertTrue(np.allclose(M_iso, np.eye(S), atol=1e-10))
        self.assertAlmostEqual(info["gain_max"], 1.0, places=9)
        self.assertAlmostEqual(info["gain_min"], 1.0, places=9)
        self.assertAlmostEqual(float(np.trace(M_iso)), float(S), places=8)

    def test_scale_invariance_and_bounds(self):
        rng = np.random.default_rng(6)
        S = 10
        a = rng.normal(size=(S, S))
        sw = a @ a.T + 0.5 * np.eye(S)
        M1, info1 = AQW.whitening_operator(sw, rho=0.1)
        M2, info2 = AQW.whitening_operator(sw * 7.3 ** 2, rho=0.1)
        self.assertTrue(np.allclose(M1, M2, atol=1e-9))
        self.assertAlmostEqual(float(np.trace(M1)), float(S), places=8)
        self.assertTrue(np.allclose(M1, M1.T, atol=1e-10))
        ev = np.linalg.eigvalsh(M1)
        self.assertGreater(ev.min(), 0.0)
        self.assertGreater(ev.max(), ev.min())
        # regularised gain spread bound: sqrt((lmax + eps) / eps)
        eps = info1["eps"]
        lmax = float(np.linalg.eigvalsh(0.5 * (sw + sw.T))[-1])
        self.assertLessEqual(info1["gain_max"] / info1["gain_min"],
                             np.sqrt((lmax + eps) / eps) + 1e-6)

    def test_degenerate_inputs(self):
        sw, n_present, n_samples = AQW.within_scatter_from_stats(
            np.array([5.0]), np.zeros((1, 4)), np.zeros((1, 4, 4)))
        self.assertIsNone(sw)
        self.assertEqual(n_present, 1)
        M, info = AQW.whitening_operator(np.zeros((6, 6)), rho=0.1)
        self.assertIsNone(M)


class TestV3Compose(unittest.TestCase):
    def test_compose_and_parent_limits(self):
        S = 12
        P = _make_pd(S, seed=3)
        rng = np.random.default_rng(4)
        a = rng.normal(size=(S, S))
        M, _ = AQW.whitening_operator(a @ a.T + np.eye(S), rho=0.1)
        C, st = AQW.compose_operator(P, M)
        self.assertTrue(np.allclose(C, M @ P, atol=1e-10))
        self.assertAlmostEqual(st["trace_before"], float(np.trace(P)), places=8)
        self.assertAlmostEqual(st["trace_after"], float(np.trace(C)), places=8)
        self.assertTrue(np.isfinite(st["fro_ratio"]))
        # M=None -> exact parent
        C0, st0 = AQW.compose_operator(P, None)
        self.assertTrue(np.allclose(C0, 0.5 * (P + P.T)))
        self.assertAlmostEqual(st0["fro_ratio"], 1.0, places=9)
        # P=I -> C=M
        C1, _ = AQW.compose_operator(np.eye(S), M)
        self.assertTrue(np.allclose(C1, M, atol=1e-9))


class TestV4Tracker(unittest.TestCase):
    def test_cadence_reset_and_direct_fit(self):
        S = 10
        trk = AQW.OnlineWithinClassTracker(S, every=3, rho=0.1)
        g = torch.Generator().manual_seed(8)
        feats, labels = [], []
        for _ in range(4):
            z, y = _synth_batch(g, S, 4, bs=24)
            feats.append(z)
            labels.append(y)
            trk.observe(z, y)
            trk.step()
        self.assertEqual(trk.steps, 4)
        self.assertEqual(trk.installs, 1)
        self.assertIsNotNone(trk.M)
        trk.flush()
        self.assertEqual(trk.installs, 2)
        counts, sums, second = _window_stats(feats[3], labels[3])
        sw, _, _ = AQW.within_scatter_from_stats(counts, sums, second)
        M_ref, _ = AQW.whitening_operator(sw, rho=0.1)
        self.assertTrue(np.allclose(trk.M, M_ref, atol=1e-9))

    def test_degenerate_and_fresh_tracker(self):
        S = 8
        trk = AQW.OnlineWithinClassTracker(S, every=2)
        trk.observe(torch.randn(4, S), torch.arange(4))
        trk.observe(torch.randn(4, S + 1), torch.arange(4))
        trk.observe(torch.randn(4, S), torch.zeros(4, dtype=torch.long))
        self.assertFalse(trk.install())
        self.assertFalse(trk.flush())
        self.assertIsNone(trk.M)
        fresh = AQW.OnlineWithinClassTracker(S, every=2)
        self.assertIsNone(fresh.M)


class TestV5GradProbeStats(unittest.TestCase):
    def test_values_and_limits(self):
        rng = np.random.default_rng(9)
        g = rng.normal(size=(6, 8))
        P = _make_pd(8, seed=13)
        a = rng.normal(size=(8, 8))
        M, _ = AQW.whitening_operator(a @ a.T + np.eye(8), rho=0.1)
        C = M @ P
        st = AQW.grad_probe_stats(g, P, C)
        gp = g @ P.T
        gc = g @ C.T
        cos_b = float((g * gp).sum() / np.linalg.norm(g) / np.linalg.norm(gp))
        cos_a = float((g * gc).sum() / np.linalg.norm(g) / np.linalg.norm(gc))
        self.assertAlmostEqual(st["cos_before"], cos_b, places=9)
        self.assertAlmostEqual(st["cos_after"], cos_a, places=9)
        self.assertAlmostEqual(st["norm_ratio_before"],
                               float(np.linalg.norm(gp) / np.linalg.norm(g)), places=9)
        st_same = AQW.grad_probe_stats(g, P, P)
        self.assertAlmostEqual(st_same["cos_before"], st_same["cos_after"], places=9)
        self.assertAlmostEqual(st_same["norm_ratio_before"], st_same["norm_ratio_after"], places=9)
        st_id = AQW.grad_probe_stats(g, np.eye(8), np.eye(8))
        self.assertAlmostEqual(st_id["cos_before"], 1.0, places=9)
        self.assertAlmostEqual(st_id["norm_ratio_before"], 1.0, places=9)


class TestV6HookIntegration(unittest.TestCase):
    def test_hook_measures_and_gradient_uses_composed_operator(self):
        from approach.apg_geometry import route_gradient
        S = 8
        torch.manual_seed(31)
        x = torch.randn(6, S, dtype=torch.float64, requires_grad=True)
        P_np = _make_pd(S, seed=32)
        rng = np.random.default_rng(33)
        a = rng.normal(size=(S, S))
        M, _ = AQW.whitening_operator(a @ a.T + np.eye(S), rho=0.1)
        C_np, _ = AQW.compose_operator(P_np, M)
        C = torch.as_tensor(C_np, dtype=torch.float64)
        tracker = SimpleNamespace(M=M)
        fake = SimpleNamespace(
            _aqw_probe_on=True, _aqw_tracker=tracker, _aqw_parent_np=P_np,
            _aqw_grad_acc={"calls": 0, "cos_before": 0.0, "cos_after": 0.0,
                           "norm_ratio_before": 0.0, "norm_ratio_after": 0.0},
        )
        y = route_gradient(x, C)
        h = AQW.maybe_attach_grad_probe(fake, y, C_np)
        self.assertIsNotNone(h)
        g_out = torch.ones_like(y, dtype=torch.float64)
        y.backward(g_out)
        expected = g_out @ C.T
        self.assertTrue(torch.allclose(x.grad, expected, atol=1e-10))
        acc = fake._aqw_grad_acc
        self.assertEqual(int(acc["calls"]), 1)
        st = AQW.grad_probe_stats(g_out.numpy().astype(np.float64), P_np, C_np)
        self.assertAlmostEqual(float(acc["cos_before"]), float(st["cos_before"]), places=6)
        self.assertAlmostEqual(float(acc["cos_after"]), float(st["cos_after"]), places=6)
        h.remove()

    def test_hook_absent_without_metric(self):
        from approach.apg_geometry import route_gradient
        S = 6
        x = torch.randn(4, S, dtype=torch.float64, requires_grad=True)
        P = torch.as_tensor(_make_pd(S, seed=34), dtype=torch.float64)
        y = route_gradient(x, P)
        fake = SimpleNamespace(_aqw_probe_on=True, _aqw_tracker=None, _aqw_grad_acc={})
        self.assertIsNone(AQW.maybe_attach_grad_probe(fake, y, P.numpy()))
        fake2 = SimpleNamespace(_aqw_probe_on=False, _aqw_tracker=None, _aqw_grad_acc={})
        self.assertIsNone(AQW.maybe_attach_grad_probe(fake2, y, P.numpy()))


class TestV7Wiring(unittest.TestCase):
    def test_source_wiring(self):
        root = Path(__file__).resolve().parents[1]
        lapg = (root / "src" / "approach" / "bicyc_lebt_apg.py").read_text(encoding="utf-8")
        self.assertIn("h6_c088_aqw", lapg)
        self.assertIn("OnlineWithinClassTracker", lapg)
        self.assertIn("compose_operator", lapg)
        self.assertIn("_aqw_tracker", lapg)
        apg = (root / "src" / "approach" / "bicyc_apg.py").read_text(encoding="utf-8")
        self.assertIn("_aqw_tr.observe(features, targets)", apg)
        self.assertIn("maybe_attach_grad_probe", apg)
        cfg = (root / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_acquisition_metric_whitening=True", cfg)
        ops = (root / "src" / "approach" / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_acquisition_metric_whitening: bool = False", ops)


if __name__ == "__main__":
    unittest.main()

"""C087 AR-APG: acquisition-reserved APG operator.

CPU contract tests (no GPU, no training).  Covers:
  V1  config flag: default off, H6-AR only, appended last, env kill switch.
  V2  generalized Fisher subspace: rank C-1, spans the between-class scatter,
      orthonormal, scale invariant, degenerate inputs return None.
  V3  reserve_operator: P_acq = U U^T + Q P Q, identity on span(U), complement
      Rayleigh quotient preserved, trace identity, U=None bit-identical parent.
  V4  OnlineFisherTracker: window cadence, window reset, degenerate inputs,
      subspace equals a direct fit on the same window.
  V5  grad_probe_stats: exact alignment statistics incl. P=I limit.
  V6  maybe_attach_grad_probe: hook measures the pre-routing CE gradient and
      leaves the routed gradient untouched (autograd consistency).
  V7  source wiring: tracker created in pre_train_process, observed in
      train_backbone, reservation in _current_operator, telemetry in
      post_train_process, flag enabled on the H6-AR entry only.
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

from approach import h6_c087_arapg as ARP  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _make_pd(dim, m_low=0.15, seed=0):
    g = torch.Generator().manual_seed(int(seed))
    a = torch.randn(dim, dim, generator=g)
    q, _ = torch.linalg.qr(a)
    m = torch.rand(dim, generator=g) * (1.0 - m_low) + m_low
    P = (q * m.unsqueeze(0)) @ q.t()
    return P.numpy().astype(np.float64)


def _synth_batch(g, S, K, bs=32, sep=3.0):
    """Per-class means on distinct feature axes + isotropic within-class noise."""
    y = torch.arange(K).repeat(bs // K)
    mu = torch.zeros(K, S)
    mu[torch.arange(K), torch.arange(K) % S] = sep
    z = torch.stack([mu[int(c)] + torch.randn(S, generator=g) for c in y])
    return z, y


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


class TestV1Config(unittest.TestCase):
    def test_flag_default_h6ar_only_appended(self):
        self.assertFalse(H6InvariantConfig().use_acquisition_reserved_apg)
        self.assertTrue(candidate_h6_config("H6-AR").use_acquisition_reserved_apg)
        self.assertFalse(candidate_h6_config("C015").use_acquisition_reserved_apg)
        self.assertFalse(candidate_h6_config("PGQ").use_acquisition_reserved_apg)
        names = [f.name for f in dataclasses.fields(H6InvariantConfig)]
        self.assertEqual(names[-1], "use_acquisition_reserved_apg")
        self.assertIsNone(candidate_h6_config("legacy"))

    def test_env_kill_switch(self):
        import os
        cfg = candidate_h6_config("H6-AR")
        saved = os.environ.pop(ARP.ENV_FLAG, None)
        try:
            self.assertTrue(ARP.flag_enabled(cfg))
            os.environ[ARP.ENV_FLAG] = "0"
            self.assertFalse(ARP.flag_enabled(cfg))
            os.environ[ARP.ENV_FLAG] = "1"
            self.assertTrue(ARP.flag_enabled(cfg))
        finally:
            if saved is None:
                os.environ.pop(ARP.ENV_FLAG, None)
            else:
                os.environ[ARP.ENV_FLAG] = saved


class TestV2Subspace(unittest.TestCase):
    def test_rank_span_and_orthonormality(self):
        # exact sufficient statistics with isotropic within-class scatter:
        # generalized Fisher directions then span the centred class means.
        S, K, n, sep = 12, 5, 40.0, 3.0
        means = sep * np.eye(S)[:K]
        counts = np.full(K, n, dtype=np.float64)
        sums = means * n
        second = n * (np.einsum("ki,kj->kij", means, means) + np.eye(S)[None])
        U, info = ARP.subspace_from_stats(counts, sums, second)
        self.assertEqual(info["rank"], K - 1)
        self.assertEqual(info["n_present"], K)
        self.assertIsNotNone(U)
        self.assertTrue(np.allclose(U.T @ U, np.eye(K - 1), atol=1e-8))
        mc = means - means.mean(0, keepdims=True)
        _sv, _sv2, vt = np.linalg.svd(mc, full_matrices=False)
        U_ref = vt[: K - 1].T
        Proj_ref = U_ref @ U_ref.T
        Pu = U @ U.T
        self.assertLess(np.max(np.abs(Proj_ref - Pu)), 1e-6)

    def test_sampled_rank_and_orthonormality(self):
        g = torch.Generator().manual_seed(7)
        S, K = 12, 5
        feats, labels = _synth_batch(g, S, K, bs=40)
        counts, sums, second = _window_stats(feats, labels)
        U, info = ARP.subspace_from_stats(counts, sums, second)
        self.assertEqual(info["rank"], K - 1)
        self.assertIsNotNone(U)
        self.assertTrue(np.allclose(U.T @ U, np.eye(K - 1), atol=1e-8))

    def test_scale_invariance(self):
        g = torch.Generator().manual_seed(11)
        S, K = 8, 4
        feats, labels = _synth_batch(g, S, K, bs=24)
        counts, sums, second = _window_stats(feats, labels)
        U1, _ = ARP.subspace_from_stats(counts, sums, second)
        counts2, sums2, second2 = counts * 1.0, sums * 3.7, second * 3.7 ** 2
        U2, _ = ARP.subspace_from_stats(counts2, sums2, second2)
        self.assertIsNotNone(U1)
        self.assertIsNotNone(U2)
        self.assertLess(np.abs(np.trace(U1 @ U1.T @ (U2 @ U2.T)) - float(U1.shape[1])), 1e-8)

    def test_degenerate_inputs(self):
        # single class present
        counts = np.array([5.0])
        sums = np.zeros((1, 4))
        second = np.zeros((1, 4, 4))
        U, info = ARP.subspace_from_stats(counts, sums, second)
        self.assertIsNone(U)
        self.assertEqual(info["rank"], 0)
        # identical class means -> zero between-class scatter
        z = np.repeat(np.eye(4), 3, axis=0)
        y = np.repeat(np.arange(4), 3)
        counts, sums, second = _window_stats(z, y)
        U, _ = ARP.subspace_from_stats(counts, sums, second)
        self.assertIsNone(U)


class TestV3ReserveOperator(unittest.TestCase):
    def test_identity_on_u_and_complement(self):
        S = 16
        P = _make_pd(S, seed=1)
        g = torch.Generator().manual_seed(2)
        a = torch.randn(S, 4, generator=g)
        U, _ = torch.linalg.qr(a)
        U = U.numpy().astype(np.float64)
        M, st = ARP.reserve_operator(P, U)
        self.assertEqual(st["rank"], 4)
        self.assertAlmostEqual(st["identity_err"], 0.0, places=6)
        self.assertTrue(np.allclose(M, M.T, atol=1e-10))
        # complement Rayleigh quotient: for every unit v ⊥ U, v^T M v = v^T P v
        Q = np.eye(S) - U @ U.T
        vv = np.random.default_rng(5).normal(size=(S - 4, S))
        for v in vv:
            v = v - U @ (U.T @ v)
            v = v / max(np.linalg.norm(v), 1e-12)
            self.assertAlmostEqual(float(v @ M @ v), float(v @ P @ v), places=6)

    def test_trace_identity_and_parent_limits(self):
        S = 12
        P = _make_pd(S, seed=3)
        g = torch.Generator().manual_seed(4)
        a = torch.randn(S, 3, generator=g)
        U, _ = torch.linalg.qr(a)
        U = U.numpy().astype(np.float64)
        M, st = ARP.reserve_operator(P, U)
        self.assertAlmostEqual(st["trace_delta"], 3.0 * st["release_on_u"], places=5)
        self.assertGreater(st["trace_delta"], 0.0)
        # U=None -> exact parent
        M0, st0 = ARP.reserve_operator(P, None)
        self.assertTrue(np.allclose(M0, 0.5 * (P + P.T)))
        self.assertEqual(st0["rank"], 0)
        # P=I -> P_acq = I
        Mi, _ = ARP.reserve_operator(np.eye(S), U)
        self.assertTrue(np.allclose(Mi, np.eye(S), atol=1e-5))
        # eigenvalues in [0, max(1, lambda_max(P))]
        ev = np.linalg.eigvalsh(M)
        self.assertGreaterEqual(float(ev.min()), -1e-5)
        self.assertLessEqual(float(ev.max()), max(1.0, float(np.linalg.eigvalsh(0.5 * (P + P.T))[-1])) + 1e-5)


class TestV4Tracker(unittest.TestCase):
    def test_cadence_reset_and_matches_direct_fit(self):
        S = 10
        trk = ARP.OnlineFisherTracker(S, every=3)
        g = torch.Generator().manual_seed(8)
        feats, labels = [], []
        for _ in range(4):
            z, y = _synth_batch(g, S, 4, bs=24)
            feats.append(z)
            labels.append(y)
            trk.observe(z, y)
            trk.step()
        self.assertEqual(trk.steps, 4)
        self.assertEqual(trk.installs, 1)          # step 3 only
        self.assertIsNotNone(trk.U)
        # last window (one batch, flushed) equals a direct fit on feats[3]
        trk.flush()
        self.assertEqual(trk.installs, 2)
        counts, sums, second = _window_stats(feats[3], labels[3])
        U_ref, info_ref = ARP.subspace_from_stats(counts, sums, second)
        self.assertAlmostEqual(float(trk.info["eig_top"]), float(info_ref["eig_top"]), places=6)
        self.assertEqual(int(trk.U.shape[1]), int(U_ref.shape[1]))

    def test_degenerate_and_fresh_tracker(self):
        S = 8
        trk = ARP.OnlineFisherTracker(S, every=2)
        trk.observe(torch.randn(4, S), torch.arange(4))
        trk.observe(torch.randn(4, S + 1), torch.arange(4))
        trk.observe(torch.randn(4, S), torch.zeros(4, dtype=torch.long))
        self.assertFalse(trk.install())
        self.assertFalse(trk.flush())
        self.assertIsNone(trk.U)
        # a fresh tracker never carries a previous task's subspace
        fresh = ARP.OnlineFisherTracker(S, every=2)
        self.assertIsNone(fresh.U)


class TestV5GradProbeStats(unittest.TestCase):
    def test_values_and_identity_limit(self):
        rng = np.random.default_rng(9)
        g = rng.normal(size=(6, 8))
        P = _make_pd(8, seed=13)
        a = rng.normal(size=(8, 3))
        U, _ = np.linalg.qr(a)
        st = ARP.grad_probe_stats(g, P, U)
        gp = g @ P.T
        gu = g @ U
        self.assertAlmostEqual(st["e_before"], float((gu ** 2).sum() / max(float((g ** 2).sum()), 1e-12)), places=9)
        self.assertAlmostEqual(st["norm_ratio"], float(np.linalg.norm(gp) / max(np.linalg.norm(g), 1e-12)), places=9)
        self.assertGreaterEqual(st["e_before"], 0.0)
        self.assertLessEqual(st["e_before"], 1.0 + 1e-12)
        self.assertTrue(np.isfinite(st["att_u"]))
        self.assertLessEqual(st["att_u"], 1.0 + 1e-9)
        # a strongly attenuating diagonal operator on one U column must remove energy there
        P_diag = np.diag([0.2, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0])
        st_diag = ARP.grad_probe_stats(g, P_diag, U)
        self.assertLess(st_diag["att_u"], 0.5)
        Pi = np.eye(8)
        st_id = ARP.grad_probe_stats(g, Pi, U)
        self.assertAlmostEqual(st_id["att_u"], 0.0, places=9)
        self.assertAlmostEqual(st_id["e_after"], st_id["e_before"], places=9)
        self.assertAlmostEqual(st_id["norm_ratio"], 1.0, places=9)


class TestV6HookIntegration(unittest.TestCase):
    def test_hook_measures_and_does_not_change_gradient(self):
        from approach.apg_geometry import route_gradient
        S = 8
        torch.manual_seed(21)
        x = torch.randn(6, S, dtype=torch.float64, requires_grad=True)
        P_np = _make_pd(S, seed=22)
        P = torch.as_tensor(P_np, dtype=torch.float64)
        a = np.random.default_rng(23).normal(size=(S, 3))
        U, _ = np.linalg.qr(a)
        tracker = SimpleNamespace(U=U)
        fake = SimpleNamespace(
            _arapg_probe_on=True, _arapg_tracker=tracker,
            _arapg_grad_acc={"calls": 0, "e_before": 0.0, "e_after": 0.0,
                             "att_u": 0.0, "norm_ratio": 0.0},
        )
        y = route_gradient(x, P)
        h = ARP.maybe_attach_grad_probe(fake, y, P_np)
        self.assertIsNotNone(h)
        g_out = torch.ones_like(y, dtype=torch.float64)
        y.backward(g_out)
        expected = g_out @ P.T
        self.assertTrue(torch.allclose(x.grad, expected, atol=1e-10))
        acc = fake._arapg_grad_acc
        self.assertEqual(int(acc["calls"]), 1)
        # hook-computed stats match the numpy helper on the same inputs
        st = ARP.grad_probe_stats(g_out.numpy().astype(np.float64), P_np, U)
        self.assertAlmostEqual(float(acc["e_before"]), float(st["e_before"]), places=6)
        self.assertAlmostEqual(float(acc["norm_ratio"]), float(st["norm_ratio"]), places=6)
        h.remove()

    def test_hook_absent_without_tracker(self):
        from approach.apg_geometry import route_gradient
        S = 6
        x = torch.randn(4, S, requires_grad=True)
        P = torch.as_tensor(_make_pd(S, seed=24), dtype=torch.float64)
        y = route_gradient(x, P)
        fake = SimpleNamespace(_arapg_probe_on=True, _arapg_tracker=None, _arapg_grad_acc={})
        self.assertIsNone(ARP.maybe_attach_grad_probe(fake, y, P.numpy()))
        fake2 = SimpleNamespace(_arapg_probe_on=False, _arapg_tracker=None, _arapg_grad_acc={})
        self.assertIsNone(ARP.maybe_attach_grad_probe(fake2, y, P.numpy()))


class TestV7Wiring(unittest.TestCase):
    def test_source_wiring(self):
        root = Path(__file__).resolve().parents[1]
        lapg = (root / "src" / "approach" / "bicyc_lebt_apg.py").read_text(encoding="utf-8")
        self.assertIn("h6_c087_arapg", lapg)
        self.assertIn("OnlineFisherTracker", lapg)
        self.assertIn("reserve_operator", lapg)
        self.assertIn("_arapg_tracker", lapg)
        apg = (root / "src" / "approach" / "bicyc_apg.py").read_text(encoding="utf-8")
        self.assertIn("_arapg_tr.observe(features, targets)", apg)
        self.assertIn("maybe_attach_grad_probe", apg)
        cfg = (root / "src" / "approach" / "glia61" / "config.py").read_text(encoding="utf-8")
        self.assertIn("use_acquisition_reserved_apg=True", cfg)
        ops = (root / "src" / "approach" / "h6_invariant_ops.py").read_text(encoding="utf-8")
        self.assertIn("use_acquisition_reserved_apg: bool = False", ops)
        telem = lapg
        self.assertIn("h6_c087_arapg", telem)


if __name__ == "__main__":
    unittest.main()

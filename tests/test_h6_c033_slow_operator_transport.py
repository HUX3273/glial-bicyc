"""C033/BOST: boundary-covariant LEBT slow-operator transport verification.

Ten independent unit/lifecycle oracles matching research_spec.md Section 12,
plus dispatch/wiring/JSONL serialization checks.  All tests are CPU-pure and
never launch formal training.
"""
import inspect
import json
import math
import sys
import types
import unittest
from dataclasses import asdict, replace
from pathlib import Path

import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.lebt_controller import (  # noqa: E402
    LEBTSpectralTransport, LEBTController,
    c033_jacobian_bank, c033_transport_slow_cov,
)
from approach import bicyc_lebt  # noqa: E402


S = 64


def _design(N=256, S_dim=S, seed=1234):
    """Exact-whitened deterministic design with (Z-zbar)^T(Z-zbar)/(N-1) = I."""
    g = torch.Generator().manual_seed(seed)
    A = torch.randn(N, S_dim, generator=g, dtype=torch.float64)
    Q, _ = torch.linalg.qr(A)
    Z = (Q * math.sqrt(N - 1)).float()
    Zc = Z - Z.mean(0, keepdim=True)
    L = torch.linalg.cholesky((Zc.t() @ Zc) / float(N - 1))
    Z = (torch.linalg.solve_triangular(L, Zc.t(), upper=False).t()).float()
    Z = Z - Z.mean(0, keepdim=True)
    return Z


def _spd(seed=7, S_dim=S):
    """Non-diagonal SPD operator with non-trivial spectrum and trace ~ S."""
    g = torch.Generator().manual_seed(seed)
    A = torch.randn(S_dim, S_dim, generator=g, dtype=torch.float64)
    C = (A @ A.t()) / float(S_dim)
    C = C / torch.diagonal(C).sum() * float(S_dim)
    return (0.5 * (C + C.t())).float()


class _PGQStub:
    def __init__(self, Z):
        self.Z = Z
        self.N = int(Z.shape[0])
        self._Z_cache = {}

    def _Z_on(self, device):
        key = str(device)
        if key not in self._Z_cache:
            self._Z_cache[key] = self.Z.to(device=device, dtype=torch.float32)
        return self._Z_cache[key]


class _ApprStub:
    def __init__(self, cfg, Z, covs_raw):
        self.device = torch.device("cpu")
        self._h6_hooks = types.SimpleNamespace(cfg=cfg)
        self._pgq = _PGQStub(Z)
        self.covs_raw = covs_raw


class _ResidualMLP(nn.Module):
    """Nonlinear residual R(x) = x + 0.1 * tanh(x) @ B."""

    def __init__(self, B):
        super().__init__()
        self.register_buffer("B", B.detach().float())

    def forward(self, x):
        return x + 0.1 * torch.tanh(x) @ self.B


class _LinearMap(nn.Module):
    def __init__(self, W, b=None):
        super().__init__()
        self.register_buffer("W", W.detach().float())
        if b is None:
            b = torch.zeros(W.shape[0], dtype=torch.float32)
        self.register_buffer("b", b.detach().float())

    def forward(self, x):
        return x @ self.W.t() + self.b


def _controller(Z, covs_raw, cfg=None, task=0):
    if cfg is None:
        cfg = candidate_h6_config("H6-AR")
    appr = _ApprStub(cfg, Z, covs_raw)
    ctl = LEBTController(appr, S=S)
    ctl.records = [{"task": int(task), "n_old": int(covs_raw.shape[0])}]
    return appr, ctl


class TestC033SlowOperatorTransport(unittest.TestCase):
    def test_c033_identity_jacobian_preserves_covariance(self):
        Z = _design()
        C = _spd()
        centres = torch.randn(3, S, generator=torch.Generator().manual_seed(2))
        bank = c033_jacobian_bank(nn.Identity(), centres)
        self.assertEqual(tuple(bank.shape), (3, S, S))
        self.assertTrue(bool(torch.allclose(bank, torch.eye(S).unsqueeze(0).expand_as(bank),
                                            atol=1e-6, rtol=1e-6)))
        T, diag = c033_transport_slow_cov(C, bank, Z)
        self.assertTrue(bool(torch.allclose(T, C, atol=2e-5, rtol=2e-5)),
                        f"max diff={(T - C).abs().max().item():.3e}")
        self.assertFalse(diag["c033_cholesky_fallback"])
        self.assertEqual(diag["c033_transport_applied"], 1)
        self.assertEqual(diag["c033_qmc_points"], Z.shape[0])
        self.assertEqual(diag["c033_centre_jacobians"], 3)
        # Unbiased N-1 denominator is confirmed by an exact whitened design.
        self.assertAlmostEqual(diag["c033_psd_min_eig"] > -1e-4, True)

    def test_c033_linear_row_vector_convention(self):
        Z = _design()
        C = _spd()
        g = torch.Generator().manual_seed(11)
        W = torch.randn(S, S, generator=g) * 0.15 + torch.eye(S) * 0.9
        b = torch.randn(S, generator=g) * 0.3
        centres = torch.randn(4, S, generator=torch.Generator().manual_seed(3))
        bank = c033_jacobian_bank(_LinearMap(W, b), centres)
        self.assertTrue(bool(torch.allclose(bank, W.unsqueeze(0).expand_as(bank),
                                            atol=1e-5, rtol=1e-5)))
        T, _ = c033_transport_slow_cov(C, bank, Z)
        expected = W @ C @ W.t()
        wrong = W.t() @ C @ W
        self.assertTrue(bool(torch.allclose(T, expected, atol=2e-5, rtol=2e-5)),
                        f"max diff={(T - expected).abs().max().item():.3e}")
        self.assertGreater(float((T - wrong).norm().item()), 1e-3)
        # Translation bias contributes no mean term to the covariance law.
        bank0 = c033_jacobian_bank(_LinearMap(W, torch.zeros_like(b)), centres)
        T0, _ = c033_transport_slow_cov(C, bank0, Z)
        self.assertTrue(bool(torch.allclose(T, T0, atol=1e-6, rtol=1e-6)))

    def test_c033_routed_wrapper_jacobian(self):
        Z = _design()
        C = _spd()
        g = torch.Generator().manual_seed(17)
        B = torch.randn(S, S, generator=g) * 0.05
        P = torch.rand(S, generator=g)
        P_A = (torch.eye(S) * P).float()
        a_g = LEBTSpectralTransport(_ResidualMLP(B), P_A).eval()
        centres = torch.randn(3, S, generator=torch.Generator().manual_seed(4))
        bank = c033_jacobian_bank(a_g, centres)
        analytic = torch.empty_like(bank)
        for c in range(centres.shape[0]):
            d = (0.1 * (1.0 - torch.tanh(centres[c]) ** 2)).float()
            # Row-vector y = x + (R(x)-x)P gives, in column-Jacobian form
            # J[i,j] = dy_i/dx_j = delta_ij + d_j (B P)[j,i].
            analytic[c] = torch.eye(S) + (B @ P_A).t() @ torch.diag(d)
        self.assertTrue(bool(torch.allclose(bank, analytic, atol=1e-5, rtol=1e-5)),
                        f"max diff={(bank - analytic).abs().max().item():.3e}")
        T, diag = c033_transport_slow_cov(C, bank, Z)
        L, _, _ = __import__("approach.pgq_state", fromlist=["safe_cholesky_pgq"]).safe_cholesky_pgq(C)
        X = (Z - Z.mean(0, keepdim=True)) @ L.t()
        direct = sum((Q.t() @ Q / float(Z.shape[0] - 1))
                     for Q in (X @ bank[c].t() for c in range(bank.shape[0]))) / float(bank.shape[0])
        direct = 0.5 * (direct + direct.t())
        self.assertTrue(bool(torch.allclose(T, direct, atol=2e-5, rtol=2e-5)))
        self.assertEqual(diag["c033_transport_applied"], 1)

    def test_c033_first_commit_then_one_step_recurrence(self):
        Z = _design()
        C_old = _spd()
        g = torch.Generator().manual_seed(21)
        covs1 = torch.eye(S).unsqueeze(0).repeat(3, 1, 1) * 0.2
        centres = torch.randn(3, S, generator=torch.Generator().manual_seed(5))
        W1 = torch.eye(S) * 0.8 + torch.randn(S, S, generator=g) * 0.03
        A1 = _LinearMap(W1)
        appr, ctl = _controller(Z, covs1)
        bank1 = c033_jacobian_bank(A1, centres)
        d1 = ctl.c033_commit(centres, bank1)
        self.assertIsNone(ctl.C_slow)
        self.assertEqual(d1["c033_transport_applied"], 0)
        self.assertEqual(d1["c033_commit_count"], 0)
        self.assertEqual(d1["c033_centre_jacobians"], 3)

        # Boundary 2: C_slow exists; use the NEW boundary's bank only.
        ctl.C_slow = C_old.clone()
        raw2 = torch.eye(S).unsqueeze(0).repeat(3, 1, 1) * 0.7
        raw2[:, 0, 0] = 3.0
        appr.covs_raw = raw2
        W2 = torch.eye(S) * 1.1 + torch.randn(S, S, generator=torch.Generator().manual_seed(22)) * 0.05
        A2 = _LinearMap(W2)
        bank2 = c033_jacobian_bank(A2, centres)
        T_expected, _ = c033_transport_slow_cov(C_old, bank2, Z)
        Sig = raw2.mean(0)
        Sig_n = 0.5 * (Sig + Sig.t()) / torch.diagonal(Sig).sum().clamp_min(1e-8)
        expected = 0.5 * T_expected + 0.5 * Sig_n
        d2 = ctl.c033_commit(centres, bank2)
        self.assertTrue(bool(torch.allclose(ctl.C_slow, expected, atol=2e-5, rtol=2e-5)),
                        f"max diff={(ctl.C_slow - expected).abs().max().item():.3e}")
        self.assertFalse(bool(torch.allclose(ctl.C_slow, C_old, atol=1e-6)))
        self.assertEqual(d2["c033_transport_applied"], 1)
        self.assertEqual(d2["c033_commit_count"], 1)
        self.assertEqual(d2["c033_bank_age"], 0)
        self.assertEqual(ctl._c033_slow_state["updates"], 1)

    def test_c033_current_sig_uses_written_raw_state(self):
        Z = _design()
        C_old = _spd()
        centres = torch.randn(3, S, generator=torch.Generator().manual_seed(6))
        bank = c033_jacobian_bank(nn.Identity(), centres)
        raw = torch.zeros(3, S, S)
        raw[:, 0, 0] = 4.0
        raw[:, 1, 1] = 1.0
        appr, ctl = _controller(Z, raw)
        ctl.C_slow = C_old.clone()
        d = ctl.c033_commit(centres, bank)
        self.assertAlmostEqual(d["c033_current_trace"], 1.0, places=6)
        T, _ = c033_transport_slow_cov(C_old, bank, Z)
        expected = 0.5 * T + 0.5 * (raw.mean(0) / 5.0)
        self.assertTrue(bool(torch.allclose(ctl.C_slow, expected, atol=2e-5, rtol=2e-5)))
        # A stale copy of covs_raw must not affect the current normalization.
        stale = raw.clone()
        appr.covs_raw = raw * 2.0
        ctl.c033_commit(centres, bank)
        self.assertTrue(bool((appr.covs_raw != stale).any()))
        self.assertAlmostEqual(ctl._c033_slow_state["last_transport"]["c033_current_trace"],
                               1.0, places=6)

    def test_c033_zero_rank_and_cholesky_fallback(self):
        Z = _design()
        centres = torch.randn(2, S, generator=torch.Generator().manual_seed(8))
        bank = c033_jacobian_bank(nn.Identity(), centres)
        zero = torch.zeros(S, S)
        T0, d0 = c033_transport_slow_cov(zero, bank, Z)
        self.assertTrue(bool(torch.isfinite(T0).all()))
        # safe_cholesky_pgq may return its documented SPD fallback (jitter 1e-6),
        # whose covariance is ~1e-6 I; no extra covariance floor is invented.
        self.assertLessEqual(float(T0.abs().max().item()), 2e-6)
        self.assertIsInstance(d0["c033_cholesky_fallback"], bool)
        # Singular PSD: must not NaN; fallback/jitter reported truthfully.
        A = torch.randn(S, 8, generator=torch.Generator().manual_seed(9))
        Cs = (A @ A.t()).float()
        Ts, ds = c033_transport_slow_cov(Cs, bank, Z)
        self.assertTrue(bool(torch.isfinite(Ts).all()))
        self.assertIsInstance(ds["c033_cholesky_fallback"], bool)
        self.assertGreaterEqual(ds["c033_cholesky_jitter"], 0.0)
        with self.assertRaises(RuntimeError):
            c033_transport_slow_cov(torch.full((S, S), float("nan")), bank, Z)
        with self.assertRaises(RuntimeError):
            bad_bank = bank.clone()
            bad_bank[0, 0, 0] = float("inf")
            c033_transport_slow_cov(_spd(), bad_bank, Z)

    def test_c033_no_grad_state_and_no_training_gradient(self):
        Z = _design()
        g = torch.Generator().manual_seed(31)
        adapter = nn.Linear(S, S)
        with torch.no_grad():
            adapter.weight.copy_(torch.eye(S) * 0.9 + torch.randn(S, S, generator=g) * 0.05)
            adapter.bias.copy_(torch.randn(S, generator=g) * 0.1)
        centres = torch.randn(3, S, generator=torch.Generator().manual_seed(10))
        x = torch.randn(16, S, generator=torch.Generator().manual_seed(12))
        target = x + 0.2
        loss = torch.nn.functional.mse_loss(adapter(x), target)
        loss.backward()
        self.assertIsNotNone(adapter.weight.grad)
        self.assertTrue(bool(adapter.weight.grad.abs().sum() > 0))
        adapter.zero_grad(set_to_none=True)
        bank = c033_jacobian_bank(adapter, centres)
        self.assertFalse(bank.requires_grad)
        self.assertIsNone(adapter.weight.grad)
        raw = torch.eye(S).unsqueeze(0).repeat(3, 1, 1) * 0.4
        _, ctl = _controller(Z, raw)
        ctl.C_slow = _spd()
        diag = ctl.c033_commit(centres, bank)
        self.assertFalse(ctl.C_slow.requires_grad)
        self.assertIsNone(adapter.weight.grad)
        self.assertFalse(isinstance(diag["c033_relative_change"], torch.Tensor))

    def test_c033_config_isolation_and_legacy_noop(self):
        cfg_ar = candidate_h6_config("H6-AR")
        self.assertTrue(cfg_ar.use_boundary_slow_operator_transport)
        for name in ("C015", "QMC-GC-C003", "QMC-GC", "REF_PROBE", "C009"):
            self.assertFalse(candidate_h6_config(name).use_boundary_slow_operator_transport, name)
        inherited = replace(cfg_ar, use_boundary_slow_operator_transport=False)
        d_ar, d_inh = asdict(cfg_ar), asdict(inherited)
        diff_keys = {k for k in d_ar if d_ar[k] != d_inh[k]}
        self.assertEqual(diff_keys, {"use_boundary_slow_operator_transport"})
        self.assertFalse(inherited.use_boundary_slow_operator_transport)
        # Legacy/noop: no bank computed, no transport, no state change.
        Z = _design()
        centres = torch.randn(2, S, generator=torch.Generator().manual_seed(13))
        _, ctl = _controller(Z, torch.eye(S).unsqueeze(0).repeat(2, 1, 1), cfg=inherited)
        ctl.C_slow = _spd()
        before = ctl.C_slow.clone()
        self.assertIsNone(ctl.c033_commit(centres, c033_jacobian_bank(nn.Identity(), centres)))
        self.assertTrue(bool(torch.equal(ctl.C_slow, before)))
        self.assertIsNone(ctl._c033_slow_state["last_transport"])

    def test_c033_serialized_diag(self):
        Z = _design()
        centres = torch.randn(3, S, generator=torch.Generator().manual_seed(14))
        raw = torch.eye(S).unsqueeze(0).repeat(3, 1, 1) * 0.5
        appr, ctl = _controller(Z, raw, task=7)
        bank = c033_jacobian_bank(nn.Identity(), centres)
        ctl.c033_commit(centres, bank)
        ctl.C_slow = _spd()
        ctl.c033_commit(centres, bank)
        rec = ctl.glial_diag(7)
        json.dumps(rec, allow_nan=False)
        required = (
            "c033_centre_jacobians", "c033_transport_applied", "c033_commit_count",
            "c033_qmc_points", "c033_cholesky_fallback", "c033_cholesky_jitter",
            "c033_fro_before", "c033_fro_after", "c033_relative_change",
            "c033_mean_jac_norm", "c033_max_jac_norm", "c033_psd_min_eig",
            "c033_asymmetry", "c033_slow_trace", "c033_current_trace",
            "c033_bank_age", "c033_diag_complete")
        for key in required:
            self.assertIn(key, rec, key)
        for key in required:
            v = rec[key]
            if key == "c033_cholesky_fallback":
                self.assertIsInstance(v, bool)
            elif key == "c033_diag_complete":
                self.assertIs(v, True)
            else:
                self.assertTrue(math.isfinite(float(v)), key)
        self.assertEqual(rec["c033_centre_jacobians"], 3)
        self.assertEqual(rec["c033_qmc_points"], Z.shape[0])
        self.assertEqual(rec["c033_transport_applied"], 1)
        self.assertGreater(rec["c033_commit_count"], 0)
        # Fail closed when an eligible H6-AR boundary has no last_transport.
        ctl._c033_slow_state["last_transport"] = None
        with self.assertRaises(RuntimeError):
            ctl.glial_diag(7)

    def test_c033_no_future_or_task_conditioning(self):
        Z = _design()
        C = _spd()
        centres = torch.randn(3, S, generator=torch.Generator().manual_seed(15))
        W = torch.eye(S) * 0.95 + torch.randn(S, S, generator=torch.Generator().manual_seed(33)) * 0.02
        A_map = _LinearMap(W)
        raw = torch.eye(S).unsqueeze(0).repeat(3, 1, 1) * 0.6
        results = []
        rng_before = torch.random.get_rng_state().clone()
        for task in (0, 5, 19, 99):
            appr, ctl = _controller(Z, raw, task=task)
            ctl.C_slow = C.clone()
            bank = c033_jacobian_bank(A_map, centres)
            d = ctl.c033_commit(centres, bank)
            results.append((ctl.C_slow.clone(), d))
        rng_after = torch.random.get_rng_state()
        self.assertTrue(bool(torch.equal(rng_before, rng_after)))
        for C_t, d_t in results[1:]:
            self.assertTrue(bool(torch.allclose(results[0][0], C_t, atol=0.0, rtol=0.0)))
            self.assertEqual(d_t, results[0][1])

    def test_c033_wiring_and_config_dispatch(self):
        src_unrouted = inspect.getsource(bicyc_lebt.Appr._adapt_unrouted_quadrature)
        src_routed = inspect.getsource(bicyc_lebt.Appr._adapt_routed)
        self.assertIn("self._c033_finish_slow_transport(old_means, adapter)", src_unrouted)
        self.assertIn("self._c033_finish_slow_transport(old_means, A_g)", src_routed)
        # Call must sit after the existing moment-write no_grad block exits.
        self.assertLess(src_unrouted.rfind("with torch.no_grad():"),
                        src_unrouted.find("self._c033_finish_slow_transport"))
        self.assertLess(src_routed.rfind("with torch.no_grad():"),
                        src_routed.find("self._c033_finish_slow_transport"))
        src_commit = inspect.getsource(LEBTController.c033_commit)
        self.assertIn("self.records[-1].update(diag)", src_commit)
        # Simulate the create_distributions GLIA_DIAG_PATH JSONL serialization.
        import os
        import tempfile
        Z = _design()
        centres = torch.randn(3, S, generator=torch.Generator().manual_seed(16))
        raw = torch.eye(S).unsqueeze(0).repeat(3, 1, 1) * 0.5
        appr, ctl = _controller(Z, raw, task=3)
        bank = c033_jacobian_bank(nn.Identity(), centres)
        ctl.c033_commit(centres, bank)
        ctl.C_slow = _spd()
        ctl.c033_commit(centres, bank)
        with tempfile.TemporaryDirectory() as td:
            path = os.path.join(td, "lebt_s0.jsonl")
            old = os.environ.get("GLIA_DIAG_PATH")
            os.environ["GLIA_DIAG_PATH"] = path
            try:
                # Same serialization call made by bicyc_lebt.create_distributions.
                with open(path, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps(ctl.glial_diag(3), ensure_ascii=False) + "\n")
            finally:
                if old is None:
                    os.environ.pop("GLIA_DIAG_PATH", None)
                else:
                    os.environ["GLIA_DIAG_PATH"] = old
            rows = [json.loads(line) for line in open(path, encoding="utf-8")]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["c033_transport_applied"], 1)
            self.assertEqual(rows[0]["c033_centre_jacobians"], 3)
            self.assertIs(rows[0]["c033_diag_complete"], True)


if __name__ == "__main__":
    unittest.main()

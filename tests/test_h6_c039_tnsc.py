"""C039 TNSC: trace-normalized full-support QMC transport of LEBT C_slow.

Verification Contract (C039_research_spec.md §12):
  1. Identity closure on an exactly whitened deterministic QMC design.
  2. Affine exactness, bias invariance and nonzero orientation change.
  3. Nonlinear routed-support equivalence to direct Cov(A_g(mu + Z L^T)),
     distinct from the raw net and from a centre Jacobian pushforward.
  4. PSD / symmetry / unit trace / exact tau EMA with trace-3 C_slow.
  5. Commit lifecycle (counts 1,2, per-task records, missing-C_slow skip,
     disabled parity with no extra map call).
  6. Tensor and JSONL evidence contract, same-task glial_diag selection,
     fail-closed on missing/incomplete/non-finite records.
  7. Numerical failures fail closed; near-PD inputs use safe-Cholesky
     jitter/fallback and increment the counters.
  8. Config enablement (H6-AR only) and parent-path source parity.
"""
import contextlib
import inspect
import json
import math
import os
import sys
import types
import unittest
from pathlib import Path

import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.lebt_controller import (  # noqa: E402
    C039_ASYM_ATOL, C039_PSD_ATOL, C039_TRACE_ATOL, C039_TRACE_EPS,
    C039_REQUIRED_DIAG_KEYS, C039_OPTIONAL_DIAG_KEYS,
    LEBTController, LEBTSpectralTransport, c039_commit_slow_operator,
    c039_enabled, c039_qmc_covariance_pushforward, c039_scalar_stats,
    c039_sym, c039_trace_normalize,
)
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402
from approach.bicyc_lebt import Appr as LEBTAppr  # noqa: E402


@contextlib.contextmanager
def _variant_env(value):
    old = os.environ.get("GLIA_H6_VARIANT")
    if value is None:
        os.environ.pop("GLIA_H6_VARIANT", None)
    else:
        os.environ["GLIA_H6_VARIANT"] = value
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("GLIA_H6_VARIANT", None)
        else:
            os.environ["GLIA_H6_VARIANT"] = old


def _exact_whitened_z(N, S, seed=3):
    """Deterministic design with exact (float64) zero mean and identity covariance."""
    g = torch.Generator().manual_seed(int(seed))
    E = torch.randn(N, S, generator=g, dtype=torch.float64)
    for _ in range(2):
        E = E - E.mean(0, keepdim=True)
        C = (E.t() @ E) / float(N - 1)
        ev, V = torch.linalg.eigh(C)
        E = E @ (V * (1.0 / torch.sqrt(ev))) @ V.t()
    E = E - E.mean(0, keepdim=True)
    return E.to(torch.float32)


class _FakeQuadrature:
    def __init__(self, Z, mode="qmc_gaussian_closure", N=None):
        self.mode = str(mode)
        self._Z = Z
        self.N = int(Z.shape[0]) if N is None else int(N)
        self.S = int(Z.shape[-1])

    def _Z_on(self, device):
        return self._Z.to(device=device, dtype=torch.float32)


def _spd_covs(S=8, C=2, seed=11):
    g = torch.Generator().manual_seed(int(seed))
    evals = torch.linspace(0.3, 2.5, S, dtype=torch.float32)
    out = []
    for c in range(C):
        A = torch.randn(S, S, generator=g, dtype=torch.float32)
        if c % 2 == 0:
            Q = torch.linalg.qr(A)[0]
        else:
            Q = torch.eye(S, dtype=torch.float32)
        M = (Q * evals) @ Q.t()
        out.append(0.5 * (M + M.t()))
    return torch.stack(out, 0)


def _means(S=8, C=2, seed=5):
    g = torch.Generator().manual_seed(int(seed))
    return torch.randn(C, S, generator=g, dtype=torch.float32)


def _fake_appr(pgq, covs_raw, flag=True):
    return types.SimpleNamespace(
        _pgq=pgq,
        covs_raw=covs_raw,
        _h6_hooks=types.SimpleNamespace(
            cfg=types.SimpleNamespace(use_qmc_slow_operator_transport=bool(flag))),
    )


class _FakeCtl:
    def __init__(self, appr, C_slow, tau=0.5, records=None, r1_task=5):
        self.appr = appr
        self.C_slow = C_slow
        self.tau = float(tau)
        self.records = [] if records is None else records
        self._r1_task = int(r1_task)
        self._c039_tnsc_commit_count = 0
        self._c039_tnsc_last_record = None

    def c039_commit_slow_operator(self, old_means, old_covs, A_g):
        return c039_commit_slow_operator(self, old_means, old_covs, A_g)


def _fake_controller(appr, C_slow, tau=0.5, records=None, r1_task=5):
    return _FakeCtl(appr, C_slow, tau=tau, records=records, r1_task=r1_task)


class _CountingMap:
    def __init__(self, fn):
        self.fn = fn
        self.calls = []

    def __call__(self, x):
        self.calls.append(tuple(x.shape))
        return self.fn(x)


class _RaisingMap:
    def __init__(self):
        self.calls = 0

    def __call__(self, x):
        self.calls += 1
        raise AssertionError("A_g must not be called on disabled or skip paths")


class _MinimalGlialController:
    """Real LEBTController instance with only the attributes glial_diag reads."""

    @staticmethod
    def build(appr, records):
        ctl = LEBTController.__new__(LEBTController)
        ctl.appr = appr
        ctl.records = records
        ctl.glial = None
        ctl.glial_writes = 0
        ctl.glial_skips = 0
        ctl.glial_dM_D_max = 0.0
        ctl.glial_coord_err = 0.0
        ctl.shared = False
        ctl.n_old = 2
        ctl.k_act = 8
        ctl._e_old = None
        ctl._old_sig_trace = 1.0
        ctl._old_snr = None
        ctl._old_between_trace = None
        ctl.M_A = None
        ctl.P_A = None
        ctl.P_D = None
        return ctl


def _nonlinear_map(S=8, seed=21, weight_scale=1.5):
    g = torch.Generator().manual_seed(int(seed))
    net = nn.Sequential(nn.Linear(S, 16), nn.Tanh(), nn.Linear(16, S))
    with torch.no_grad():
        for p in net.parameters():
            p.mul_(float(weight_scale))
    net.eval()
    A = torch.randn(S, S, generator=g, dtype=torch.float32)
    Q = torch.linalg.qr(A)[0]
    m = torch.linspace(0.25, 0.95, S, dtype=torch.float32)
    P = (Q * m) @ Q.t()
    P = 0.5 * (P + P.t())
    A_g = LEBTSpectralTransport(net, P)
    A_g.eval()
    return net, P, A_g


class TestC039TNSC(unittest.TestCase):
    # 1 -------------------------------------------------------------------
    def test_identity_closure_and_normalized_commit(self):
        S, C, N = 8, 2, 256
        Z = _exact_whitened_z(N, S, seed=3)
        q = _FakeQuadrature(Z)
        means, covs = _means(S, C), _spd_covs(S, C)
        A = nn.Identity()

        T, stats = c039_qmc_covariance_pushforward(
            A, means, covs, q, torch.device("cpu"))
        self.assertEqual(tuple(T.shape), (S, S))
        self.assertEqual(T.dtype, torch.float32)
        self.assertFalse(T.requires_grad)
        self.assertTrue(bool(torch.allclose(T, covs.mean(0), atol=2e-5, rtol=2e-5)))
        self.assertEqual(stats["c039_tnsc_n_classes"], C)
        self.assertEqual(stats["c039_tnsc_qmc_points"], N)
        self.assertEqual(stats["c039_tnsc_jitter_count"], 0)
        self.assertEqual(stats["c039_tnsc_fallback_count"], 0)

        Tn, tr_T = c039_trace_normalize(T)
        self.assertAlmostEqual(float(torch.diagonal(Tn).sum()), 1.0, delta=2e-5)
        self.assertGreater(tr_T, 0.0)

        with _variant_env("H6-AR"):
            appr = _fake_appr(q, covs.clone(), flag=True)
            ctl = _fake_controller(appr, covs.mean(0) * 2.0,
                                   records=[{"task": 5, "n_old": C}], r1_task=5)
            rec = c039_commit_slow_operator(ctl, means, covs, A)
        self.assertEqual(rec["c039_tnsc_applied"], 1)
        self.assertIsNone(rec["c039_tnsc_skip_reason"])
        self.assertEqual(rec["c039_tnsc_commit_count"], 1)
        self.assertIs(rec["c039_tnsc_diag_complete"], True)
        Sn = covs.mean(0) / torch.diagonal(covs.mean(0)).sum()
        self.assertTrue(bool(torch.allclose(ctl.C_slow, Sn, atol=2e-5, rtol=2e-5)))
        self.assertAlmostEqual(rec["c039_tnsc_trace_before"],
                               2.0 * float(torch.diagonal(covs.mean(0)).sum()), delta=1e-4)
        self.assertAlmostEqual(rec["c039_tnsc_trace_after"], 1.0, delta=2e-5)
        self.assertLessEqual(rec["c039_tnsc_trace_after_error"], 2e-5)
        self.assertTrue(bool(torch.allclose(ctl.C_slow, ctl.C_slow.t(), atol=1e-6)))

    # 2 -------------------------------------------------------------------
    def test_affine_exactness_bias_invariance_and_shape_change(self):
        S, C, N = 8, 2, 256
        Z = _exact_whitened_z(N, S, seed=7)
        q = _FakeQuadrature(Z)
        means, covs = _means(S, C, seed=13), _spd_covs(S, C, seed=17)
        g = torch.Generator().manual_seed(23)
        W = 0.35 * torch.eye(S) + 0.5 * torch.randn(S, S, generator=g) / math.sqrt(S)
        b = torch.linspace(-1.5, 2.0, S)
        A_bias = lambda x: x @ W.t() + b
        A_nobias = lambda x: x @ W.t()

        T, _ = c039_qmc_covariance_pushforward(A_bias, means, covs, q, torch.device("cpu"))
        T0, _ = c039_qmc_covariance_pushforward(A_nobias, means, covs, q, torch.device("cpu"))
        expected = torch.stack([W @ Sig @ W.t() for Sig in covs], 0).mean(0)
        self.assertTrue(bool(torch.allclose(T, expected, atol=2e-5, rtol=2e-5)))
        self.assertTrue(bool(torch.allclose(T, T0, atol=2e-5, rtol=2e-5)))

        with _variant_env("H6-AR"):
            appr = _fake_appr(q, covs.clone(), flag=True)
            ctl = _fake_controller(appr, covs.mean(0),
                                   records=[{"task": 5, "n_old": C}], r1_task=5)
            rec = c039_commit_slow_operator(ctl, means, covs, A_bias)
        Tn, _ = c039_trace_normalize(T)
        Sn = covs.mean(0) / torch.diagonal(covs.mean(0)).sum()
        expected_after = 0.5 * Tn + 0.5 * Sn
        self.assertTrue(bool(torch.allclose(ctl.C_slow, expected_after, atol=2e-5, rtol=2e-5)))
        self.assertGreater(rec["c039_tnsc_shape_change_rel"], 1e-3)
        self.assertGreater(rec["c039_tnsc_frame_correction_rel"], 1e-3)
        self.assertFalse(bool(torch.allclose(Tn, Sn, atol=1e-4, rtol=1e-4)))
        self.assertAlmostEqual(rec["c039_tnsc_trace_transport_normalized"], 1.0, delta=2e-5)
        self.assertAlmostEqual(rec["c039_tnsc_trace_after"], 1.0, delta=2e-5)

    # 3 -------------------------------------------------------------------
    def test_nonlinear_routed_support_matches_direct_covariance(self):
        S, C, N = 8, 2, 256
        Z = _exact_whitened_z(N, S, seed=29)
        q = _FakeQuadrature(Z)
        means, covs = _means(S, C, seed=31), _spd_covs(S, C, seed=37)
        net, P, A_g = _nonlinear_map(S)
        self.assertGreater(float(torch.diagonal(P).sum()), 0.5)
        self.assertFalse(bool(torch.allclose(P, torch.eye(S), atol=1e-3)))

        counting = _CountingMap(A_g)
        T, stats = c039_qmc_covariance_pushforward(
            counting, means, covs, q, torch.device("cpu"))
        self.assertEqual(len(counting.calls), C)
        self.assertEqual(counting.calls, [(N, S)] * C)
        self.assertEqual(stats["c039_tnsc_jitter_count"], 0)

        # Independent direct loop: Cov(A_g(mu_c + Z L_c^T)) via torch.cov.
        direct = torch.zeros(S, S)
        net_only = torch.zeros(S, S)
        jac_push = torch.zeros(S, S)
        for c in range(C):
            Sigma_c = c039_sym(covs[c])
            L_c = torch.linalg.cholesky(Sigma_c)
            X_c = means[c].unsqueeze(0) + Z @ L_c.t()
            Y_c = A_g(X_c)
            direct = direct + torch.cov(Y_c.t()) / float(C)
            Y_net = net(X_c)
            net_only = net_only + torch.cov(Y_net.t()) / float(C)
            J_c = torch.autograd.functional.jacobian(
                lambda x: A_g(x.unsqueeze(0)).squeeze(0), means[c])
            jac_push = jac_push + (J_c @ Sigma_c @ J_c.t()) / float(C)
        direct = 0.5 * (direct + direct.t())
        jac_push = 0.5 * (jac_push + jac_push.t())
        self.assertTrue(bool(torch.allclose(T, direct, atol=2e-5, rtol=2e-5)))
        # The actual routed wrapper is used, not the raw net.
        self.assertFalse(bool(torch.allclose(T, net_only, atol=1e-4, rtol=1e-4)))
        # Full nonlinear support differs from a centre-Jacobian pushforward.
        self.assertFalse(bool(torch.allclose(T, jac_push, atol=1e-4, rtol=1e-4)))

    # 4 -------------------------------------------------------------------
    def test_psd_trace_ema_with_trace_three(self):
        S, C, N = 8, 2, 256
        Z = _exact_whitened_z(N, S, seed=41)
        q = _FakeQuadrature(Z)
        means, covs = _means(S, C, seed=43), _spd_covs(S, C, seed=47)
        _, _, A_g = _nonlinear_map(S, seed=53)
        C_slow = torch.diag(torch.tensor(
            [0.75, 0.5, 0.5, 0.375, 0.375, 0.25, 0.125, 0.125], dtype=torch.float32))
        self.assertAlmostEqual(float(torch.diagonal(C_slow).sum()), 3.0, places=6)

        with _variant_env("H6-AR"):
            appr = _fake_appr(q, covs.clone(), flag=True)
            ctl = _fake_controller(appr, C_slow.clone(),
                                   tau=0.5, records=[{"task": 5, "n_old": C}], r1_task=5)
            rec = c039_commit_slow_operator(ctl, means, covs, A_g)
        new = ctl.C_slow
        self.assertEqual(tuple(new.shape), (S, S))
        self.assertEqual(new.dtype, torch.float32)
        self.assertFalse(new.requires_grad)
        self.assertLessEqual(float((new - new.t()).abs().max()), C039_ASYM_ATOL)
        self.assertGreaterEqual(float(torch.linalg.eigvalsh(c039_sym(new)).min()),
                                -C039_PSD_ATOL)
        self.assertAlmostEqual(float(torch.diagonal(new).sum()), 1.0, delta=C039_TRACE_ATOL)

        T, _ = c039_qmc_covariance_pushforward(A_g, means, covs, q, torch.device("cpu"))
        Tn, _ = c039_trace_normalize(T)
        Sn = covs.mean(0) / torch.diagonal(covs.mean(0)).sum()
        expected = c039_sym(0.5 * Tn + 0.5 * Sn)
        self.assertTrue(bool(torch.allclose(new, expected, atol=2e-5, rtol=2e-5)))
        self.assertAlmostEqual(rec["c039_tnsc_trace_before"], 3.0, delta=1e-4)
        self.assertAlmostEqual(rec["c039_tnsc_trace_transport_normalized"], 1.0, delta=2e-5)
        self.assertAlmostEqual(rec["c039_tnsc_trace_after"], 1.0, delta=2e-5)
        # The parent recurrence on the un-normalized C_slow would not be trace-one.
        parent_after = 0.5 * C_slow + 0.5 * Sn
        self.assertGreater(abs(float(torch.diagonal(parent_after).sum()) - 1.0), 0.5)
        self.assertLessEqual(rec["c039_tnsc_psd_min_eig"], 1.0)
        self.assertGreaterEqual(rec["c039_tnsc_psd_min_eig"], -C039_PSD_ATOL)

    # 5 -------------------------------------------------------------------
    def test_commit_lifecycle_counts_records_and_skip(self):
        S, C, N = 8, 2, 256
        Z = _exact_whitened_z(N, S, seed=59)
        q = _FakeQuadrature(Z)
        means, covs = _means(S, C, seed=61), _spd_covs(S, C, seed=67)
        A = nn.Identity()
        with _variant_env("H6-AR"):
            records = [{"task": 5, "n_old": C}, {"task": 6, "n_old": C}]
            appr = _fake_appr(q, covs.clone(), flag=True)
            ctl = _fake_controller(appr, covs.mean(0), records=records, r1_task=5)
            rec1 = LEBTController.c039_commit_slow_operator(ctl, means, covs, A)
            self.assertEqual(rec1["c039_tnsc_commit_count"], 1)
            self.assertEqual(records[0]["c039_tnsc_commit_count"], 1)
            self.assertEqual(records[0]["c039_tnsc_applied"], 1)
            self.assertNotIn("c039_tnsc_applied", records[1])
            self.assertEqual(ctl._c039_tnsc_commit_count, 1)
            self.assertEqual(ctl._c039_tnsc_last_record["c039_tnsc_commit_count"], 1)

            ctl._r1_task = 6
            appr.covs_raw = (covs * 1.5).clone()
            rec2 = c039_commit_slow_operator(ctl, means, covs * 1.5, A)
            self.assertEqual(rec2["c039_tnsc_commit_count"], 2)
            self.assertEqual(records[1]["c039_tnsc_commit_count"], 2)
            self.assertEqual(records[0]["c039_tnsc_commit_count"], 1)
            self.assertEqual(ctl._c039_tnsc_last_record["c039_tnsc_commit_count"], 2)
            self.assertEqual(len(ctl.records), 2)

            # Missing C_slow: explicit skip, no state/count change, no A_g call.
            raising = _RaisingMap()
            appr2 = _fake_appr(q, covs.clone(), flag=True)
            ctl2 = _fake_controller(appr2, None,
                                    records=[{"task": 4, "n_old": 0}], r1_task=4)
            skip = c039_commit_slow_operator(ctl2, means, covs, raising)
            self.assertEqual(skip["c039_tnsc_applied"], 0)
            self.assertEqual(skip["c039_tnsc_skip_reason"],
                             "missing_previous_slow_operator")
            self.assertEqual(skip["c039_tnsc_commit_count"], 0)
            self.assertEqual(skip["c039_tnsc_n_classes"], C)
            self.assertEqual(skip["c039_tnsc_qmc_points"], N)
            self.assertIs(skip["c039_tnsc_diag_complete"], True)
            self.assertIsNone(ctl2.C_slow)
            self.assertEqual(ctl2._c039_tnsc_commit_count, 0)
            self.assertIsNone(ctl2._c039_tnsc_last_record)
            self.assertEqual(raising.calls, 0)
            self.assertNotIn("c039_tnsc_applied", ctl2.records[0])

    def test_appr_finish_helper_disabled_and_enabled(self):
        S, C, N = 8, 2, 128
        Z = _exact_whitened_z(N, S, seed=71)
        q = _FakeQuadrature(Z)
        means, covs = _means(S, C, seed=73), _spd_covs(S, C, seed=79)
        raising = _RaisingMap()

        obj = LEBTAppr.__new__(LEBTAppr)
        obj._h6_hooks = types.SimpleNamespace(
            cfg=types.SimpleNamespace(use_qmc_slow_operator_transport=False))
        with _variant_env("H6-AR"):
            self.assertIsNone(obj._c039_finish_slow_transport(means, covs, raising))
        obj._h6_hooks = types.SimpleNamespace(
            cfg=types.SimpleNamespace(use_qmc_slow_operator_transport=True))
        with _variant_env("legacy"):
            self.assertIsNone(obj._c039_finish_slow_transport(means, covs, raising))
        self.assertEqual(raising.calls, 0)

        with _variant_env("H6-AR"):
            appr = _fake_appr(q, covs.clone(), flag=True)
            ctl = _fake_controller(appr, covs.mean(0),
                                   records=[{"task": 5, "n_old": C}], r1_task=5)
            obj._lebt = ctl
            rec = obj._c039_finish_slow_transport(means, covs, nn.Identity())
        self.assertEqual(rec["c039_tnsc_applied"], 1)
        self.assertEqual(ctl._c039_tnsc_commit_count, 1)
        self.assertEqual(ctl.records[0]["c039_tnsc_applied"], 1)

    # 6 -------------------------------------------------------------------
    def test_tensor_evidence_contract_and_same_task_glial_diag(self):
        S, C, N = 8, 2, 128
        Z = _exact_whitened_z(N, S, seed=83)
        q = _FakeQuadrature(Z)
        means, covs = _means(S, C, seed=89), _spd_covs(S, C, seed=97)
        _, _, A_g = _nonlinear_map(S, seed=101)
        with _variant_env("H6-AR"):
            records = [{"task": 5, "n_old": C, "old_basis_src": "x"},
                       {"task": 6, "n_old": C, "old_basis_src": "x"}]
            appr = _fake_appr(q, covs.clone(), flag=True)
            ctl = _fake_controller(appr, covs.mean(0), records=records, r1_task=6)
            rec = c039_commit_slow_operator(ctl, means, covs, A_g)

        self.assertEqual(ctl.C_slow.dtype, torch.float32)
        self.assertEqual(tuple(ctl.C_slow.shape), (S, S))
        self.assertFalse(ctl.C_slow.requires_grad)
        for key in C039_REQUIRED_DIAG_KEYS:
            self.assertIn(key, rec)
            self.assertIn(key, ctl._c039_tnsc_last_record)
            self.assertIn(key, records[1])
            self.assertIsNotNone(rec[key])
        for key in C039_REQUIRED_DIAG_KEYS:
            if key != "c039_tnsc_diag_complete":
                self.assertTrue(math.isfinite(float(rec[key])), key)
        self.assertIs(rec["c039_tnsc_diag_complete"], True)
        self.assertIsNone(rec["c039_tnsc_skip_reason"])
        for key in ("c039_tnsc_jitter_max", "c039_tnsc_trace_current_raw",
                    "c039_tnsc_trace_after_error"):
            self.assertIn(key, rec)
            self.assertTrue(math.isfinite(float(rec[key])))
        # No tensors / clouds stored in records.
        for value in ctl._c039_tnsc_last_record.values():
            self.assertNotIsInstance(value, torch.Tensor)
            self.assertIsInstance(value, (int, float, bool, str, type(None)))
        for r in ctl.records:
            for value in r.values():
                self.assertNotIsInstance(value, torch.Tensor)
        json.dumps(rec)
        json.dumps(ctl._c039_tnsc_last_record)

        # glial_diag selects the same-task record (task 6, not task 5).
        stats5 = dict(rec)
        stats5["c039_tnsc_shape_change_rel"] = 0.111
        stats5["c039_tnsc_commit_count"] = 1
        stats6 = dict(rec)
        stats6["c039_tnsc_shape_change_rel"] = 0.222
        stats6["c039_tnsc_commit_count"] = 2
        recs = [{"task": 5, "n_old": C, "old_basis_src": "x", **stats5},
                {"task": 6, "n_old": C, "old_basis_src": "x", **stats6}]
        with _variant_env("H6-AR"):
            gappr = types.SimpleNamespace(
                _h6_hooks=types.SimpleNamespace(
                    cfg=types.SimpleNamespace(use_qmc_slow_operator_transport=True)),
                _old_energy=0.0)
            gctl = _MinimalGlialController.build(gappr, recs)
            diag6 = gctl.glial_diag(6)
            self.assertEqual(diag6["task"], 6)
            self.assertAlmostEqual(diag6["c039_tnsc_shape_change_rel"], 0.222, places=6)
            self.assertEqual(diag6["c039_tnsc_commit_count"], 2)
            for key in C039_REQUIRED_DIAG_KEYS:
                self.assertIn(key, diag6)
            json.dumps(diag6)

            # Missing record on an eligible active boundary fails closed.
            gctl_missing = _MinimalGlialController.build(
                gappr, [{"task": 7, "n_old": C, "old_basis_src": "x"}])
            with self.assertRaises(RuntimeError):
                gctl_missing.glial_diag(7)
            # Incomplete record fails closed.
            bad = dict(stats6)
            bad.pop("c039_tnsc_trace_after")
            gctl_inc = _MinimalGlialController.build(
                gappr, [{"task": 8, "n_old": C, **bad}])
            with self.assertRaises(RuntimeError):
                gctl_inc.glial_diag(8)
            # Non-finite diagnostic fails closed.
            nan = dict(stats6)
            nan["c039_tnsc_shape_change_rel"] = float("nan")
            gctl_nan = _MinimalGlialController.build(
                gappr, [{"task": 9, "n_old": C, **nan}])
            with self.assertRaises(RuntimeError):
                gctl_nan.glial_diag(9)
            # Pre-onset (no basis record) is a no-op without c039 fields.
            gctl_pre = _MinimalGlialController.build(gappr, [])
            pre = gctl_pre.glial_diag(3)
            self.assertNotIn("c039_tnsc_applied", pre)

        # Disabled flag / non-H6-AR variant: no validation, no fields.
        for env_val, flag in (("H6-AR", False), ("legacy", True)):
            dappr = types.SimpleNamespace(
                _h6_hooks=types.SimpleNamespace(
                    cfg=types.SimpleNamespace(use_qmc_slow_operator_transport=flag)),
                _old_energy=0.0)
            gctl_off = _MinimalGlialController.build(
                dappr, [{"task": 7, "n_old": C}])
            with _variant_env(env_val):
                d = gctl_off.glial_diag(7)
            self.assertNotIn("c039_tnsc_applied", d)

    # 7 -------------------------------------------------------------------
    def test_numerical_fail_closed_and_safe_cholesky_counters(self):
        S, C, N = 8, 2, 128
        Z = _exact_whitened_z(N, S, seed=103)
        q = _FakeQuadrature(Z)
        means, covs = _means(S, C, seed=107), _spd_covs(S, C, seed=109)
        cpu = torch.device("cpu")
        A = nn.Identity()

        bad_cov = covs.clone(); bad_cov[0, 0, 0] = float("nan")
        with self.assertRaises(FloatingPointError):
            c039_qmc_covariance_pushforward(A, means, bad_cov, q, cpu)
        bad_cov = covs.clone(); bad_cov[0, 1, 1] = float("inf")
        with self.assertRaises(FloatingPointError):
            c039_qmc_covariance_pushforward(A, means, bad_cov, q, cpu)
        bad_means = means.clone(); bad_means[0, 0] = float("nan")
        with self.assertRaises(FloatingPointError):
            c039_qmc_covariance_pushforward(A, bad_means, covs, q, cpu)
        with self.assertRaises(ValueError):
            c039_qmc_covariance_pushforward(A, means, torch.zeros(C, S, S - 1), q, cpu)
        with self.assertRaises(ValueError):
            c039_qmc_covariance_pushforward(A, means[0], covs, q, cpu)
        with self.assertRaises(ValueError):
            c039_qmc_covariance_pushforward(A, means[:1], covs, q, cpu)
        with self.assertRaises(RuntimeError):
            c039_qmc_covariance_pushforward(None, means, covs, q, cpu)
        with self.assertRaises(RuntimeError):
            c039_qmc_covariance_pushforward(A, means, None, q, cpu)
        with self.assertRaises(ValueError):
            c039_qmc_covariance_pushforward(
                A, means, covs, _FakeQuadrature(torch.zeros(1, S)), cpu)
        with self.assertRaises(ValueError):
            c039_qmc_covariance_pushforward(
                A, means, covs, _FakeQuadrature(torch.zeros(N, S - 1)), cpu)
        with self.assertRaises(FloatingPointError):
            c039_qmc_covariance_pushforward(
                A, means, covs, _FakeQuadrature(torch.full((N, S), float("nan"))), cpu)
        with self.assertRaises(RuntimeError):
            c039_qmc_covariance_pushforward(
                lambda x: x[:, :S - 1], means, covs, q, cpu)
        with self.assertRaises(FloatingPointError):
            c039_qmc_covariance_pushforward(
                lambda x: x * float("nan"), means, covs, q, cpu)

        with _variant_env("H6-AR"):
            # Missing / wrong quadrature state fails closed.
            appr_noq = _fake_appr(None, covs.clone(), flag=True)
            ctl = _fake_controller(appr_noq, covs.mean(0),
                                   records=[{"task": 5, "n_old": C}], r1_task=5)
            with self.assertRaises(RuntimeError):
                c039_commit_slow_operator(ctl, means, covs, A)
            appr_pgq = _fake_appr(_FakeQuadrature(Z, mode="persistent"),
                                  covs.clone(), flag=True)
            ctl = _fake_controller(appr_pgq, covs.mean(0),
                                   records=[{"task": 5, "n_old": C}], r1_task=5)
            with self.assertRaises(RuntimeError):
                c039_commit_slow_operator(ctl, means, covs, A)
            appr = _fake_appr(q, covs.clone(), flag=True)
            ctl = _fake_controller(appr, covs.mean(0),
                                   records=[{"task": 5, "n_old": C}], r1_task=5)
            with self.assertRaises(RuntimeError):
                c039_commit_slow_operator(ctl, None, covs, A)
            with self.assertRaises(ValueError):
                c039_commit_slow_operator(ctl, means[:1], covs, A)

            # Zero transported operator: T=0 cannot be normalized.
            T_zero, _ = c039_qmc_covariance_pushforward(
                lambda x: torch.zeros_like(x), means, covs, q, cpu)
            self.assertEqual(float(T_zero.abs().max()), 0.0)
            with self.assertRaises(RuntimeError):
                c039_trace_normalize(T_zero)
            with self.assertRaises(RuntimeError):
                c039_commit_slow_operator(
                    ctl, means, covs, lambda x: torch.zeros_like(x))
            self.assertEqual(ctl._c039_tnsc_commit_count, 0)

            # Zero C_slow and zero post Sig fail closed.
            ctl_zero_c = _fake_controller(
                appr, torch.zeros(S, S), records=[{"task": 5, "n_old": C}], r1_task=5)
            with self.assertRaises(RuntimeError):
                c039_commit_slow_operator(ctl_zero_c, means, covs, A)
            appr_zero_sig = _fake_appr(q, torch.zeros(C, S, S), flag=True)
            ctl_zero_sig = _fake_controller(
                appr_zero_sig, covs.mean(0), records=[{"task": 5, "n_old": C}], r1_task=5)
            with self.assertRaises(RuntimeError):
                c039_commit_slow_operator(ctl_zero_sig, means, covs, A)
            # Non-finite post covs_raw fails closed.
            nan_raw = covs.clone(); nan_raw[0, 0, 0] = float("nan")
            appr_nan = _fake_appr(q, nan_raw, flag=True)
            ctl_nan = _fake_controller(
                appr_nan, covs.mean(0), records=[{"task": 5, "n_old": C}], r1_task=5)
            with self.assertRaises(FloatingPointError):
                c039_commit_slow_operator(ctl_nan, means, covs, A)
            # Missing post covs_raw fails closed.
            appr_noraw = _fake_appr(q, None, flag=True)
            ctl_noraw = _fake_controller(
                appr_noraw, covs.mean(0), records=[{"task": 5, "n_old": C}], r1_task=5)
            with self.assertRaises(RuntimeError):
                c039_commit_slow_operator(ctl_noraw, means, covs, A)

            # Near-PD covariance: safe-Cholesky jitter increments counters.
            ev = torch.linspace(0.3, 2.5, S)
            ev[0] = -1e-4
            Q = torch.eye(S)
            near_pd = (Q * ev) @ Q.t()
            covs_jit = covs.clone(); covs_jit[0] = near_pd
            appr_jit = _fake_appr(q, covs_jit.clone(), flag=True)
            recs_jit = [{"task": 5, "n_old": C}]
            ctl_jit = _fake_controller(appr_jit, covs_jit.mean(0),
                                       records=recs_jit, r1_task=5)
            rec_jit = c039_commit_slow_operator(ctl_jit, means, covs_jit, A)
            self.assertGreaterEqual(rec_jit["c039_tnsc_jitter_count"], 1)
            self.assertEqual(recs_jit[0]["c039_tnsc_jitter_count"],
                             rec_jit["c039_tnsc_jitter_count"])
            self.assertGreater(rec_jit["c039_tnsc_jitter_max"], 0.0)
            self.assertAlmostEqual(rec_jit["c039_tnsc_trace_after"], 1.0, delta=2e-5)

            # Strongly indefinite covariance: eigendecomposition fallback path.
            ev2 = torch.linspace(0.3, 2.5, S)
            ev2[0] = -1.0
            ind = (torch.eye(S) * ev2) @ torch.eye(S).t()
            covs_fb = covs.clone(); covs_fb[1] = ind
            appr_fb = _fake_appr(q, covs_fb.clone(), flag=True)
            recs_fb = [{"task": 5, "n_old": C}]
            ctl_fb = _fake_controller(appr_fb, covs_fb.mean(0),
                                      records=recs_fb, r1_task=5)
            rec_fb = c039_commit_slow_operator(ctl_fb, means, covs_fb, A)
            self.assertGreaterEqual(rec_fb["c039_tnsc_fallback_count"], 1)
            self.assertGreaterEqual(rec_fb["c039_tnsc_jitter_count"], 1)
            self.assertEqual(recs_fb[0]["c039_tnsc_fallback_count"], 1)
            self.assertAlmostEqual(rec_fb["c039_tnsc_trace_after"], 1.0, delta=2e-5)
            self.assertGreaterEqual(float(torch.linalg.eigvalsh(
                c039_sym(ctl_fb.C_slow)).min()), -C039_PSD_ATOL)

    # 8 -------------------------------------------------------------------
    def test_config_enablement_and_parent_parity(self):
        self.assertFalse(H6InvariantConfig().use_qmc_slow_operator_transport)
        self.assertTrue(candidate_h6_config("H6-AR").use_qmc_slow_operator_transport)
        self.assertIsNone(candidate_h6_config("legacy"))
        for cid in ("C015", "QMC-GC", "QMC-GC-C003", "PGQ", "C003", "C016"):
            cfg = candidate_h6_config(cid)
            self.assertFalse(getattr(cfg, "use_qmc_slow_operator_transport", False), cid)

        # build() keeps the exact parent C_slow recurrence (no C039 branch).
        build_src = inspect.getsource(LEBTController.build)
        self.assertIn(
            "self.C_slow = Sig_n if self.C_slow is None else self.tau * self.C_slow + (1.0 - self.tau) * Sig_n",
            build_src)
        self.assertNotIn("c039", build_src.lower())
        # Routed wrapper forward is unchanged.
        self.assertIn("return x + (self.net(x) - x) @ self.P",
                      inspect.getsource(LEBTSpectralTransport.forward))
        # One guarded commit call after the QMC-GC adapt record.
        routed_src = inspect.getsource(LEBTAppr._adapt_routed)
        self.assertIn(
            "if c039_enabled(self):\n                self._c039_finish_slow_transport(old_means, old_covs, A_g)",
            routed_src)
        self.assertLess(routed_src.index('_pgq.record_task(int(t), "adapt"'),
                        routed_src.index("self._c039_finish_slow_transport(old_means, old_covs, A_g)"))
        self.assertEqual(
            routed_src.count("self._c039_finish_slow_transport(old_means, old_covs, A_g)"), 1)

        # Disabled commit: returns None, no A_g call, C_slow untouched.
        S, C, N = 8, 2, 128
        q = _FakeQuadrature(_exact_whitened_z(N, S, seed=113))
        means, covs = _means(S, C, seed=127), _spd_covs(S, C, seed=131)
        C0 = torch.diag(torch.linspace(0.05, 0.2, S))
        raising = _RaisingMap()
        for env_val, flag in (("H6-AR", False), ("legacy", True), ("C015", True)):
            appr = _fake_appr(q, covs.clone(), flag=flag)
            ctl = _fake_controller(appr, C0.clone(),
                                   records=[{"task": 5, "n_old": C}], r1_task=5)
            with _variant_env(env_val):
                out = c039_commit_slow_operator(ctl, means, covs, raising)
            self.assertIsNone(out)
            self.assertTrue(bool(torch.equal(ctl.C_slow, C0)))
            self.assertEqual(ctl._c039_tnsc_commit_count, 0)
            self.assertIsNone(ctl._c039_tnsc_last_record)
            self.assertNotIn("c039_tnsc_applied", ctl.records[0])
        self.assertEqual(raising.calls, 0)

    # extra: helper purity / trace normalization edge ----------------------
    def test_trace_normalize_purity_and_edges(self):
        M = torch.tensor([[2.0, 1.0], [0.0, 2.0]])
        M0 = M.clone()
        out, tr = c039_trace_normalize(M)
        self.assertTrue(bool(torch.equal(M, M0)))
        self.assertAlmostEqual(tr, 4.0, places=6)
        self.assertTrue(bool(torch.allclose(out, c039_sym(M) / 4.0, atol=1e-7)))
        self.assertAlmostEqual(float(torch.diagonal(out).sum()), 1.0, places=6)
        with self.assertRaises(RuntimeError):
            c039_trace_normalize(torch.zeros(2, 2))
        with self.assertRaises(RuntimeError):
            c039_trace_normalize(torch.eye(2) * (C039_TRACE_EPS / 4.0))
        with self.assertRaises(FloatingPointError):
            c039_trace_normalize(torch.tensor([[float("nan"), 0.0], [0.0, 1.0]]))
        self.assertTrue(bool(torch.allclose(c039_sym(M), torch.tensor(
            [[2.0, 0.5], [0.5, 2.0]]), atol=1e-7)))


if __name__ == "__main__":
    unittest.main(verbosity=2)

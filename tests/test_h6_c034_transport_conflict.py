"""C034: per-sample transport-conflict projection for APG (TCP-APG) tests.

Covers C034 Verification Contract items 1-7 plus an end-to-end CPU check of the
real ``bicyc_apg.Appr.train_backbone`` loop on a tiny synthetic model.  No formal
training, dataset download or GPU requirement is involved.
"""
import copy
import json
import math
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import bicyc_apg as bicyc_apg_mod  # noqa: E402
from approach.apg_geometry import (  # noqa: E402
    APG,
    EventCapture,
    project_transport_conflict_rows,
    route_gradient,
    route_transport_conflict_gradient,
    TransportConflictPrecondition,
)
from approach.bicyc import Appr as OfficialAppr  # noqa: E402
from approach.bicyc_apg import Appr as APGAppr  # noqa: E402
from approach.criterions.ce import CE  # noqa: E402
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig, H6InvariantHooks  # noqa: E402


C034_KEYS = (
    "c034_transport_conflict_calls",
    "c034_transport_conflict_rows",
    "c034_transport_conflict_active_rows",
    "c034_transport_conflict_removed_norm",
    "c034_transport_conflict_plastic_norm_before",
    "c034_transport_conflict_plastic_norm_after",
    "c034_transport_conflict_transport_norm",
    "c034_transport_conflict_post_dot_violation",
)


def _bare_appr(enabled=True, apg_mode="plastic"):
    appr = object.__new__(APGAppr)
    appr.apg_mode = apg_mode
    appr.apg_beta = 1.0
    appr.apg_seed = 0
    appr.apg_diag_path = ""
    appr.apg_horizon_tasks = 1.0
    appr.apg_stage = "TEST"
    appr.apg_start_task = 1
    appr.apg_end_task = 999999
    appr.apg_onset = "fixed"
    appr.apg_onset_classes = 0
    appr.apg_epoch_start = 0
    appr.apg_epoch_end = 999999
    appr._apg_epoch = 0
    appr.apg_subspace = -1
    appr.apg_late_start = 999999
    appr.apg_late_scale = 1.0
    appr.apg_refresh_mode = "fixed"
    appr.apg_refresh = 10
    appr.apg_refresh_n = 340
    appr.apg_free_gain = 0.5
    appr.apg_top_k_override = 0
    appr._apg_refresh = 10
    appr._apg_refresh_n = 0
    appr._routed_batches = 0
    appr._route_calls = 0
    appr._apg = None
    appr._apg_event = None
    appr._apg_q = None
    appr._apg_q_matrix = None
    appr._apg_diag_fh = None
    appr._apg_last_q = None
    appr._apg_prev_P = None
    appr._apg_batches_per_task = None
    appr._apg_rho = None
    appr._apg_alpha = None
    appr._apg_top_k = None
    appr._apg_group_metrics = None
    appr._apg_group_snapshot = None
    appr._apg_group_names = []
    appr._func_ckpt_dir = ""
    appr._func_ckpt_epochs = set()
    appr._func_ckpt_count = 0
    appr._glia_action = None
    appr._glia40 = None
    appr._glia = None
    appr.S = 4
    appr.nepochs = 2
    appr._c034_reset_task()
    cfg = H6InvariantConfig(use_apg_transport_conflict_projection=bool(enabled))
    appr._h6_hooks = H6InvariantHooks(cfg)
    return appr


class TestC034ProjectionMath(unittest.TestCase):
    def test_01_closed_form_rows(self):
        H = torch.tensor([[-2.0, 1.0], [1.0, 1.0], [0.0, 0.0]], dtype=torch.float64)
        T = torch.tensor([[1.0, 0.0], [1.0, 0.0], [0.0, 0.0]], dtype=torch.float64)
        H0, T0 = H.clone(), T.clone()
        Q, st = project_transport_conflict_rows(H, T)
        expected = torch.tensor([[0.0, 1.0], [1.0, 1.0], [0.0, 0.0]], dtype=torch.float64)
        self.assertTrue(torch.allclose(Q, expected, atol=1e-12, rtol=1e-10))
        self.assertEqual(st["c034_transport_conflict_calls"], 1.0)
        self.assertEqual(st["c034_transport_conflict_rows"], 3.0)
        self.assertEqual(st["c034_transport_conflict_active_rows"], 1.0)
        self.assertLessEqual(st["c034_transport_conflict_post_dot_violation"], 1e-12)
        self.assertTrue(math.isfinite(st["c034_transport_conflict_removed_norm"]))
        self.assertGreater(st["c034_transport_conflict_removed_norm"], 0.0)
        self.assertTrue(torch.equal(H, H0) and torch.equal(T, T0))

        # Near-zero transport row (s_i = 1e-16 <= eps = 1e-12) must stay unchanged.
        Hn = torch.tensor([[-1.0, 0.5]], dtype=torch.float64)
        Tn = torch.tensor([[1e-8, 0.0]], dtype=torch.float64)
        Qn, stn = project_transport_conflict_rows(Hn, Tn)
        self.assertTrue(torch.equal(Qn, Hn))
        self.assertEqual(stn["c034_transport_conflict_active_rows"], 0.0)

    def test_02_per_sample_not_batch_cancellation(self):
        H = torch.tensor([[-1.0, 0.0], [10.0, 0.0]], dtype=torch.float64)
        T = torch.tensor([[1.0, 0.0], [1.0, 0.0]], dtype=torch.float64)
        self.assertGreater(float((H * T).sum()), 0.0)
        Q, st = project_transport_conflict_rows(H, T)
        self.assertTrue(torch.equal(Q[0], torch.tensor([0.0, 0.0], dtype=torch.float64)))
        self.assertTrue(torch.equal(Q[1], torch.tensor([10.0, 0.0], dtype=torch.float64)))
        self.assertEqual(st["c034_transport_conflict_active_rows"], 1.0)

    def test_03_projection_properties_random(self):
        for dtype in (torch.float32, torch.float64):
            torch.manual_seed(1234)
            H = torch.randn(128, 7, dtype=dtype)
            T = torch.randn(128, 7, dtype=dtype)
            T[5].zero_()
            T[10].mul_(1e-8)  # s ~ 1e-15 < eps
            H0, T0 = H.clone(), T.clone()
            Q, st = project_transport_conflict_rows(H, T)
            self.assertTrue(torch.equal(H, H0) and torch.equal(T, T0))

            dot = (H * T).sum(dim=1)
            s = (T * T).sum(dim=1)
            eligible = s > 1e-12
            active = eligible & (dot < 0.0)
            inactive = ~active
            self.assertEqual(st["c034_transport_conflict_active_rows"], float(active.sum()))
            # Inactive rows are bit-exactly unchanged.
            self.assertTrue(torch.equal(Q[inactive], H[inactive]))

            coeff = dot[active] / s[active]
            Q_ref = H[active] - coeff.unsqueeze(1) * T[active]
            atol = 1e-6 if dtype == torch.float32 else 1e-12
            rtol = 1e-5 if dtype == torch.float32 else 1e-10
            self.assertTrue(torch.allclose(Q[active], Q_ref, atol=atol, rtol=rtol))

            post = (Q * T).sum(dim=1)
            if dtype == torch.float32:
                tol = 1e-5 * (1.0 + Q.norm(dim=1) * T.norm(dim=1))
                self.assertTrue(bool((post[eligible] >= -tol[eligible]).all()),
                                f"min post dot={float(post[eligible].min())}")
            else:
                self.assertTrue(bool((post[eligible] >= -1e-12).all()))

            # Norm non-increase row-wise.
            hn = H.norm(dim=1)
            qn = Q.norm(dim=1)
            self.assertTrue(bool((qn <= hn + atol + rtol * hn).all()))
            self.assertLessEqual(st["c034_transport_conflict_plastic_norm_after"],
                                 st["c034_transport_conflict_plastic_norm_before"] + atol)

            # Correction parallel to t_i on active rows.
            diff = H[active] - Q[active]
            Ta = T[active]
            along = (diff * Ta).sum(dim=1) / s[active]
            perp = diff - along.unsqueeze(1) * Ta
            self.assertLess(float(perp.norm()), 1e-5 if dtype == torch.float32 else 1e-11)

            # Idempotence within roundoff tolerance.
            Q2, _ = project_transport_conflict_rows(Q, T)
            self.assertTrue(torch.allclose(Q2, Q, atol=atol, rtol=rtol))

            # Positive scaling properties (away from eps boundary).
            Q_scale_both, _ = project_transport_conflict_rows(3.0 * H, 3.0 * T)
            self.assertTrue(torch.allclose(Q_scale_both, 3.0 * Q, atol=atol, rtol=rtol))
            Q_scale_t, _ = project_transport_conflict_rows(H, 4.0 * T)
            self.assertTrue(torch.allclose(Q_scale_t[active], Q[active], atol=atol, rtol=rtol))

    def test_04_non_identity_p_autograd(self):
        x = torch.tensor([[2.0, 3.0]], dtype=torch.float64, requires_grad=True)
        P = torch.tensor([[4.0, 0.0], [0.0, 1.0]], dtype=torch.float64, requires_grad=True)
        probe_cls, probe_kd = {}, {}
        fc, fk = route_transport_conflict_gradient(
            x, P, probe_cls=probe_cls, probe_kd=probe_kd)
        self.assertTrue(torch.equal(fc, x))
        self.assertTrue(torch.equal(fk, x))
        grad_cls = torch.tensor([[-0.5, 1.0]], dtype=torch.float64)
        grad_kd = torch.tensor([[1.0, 0.0]], dtype=torch.float64)
        torch.autograd.backward([fc, fk], [grad_cls, grad_kd])
        # H = G P^T = (-2, 1), T = (1, 0) -> Q = (0, 1), Q + T = (1, 1).
        self.assertTrue(torch.allclose(x.grad, torch.tensor([[1.0, 1.0]], dtype=torch.float64),
                                       atol=1e-12, rtol=1e-10))
        self.assertIsNone(P.grad)
        self.assertEqual(probe_cls["c034_transport_conflict_active_rows"], 1.0)
        self.assertIn("before", probe_cls)
        self.assertIn("after", probe_cls)

        # Multi-row oracle with non-symmetric P.
        torch.manual_seed(99)
        x2 = torch.randn(5, 4, dtype=torch.float64, requires_grad=True)
        P2 = torch.randn(4, 4, dtype=torch.float64) + 2.0 * torch.eye(4, dtype=torch.float64)
        g1 = torch.randn(5, 4, dtype=torch.float64)
        g2 = torch.randn(5, 4, dtype=torch.float64)
        a, b = route_transport_conflict_gradient(x2, P2)
        torch.autograd.backward([a, b], [g1, g2])
        H = g1 @ P2.t()
        Q_ref, _ = project_transport_conflict_rows(H, g2)
        self.assertTrue(torch.allclose(x2.grad, Q_ref + g2, atol=1e-12, rtol=1e-10))

    def test_05_zero_none_malformed_dtype_empty(self):
        H = torch.randn(6, 4, dtype=torch.float32)
        Tz = torch.zeros_like(H)
        Qz, stz = project_transport_conflict_rows(H, Tz)
        self.assertTrue(torch.equal(Qz, H))
        self.assertEqual(stz["c034_transport_conflict_active_rows"], 0.0)

        # Zero plastic -> transport only (through real autograd node).
        x = torch.randn(3, 2, requires_grad=True, dtype=torch.float64)
        P = torch.eye(2, dtype=torch.float64)
        fc, fk = route_transport_conflict_gradient(x, P)
        gt = torch.tensor([[1.0, -2.0], [0.5, 0.5], [-1.0, 3.0]], dtype=torch.float64)
        torch.autograd.backward([fc, fk], [torch.zeros_like(gt), gt])
        self.assertTrue(torch.allclose(x.grad, gt, atol=1e-12, rtol=1e-10))

        # Unused-output None: only fc used -> grad_kd is None -> T = 0 -> inherited APG H.
        x1 = torch.randn(4, 3, dtype=torch.float64, requires_grad=True)
        a1, _b1 = route_transport_conflict_gradient(x1, torch.eye(3, dtype=torch.float64))
        g1 = torch.randn(4, 3, dtype=torch.float64)
        (a1 * g1).sum().backward()
        self.assertTrue(torch.allclose(x1.grad, g1, atol=1e-12, rtol=1e-10))

        # Only fk used -> grad_cls is None -> H = 0 -> T untouched.
        x2 = torch.randn(4, 3, dtype=torch.float64, requires_grad=True)
        _a2, b2 = route_transport_conflict_gradient(x2, torch.eye(3, dtype=torch.float64))
        g2 = torch.randn(4, 3, dtype=torch.float64)
        (b2 * g2).sum().backward()
        self.assertTrue(torch.allclose(x2.grad, g2, atol=1e-12, rtol=1e-10))

        # Both upstream None -> RuntimeError.
        ctx = types.SimpleNamespace(saved_tensors=(torch.eye(2, dtype=torch.float64),),
                                    probe_cls=None, probe_kd=None, eps=1e-12)
        with self.assertRaises(RuntimeError):
            TransportConflictPrecondition.backward(ctx, None, None)

        # Malformed inputs.
        with self.assertRaises(ValueError):
            project_transport_conflict_rows(torch.randn(4), torch.randn(4))
        with self.assertRaises(ValueError):
            project_transport_conflict_rows(torch.randn(4, 3), torch.randn(4, 4))
        with self.assertRaises(ValueError):
            project_transport_conflict_rows(torch.randn(4, 3, dtype=torch.float32),
                                            torch.randn(4, 3, dtype=torch.float64))
        for bad_eps in (0.0, -1e-12, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                project_transport_conflict_rows(H, H, eps=bad_eps)
        bad = H.clone()
        bad[0, 0] = float("nan")
        with self.assertRaises(FloatingPointError):
            project_transport_conflict_rows(bad, H)
        bad2 = H.clone()
        bad2[1, 1] = float("inf")
        with self.assertRaises(FloatingPointError):
            project_transport_conflict_rows(H, bad2)
        with self.assertRaises(ValueError):
            route_transport_conflict_gradient(torch.randn(4), torch.eye(4))
        with self.assertRaises(ValueError):
            route_transport_conflict_gradient(torch.randn(3, 4), torch.eye(5))
        Pnan = torch.eye(4)
        Pnan[0, 0] = float("nan")
        with self.assertRaises(FloatingPointError):
            route_transport_conflict_gradient(torch.randn(3, 4), Pnan)
        if torch.cuda.is_available():
            with self.assertRaises(ValueError):
                project_transport_conflict_rows(torch.randn(2, 2, device="cuda"), H[:2, :2])

        # Empty input.
        He = torch.zeros(0, 4, dtype=torch.float64)
        Te = torch.zeros(0, 4, dtype=torch.float64)
        Qe, ste = project_transport_conflict_rows(He, Te)
        self.assertEqual(tuple(Qe.shape), (0, 4))
        self.assertEqual(ste["c034_transport_conflict_calls"], 1.0)
        self.assertEqual(ste["c034_transport_conflict_rows"], 0.0)
        self.assertEqual(ste["c034_transport_conflict_active_rows"], 0.0)
        for v in ste.values():
            self.assertTrue(math.isfinite(v))

        xe = torch.randn(0, 3, dtype=torch.float64, requires_grad=True)
        ae, be = route_transport_conflict_gradient(xe, torch.eye(3, dtype=torch.float64))
        (ae.sum() + be.sum()).backward()
        self.assertEqual(tuple(xe.grad.shape), (0, 3))

        # dtype preservation and non-contiguous / no input mutation.
        for dt in (torch.float16, torch.bfloat16, torch.float32, torch.float64):
            base = torch.randn(5, 8, dtype=torch.float32).to(dt)
            base_t = torch.randn(5, 8, dtype=torch.float32).to(dt)
            base0, base_t0 = base.clone(), base_t.clone()
            Qd, std = project_transport_conflict_rows(base, base_t)
            self.assertEqual(Qd.dtype, dt)
            self.assertEqual(Qd.device, base.device)
            self.assertTrue(torch.equal(base, base0) and torch.equal(base_t, base_t0))
            self.assertTrue(math.isfinite(std["c034_transport_conflict_removed_norm"]))

    def test_05b_dtype_and_parity_through_node(self):
        # Float16/bfloat16 through node: grad returned in input dtype.
        for dt in (torch.float16, torch.bfloat16, torch.float32, torch.float64):
            x = torch.randn(4, 3, dtype=dt, requires_grad=True)
            P = torch.eye(3, dtype=torch.float32)
            fc, fk = route_transport_conflict_gradient(x, P)
            loss = fc.float().pow(2).sum() + fk.float().pow(2).sum()
            loss.backward()
            self.assertEqual(x.grad.dtype, dt)
            self.assertTrue(bool(torch.isfinite(x.grad.float()).all()))


@unittest.skipIf(not torch.cuda.is_available(), "CUDA not available")
class TestC034CudaFloat32(unittest.TestCase):
    def test_cuda_float32_projection_and_autograd(self):
        H = torch.tensor([[-2.0, 1.0], [1.0, 1.0], [0.0, 0.0]], device="cuda", dtype=torch.float32)
        T = torch.tensor([[1.0, 0.0], [1.0, 0.0], [0.0, 0.0]], device="cuda", dtype=torch.float32)
        Q, st = project_transport_conflict_rows(H, T)
        self.assertEqual(Q.device.type, "cuda")
        self.assertEqual(Q.dtype, torch.float32)
        self.assertTrue(torch.allclose(Q, torch.tensor([[0.0, 1.0], [1.0, 1.0], [0.0, 0.0]], device="cuda"),
                                      atol=1e-6, rtol=1e-5))
        self.assertEqual(st["c034_transport_conflict_active_rows"], 1.0)

        x = torch.tensor([[2.0, 3.0]], device="cuda", dtype=torch.float32, requires_grad=True)
        P = torch.diag(torch.tensor([4.0, 1.0], device="cuda", dtype=torch.float32))
        fc, fk = route_transport_conflict_gradient(x, P)
        torch.autograd.backward([fc, fk], [torch.tensor([[-0.5, 1.0]], device="cuda"),
                                          torch.tensor([[1.0, 0.0]], device="cuda")])
        self.assertTrue(torch.allclose(x.grad, torch.tensor([[1.0, 1.0]], device="cuda"),
                                      atol=1e-6, rtol=1e-5))


class TestC034DispatchAndTelemetry(unittest.TestCase):
    def test_06_config_flags_h6_ar_only(self):
        self.assertTrue(candidate_h6_config("H6-AR").use_apg_transport_conflict_projection)
        self.assertFalse(H6InvariantConfig().use_apg_transport_conflict_projection)
        self.assertFalse(candidate_h6_config("QMC-GC").use_apg_transport_conflict_projection)
        self.assertFalse(candidate_h6_config("QMC-GC-C003").use_apg_transport_conflict_projection)
        for cid in candidate_h6_config_ids():
            cfg = candidate_h6_config(cid)
            if cid == "H6-AR":
                self.assertTrue(cfg.use_apg_transport_conflict_projection)
            elif cfg is not None:
                self.assertFalse(cfg.use_apg_transport_conflict_projection, cid)

    def test_06_flag_false_parity_with_parent_two_route(self):
        appr = _bare_appr(enabled=False, apg_mode="plastic")
        torch.manual_seed(11)
        P_np = np.array([[1.2, 0.3, 0.0, 0.1],
                         [0.0, 0.7, 0.2, 0.0],
                         [0.1, 0.0, 1.5, 0.2],
                         [0.0, 0.1, 0.0, 0.9]], dtype=np.float64)
        base = torch.randn(8, 4, dtype=torch.float64)
        g_cls = torch.randn(8, 4, dtype=torch.float64)
        g_kd = torch.randn(8, 4, dtype=torch.float64)

        f_off = base.clone().requires_grad_(True)
        with mock.patch.object(bicyc_apg_mod, "route_transport_conflict_gradient",
                               side_effect=AssertionError("C034 route must not run")) as spy:
            fc, fk, pc, pk, handles = appr._route_features(f_off, 2, P_np)
            ((fc * g_cls).sum() + (fk * g_kd).sum()).backward()
            self.assertFalse(spy.called)
        for h in handles:
            h.remove()
        self.assertEqual(len(handles), 1)  # parent plastic branch registers kd hook

        f_ref = base.clone().requires_grad_(True)
        P_t = torch.as_tensor(P_np, device=f_ref.device, dtype=f_ref.dtype)
        ref_cls = route_gradient(f_ref, P_t, {})
        ref_kd = f_ref.view_as(f_ref)
        ((ref_cls * g_cls).sum() + (ref_kd * g_kd).sum()).backward()
        self.assertTrue(torch.equal(f_off.grad, f_ref.grad))
        self.assertEqual(appr._c034_task["calls"], 0.0)
        # Accumulate is a no-op when disabled.
        appr._c034_accumulate({C034_KEYS[0]: 1.0})
        self.assertEqual(appr._c034_task["calls"], 0.0)

    def test_06_gate_closed_branches_never_invoke_c034(self):
        cases = [
            ("task0", 0, dict(apg_start_task=0), True, 0, 0, 999999),
            ("detached", 2, dict(apg_start_task=1), False, 0, 0, 999999),
            ("task_window", 2, dict(apg_start_task=6), True, 0, 0, 999999),
            ("onset_never", 2, dict(apg_start_task=1, apg_onset="never"), True, 0, 0, 999999),
            ("epoch_window", 2, dict(apg_start_task=1, apg_epoch_start=5, apg_epoch_end=8), True, 2, 5, 8),
        ]
        for name, t, attrs, req_grad, ep, es, ee in cases:
            with self.subTest(case=name):
                appr = _bare_appr(enabled=True, apg_mode="plastic")
                for k, v in attrs.items():
                    setattr(appr, k, v)
                appr._apg_epoch = ep
                features = torch.randn(4, 4, dtype=torch.float64, requires_grad=req_grad)
                with mock.patch.object(bicyc_apg_mod, "route_transport_conflict_gradient",
                                       side_effect=AssertionError("C034 route must not run")) as spy:
                    fc, fk, pc, pk, handles = appr._route_features(features, t, np.eye(4))
                    self.assertFalse(spy.called)
                self.assertIs(fc, features)
                self.assertIs(fk, features)
                self.assertEqual(handles, [])
                self.assertEqual(pc, {})
                appr._c034_accumulate(pc)
                self.assertEqual(appr._c034_task["calls"], 0.0)

    def test_06_open_branch_and_mode_guard_and_aligned_parity(self):
        appr = _bare_appr(enabled=True, apg_mode="plastic")
        appr.apg_start_task = 1
        x = torch.randn(5, 3, dtype=torch.float64, requires_grad=True)
        P_np = np.diag([2.0, 0.5, 1.5])
        fc, fk, pc, pk, handles = appr._route_features(x, 2, P_np)
        self.assertEqual(handles, [])
        self.assertTrue(torch.equal(fc, x) and torch.equal(fk, x))
        # Choose g_kd = P^T g_cls so H = P^T g_cls and T = H -> all rows non-conflicting.
        P_t = torch.as_tensor(P_np, dtype=torch.float64)
        g_cls = torch.randn(5, 3, dtype=torch.float64)
        g_kd = g_cls @ P_t.t()
        torch.autograd.backward([fc, fk], [g_cls, g_kd])
        expected = g_cls @ P_t.t() + g_kd
        self.assertTrue(torch.allclose(x.grad, expected, atol=1e-12, rtol=1e-10))
        self.assertEqual(pc["c034_transport_conflict_active_rows"], 0.0)

        # Non-plastic branch with C034 enabled fails closed.
        appr_all = _bare_appr(enabled=True, apg_mode="all")
        with self.assertRaises(RuntimeError):
            appr_all._route_features(torch.randn(4, 4, requires_grad=True), 2, np.eye(4))

    def test_07_counter_oracle_reset_and_jsonl_emission(self):
        appr = _bare_appr(enabled=True, apg_mode="plastic")
        appr.apg_start_task = 1
        x = torch.zeros(3, 2, dtype=torch.float64, requires_grad=True)
        grad_cls = torch.tensor([[-2.0, 1.0], [1.0, 1.0], [0.0, 0.0]], dtype=torch.float64)
        grad_kd = torch.tensor([[1.0, 0.0], [1.0, 0.0], [0.0, 0.0]], dtype=torch.float64)
        fc, fk, pc, pk, handles = appr._route_features(x, 1, np.eye(2))
        self.assertEqual(handles, [])
        torch.autograd.backward([fc, fk], [grad_cls, grad_kd])
        appr._c034_accumulate(pc)

        self.assertEqual(appr._c034_task["calls"], 1.0)
        self.assertEqual(appr._c034_task["rows"], 3.0)
        self.assertEqual(appr._c034_task["active_rows"], 1.0)
        self.assertTrue(math.isfinite(appr._c034_task["removed_norm"]))
        self.assertGreater(appr._c034_task["plastic_before"], appr._c034_task["plastic_after"])
        self.assertLessEqual(appr._c034_task["post_dot_violation"], 1e-12)

        end_rec = appr._c034_task_end_record(1)
        self.assertEqual(end_rec["event"], "h6_c034_transport_conflict")
        self.assertEqual(end_rec["phase"], "task_end")
        self.assertAlmostEqual(end_rec["c034_transport_conflict_fraction"], 1.0 / 3.0, places=12)
        self.assertAlmostEqual(
            end_rec["c034_transport_conflict_norm_ratio"],
            end_rec["c034_transport_conflict_plastic_norm_after"]
            / end_rec["c034_transport_conflict_plastic_norm_before"],
            places=12,
        )
        for k in C034_KEYS:
            self.assertIn(k, end_rec)
            self.assertTrue(math.isfinite(end_rec[k]))

        # Batch record carries C034 fields when present and never overwrites parent keys.
        appr.S = 2
        appr._apg = APG(2)
        P_np = np.eye(2)
        b_rec = appr._apg_batch_record(1, 0, 0, np.zeros(2), P_np, pc, pk, 0)
        for k in C034_KEYS:
            self.assertIn(k, b_rec)
            self.assertEqual(b_rec[k], float(pc[k]))
        self.assertEqual(b_rec["grad_cls_norm_before"], float(pc["before"]))
        pc_plain = {"before": 1.0, "after": 0.5}
        b_rec2 = appr._apg_batch_record(1, 0, 1, np.zeros(2), P_np, pc_plain, pk, 0)
        for k in C034_KEYS:
            self.assertNotIn(k, b_rec2)

        # Real _apg_emit path writes a parseable JSONL record.
        with tempfile.TemporaryDirectory() as tmp:
            diag_file = Path(tmp) / "diag" / "apg_s0.jsonl"
            appr.apg_diag_path = str(diag_file)
            appr._apg_emit(end_rec)
            if appr._apg_diag_fh is not None:
                appr._apg_diag_fh.close()
                appr._apg_diag_fh = None
            lines = [json.loads(line) for line in diag_file.read_text(encoding="utf-8").splitlines()
                     if line.strip()]
            matched = [r for r in lines if r.get("event") == "h6_c034_transport_conflict"]
            self.assertEqual(len(matched), 1)
            self.assertEqual(matched[0]["c034_transport_conflict_active_rows"], 1.0)

        # Task reset zeros the ledger, including through real pre_train_process.
        with mock.patch.object(OfficialAppr, "pre_train_process", return_value=None):
            loader = types.SimpleNamespace(batch_size=2, dataset=list(range(8)))
            appr.pre_train_process(0, loader)
            self.assertTrue(all(v == 0.0 for v in appr._c034_task.values()))
            appr._c034_task["calls"] = 9.0
            appr.pre_train_process(1, loader)
            self.assertTrue(all(v == 0.0 for v in appr._c034_task.values()))


class TestC034TrainBackboneIntegration(unittest.TestCase):
    def _make_full_appr(self, enabled, tmpdir):
        torch.manual_seed(2026)
        appr = _bare_appr(enabled=enabled, apg_mode="plastic")
        S = 4
        appr.S = S
        appr.multiplier = 2
        appr.device = torch.device("cpu")
        appr.nepochs = 2
        appr.apg_start_task = 1
        appr.apg_start_task = 1
        appr.apg_end_task = 999999
        appr.is_rotation = False
        appr.task_offset = [0, 2, 4]
        appr.lr_backbone = 0.01
        appr.lr_adapter = 0.01
        appr.lr = 0.01
        appr.DA_lr = 0.0
        appr.DA_wd = 0.0
        appr.wd = 0.0
        appr.pretrained = False
        appr.alpha = 0.1
        appr.beta = 0.5
        appr.rho_ce = 0.0
        appr.lambda_fp_ce = 0.0
        appr.lambda_bi = 2.95
        appr.lambda_cycle = 0.5
        appr.lambda_pair = 0.0
        appr.pair_preserve = False
        appr.criterion = CE
        appr.model = nn.Linear(6, S, bias=False)
        appr.old_model = copy.deepcopy(appr.model).eval()
        for p in appr.old_model.parameters():
            p.requires_grad_(False)
        appr._build_mlp = OfficialAppr._build_mlp.__get__(appr, type(appr))
        appr.get_optimizer = OfficialAppr.get_optimizer.__get__(appr, type(appr))
        appr.distill_bidirectional = OfficialAppr.distill_bidirectional.__get__(appr, type(appr))
        appr._apg = APG(S, rho=0.9, alpha=0.5, beta=1.0, refresh=2, top_k=2, free_gain=0.5)
        # Non-identity symmetric P to exercise real APG multiplication.
        appr._apg.K = np.diag([0.5, 2.0, 1.0, 0.2]).astype(np.float64)
        appr._apg.refresh_operator()
        appr._apg_event = EventCapture(S)
        appr._apg_rho = appr._apg.rho
        appr._apg_alpha = appr._apg.alpha
        appr._apg_top_k = appr._apg.top_k
        appr.apg_diag_path = str(Path(tmpdir) / ("on_apg_s0.jsonl" if enabled else "off_apg_s0.jsonl"))

        g = torch.Generator().manual_seed(314)
        xs = torch.randn(16, 6, generator=g)
        ys = torch.randint(2, 4, (16,), generator=g)  # global labels 2,3 for t=1 (offset=2)
        ds = torch.utils.data.TensorDataset(xs, ys)
        trn = torch.utils.data.DataLoader(ds, batch_size=8, shuffle=False, num_workers=0)
        val = torch.utils.data.DataLoader(ds, batch_size=8, shuffle=False, num_workers=0)
        return appr, trn, val

    def test_train_backbone_on_emits_exactly_one_complete_task_end_record(self):
        for enabled in (True, False):
            with self.subTest(enabled=enabled), tempfile.TemporaryDirectory() as tmp:
                appr, trn, val = self._make_full_appr(enabled, tmp)
                env = dict(os.environ)
                env.pop("GLIA_STAGE_A_PATH", None)
                env.pop("GLIA_R358_DIAG_PATH", None)
                env.pop("GLIA_R358_PATH", None)
                with mock.patch.dict(os.environ, env, clear=True), \
                        mock.patch("approach.bicyc_apg.r358_diag.enabled", return_value=False):
                    appr.train_backbone(1, trn, val, 2)
                if appr._apg_diag_fh is not None:
                    appr._apg_diag_fh.close()
                    appr._apg_diag_fh = None

                path = Path(appr.apg_diag_path)
                self.assertTrue(path.is_file())
                records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
                           if line.strip()]
                c_recs = [r for r in records if r.get("event") == "h6_c034_transport_conflict"]
                # Save a copy of the sample JSONL for outer engineering evidence.
                sample_out = os.environ.get("C034_SAMPLE_JSONL_DIR", "")
                if sample_out:
                    dst = Path(sample_out) / Path(appr.apg_diag_path).name
                    dst.write_bytes(path.read_bytes())

                if enabled:
                    self.assertEqual(len(c_recs), 1)
                    r = c_recs[0]
                    self.assertEqual(r["phase"], "task_end")
                    self.assertEqual(r["task"], 1)
                    # 2 epochs * 2 batches/epoch = 4 eligible backwards, B=8 rows each.
                    self.assertEqual(r["c034_transport_conflict_calls"], 4.0)
                    self.assertEqual(r["c034_transport_conflict_rows"], 32.0)
                    self.assertTrue(r["c034_inherited_task_gate_open"])
                    self.assertGreaterEqual(r["c034_transport_conflict_active_rows"], 0.0)
                    self.assertLessEqual(r["c034_transport_conflict_active_rows"], 32.0)
                    self.assertLessEqual(
                        r["c034_transport_conflict_plastic_norm_after"],
                        r["c034_transport_conflict_plastic_norm_before"] + 1e-4)
                    self.assertLessEqual(r["c034_transport_conflict_post_dot_violation"], 1e-4)
                    self.assertAlmostEqual(
                        r["c034_transport_conflict_fraction"],
                        r["c034_transport_conflict_active_rows"] / 32.0, places=12)
                    # Sampled batch records carry C034 fields too.
                    b_recs = [b for b in records if b.get("event") == "batch" and b.get("batch") == 0]
                    self.assertTrue(b_recs)
                    self.assertIn("c034_transport_conflict_calls", b_recs[0])
                else:
                    self.assertEqual(len(c_recs), 0)
                    self.assertEqual(appr._c034_task["calls"], 0.0)


if __name__ == "__main__":
    unittest.main()

"""Verification contract for C045: bypass-detached new-to-old spectral distillation."""
from __future__ import annotations

import unittest
from types import SimpleNamespace

import torch
import torch.nn as nn
import torch.nn.functional as F

from approach.bicyc_lebt import Appr as LEBTAppr
from approach.glia61.config import candidate_h6_config
from approach.h6_invariant_ops import bypass_detached_residual_map
from approach.lebt_controller import LEBTSpectralTransport


def _psd_router(d: int = 12, floor: float = 0.15, seed: int = 0) -> torch.Tensor:
    g = torch.Generator().manual_seed(seed)
    a = torch.randn(d, d, generator=g, dtype=torch.float32)
    q, _ = torch.linalg.qr(a)
    vals = torch.linspace(floor, 1.0, d)
    p = (q * vals) @ q.t()
    return 0.5 * (p + p.t())


def _make_mlp(d: int = 12, h: int = 20, seed: int = 0) -> nn.Sequential:
    torch.manual_seed(seed)
    return nn.Sequential(nn.Linear(d, h), nn.GELU(), nn.Linear(h, d))


class _FakeCtl:
    def __init__(self, s: int = 12, seed: int = 0):
        self.P_A = _psd_router(s, 0.15, seed)
        self.P_D = _psd_router(s, 0.15, seed + 1)
        self.U_old = torch.eye(s)
        self.U_new = torch.eye(s)
        self.W_cyc = torch.ones(s)
        self.W_cyc_new = torch.ones(s)
        self.ecafr = False
        self.ecafr2 = False
        self.ecafr3 = False
        self.ecafr_dadd = False
        self.ecafr_drel = False
        self.ecafr_crel = False
        self._transport_metric = None
        self._posterior_transport = None
        self._angular_transport = False
        self._ecafr_stats = None
        self.logged = 0

    def wrap(self, net, which):
        return LEBTSpectralTransport(net, self.P_D if which == "D" else self.P_A)

    def _laa_batch(self, *args):
        return None

    def ecaf_batch(self, *args):
        return None

    def glial_step(self, *args):
        return None

    def ecaf_engram_loss(self, *args):
        return None

    def log_cycle(self, *args):
        self.logged += 1


def _make_routed_obj(flag: bool, s: int = 12, seed: int = 0):
    obj = LEBTAppr.__new__(LEBTAppr)
    obj.S = s
    obj.device = torch.device("cpu")
    obj._lebt = _FakeCtl(s=s, seed=seed)
    obj._h6_cfg = SimpleNamespace(use_bypass_detached_d_transport=flag)
    obj._h6_hooks = None
    obj._glia40 = None
    obj.old_model = _make_mlp(s, 2 * s, seed + 10).eval()
    for p in obj.old_model.parameters():
        p.requires_grad_(False)
    obj.means = torch.randn(4, s, generator=torch.Generator().manual_seed(seed + 3))
    obj.lambda_bi = 2.95
    obj.lambda_cycle = 2.0
    obj.pair_preserve = True
    obj.lambda_pair = 0.05
    obj.tctc_geom = 0.0
    obj.lebt_lambda_task_scales = None
    obj._bh = SimpleNamespace(scale=1.0)
    obj._frac_gain = lambda: 1.0
    obj._task_scale = lambda _t: 1.0
    obj._glia_action = None
    return obj


class TestC045BypassDetachedDistill(unittest.TestCase):
    def test_config_enabled_only_for_h6_ar(self):
        self.assertTrue(candidate_h6_config("H6-AR").use_bypass_detached_d_transport)
        self.assertFalse(candidate_h6_config("QMC-GC").use_bypass_detached_d_transport)
        self.assertFalse(candidate_h6_config("PGQ").use_bypass_detached_d_transport)
        self.assertFalse(candidate_h6_config("C003").use_bypass_detached_d_transport)

    def test_forward_and_loss_bit_identical_to_parent(self):
        s = 12
        P = _psd_router(s)
        net = _make_mlp(s)
        x = torch.randn(32, s, generator=torch.Generator().manual_seed(1))
        z_old = torch.randn(32, s, generator=torch.Generator().manual_seed(2))
        d_g = LEBTSpectralTransport(net, P)
        with torch.no_grad():
            parent = d_g(x)
            bds = bypass_detached_residual_map(net(x), x, P)
        self.assertTrue(torch.equal(parent, bds))
        z1 = x.clone().requires_grad_(True)
        z2 = x.clone().requires_grad_(True)
        loss_p = F.mse_loss(d_g(z1), z_old)
        loss_b = F.mse_loss(bypass_detached_residual_map(net(z2), z2, P), z_old)
        self.assertTrue(torch.equal(loss_p, loss_b))

    def test_distiller_parameter_gradients_unchanged(self):
        s = 12
        P = _psd_router(s)
        net1 = _make_mlp(s, seed=5)
        net2 = _make_mlp(s, seed=5)
        x = torch.randn(20, s, generator=torch.Generator().manual_seed(3))
        z_old = torch.randn(20, s, generator=torch.Generator().manual_seed(4))
        loss_p = F.mse_loss(LEBTSpectralTransport(net1, P)(x), z_old)
        loss_b = F.mse_loss(
            bypass_detached_residual_map(net2(x), x, P), z_old)
        gp = torch.autograd.grad(loss_p, list(net1.parameters()), retain_graph=True)
        gb = torch.autograd.grad(loss_b, list(net2.parameters()), retain_graph=True)
        for a, b in zip(gp, gb):
            self.assertLessEqual(float((a - b).abs().max()), 1e-7)

    def test_backbone_gradient_removes_exact_identity_bypass_term(self):
        s = 12
        P = _psd_router(s)
        net = _make_mlp(s, seed=7)
        x = torch.randn(16, s, generator=torch.Generator().manual_seed(5),
                        requires_grad=True)
        z_old = torch.randn(16, s, generator=torch.Generator().manual_seed(6))
        loss_p = F.mse_loss(LEBTSpectralTransport(net, P)(x), z_old)
        g_p = torch.autograd.grad(loss_p, x, retain_graph=True)[0]
        loss_b = F.mse_loss(
            bypass_detached_residual_map(net(x), x, P), z_old)
        g_b = torch.autograd.grad(loss_b, x, retain_graph=True)[0]
        e = (LEBTSpectralTransport(net, P)(x).detach() - z_old)
        expected_removed = (2.0 / x.numel()) * (e @ (torch.eye(s) - P).t())
        self.assertLessEqual(float((g_p - g_b - expected_removed).abs().max()), 1e-6)
        self.assertGreater(float((g_p - g_b).norm()), 1e-5)
        self.assertGreater(float(g_b.norm()), 1e-6)

    def test_full_open_mask_has_zero_removed_bypass_gradient(self):
        s = 8
        eye = torch.eye(s)
        net = _make_mlp(s)
        x = torch.randn(10, s, requires_grad=True)
        z_old = torch.randn(10, s)
        loss_p = F.mse_loss(LEBTSpectralTransport(net, eye)(x), z_old)
        g_p = torch.autograd.grad(loss_p, x, retain_graph=True)[0]
        loss_b = F.mse_loss(
            bypass_detached_residual_map(net(x), x, eye), z_old)
        g_b = torch.autograd.grad(loss_b, x)[0]
        # For P = I, x + (net(x)-x)P = net(x): Jacobian is J_D with I - P = 0.
        self.assertLessEqual(float((g_p - g_b).abs().max()), 1e-6)

    def test_identity_net_analytic_jacobian_is_p_only(self):
        s = 6
        P = _psd_router(s)
        x = torch.randn(7, s, requires_grad=True)
        z_old = torch.randn(7, s)
        # net(x) = x (identity linear map): BDS map = x_det + (x - x_det) P
        # has exact Jacobian J = P (bypass (I-P) removed -> J = P, not I).
        out = bypass_detached_residual_map(x, x, P)
        self.assertTrue(torch.equal(out, x.detach()))
        loss = F.mse_loss(out, z_old)
        gx = torch.autograd.grad(loss, x)[0]
        # Live variable is net(x)=x inside (net(x)-x_det): d(out)/d(x) = P only.
        e_live = out.detach() - z_old
        expected = (2.0 / x.numel()) * (e_live @ P.t())
        self.assertLessEqual(float((gx - expected).abs().max()), 1e-5)
        g_parent = torch.autograd.grad(F.mse_loss(x, z_old), x)[0]
        self.assertGreater(float((gx - g_parent).abs().max()), 1e-4)

    def test_bds_method_gating_and_record_and_flush(self):
        obj = LEBTAppr.__new__(LEBTAppr)
        records = []
        obj._apg_emit = records.append
        obj._h6_cfg = SimpleNamespace(use_bypass_detached_d_transport=True)
        ctl = SimpleNamespace(P_D=_psd_router(8))
        z = torch.randn(9, 8, requires_grad=True)
        z_old = torch.randn(9, 8)
        net = _make_mlp(8)
        d_g = LEBTSpectralTransport(net, ctl.P_D)
        out_on, on_flag = obj._c045_d_transport_map(ctl, d_g, net, z)
        self.assertTrue(on_flag)
        obj._c045_record_bds_batch(out_on, z_old, ctl.P_D)
        self.assertEqual(obj._c045_bds_task_acc["batches"], 1)
        # Disabled flag -> exact D_g object path and no telemetry accumulation.
        obj._h6_cfg = SimpleNamespace(use_bypass_detached_d_transport=False)
        out_off, off_flag = obj._c045_d_transport_map(ctl, d_g, net, z)
        self.assertFalse(off_flag)
        self.assertTrue(torch.equal(out_on.detach(), out_off.detach()))
        # Flush emits one task-level record and clears accumulator.
        obj._h6_cfg = SimpleNamespace(use_bypass_detached_d_transport=True)
        obj.post_train_process(5, None)
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec["event"], "c045_bds_new2old_bypass_detach")
        self.assertEqual(rec["active"], 1)
        self.assertEqual(rec["batches"], 1)
        self.assertGreater(rec["removed_bypass_grad_norm_mean"], 0.0)
        self.assertIsNone(obj._c045_bds_task_acc)
        obj._c045_flush_bds_telemetry(5)
        self.assertEqual(len(records), 1)

    def test_real_distill_routed_integration_flag_on_vs_off(self):
        s = 12
        torch.manual_seed(99)
        backbone = nn.Sequential(nn.Linear(s, s), nn.GELU(), nn.Linear(s, s))
        images = torch.randn(24, s, generator=torch.Generator().manual_seed(21))
        grads = {}
        losses = {}
        objs = {}
        dist_g = None
        for flag in (False, True):
            obj = _make_routed_obj(flag=flag, s=s)
            objs[flag] = obj
            bb = backbone.__class__(
                nn.Linear(s, s), nn.GELU(), nn.Linear(s, s))
            bb.load_state_dict(backbone.state_dict())
            distiller = _make_mlp(s, seed=77)
            adapter = _make_mlp(s, seed=78)
            z_new = bb(images)
            base_loss = (z_new * 0.3).square().mean()
            total, kd = obj._distill_routed(5, base_loss, z_new, distiller, adapter, images)
            self.assertTrue(torch.isfinite(total))
            params_bb = list(bb.parameters())
            params_d = list(distiller.parameters())
            all_g = torch.autograd.grad(total, params_bb + params_d)
            g_bb = list(all_g[:len(params_bb)])
            g_d = list(all_g[len(params_bb):])
            losses[flag] = (float(total.detach()), float(kd.detach()))
            grads[flag] = [g.detach() for g in g_bb]
            dist_g = dist_g or [g.detach() for g in g_d]
            if flag:
                for a, b in zip(dist_g, g_d):
                    self.assertLessEqual(float((a - b).abs().max()), 1e-6)
        self.assertLessEqual(abs(losses[True][0] - losses[False][0]), 1e-6)
        self.assertLessEqual(abs(losses[True][1] - losses[False][1]), 1e-6)
        diff = sum(float((a - b).pow(2).sum()) for a, b in zip(grads[True], grads[False])) ** 0.5
        self.assertGreater(diff, 1e-5)
        st_on = objs[True]._c045_bds_task_acc
        self.assertIsNotNone(st_on)
        self.assertGreaterEqual(st_on["batches"], 1)
        self.assertGreater(st_on["removed_gnorm_sum"], 0.0)
        self.assertIsNone(getattr(objs[False], "_c045_bds_task_acc", None))


if __name__ == "__main__":
    unittest.main()

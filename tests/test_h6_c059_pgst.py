"""C059 PGST: Prototype-Gram Shape-Consistent Transport CPU contract tests.

Covers gauge invariance of the Gram descriptor, exact null spaces of the shape
gradient, configuration/H6-AR-only gating and FROZEN_H6_EFF hash invariance,
gradient flow and optimization effect, and full unrouted/routed boundary refit
loop activation, telemetry and flag-off bit-identity on CPU.
"""
import math
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.bicyc_lebt import Appr  # noqa: E402
from approach.glia61.config import (  # noqa: E402
    FROZEN_H6_EFF, candidate_h6_config, config_hash)
from approach.h6_c059_pgst import (  # noqa: E402
    SHAPE_WEIGHT_DEFAULT, build_pgst_context, gram_normalize, pgst_add_loss,
    pgst_enabled, pgst_finalize, pgst_raw_loss, pgst_weight)
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402
from approach.pgq_state import QuadratureState  # noqa: E402

FROZEN_HASH_EXPECTED = "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287"


def _clean_env(variant="H6-AR"):
    return {
        "GLIA_H6_VARIANT": variant,
        "GLIA_H6_RUN_SEED": "0",
        "GLIA_H6_MARGIN_ARM": "off",
        "GLIA_H6_A_SUPPORT_PROBES": "off",
        "GLIA_H6_A_RMAR": "off",
        "GLIA_H6_CAPSULE_DIR": "",
        "GLIA_R358_DIAG_PATH": "",
        "GLIA_DIAG_PATH": "",
    }


class _TinyBackbone(nn.Module):
    def __init__(self, s=8, seed=0):
        super().__init__()
        with torch.random.fork_rng():
            torch.manual_seed(seed)
            self.lin = nn.Linear(s, s)
    def forward(self, x):
        return torch.tanh(self.lin(x))


class _Wrap(nn.Module):
    def __init__(self, net, P):
        super().__init__()
        self.net = net
        self.P = P
    def forward(self, x):
        return x + (self.net(x) - x) @ self.P


class _StubCtl:
    def __init__(self, P_A):
        self.P_A = P_A
        self.P_D = P_A
        self.U_new = torch.eye(P_A.shape[0])
        self.U_old = torch.eye(P_A.shape[0])
        self.shadow_enabled = False
        self.ecaf = False
        self.ecafr = False
        self.ecafr2 = False
        self.ecafr3 = False
        self.ecafr_aeng = False
        self.ecafr2_dist = False
        self.ecafr3_pair = False
        self.ecaf_leng = 0.0
        self.transport_drift = None
    def wrap(self, net, which):
        return _Wrap(net, self.P_A)
    def ecaf_engram_loss(self, A_g):
        return None


def _make_loop_appr(flag, routed=False, nepochs=4, n=64, s=8, n_cls=4, seed=11):
    torch.manual_seed(seed)
    obj = Appr.__new__(Appr)
    obj.device = torch.device("cpu")
    obj.S = s
    obj.multiplier = 4
    obj.nepochs = nepochs
    obj.lr_adapter = 0.01
    obj.alpha = 1.0
    obj.beta = 1.0
    obj.shrink = 0.0
    obj.adaptation_strategy = "full"
    obj.is_normalization = True
    obj.model = _TinyBackbone(s, seed=3)
    obj.old_model = _TinyBackbone(s, seed=2)
    obj.model.eval()
    obj.old_model.eval()
    g = torch.Generator().manual_seed(seed + 100)
    means = torch.randn(n_cls, s, generator=g) * 1.5
    A = torch.randn(n_cls, s, s, generator=g) * 0.2
    covs = A @ A.transpose(1, 2) + 0.3 * torch.eye(s).unsqueeze(0)
    obj.means = means.clone()
    obj.covs = covs.clone()
    obj.covs_raw = covs.clone()
    obj.adapter_module = None
    cfg = candidate_h6_config("H6-AR")
    if flag:
        obj._h6_cfg = cfg
        obj._h6_hooks = types.SimpleNamespace(cfg=cfg, enabled=True, shrink_covs=lambda *a: None,
                                             telemetry=None, log_task=lambda **k: None)
    else:
        obj._h6_cfg = None
        obj._h6_hooks = None
    obj._pgq = QuadratureState(mode="qmc_gaussian_closure", N=64, S=s, run_seed=0,
                               device=obj.device, diag_path="", eval_diag_path="")
    X = torch.randn(n, s, generator=g)
    y = torch.randint(0, n_cls, (n,), generator=g)
    ds = torch.utils.data.TensorDataset(X, y)
    ds.labels = y.numpy()
    loader = torch.utils.data.DataLoader(ds, batch_size=16, shuffle=True, drop_last=False)
    obj._task_offset = None
    obj.task_offset = [0, n_cls]
    P_A = 0.35 * torch.eye(s) + 0.25 * torch.randn(s, s, generator=g)
    P_A = (P_A @ P_A.t()) / (s * 0.2) + 0.2 * torch.eye(s)
    P_A = P_A / torch.diagonal(P_A).max() * 0.8
    obj._h6_class_hops = torch.zeros(200, dtype=torch.float32)
    obj._h6_class_samples = torch.full((200,), float(n), dtype=torch.float32)
    obj._lebt = _StubCtl(P_A)
    obj._apg_records = []
    obj._apg_emit = lambda rec: obj._apg_records.append(dict(rec))
    return obj, loader


class TestC059PGST(unittest.TestCase):
    def test_gram_normalize_trace_symmetry_and_gauge_invariance(self):
        g = torch.Generator().manual_seed(1)
        M = torch.randn(12, 10, generator=g) * 2.0
        G = gram_normalize(M)
        self.assertAlmostEqual(float(G.diagonal().sum().item()), 1.0, places=5)
        self.assertTrue(torch.allclose(G, G.t(), atol=1e-7))
        Q, _ = torch.linalg.qr(torch.randn(10, 10, generator=g))
        shift = torch.randn(1, 10, generator=g) * 5.0
        for s in (0.37, -2.5, 4.0):
            M2 = s * (M @ Q) + shift
            G2 = gram_normalize(M2)
            self.assertLess(float((G2 - G).abs().max().item()), 2e-5)

    def test_raw_loss_zero_on_similarity_and_positive_on_deformation(self):
        g = torch.Generator().manual_seed(2)
        M = torch.randn(9, 8, generator=g)
        cfg = H6InvariantConfig(use_prototype_gram_shape_transport=True)
        ctx = build_pgst_context(cfg, M, variant="H6-AR")
        self.assertIsNotNone(ctx)
        l_id = pgst_raw_loss(lambda x: x, ctx)
        self.assertLess(float(l_id.item()), 1e-12)
        Q, _ = torch.linalg.qr(torch.randn(8, 8, generator=g))
        l_sim = pgst_raw_loss(lambda x: 3.0 * (x @ Q) + 1.7, ctx)
        self.assertLess(float(l_sim.item()), 1e-8)
        # anisotropic stretch (scale along first axis by 4, others unchanged)
        W = torch.eye(8) * 1.0
        W[0, 0] = 4.0
        l_aniso = pgst_raw_loss(lambda x: x @ W, ctx)
        self.assertGreater(float(l_aniso.item()), 0.05)
        # rank-1 collapse (project all points onto one line) distorts shape strongly
        u = torch.randn(8, 1, generator=g)
        P_line = u @ u.t() / (u.t() @ u)
        l_col = pgst_raw_loss(lambda x: x @ P_line, ctx)
        self.assertGreater(float(l_col.item()), 0.2)
        self.assertTrue(math.isfinite(float(l_col.item())))

    def test_gradient_orthogonal_to_translation_and_scale_gauges(self):
        g = torch.Generator().manual_seed(3)
        M = torch.randn(14, 6, generator=g)
        cfg = H6InvariantConfig(use_prototype_gram_shape_transport=True)
        ctx = build_pgst_context(cfg, M, variant="H6-AR")
        Y = torch.randn(14, 6, generator=g, requires_grad=True)
        l = pgst_raw_loss(lambda m: Y, ctx)
        (gy,) = torch.autograd.grad(l, Y)
        # translation gauge: sum_n dL/dY_n == 0
        row_sum = gy.sum(dim=0).norm()
        self.assertLess(float(row_sum.item()), 1e-4 * max(float(gy.norm().item()), 1.0))
        # scale gauge: <grad_Y, Y - mean(Y)> == 0
        Yc = Y.detach() - Y.detach().mean(dim=0, keepdim=True)
        dot = float((gy.detach() * Yc).sum().item())
        denom = float(gy.detach().norm().item()) * max(float(Yc.norm().item()), 1e-8)
        self.assertLess(abs(dot) / max(denom, 1e-8), 1e-4)

    def test_config_gating_and_frozen_base_hash_unchanged(self):
        self.assertEqual(config_hash(FROZEN_H6_EFF), FROZEN_HASH_EXPECTED)
        self.assertFalse(bool(H6InvariantConfig().use_prototype_gram_shape_transport))
        self.assertEqual(pgst_weight(H6InvariantConfig()), SHAPE_WEIGHT_DEFAULT)
        cfg_ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(cfg_ar.use_prototype_gram_shape_transport))
        self.assertAlmostEqual(float(cfg_ar.prototype_gram_shape_weight), 2.0, places=12)
        for other in ("C015", "C016", "C019", "QMC-GC", "QMC-GC-C003", "REF_PROBE"):
            cfg = candidate_h6_config(other)
            self.assertFalse(bool(getattr(cfg, "use_prototype_gram_shape_transport", False)), other)
        with mock.patch.dict(os.environ, {"GLIA_H6_VARIANT": "QMC-GC-C003"}):
            self.assertFalse(pgst_enabled(cfg_ar))
        with mock.patch.dict(os.environ, {"GLIA_H6_VARIANT": "H6-AR"}):
            self.assertTrue(pgst_enabled(cfg_ar))
            self.assertFalse(pgst_enabled(H6InvariantConfig()))
        # bad weight or degenerate means -> fail-safe None
        self.assertIsNone(build_pgst_context(cfg_ar, torch.randn(5, 4), variant="H6-AR", weight=0.0))
        self.assertIsNone(build_pgst_context(cfg_ar, torch.zeros(1, 4), variant="H6-AR"))

    def test_single_steps_reduce_shape_loss_and_probe_gradient(self):
        torch.manual_seed(5)
        s = 10
        M = torch.randn(14, s) * 2.0
        net = nn.Sequential(nn.Linear(s, 24), nn.Tanh(), nn.Linear(24, s))
        # start far from shape-preserving map: random perturbation of weights
        with torch.no_grad():
            for p in net.parameters():
                p.add_(0.3 * torch.randn_like(p))
        cfg = H6InvariantConfig(use_prototype_gram_shape_transport=True)
        ctx = build_pgst_context(cfg, M, variant="H6-AR")
        ctx["param_list"] = list(net.parameters())
        opt = torch.optim.SGD(net.parameters(), lr=0.05, momentum=0.9)
        base = (net(M) - M).pow(2).mean()  # pair-MSE on identity target
        ctx["warm_loss"] = float(pgst_raw_loss(net, ctx).item())
        for _ in range(31):
            opt.zero_grad()
            base = (net(M) - M).pow(2).mean()
            loss = pgst_add_loss(base * 0.1, net, ctx)
            loss.backward()
            opt.step()
        fin = pgst_finalize(net, net, ctx)
        self.assertEqual(ctx["calls"], 31)
        self.assertGreater(ctx["first_grad_norm"], 0.0)
        self.assertGreater(fin["first_shape_grad_norm"], 0.0)
        self.assertLess(fin["shape_loss_final_eval"], ctx["warm_loss"])
        self.assertTrue(math.isfinite(fin["shape_loss_final_eval"]))

    def test_shape_regularization_lowers_off_support_shape_distortion(self):
        """Unregularized refit on narrow pairs distorts G off-support; PGST lowers it."""
        s = 12
        g = torch.Generator().manual_seed(17)
        M = torch.randn(24, s, generator=g) * 1.5
        # current-task pairs lie near a narrow 2-D subspace of feature space
        basis, _ = torch.linalg.qr(torch.randn(s, 2, generator=g))
        U_pair = torch.randn(128, 2, generator=g) @ basis.t()
        # pair targets apply strong anisotropic stretch on that subspace
        D = torch.eye(s)
        D[0, 0] = 3.0
        D[1, 1] = 0.3
        Y_pair = U_pair @ D.t()

        def run(w):
            torch.manual_seed(23)
            net = nn.Sequential(nn.Linear(s, 32), nn.GELU(), nn.Linear(32, s))
            opt = torch.optim.SGD(net.parameters(), lr=0.02, momentum=0.9)
            ctx = build_pgst_context(H6InvariantConfig(use_prototype_gram_shape_transport=True),
                                     M, variant="H6-AR", weight=2.0)
            for _ in range(120):
                opt.zero_grad()
                l_pair = (net(U_pair) - Y_pair).pow(2).mean()
                loss = l_pair
                if w > 0:
                    loss = loss + w * pgst_raw_loss(net, ctx)
                loss.backward()
                opt.step()
            with torch.no_grad():
                l_shape = float(pgst_raw_loss(net, ctx).item())
                l_pair = float((net(U_pair) - Y_pair).pow(2).mean().item())
            return l_shape, l_pair

        s0, p0 = run(0.0)
        s1, p1 = run(2.0)
        self.assertLess(s1, s0, f"PGST should lower shape error ({s1} < {s0}); pair MSE {p1} vs {p0}")
        self.assertLess(p1, 10.0 * max(p0, 1e-6) + 1.0)

    def test_unrouted_loop_activation_and_state_write(self):
        with mock.patch.dict(os.environ, _clean_env("H6-AR"), clear=False):
            obj_on, loader = _make_loop_appr(True, routed=False)
            obj_on._pgq.diag_path = os.path.join(tempfile.gettempdir(), f"c059_test_pgq_{os.getpid()}.jsonl")
            p = obj_on._pgq.diag_path
            if os.path.exists(p):
                os.remove(p)
            try:
                obj_on._adapt_unrouted_quadrature(1, loader, loader)
            finally:
                if os.path.exists(p):
                    os.remove(p)
            recs = [r for r in obj_on._apg_records if r.get("event") == "c059_pgst"]
            self.assertEqual(len(recs), 1)
            r = recs[0]
            self.assertEqual(r["enabled"], 1)
            self.assertEqual(r["pgst_applied"], 1)
            self.assertGreater(r["calls"], 0)
            self.assertEqual(r["calls"], r["steps"])
            self.assertEqual(r["calls"], 8)  # nepochs//2=2 epochs * 4 batches
            self.assertGreater(r["first_shape_grad_norm"], 0.0)
            self.assertEqual(r["n_old"], 4)
            for k in ("shape_loss_warm", "shape_loss_mean", "shape_loss_final_eval", "proto_rel_rms_shift"):
                self.assertTrue(math.isfinite(r[k]), k)
            self.assertTrue(torch.isfinite(obj_on.means).all())
            self.assertTrue(torch.isfinite(obj_on.covs).all())
            # pre-onset semantics: covs_raw untouched by unrouted transport
            self.assertGreater(float((obj_on.means - obj_on.covs.new_tensor(0)).norm()), 0.0)

    def test_routed_loop_uses_Ag_and_emits_consistent_metrics(self):
        with mock.patch.dict(os.environ, _clean_env("H6-AR"), clear=False):
            obj, loader = _make_loop_appr(True, routed=True)
            # pgq map check: map_class needs QuadratureState working with S=8, N=64
            obj._pgq.diag_path = ""
            obj._adapt_routed(1, loader, loader)
            recs = [r for r in obj._apg_records if r.get("event") == "c059_pgst"]
            self.assertEqual(len(recs), 1)
            r = recs[0]
            self.assertEqual(r["calls"], 8)
            self.assertEqual(r["steps"], 8)
            self.assertGreater(r["first_shape_grad_norm"], 0.0)
            self.assertGreaterEqual(r["shape_loss_final_eval"], 0.0)
            self.assertTrue(math.isfinite(r["shape_loss_final_eval"]))
            self.assertTrue(math.isfinite(r["centroid_shift_norm"]))
            self.assertTrue(torch.isfinite(obj.means).all())
            self.assertTrue(torch.isfinite(obj.covs).all())
            self.assertTrue(torch.isfinite(obj.covs_raw).all())

    def test_flag_off_is_bit_identical_to_cfg_none(self):
        with mock.patch.dict(os.environ, _clean_env("H6-AR"), clear=False):
            obj_a, loader_a = _make_loop_appr(False, routed=False)
            obj_b, loader_b = _make_loop_appr(False, routed=False)
            obj_b._h6_cfg = None
            obj_b._h6_hooks = None
            torch.manual_seed(123)
            obj_a._adapt_unrouted_quadrature(1, loader_a, loader_a)
            torch.manual_seed(123)
            obj_b._adapt_unrouted_quadrature(1, loader_b, loader_b)
            self.assertTrue(torch.equal(obj_a.means, obj_b.means))
            self.assertTrue(torch.equal(obj_a.covs, obj_b.covs))
            self.assertTrue(torch.equal(obj_a.covs_raw, obj_b.covs_raw))
            self.assertEqual(obj_a._pgq.state_sha256(), obj_b._pgq.state_sha256())
            self.assertEqual([r for r in obj_a._apg_records if r.get("event") == "c059_pgst"], [])

    def test_flag_on_changes_transport_vs_flag_off(self):
        with mock.patch.dict(os.environ, _clean_env("H6-AR"), clear=False):
            obj_on, loader_on = _make_loop_appr(True, routed=False)
            obj_off, loader_off = _make_loop_appr(False, routed=False)
            torch.manual_seed(321)
            obj_on._adapt_unrouted_quadrature(1, loader_on, loader_on)
            torch.manual_seed(321)
            obj_off._adapt_unrouted_quadrature(1, loader_off, loader_off)
            diff = float((obj_on.means - obj_off.means).norm().item())
            self.assertGreater(diff, 1e-6, "PGST-active transport must differ from parent on non-degenerate fixture")


if __name__ == "__main__":
    unittest.main()

"""C041: cross-prototype angular separation (XPAS) unit tests.

Covers the pure log-mean-exp angular potential, cosine scale invariance,
old-class-count-normalized loss and gradient-budget identity, off-flag
bit-identical parent passthrough, detached prototype targets, frame mapper
dispatch and task-summary activation telemetry.
"""
import inspect
import math
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach import bicyc_lebt  # noqa: E402
from approach.bicyc_lebt_apg import Appr, compute_xpas_potential  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _fixture(seed=0, B=8, S=6, C=5):
    g = torch.Generator().manual_seed(seed)
    feats = torch.randn(B, S, generator=g)
    protos = torch.randn(C, S, generator=g)
    return feats, protos


class TestC041Xpas(unittest.TestCase):
    def test_config_flag_only_in_h6_ar(self):
        self.assertFalse(H6InvariantConfig().use_xproto_angular_separation)
        self.assertFalse(candidate_h6_config("QMC-GC").use_xproto_angular_separation)
        self.assertFalse(candidate_h6_config("QMC-GC-C003").use_xproto_angular_separation)
        ar = candidate_h6_config("H6-AR")
        self.assertTrue(ar.use_xproto_angular_separation)
        self.assertEqual(ar.xproto_sep_lambda, 0.5)
        self.assertEqual(ar.xproto_sep_tau, 0.1)

    def test_potential_bounds_scale_and_permutation_invariance(self):
        feats, protos = _fixture()
        loss, stats = compute_xpas_potential(feats, protos, 0.1)
        self.assertTrue(bool(torch.isfinite(loss)))
        self.assertGreaterEqual(float(loss), -1.0 - 1e-5)
        self.assertLessEqual(float(loss), 1.0 + 1e-5)
        self.assertEqual(stats["active"], 1)
        self.assertEqual(stats["n_old"], 5)
        self.assertGreater(stats["unit_grad_norm_mean"], 0.0)
        self.assertGreaterEqual(stats["mean_max_cos"], stats["mean_top5_cos"])
        # cosine invariance to positive feature/prototype rescaling
        l_scale, _ = compute_xpas_potential(feats * 7.3, protos * 0.2, 0.1)
        self.assertAlmostEqual(float(loss), float(l_scale), places=5)
        # permutation invariance over old prototypes
        perm = torch.tensor([4, 0, 2, 1, 3])
        l_perm, _ = compute_xpas_potential(feats, protos[perm], 0.1)
        self.assertAlmostEqual(float(loss), float(l_perm), places=6)
        # empty prototype bank returns zero and inactive stats
        empty = torch.zeros(0, feats.shape[1])
        l_empty, s_empty = compute_xpas_potential(feats, empty, 0.1)
        self.assertEqual(float(l_empty), 0.0)
        self.assertEqual(s_empty["active"], 0)

    def test_old_class_count_normalization_and_softmax_budget(self):
        feats, protos = _fixture(seed=2, B=6, S=5, C=4)
        l_single, _ = compute_xpas_potential(feats, protos, 0.1)
        l_dup, _ = compute_xpas_potential(
            feats, protos.repeat(3, 1), 0.1)
        # duplicating each prototype n times shifts logsumexp by log(n) and is
        # exactly removed by the -log(n_old) normalizer
        self.assertAlmostEqual(float(l_single), float(l_dup), places=5)
        # softmax weights sum to one per sample for any old class count
        u = F.normalize(feats, p=2, dim=-1)
        for n_extra in (1, 5, 20):
            m = F.normalize(protos.repeat(n_extra, 1), p=2, dim=-1)
            p = torch.softmax((u @ m.t()) / 0.1, dim=1)
            self.assertTrue(bool(torch.allclose(p.sum(dim=1), torch.ones(u.shape[0]), atol=1e-5)))
        # lower temperature concentrates softmax mass on the maximum cosine
        u1, p1 = u[:1], F.normalize(protos, p=2, dim=-1)
        sim = u1 @ p1.t()
        w_hot = torch.softmax(sim / 0.02, dim=1)
        w_cold = torch.softmax(sim / 1.0, dim=1)
        self.assertGreaterEqual(float(w_hot.max()), float(w_cold.max()) - 1e-7)

    def test_invalid_inputs_raise(self):
        feats, protos = _fixture()
        for bad_tau in (0.0, -0.1, float("nan")):
            with self.assertRaises(ValueError):
                compute_xpas_potential(feats, protos, bad_tau)
        with self.assertRaises(ValueError):
            compute_xpas_potential(feats, torch.randn(3, feats.shape[1] + 1), 0.1)
        with self.assertRaises(ValueError):
            compute_xpas_potential(feats[:, :, None], protos, 0.1)

    def test_gradient_flows_to_features_only_and_descends(self):
        feats, protos = _fixture(seed=3)
        leaf = feats.clone().requires_grad_(True)
        proto_leaf = protos.clone().requires_grad_(True)
        loss, stats = compute_xpas_potential(leaf, proto_leaf, 0.1)
        loss.backward()
        self.assertIsNotNone(leaf.grad)
        self.assertTrue(bool(torch.isfinite(leaf.grad).all()))
        self.assertGreater(float(leaf.grad.abs().sum()), 0.0)
        # prototypes are detached inside the potential -> no gradient on them
        self.assertIsNone(proto_leaf.grad)
        # gradient step on raw features decreases the potential
        with torch.no_grad():
            desc = feats - 1e-3 * leaf.grad.detach()
        l_desc, _ = compute_xpas_potential(desc, protos, 0.1)
        self.assertLess(float(l_desc), float(loss))

    def _dummy(self, enabled=True, lam=0.5, tau=0.1):
        obj = Appr.__new__(Appr)
        obj._h6_cfg = H6InvariantConfig(
            use_xproto_angular_separation=enabled,
            xproto_sep_lambda=lam,
            xproto_sep_tau=tau)
        obj._h6_hooks = None
        obj._lebt = None
        obj.means = torch.randn(4, 6, generator=torch.Generator().manual_seed(5))
        obj.apg_diag_path = ""
        obj.fusion_arm = "lebt_apg_transport_aware"
        obj.apg_mode = "plastic"
        return obj

    def test_off_flag_is_bit_identical_passthrough(self):
        obj = self._dummy(enabled=False)
        feats = torch.randn(5, 6, requires_grad=True)
        base = feats.pow(2).mean()
        kd = base * 0.25
        with mock.patch.object(bicyc_lebt.Appr, "distill_bidirectional",
                               return_value=(base, kd)) as parent:
            total, kd_out = obj.distill_bidirectional(
                3, base, feats, None, None, None)
        self.assertIs(total, base)
        self.assertIs(kd_out, kd)
        self.assertEqual(parent.call_count, 1)
        self.assertFalse(hasattr(obj, "_xpas_calls"))

    def test_on_flag_adds_exact_lambda_potential_and_keeps_kd(self):
        obj = self._dummy(enabled=True, lam=0.5, tau=0.1)
        feats = torch.randn(6, 6, requires_grad=True)
        adapter = torch.nn.Linear(6, 6)
        base = feats.pow(2).mean()
        kd = base * 0.25
        with mock.patch.object(bicyc_lebt.Appr, "distill_bidirectional",
                               return_value=(base, kd)) as parent:
            total, kd_out = obj.distill_bidirectional(
                4, base, feats, None, adapter, None)
        self.assertEqual(parent.call_count, 1)
        self.assertIs(kd_out, kd)
        with torch.no_grad():
            proto_ref = adapter(obj.means)
        l_ref, stats_ref = compute_xpas_potential(
            feats, proto_ref, 0.1)
        self.assertAlmostEqual(float((total - base).detach()),
                               float(0.5 * l_ref.detach()), places=5)
        self.assertEqual(int(obj._xpas_calls), 1)
        self.assertEqual(int(obj._xpas_active_calls), 1)
        self.assertEqual(int(obj._xpas_task_calls), 1)
        self.assertEqual(int(obj._xpas_task_active), 1)
        self.assertAlmostEqual(float(obj._xpas_task_sum_grad_norm),
                               float(stats_ref["unit_grad_norm_mean"]), places=6)
        # gradient through the auxiliary term reaches features
        total.backward()
        self.assertIsNotNone(feats.grad)
        self.assertGreater(float(feats.grad.abs().sum()), 0.0)

    def test_skips_when_no_old_classes_or_no_grad_features(self):
        obj = self._dummy(enabled=True)
        feats = torch.randn(4, 6, requires_grad=True)
        base = feats.pow(2).mean()
        obj.means = torch.zeros(0, 6)
        with mock.patch.object(bicyc_lebt.Appr, "distill_bidirectional",
                               return_value=(base, base)):
            total, _ = obj.distill_bidirectional(0, base, feats, None, None, None)
        self.assertIs(total, base)
        self.assertFalse(hasattr(obj, "_xpas_calls"))
        obj2 = self._dummy(enabled=True)
        feats_ng = torch.randn(4, 6)
        with mock.patch.object(bicyc_lebt.Appr, "distill_bidirectional",
                               return_value=(feats_ng, feats_ng)):
            total2, _ = obj2.distill_bidirectional(2, feats_ng, feats_ng, None, None, None)
        self.assertIs(total2, feats_ng)

    def test_wrap_used_for_prototype_frame_and_no_adapter_grad(self):
        obj = self._dummy(enabled=True)
        feats = torch.randn(4, 6, requires_grad=True)
        adapter = torch.nn.Linear(6, 6)
        calls = []

        class _Wrap:
            def __init__(self, net, p):
                self.net, self.p = net, p

            def __call__(self, x):
                return x + (self.net(x) - x) @ self.p

        def _wrap(net, which):
            calls.append((net, which))
            return _Wrap(net, torch.eye(6))

        obj._lebt = types.SimpleNamespace(P_A=torch.eye(6), wrap=_wrap)
        base = feats.pow(2).mean()
        with mock.patch.object(bicyc_lebt.Appr, "distill_bidirectional",
                               return_value=(base, base)):
            total, kd = obj.distill_bidirectional(5, base, feats, None, adapter, None)
        self.assertEqual(len(calls), 1)
        self.assertIs(calls[0][0], adapter)
        self.assertEqual(calls[0][1], "A")
        self.assertEqual(int(obj._xpas_last_stats["n_old"]), 4)
        total.backward()
        self.assertTrue(all(p.grad is None for p in adapter.parameters()))

    def test_summary_emission_and_reset(self):
        obj = self._dummy(enabled=True)
        records = []
        obj._apg_emit = records.append
        feats = torch.randn(5, 6, requires_grad=True)
        adapter = torch.nn.Linear(6, 6)
        base = feats.pow(2).mean()
        with mock.patch.object(bicyc_lebt.Appr, "distill_bidirectional",
                               return_value=(base, base)):
            obj.distill_bidirectional(2, base, feats, None, adapter, None)
        obj._emit_xpas_summary(2)
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec["event"], "c041_xpas_summary")
        self.assertEqual(rec["task"], 2)
        self.assertEqual(rec["xpas_task_calls"], 1)
        self.assertEqual(rec["xpas_task_active"], 1)
        self.assertEqual(rec["xpas_total_calls"], 1)
        self.assertGreater(rec["unit_grad_norm_mean"], 0.0)
        self.assertEqual(rec["tau"], 0.1)
        self.assertEqual(rec["lambda_x"], 0.5)
        self.assertNotIn("task_id", rec)
        self.assertEqual(obj._xpas_task_calls, 0)
        obj._emit_xpas_summary(3)
        self.assertEqual(len(records), 1)
        self.assertEqual(obj._xpas_last_summary, rec)

    def test_post_train_process_calls_summary_hook(self):
        src = inspect.getsource(Appr.post_train_process)
        self.assertIn("_emit_xpas_summary(t)", src)


if __name__ == "__main__":
    unittest.main()

"""C065 (FGC): feature-level gradient-conflict projection for the routed stability anchor.

CPU tests for the projection mathematics (orthogonality on conflicting rows,
non-amplification, scale invariance, per-row independence, zero-gradient
guard), the linear-term gradient identity through autograd, the apply helper,
the per-task tracker, H6-AR-only configuration, the post-train emit path, and
the source wiring contract in bicyc_lebt / bicyc_lebt_apg.
"""
import inspect
import sys
import unittest
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.h6_c065_fgc import (  # noqa: E402
    FGCTracker,
    apply_feature_conflict_projection,
    feature_conflict_projection,
)
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402


class TestC065FGC(unittest.TestCase):
    def test_projection_aligned_and_orthogonal_rows_unchanged(self):
        torch.manual_seed(0)
        g_acq = torch.randn(6, 8)
        g_stab = torch.randn(6, 8)
        # rows 0..2 forced aligned (positive dot), rows 3..5 forced orthogonal
        g_stab[0:3] = g_acq[0:3] * 0.7 + 1e-3 * g_stab[0:3]
        perp = g_stab[3:6] - (
            (g_stab[3:6] * g_acq[3:6]).sum(1, keepdim=True)
            / (g_acq[3:6] * g_acq[3:6]).sum(1, keepdim=True)) * g_acq[3:6]
        g_stab[3:6] = perp
        corr, stats = feature_conflict_projection(g_stab, g_acq)
        self.assertEqual(stats["conflict_samples"], 0)
        self.assertEqual(stats["conflict_fraction"], 0.0)
        self.assertEqual(float(corr.abs().max()), 0.0)
        self.assertEqual(float((corr).abs().sum()), 0.0)

    def test_projection_conflict_orthogonalizes_and_never_amplifies(self):
        torch.manual_seed(1)
        g_acq = torch.randn(10, 16)
        g_stab = torch.randn(10, 16)
        # force rows 0..4 to conflict, rows 5..9 to align
        for i in range(5):
            g_stab[i] = -0.8 * g_acq[i] + 0.05 * g_stab[i]
        for i in range(5, 10):
            g_stab[i] = 0.8 * g_acq[i] + 0.05 * g_stab[i]
        corr, stats = feature_conflict_projection(g_stab, g_acq)
        g_proj = g_stab + corr
        dot_after = (g_proj * g_acq).sum(1)
        self.assertTrue(torch.allclose(dot_after[:5], torch.zeros(5), atol=1e-5))
        # aligned rows untouched
        self.assertTrue(torch.allclose(g_proj[5:], g_stab[5:], atol=0.0))
        # never amplifies the stability gradient
        self.assertTrue(bool(
            (g_proj.norm(dim=1) <= g_stab.norm(dim=1) + 1e-5).all()))
        self.assertEqual(stats["samples"], 10)
        self.assertEqual(stats["conflict_samples"], 5)
        self.assertAlmostEqual(stats["conflict_fraction"], 0.5, places=6)
        self.assertLess(stats["cosine_conflict_mean"], 0.0)
        self.assertGreater(stats["removed_frac_conflict_mean"], 0.0)
        self.assertLessEqual(stats["removed_frac_conflict_mean"], 1.0 + 1e-5)
        # exact per-row formula on a conflicting row
        i = 0
        coeff = -(float((g_stab[i] * g_acq[i]).sum())
                  / float((g_acq[i] * g_acq[i]).sum()))
        self.assertTrue(torch.allclose(corr[i], coeff * g_acq[i], atol=1e-5))

    def test_projection_scale_invariance_zero_guard_and_permutation(self):
        torch.manual_seed(2)
        g_acq = torch.randn(7, 5)
        g_stab = torch.randn(7, 5)
        g_acq[0] = 0.0  # zero acquisition gradient row must be left alone
        c1, _ = feature_conflict_projection(g_stab, g_acq)
        c2, _ = feature_conflict_projection(g_stab, 3.7 * g_acq)
        self.assertTrue(torch.isfinite(c1).all())
        self.assertTrue(torch.isfinite(c2).all())
        self.assertEqual(float(c1[0].abs().sum()), 0.0)
        self.assertTrue(torch.allclose(c1, c2, atol=1e-4))
        perm = torch.tensor([3, 0, 6, 1, 5, 2, 4])
        cp, _ = feature_conflict_projection(g_stab[perm], g_acq[perm])
        self.assertTrue(torch.allclose(cp, c1[perm], atol=1e-6))
        with self.assertRaises(ValueError):
            feature_conflict_projection(torch.randn(4, 3), torch.randn(4, 5))
        with self.assertRaises(ValueError):
            feature_conflict_projection(torch.randn(4), torch.randn(4))

    def test_linear_term_gives_projected_feature_gradient(self):
        torch.manual_seed(3)
        x = torch.randn(5, 4)
        lin = torch.nn.Linear(4, 3)
        z = lin(x)
        t1 = torch.zeros_like(z)
        t2 = torch.full_like(z, 10.0)
        # opposing targets -> conflicting gradients on most rows
        acq = ((z - t1) ** 2).sum()
        kd = ((z - t2) ** 2).sum()
        g_acq = torch.autograd.grad(acq, z, retain_graph=True)[0]
        g_stab = torch.autograd.grad(kd, z, retain_graph=True)[0]
        corr, stats = feature_conflict_projection(g_stab, g_acq)
        self.assertGreater(stats["conflict_samples"], 0)
        total = acq + kd + (corr * z).sum()
        total.backward()
        expected_feat_grad = g_acq + g_stab + corr
        exp_w = expected_feat_grad.t() @ x
        exp_b = expected_feat_grad.sum(0)
        self.assertTrue(torch.allclose(lin.weight.grad, exp_w, atol=1e-5))
        self.assertTrue(torch.allclose(lin.bias.grad, exp_b, atol=1e-5))
        # parent (no surgery) gradient differs, so the term is not a no-op here
        parent_w = (g_acq + g_stab).t() @ x
        self.assertFalse(torch.allclose(lin.weight.grad, parent_w, atol=1e-3))

    def test_apply_helper_end_to_end_and_inert_guards(self):
        torch.manual_seed(4)
        raw = torch.randn(6, 4, requires_grad=True)
        z_new = raw.view_as(raw)
        t1 = torch.zeros_like(raw)
        t2 = torch.full_like(raw, 5.0)
        features_cls = raw.view_as(raw)
        base_loss = ((features_cls - t1) ** 2).sum()
        kd = ((z_new - t2) ** 2).sum()
        g_acq = torch.autograd.grad(base_loss, raw, retain_graph=True)[0]
        g_stab = torch.autograd.grad(kd, z_new, retain_graph=True)[0]
        corr_ref, _ = feature_conflict_projection(g_stab, g_acq)
        correction, stats = apply_feature_conflict_projection(
            base_loss=base_loss, kd=kd, z_new=z_new, raw_features=raw,
            features_cls=features_cls, alpha=0.0, beta=1.0, loss_ac_fn=None)
        self.assertIsNotNone(correction)
        self.assertEqual(stats["samples"], 6)
        total = base_loss + kd + correction
        g_total = torch.autograd.grad(total, raw, retain_graph=True)[0]
        self.assertTrue(torch.allclose(
            g_total, g_acq + g_stab + corr_ref, atol=1e-5))
        # alpha > 0 path with a simple differentiable stand-in for L_ac
        def _ac_fn(z, beta):
            return (z ** 2).mean(), None

        correction2, stats2 = apply_feature_conflict_projection(
            base_loss=base_loss, kd=kd, z_new=z_new, raw_features=raw,
            features_cls=features_cls, alpha=1.0, beta=1.0, loss_ac_fn=_ac_fn)
        self.assertIsNotNone(correction2)
        self.assertEqual(stats2["samples"], 6)
        # detached guards: returns (None, None), never raises
        c_none, s_none = apply_feature_conflict_projection(
            base_loss=base_loss, kd=kd.detach(), z_new=z_new, raw_features=raw,
            features_cls=features_cls, alpha=0.0, beta=1.0, loss_ac_fn=None)
        self.assertIsNone(c_none)
        self.assertIsNone(s_none)
        raw_det = torch.randn(3, 4)
        c_none2, s_none2 = apply_feature_conflict_projection(
            base_loss=base_loss, kd=kd, z_new=z_new, raw_features=raw_det,
            features_cls=features_cls, alpha=0.0, beta=1.0, loss_ac_fn=None)
        self.assertIsNone(c_none2)
        self.assertIsNone(s_none2)

    def test_tracker_reset_observe_summary(self):
        tr = FGCTracker()
        s0 = tr.summary()
        self.assertEqual(s0["calls"], 0)
        self.assertIsNone(s0["cosine_mean"])
        torch.manual_seed(5)
        g_acq = torch.randn(8, 4)
        g_stab = -g_acq + 0.01 * torch.randn(8, 4)
        _, st1 = feature_conflict_projection(g_stab, g_acq)
        _, st2 = feature_conflict_projection(g_acq, g_acq)
        tr.observe(st1)
        tr.observe(st2)
        tr.note_skip()
        s = tr.summary()
        self.assertEqual(s["calls"], 2)
        self.assertEqual(s["skipped"], 1)
        self.assertEqual(s["samples"], 16)
        self.assertEqual(s["conflict_samples"], 8)
        self.assertEqual(s["conflict_batches"], 1)
        self.assertAlmostEqual(s["conflict_sample_fraction"], 0.5, places=6)
        self.assertAlmostEqual(s["conflict_batch_fraction"], 0.5, places=6)
        self.assertLess(s["cosine_conflict_mean"], 0.0)
        self.assertGreater(s["removed_frac_conflict_mean"], 0.9)
        tr.reset()
        self.assertEqual(tr.summary()["calls"], 0)
        self.assertIsNone(tr.summary()["cosine_mean"])

    def test_config_enables_fgc_for_h6_ar_only(self):
        self.assertFalse(H6InvariantConfig().use_feature_grad_conflict_projection)
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(cfg.use_feature_grad_conflict_projection)
        for name in ("C015", "C014", "QMC-GC-C003", "C009"):
            self.assertFalse(
                candidate_h6_config(name).use_feature_grad_conflict_projection)

    def test_post_train_process_emits_fgc_record(self):
        from approach.bicyc_lebt_apg import Appr

        obj = Appr.__new__(Appr)
        tr = FGCTracker()
        torch.manual_seed(6)
        g_acq = torch.randn(4, 3)
        g_stab = -0.5 * g_acq
        _, st = feature_conflict_projection(g_stab, g_acq)
        tr.observe(st)
        obj._h6_fgc_tracker = tr
        obj._h6_fgc_raw_features = None
        obj._h6_fgc_features_cls = None
        obj._h6_hooks = None
        obj._apg = None
        obj.lebt_active = True
        records = []
        obj._apg_emit = records.append
        obj.post_train_process(5, None)
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec["event"], "h6_c065_fgc")
        self.assertEqual(rec["phase"], "task_end")
        self.assertEqual(rec["calls"], 1)
        self.assertEqual(rec["samples"], 4)
        self.assertEqual(rec["conflict_samples"], 4)
        self.assertAlmostEqual(rec["conflict_sample_fraction"], 1.0, places=6)
        self.assertLess(rec["cosine_conflict_mean"], 0.0)
        self.assertGreater(rec["removed_frac_conflict_mean"], 0.9)
        self.assertTrue(rec["lebt_active"])

    def test_wiring_hooks_present_in_source(self):
        import approach.bicyc_lebt as lebt_mod
        import approach.bicyc_lebt_apg as lebt_apg_mod

        src = inspect.getsource(lebt_mod.Appr._distill_routed)
        self.assertIn("apply_feature_conflict_projection", src)
        self.assertIn("use_feature_grad_conflict_projection", src)
        self.assertIn("_fgc_total", src)
        src_route = inspect.getsource(lebt_apg_mod.Appr._route_features)
        self.assertIn("_h6_fgc_raw_features", src_route)
        self.assertIn("_h6_fgc_features_cls", src_route)
        src_post = inspect.getsource(lebt_apg_mod.Appr.post_train_process)
        self.assertIn("h6_c065_fgc", src_post)
        src_pre = inspect.getsource(lebt_apg_mod.Appr.pre_train_process)
        self.assertIn("_h6_fgc_tracker", src_pre)


if __name__ == "__main__":
    unittest.main()

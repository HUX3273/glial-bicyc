"""C066 (BNC): task-balanced cumulative BatchNorm running statistics.

CPU tests for the activation helper (idempotent, fail-closed counts), the
exact cumulative-average semantics of PyTorch ``momentum=None`` (running mean
equals the arithmetic mean of batch means; task carry-over preserved instead
of exponentially erased), the unchanged train-mode forward arithmetic, the
snapshot / relative-change telemetry helpers, the tracker, H6-AR-only
configuration, the post-train emit path, and the source wiring contract.
"""
import inspect
import copy
import sys
import unittest
from pathlib import Path

import torch
from torch import nn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.h6_c066_bn_cumulative import (  # noqa: E402
    BNCTracker,
    bn_stat_change,
    enable_cumulative_bn_stats,
    snapshot_bn_stats,
)
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402


def _tiny_bn_model():
    return nn.Sequential(nn.BatchNorm2d(4), nn.ReLU(), nn.BatchNorm2d(4))


class TestC066BNC(unittest.TestCase):
    def test_enable_ids_idempotent_and_fail_closed_counts(self):
        m = _tiny_bn_model()
        act = enable_cumulative_bn_stats(m)
        self.assertEqual(act["eligible_layers"], 2)
        self.assertEqual(act["momentum_none_layers"], 2)
        self.assertEqual(act["changed_layers"], 2)
        self.assertEqual(len(act["changed_names"]), 2)
        self.assertIsNone(m[0].momentum)
        self.assertIsNone(m[2].momentum)
        act2 = enable_cumulative_bn_stats(m)
        self.assertEqual(act2["eligible_layers"], 2)
        self.assertEqual(act2["momentum_none_layers"], 2)
        self.assertEqual(act2["changed_layers"], 0)

    def test_cumulative_mean_equals_arithmetic_mean_of_batch_means(self):
        torch.manual_seed(0)
        cum = nn.BatchNorm2d(3)
        exp = nn.BatchNorm2d(3)
        enable_cumulative_bn_stats(cum)
        self.assertEqual(exp.momentum, 0.1)
        means = []
        for k in range(6):
            x = torch.randn(5, 3, 4, 4) + float(k)
            means.append(x.mean(dim=(0, 2, 3)))
            cum(x)
            exp(x)
        expected = torch.stack(means, dim=0).mean(dim=0)
        self.assertTrue(torch.allclose(cum.running_mean, expected, atol=1e-5))
        self.assertEqual(int(cum.num_batches_tracked.item()), 6)
        # the exponential control does not equal the cumulative mean
        self.assertFalse(torch.allclose(exp.running_mean, expected, atol=1e-2))

    def test_running_var_is_cumulative_mean_of_unbiased_batch_var(self):
        torch.manual_seed(1)
        cum = nn.BatchNorm2d(2)
        enable_cumulative_bn_stats(cum)
        cum.running_var.zero_()
        bvs = []
        for k in range(5):
            x = torch.randn(6, 2, 3, 3) * (1.0 + 0.5 * k) + k
            bvs.append(x.var(dim=(0, 2, 3), unbiased=True))
            cum(x)
        expected = torch.stack(bvs, dim=0).mean(dim=0)
        # PyTorch updates running_var with the unbiased per-batch variance
        self.assertTrue(torch.allclose(cum.running_var, expected, atol=1e-4))

    def test_task_carry_over_preserved_vs_exponential_reset(self):
        # Two "tasks" of equal batch count with distinct input means: the
        # cumulative estimator keeps the earlier task in the shared frame with
        # equal weight, the default exponential estimator erases it.
        cum = nn.BatchNorm2d(1)
        exp = nn.BatchNorm2d(1)
        enable_cumulative_bn_stats(cum)
        n_per_task = 40
        for _ in range(n_per_task):
            x = torch.full((2, 1, 2, 2), 10.0)
            cum(x)
            exp(x)
        for _ in range(n_per_task):
            x = torch.zeros(2, 1, 2, 2)
            cum(x)
            exp(x)
        self.assertAlmostEqual(float(cum.running_mean.item()), 5.0, delta=1e-4)
        carry = float(exp.running_mean.item())
        # exponential carry-over of task A after 40 batches: ~10*0.9**40
        self.assertLess(carry, 10.0 * (0.9 ** 40) + 1e-3)
        self.assertLess(carry, 0.5)

    def test_train_mode_forward_arithmetic_is_unchanged(self):
        torch.manual_seed(2)
        a = nn.BatchNorm2d(3)
        b = copy.deepcopy(a)
        enable_cumulative_bn_stats(b)
        x = torch.randn(4, 3, 5, 5)
        a.train(); b.train()
        ya = a(x)
        yb = b(x)
        self.assertTrue(torch.allclose(ya, yb, atol=0.0))
        # but the stored frames differ after the first batch
        self.assertFalse(torch.allclose(a.running_mean, b.running_mean, atol=1e-3))

    def test_snapshot_and_change_helpers(self):
        m = _tiny_bn_model()
        enable_cumulative_bn_stats(m)
        snap = snapshot_bn_stats(m)
        self.assertEqual(len(snap), 2)
        with torch.no_grad():
            m[0].running_mean.add_(0.5)
            m[0].num_batches_tracked.add_(7)
        cur = snapshot_bn_stats(m)
        chg = bn_stat_change(snap, cur)
        self.assertEqual(chg["layers_compared"], 2)
        self.assertGreater(chg["mean_rel_max"], 0.0)
        self.assertEqual(chg["num_batches_tracked_max"], 7)
        self.assertEqual(chg["batches_delta_max"], 7)
        empty = bn_stat_change({}, {})
        self.assertEqual(empty["layers_compared"], 0)
        self.assertEqual(empty["mean_rel_mean"], 0.0)

    def test_tracker_reset_observe_summary(self):
        tr = BNCTracker()
        self.assertEqual(tr.summary()["tasks"], 0)
        act = {"momentum_none_layers": 20, "eligible_layers": 20}
        chg = {"mean_rel_mean": 0.2, "mean_rel_max": 0.4,
               "var_rel_mean": 0.3, "var_rel_max": 0.6,
               "num_batches_tracked_max": 190, "batches_delta_max": 190}
        tr.observe(act, chg)
        s = tr.summary()
        self.assertEqual(s["tasks"], 1)
        self.assertEqual(s["cumulative_layers"], 20)
        self.assertAlmostEqual(s["max_mean_rel"], 0.4)
        self.assertAlmostEqual(s["max_var_rel"], 0.6)
        self.assertEqual(s["num_batches_tracked_max"], 190)
        tr.reset()
        self.assertEqual(tr.summary()["tasks"], 0)

    def test_config_enables_bnc_for_h6_ar_only(self):
        self.assertFalse(H6InvariantConfig().use_bn_cumulative_stats)
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(cfg.use_bn_cumulative_stats)
        for name in ("C015", "C014", "QMC-GC-C003", "C009"):
            self.assertFalse(candidate_h6_config(name).use_bn_cumulative_stats)

    def test_post_train_process_emits_bnc_record(self):
        from approach.bicyc_lebt_apg import Appr

        obj = Appr.__new__(Appr)
        obj.model = nn.Sequential(nn.BatchNorm2d(2))
        act = enable_cumulative_bn_stats(obj.model)
        obj._h6_bnc = BNCTracker()
        obj._h6_bnc_activation = act
        obj.model.train()
        obj._h6_bnc_snapshot = snapshot_bn_stats(obj.model)
        obj.model(torch.randn(4, 2, 3, 3))
        obj._h6_hooks = None
        obj._apg = None
        obj.lebt_active = True
        records = []
        obj._apg_emit = records.append
        obj.post_train_process(5, None)
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec["event"], "h6_c066_bn_cumulative")
        self.assertEqual(rec["phase"], "task_end")
        self.assertEqual(rec["cumulative_layers"], 1)
        self.assertEqual(rec["eligible_layers"], 1)
        self.assertEqual(rec["layers_compared"], 1)
        self.assertEqual(rec["num_batches_tracked_max"], 1)
        self.assertEqual(rec["batches_delta_max"], 1)
        self.assertGreater(rec["bn_mean_rel_delta_max"], 0.0)
        self.assertGreater(rec["bn_var_rel_delta_max"], 0.0)
        self.assertTrue(rec["lebt_active"])

    def test_wiring_hooks_present_in_source(self):
        import approach.bicyc_lebt_apg as lebt_apg_mod

        src_init = inspect.getsource(lebt_apg_mod.Appr.__init__)
        self.assertIn("use_bn_cumulative_stats", src_init)
        self.assertIn("enable_cumulative_bn_stats", src_init)
        src_pre = inspect.getsource(lebt_apg_mod.Appr.pre_train_process)
        self.assertIn("snapshot_bn_stats", src_pre)
        self.assertIn("_h6_bnc", src_pre)
        src_post = inspect.getsource(lebt_apg_mod.Appr.post_train_process)
        self.assertIn("h6_c066_bn_cumulative", src_post)
        self.assertIn("bn_stat_change", src_post)


if __name__ == "__main__":
    unittest.main()

"""C057 HRS: horizon-relative boundary A-map optimizer schedule (CPU contract tests).

The boundary adapter refit uses bicyc.Appr.get_adapter_optimizer, whose frozen
MultiStepLR milestones (30, 60, 90) are the 0.3/0.6/0.9 fractions of the 200ep
boundary horizon (100 epochs) written as absolute numbers, so at 10ep/30ep the
refit never decays while the backbone optimizer does.  HRS recomputes the
boundary milestones as the same fractional schedule over H = nepochs // 2.
These tests cover the schedule arithmetic, the optimizer wiring, the exact
200ep identity, the legacy parity, the config gating and the telemetry record.
"""
import sys
import types
import unittest
from pathlib import Path

import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.bicyc_lebt import Appr  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_c057_boundary_schedule import (  # noqa: E402
    PARENT_MILESTONES,
    boundary_epochs,
    boundary_milestones,
    horizon_relative_enabled,
    integrated_lr,
    param_update_norm,
    param_vector,
    schedule_summary,
)
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


def _mlp(s=8, mult=2):
    return nn.Sequential(nn.Linear(s, mult * s), nn.GELU(), nn.Linear(mult * s, s))


def _dummy_appr(nepochs, flag):
    obj = Appr.__new__(Appr)
    obj.nepochs = int(nepochs)
    obj.lr_adapter = 0.01
    obj._h6_cfg = types.SimpleNamespace(
        use_horizon_relative_boundary_schedule=bool(flag))
    return obj


class TestC057HorizonRelativeBoundarySchedule(unittest.TestCase):
    def test_200ep_is_exactly_the_parent_tuple(self):
        self.assertEqual(boundary_epochs(200), 100)
        self.assertEqual(boundary_milestones(200), PARENT_MILESTONES)
        summ = schedule_summary(200, 0.01)
        self.assertEqual(summ["milestones"], [30, 60, 90])
        self.assertAlmostEqual(summ["integrated_lr"], summ["parent_integrated_lr"], places=12)
        self.assertAlmostEqual(summ["dose_ratio_vs_parent"], 1.0, places=12)

    def test_short_budgets_follow_backbone_fractional_convention(self):
        self.assertEqual(boundary_epochs(10), 5)
        self.assertEqual(boundary_epochs(30), 15)
        self.assertEqual(boundary_milestones(10), (1, 3, 4))
        self.assertEqual(boundary_milestones(30), (4, 9, 13))
        # same int() convention as bicyc.Appr.get_optimizer on the boundary horizon
        self.assertEqual(boundary_milestones(30),
                         tuple(int(f * 15) for f in (0.3, 0.6, 0.9)))

    def test_integrated_lr_matches_analytic_values_and_ratios(self):
        i10 = integrated_lr(boundary_milestones(10), 5, 0.01)
        p10 = integrated_lr(PARENT_MILESTONES, 5, 0.01)
        self.assertAlmostEqual(i10, 0.01 * (1 + 0.1 + 0.1 + 0.01 + 0.001), places=12)
        self.assertAlmostEqual(p10, 0.05, places=12)
        i30 = integrated_lr(boundary_milestones(30), 15, 0.01)
        p30 = integrated_lr(PARENT_MILESTONES, 15, 0.01)
        self.assertAlmostEqual(i30, 0.01 * (4 + 0.5 + 0.04 + 0.002), places=12)
        self.assertAlmostEqual(p30, 0.15, places=12)
        s10 = schedule_summary(10, 0.01)
        s30 = schedule_summary(30, 0.01)
        self.assertAlmostEqual(s10["dose_ratio_vs_parent"], i10 / p10, places=12)
        self.assertAlmostEqual(s30["dose_ratio_vs_parent"], i30 / p30, places=12)
        self.assertAlmostEqual(s10["dose_ratio_vs_parent"], 0.2422, places=4)
        self.assertAlmostEqual(s30["dose_ratio_vs_parent"], 0.3028, places=4)
        # dose shrinks strictly at gate budgets and never exceeds the parent
        self.assertLess(s10["integrated_lr"], s10["parent_integrated_lr"])
        self.assertLess(s30["integrated_lr"], s30["parent_integrated_lr"])

    def test_degenerate_budgets_stay_well_defined(self):
        for n in (2, 3, 4, 6, 20, 100):
            ms = boundary_milestones(n)
            h = boundary_epochs(n)
            self.assertTrue(all(1 <= m <= h for m in ms), (n, ms, h))
            self.assertEqual(list(ms), sorted(set(ms)), (n, ms))
        self.assertEqual(boundary_epochs(0), 1)
        self.assertEqual(boundary_milestones(1), (1,))

    def test_get_adapter_optimizer_lr_sequence_matches_analytic_profile(self):
        for nepochs, expected in ((10, [0.01, 0.001, 0.001, 0.0001, 0.00001]),
                                  (30, [0.01] * 4 + [0.001] * 5 + [0.0001] * 4 + [0.00001] * 2),
                                  (200, [0.01] * 30 + [0.001] * 30 + [0.0001] * 30 + [0.00001] * 10)):
            obj = _dummy_appr(nepochs, True)
            net = _mlp()
            opt, sched = obj.get_adapter_optimizer(net.parameters())
            self.assertEqual(opt.param_groups[0]["momentum"], 0.9)
            self.assertAlmostEqual(opt.param_groups[0]["weight_decay"], 5e-4)
            lrs = []
            for _ in range(len(expected)):
                lrs.append(opt.param_groups[0]["lr"])
                sched.step()
            self.assertTrue(all(abs(a - b) < 1e-15 for a, b in zip(lrs, expected)),
                            (nepochs, lrs[:6], expected[:6]))
            self.assertAlmostEqual(sum(lrs), integrated_lr(
                boundary_milestones(nepochs), boundary_epochs(nepochs), 0.01), places=10)

    def test_legacy_and_non_h6_ar_keep_parent_schedule(self):
        obj = _dummy_appr(30, False)
        net = _mlp()
        opt, sched = obj.get_adapter_optimizer(net.parameters())
        lrs = []
        for _ in range(15):
            lrs.append(opt.param_groups[0]["lr"])
            sched.step()
        self.assertTrue(all(abs(x - 0.01) < 1e-15 for x in lrs))
        self.assertEqual(list(sched.milestones), [30, 60, 90])
        obj2 = Appr.__new__(Appr)
        obj2.nepochs = 30
        obj2.lr_adapter = 0.01
        obj2._h6_cfg = None
        opt2, sched2 = obj2.get_adapter_optimizer(net.parameters())
        self.assertEqual(list(sched2.milestones), [30, 60, 90])
        self.assertAlmostEqual(opt2.param_groups[0]["lr"], 0.01)

    def test_config_enables_hrs_only_on_h6_ar(self):
        cfg_ar = candidate_h6_config("H6-AR")
        self.assertTrue(bool(cfg_ar.use_horizon_relative_boundary_schedule))
        self.assertTrue(horizon_relative_enabled(cfg_ar))
        self.assertFalse(horizon_relative_enabled(None))
        self.assertFalse(bool(H6InvariantConfig().use_horizon_relative_boundary_schedule))
        for other in ("C015", "C016", "C019", "QMC-GC", "QMC-GC-C003", "REF_PROBE"):
            cfg = candidate_h6_config(other)
            self.assertFalse(
                bool(getattr(cfg, "use_horizon_relative_boundary_schedule", False)),
                f"{other} must not enable HRS")
            self.assertFalse(horizon_relative_enabled(cfg))

    def test_telemetry_record_fields_and_inert_when_off(self):
        obj = _dummy_appr(30, True)
        records = []
        obj._apg_emit = records.append
        torch.manual_seed(0)
        adapter = _mlp(4)
        theta0 = param_vector(adapter)
        with torch.no_grad():
            next(adapter.parameters()).add_(0.05)
        old_means = torch.randn(3, 4)
        obj._c057_emit_boundary(2, 285, theta0, adapter, old_means)
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec["event"], "c057_boundary_schedule")
        self.assertEqual(rec["task"], 2)
        self.assertEqual(rec["boundary_steps"], 285)
        self.assertEqual(rec["milestones"], [4, 9, 13])
        self.assertEqual(rec["boundary_epochs"], 15)
        self.assertAlmostEqual(rec["dose_ratio_vs_parent"], 0.3028, places=4)
        self.assertEqual(rec["schedule_active"], 1)
        self.assertGreater(rec["adapter_update_norm"], 0.0)
        self.assertGreaterEqual(rec["proto_disp_mean"], 0.0)
        for key in ("integrated_lr", "parent_integrated_lr", "lr_adapter"):
            self.assertTrue(float(rec[key]) > 0.0)

        obj_off = _dummy_appr(30, False)
        records_off = []
        obj_off._apg_emit = records_off.append
        obj_off._c057_emit_boundary(2, 285, theta0, adapter, old_means)
        self.assertEqual(records_off, [])

    def test_param_update_norm_is_zero_for_identical_snapshot(self):
        torch.manual_seed(1)
        net = _mlp(6)
        theta0 = param_vector(net)
        self.assertEqual(param_update_norm(net, theta0), 0.0)
        self.assertEqual(param_update_norm(net, None), 0.0)
        with torch.no_grad():
            next(net.parameters()).add_(1.0)
        self.assertGreater(param_update_norm(net, theta0), 0.0)


if __name__ == "__main__":
    unittest.main()

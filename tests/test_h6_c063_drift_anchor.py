"""C063: drift-ratio parameter anchor (DRA) on the H6-AR backbone.

CPU tests for the self-calibrated parameter-space drift anchor: exact drift
measurement, penalty value/gradient, inactive paths, detached reference and
fail-closed parameter-count check, H6-AR-only configuration, and the wiring
contract in bicyc_lebt_apg / bicyc_apg.
"""
import inspect
import sys
import types
import unittest
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.h6_c063_drift_anchor import DriftRatioAnchor  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402


class _ToyModel(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.a = torch.nn.Parameter(torch.tensor([3.0, 4.0]))
        self.b = torch.nn.Parameter(torch.tensor([[1.0, 2.0], [3.0, 4.0]]))


class TestC063DriftRatioAnchor(unittest.TestCase):
    def test_observe_task_start_measures_exact_relative_drift_and_radius(self):
        torch.manual_seed(0)
        model = _ToyModel()
        anchor = DriftRatioAnchor(rho=0.5)
        obs0 = anchor.observe_task_start(model, 0)
        self.assertIsNone(obs0["drift"])
        self.assertIsNone(obs0["radius"])
        self.assertAlmostEqual(obs0["prev_norm2"],
                               float(sum(p.detach().pow(2).sum() for p in model.parameters())),
                               places=8)
        theta0 = [p.detach().clone() for p in model.parameters()]
        norm0 = float(sum(p.pow(2).sum() for p in theta0)) ** 0.5
        # apply a known displacement
        with torch.no_grad():
            model.a.add_(torch.tensor([0.3, -0.4]))
            model.b.add_(torch.tensor([[0.0, 0.2], [-0.1, 0.0]]))
        theta1 = [p.detach().clone() for p in model.parameters()]
        norm1 = float(sum(p.pow(2).sum() for p in theta1)) ** 0.5
        diff = float(sum((p - q).pow(2).sum() for p, q in zip(theta1, theta0))) ** 0.5
        expected_drift = diff / norm0
        expected_radius = expected_drift * norm1
        obs1 = anchor.observe_task_start(model, 1)
        self.assertAlmostEqual(obs1["drift"], expected_drift, places=6)
        self.assertAlmostEqual(obs1["radius"], expected_radius, places=6)
        self.assertGreater(obs1["drift"], 0.0)
        self.assertEqual(anchor.task, 1)

    def test_penalty_value_and_gradient_match_closed_form(self):
        model = _ToyModel()
        anchor = DriftRatioAnchor(rho=0.5)
        anchor.observe_task_start(model, 0)
        with torch.no_grad():
            model.a.add_(torch.tensor([1.0, 0.0]))
        anchor.observe_task_start(model, 1)
        radius = anchor.radius
        self.assertIsNotNone(radius)
        # move parameters again and evaluate penalty + gradient
        with torch.no_grad():
            model.a.add_(torch.tensor([0.5, 0.5]))
        anchor.prev_params = [p.detach().clone() for p in model.parameters()]
        # construct a controlled reference so the closed form is exact
        ref = [p.detach().clone() for p in model.parameters()]
        anchor.prev_params = ref
        anchor.radius = 2.0
        with torch.no_grad():
            model.a.add_(torch.tensor([1.0, -2.0]))
        pen = anchor.penalty(model, active=True)
        self.assertIsNotNone(pen)
        sq = float(sum((p.detach() - q).pow(2).sum() for p, q in zip(model.parameters(), ref)))
        self.assertAlmostEqual(float(pen.detach()), 0.5 * 0.5 * sq / 2.0, places=8)
        pen.backward()
        expected_grad = 0.5 * (model.a.detach() - ref[0]) / 2.0
        self.assertTrue(torch.allclose(model.a.grad, expected_grad, atol=1e-6))
        # gradient norm at ||Delta|| == radius equals rho exactly
        anchor2 = DriftRatioAnchor(rho=0.5)
        m2 = _ToyModel()
        anchor2.prev_params = [p.detach().clone() for p in m2.parameters()]
        anchor2.prev_norm2 = float(sum(p.detach().pow(2).sum() for p in m2.parameters()))
        anchor2.radius = 1.0
        with torch.no_grad():
            m2.a.add_(torch.tensor([0.6, 0.8]))  # norm 1.0
        pen2 = anchor2.penalty(m2, active=True)
        pen2.backward()
        gnorm = float(sum(float(p.grad.pow(2).sum()) for p in m2.parameters())) ** 0.5
        self.assertAlmostEqual(gnorm, 0.5, places=6)
        self.assertEqual(anchor2.penalty_calls, 1)
        self.assertGreater(anchor2.last_penalty, 0.0)

    def test_penalty_inactive_paths(self):
        model = _ToyModel()
        anchor = DriftRatioAnchor(rho=0.5)
        # before any observation
        self.assertIsNone(anchor.penalty(model, active=True))
        anchor.observe_task_start(model, 0)
        with torch.no_grad():
            model.a.add_(torch.tensor([0.1, 0.0]))
        anchor.observe_task_start(model, 1)
        self.assertIsNotNone(anchor.penalty(model, active=True))
        self.assertIsNone(anchor.penalty(model, active=False))
        zero = DriftRatioAnchor(rho=0.0)
        zero.observe_task_start(model, 0)
        with torch.no_grad():
            model.a.add_(torch.tensor([0.1, 0.0]))
        zero.observe_task_start(model, 1)
        self.assertIsNone(zero.penalty(model, active=True))

    def test_reference_is_detached_and_parameter_count_fails_closed(self):
        model = _ToyModel()
        anchor = DriftRatioAnchor(rho=0.5)
        anchor.observe_task_start(model, 0)
        with torch.no_grad():
            model.a.add_(torch.tensor([0.2, 0.0]))
        anchor.observe_task_start(model, 1)
        self.assertTrue(all(not p.requires_grad for p in anchor.prev_params))
        other = torch.nn.Sequential(torch.nn.Linear(2, 2), torch.nn.Linear(2, 2))
        with self.assertRaises(RuntimeError):
            anchor.penalty(other, active=True)

    def test_three_task_loop_is_active_only_after_reference(self):
        model = _ToyModel()
        opt = torch.optim.SGD(model.parameters(), lr=0.05)
        anchor = DriftRatioAnchor(rho=0.5)
        active = [False, False, True]
        calls = []
        for t in range(3):
            anchor.observe_task_start(model, t)
            n_before = anchor.penalty_calls
            for _ in range(3):
                opt.zero_grad()
                loss = (model.a - torch.tensor([0.0, 0.0])).pow(2).sum()
                pen = anchor.penalty(model, active=active[t])
                if pen is not None:
                    loss = loss + pen
                loss.backward()
                opt.step()
            calls.append(anchor.penalty_calls - n_before)
        self.assertEqual(calls[0], 0)
        self.assertEqual(calls[1], 0)
        self.assertEqual(calls[2], 3)
        self.assertIsNotNone(anchor.drift)
        self.assertGreater(anchor.drift, 0.0)
        self.assertGreater(anchor.radius, 0.0)
        self.assertGreater(anchor.last_penalty, 0.0)

    def test_config_enables_drift_anchor_for_h6_ar_only(self):
        self.assertFalse(H6InvariantConfig().use_drift_ratio_anchor)
        self.assertEqual(H6InvariantConfig().drift_anchor_rho, 0.5)
        cfg = candidate_h6_config("H6-AR")
        self.assertTrue(cfg.use_drift_ratio_anchor)
        self.assertEqual(float(cfg.drift_anchor_rho), 0.5)
        self.assertFalse(candidate_h6_config("C015").use_drift_ratio_anchor)
        self.assertFalse(candidate_h6_config("QMC-GC-C003").use_drift_ratio_anchor)

    def test_post_train_process_emits_drift_anchor_record(self):
        from approach.bicyc_lebt_apg import Appr

        obj = Appr.__new__(Appr)
        anchor = DriftRatioAnchor(rho=0.5)
        m = _ToyModel()
        anchor.observe_task_start(m, 0)
        with torch.no_grad():
            m.a.add_(torch.tensor([0.1, 0.0]))
        anchor.observe_task_start(m, 1)
        with torch.no_grad():
            m.a.add_(torch.tensor([0.05, 0.0]))
        anchor.penalty(m, active=True)
        obj._h6_drift_anchor = anchor
        obj._h6_hooks = None
        obj._apg = None
        obj.lebt_active = True
        records = []
        obj._apg_emit = records.append
        obj.post_train_process(2, None)
        self.assertEqual(len(records), 1)
        rec = records[0]
        self.assertEqual(rec["event"], "h6_c063_drift_anchor")
        self.assertEqual(rec["phase"], "task_end")
        self.assertEqual(rec["penalty_calls"], 1)
        self.assertGreater(rec["last_penalty"], 0.0)
        self.assertGreater(rec["radius"], 0.0)

    def test_wiring_hooks_present_in_source(self):
        import approach.bicyc_apg as apg_mod
        import approach.bicyc_lebt_apg as lebt_apg_mod

        src_backbone = inspect.getsource(apg_mod.Appr.train_backbone)
        self.assertIn("_h6_drift_anchor", src_backbone)
        self.assertIn("penalty(", src_backbone)
        self.assertIn("lebt_active", src_backbone)
        src_pre = inspect.getsource(lebt_apg_mod.Appr.pre_train_process)
        self.assertIn("observe_task_start", src_pre)
        self.assertIn("h6_c063_drift_anchor", src_pre)
        src_post = inspect.getsource(lebt_apg_mod.Appr.post_train_process)
        self.assertIn("h6_c063_drift_anchor", src_post)


if __name__ == "__main__":
    unittest.main()

"""CPU regressions for C020 aligned A-map momentum transport."""
import json
import sys
import unittest
from pathlib import Path

import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_amap_momentum_transport import BoundaryMomentumTransport  # noqa: E402
from approach.h6_invariant_ops import H6InvariantConfig  # noqa: E402


class TestC020AlignedMomentum(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(7)

    @staticmethod
    def _optimizer(module):
        return torch.optim.SGD(module.parameters(), lr=0.1, momentum=0.9, weight_decay=0.0)

    def _saved(self, values):
        module = torch.nn.Linear(2, 1, bias=False)
        with torch.no_grad():
            module.weight.copy_(torch.tensor([[0.5, -0.25]]))
        optimizer = self._optimizer(module)
        optimizer.state[module.weight]["momentum_buffer"] = values.clone()
        return BoundaryMomentumTransport.capture_state(optimizer)

    def _transport(self, saved):
        module = torch.nn.Linear(2, 1, bias=False)
        with torch.no_grad():
            module.weight.copy_(torch.tensor([[0.5, -0.25]]))
        optimizer = self._optimizer(module)
        return module, optimizer, BoundaryMomentumTransport(optimizer, saved, "test")

    def test_aligned_first_update_has_local_descent_certificate(self):
        velocity = torch.tensor([[1.0, 2.0]])
        gradient = torch.tensor([[0.5, 1.0]])
        module, optimizer, transport = self._transport(self._saved(velocity))
        before = module.weight.detach().clone()
        record = transport.gate([gradient])
        self.assertEqual(record["reason"], "aligned")
        self.assertAlmostEqual(record["gain"], 1.0, places=6)
        self.assertTrue(torch.allclose(
            optimizer.state[module.weight]["momentum_buffer"], velocity))
        module.weight.grad = gradient.clone()
        optimizer.step()
        expected = before - 0.1 * (gradient + 0.9 * velocity)
        self.assertTrue(torch.allclose(module.weight, expected, atol=1e-6))
        with self.assertRaises(RuntimeError):
            transport.gate([gradient])

    def test_conflicting_velocity_exactly_restores_fresh_first_step(self):
        velocity = torch.tensor([[1.0, 2.0]])
        gradient = -velocity
        module, optimizer, transport = self._transport(self._saved(velocity))
        before = module.weight.detach().clone()
        record = transport.gate([gradient])
        self.assertEqual(record["reason"], "conflicting_objective")
        self.assertEqual(record["gain"], 0.0)
        self.assertNotIn("momentum_buffer", optimizer.state[module.weight])
        module.weight.grad = gradient.clone()
        optimizer.step()
        self.assertTrue(torch.allclose(module.weight, before - 0.1 * gradient))

    def test_zero_gradient_or_zero_saved_norm_fails_closed(self):
        module, optimizer, transport = self._transport(self._saved(torch.ones(1, 2)))
        record = transport.gate([torch.zeros(1, 2)])
        self.assertEqual(record["reason"], "degenerate_zero_norm")
        self.assertEqual(record["installed_norm"], 0.0)
        self.assertNotIn("momentum_buffer", optimizer.state[module.weight])
        module2, optimizer2, transport2 = self._transport(self._saved(torch.zeros(1, 2)))
        record2 = transport2.gate([torch.ones(1, 2)])
        self.assertEqual(record2["reason"], "degenerate_zero_norm")
        self.assertNotIn("momentum_buffer", optimizer2.state[module2.weight])

    def test_incompatible_layout_discards_saved_state(self):
        saved = self._saved(torch.ones(1, 2))
        module = torch.nn.Linear(3, 1, bias=False)
        optimizer = self._optimizer(module)
        transport = BoundaryMomentumTransport(optimizer, saved, "test")
        record = transport.gate([torch.ones_like(module.weight)])
        self.assertEqual(record["reason"], "incompatible_previous_state")
        self.assertEqual(record["installed_buffers"], 0)
        self.assertEqual(len(optimizer.state), 0)

    def test_capture_preserves_layout_and_only_finite_momentum(self):
        module = torch.nn.Linear(2, 1, bias=True)
        optimizer = self._optimizer(module)
        module.weight.grad = torch.ones_like(module.weight)
        module.bias.grad = torch.ones_like(module.bias)
        optimizer.step()
        saved = BoundaryMomentumTransport.capture_state(optimizer)
        self.assertEqual(saved["buffers"], 2)
        self.assertEqual(saved["groups"][0][0]["shape"], (1, 2))
        self.assertEqual(saved["groups"][0][1]["shape"], (1,))
        self.assertGreater(saved["momentum_norm"], 0.0)
        optimizer.state[module.bias]["momentum_buffer"][0] = float("nan")
        bad = BoundaryMomentumTransport.capture_state(optimizer)
        self.assertEqual(bad["buffers"], 1)
        self.assertIsNone(bad["groups"][0][1])

    def test_finish_reports_real_effect_and_preserves_scheduler_groups(self):
        module, optimizer, transport = self._transport(self._saved(torch.ones(1, 2)))
        scheduler = torch.optim.lr_scheduler.MultiStepLR(optimizer, milestones=[1], gamma=0.1)
        original = [(g["lr"], g["momentum"], g["weight_decay"]) for g in optimizer.param_groups]
        transport.gate([torch.ones(1, 2)])
        module.weight.grad = torch.ones_like(module.weight)
        optimizer.step()
        scheduler.step()
        record, next_state = transport.finish(optimizer, 1, 0.25)
        self.assertEqual(record["optimizer_steps"], 1)
        self.assertEqual(record["aligned_momentum_applied"], 1)
        self.assertGreater(record["a_parameter_update_norm"], 0.0)
        self.assertEqual(record["captured_buffers"], 1)
        self.assertGreater(record["captured_momentum_norm"], 0.0)
        self.assertGreater(next_state["momentum_norm"], 0.0)
        current = [(g["lr"], g["momentum"], g["weight_decay"]) for g in optimizer.param_groups]
        self.assertEqual(current[0][0], original[0][0] * 0.1)
        self.assertEqual(current[0][1:], original[0][1:])
        self.assertEqual(scheduler.last_epoch, 1)
        json.dumps(record, allow_nan=False)

    def test_autograd_gate_does_not_pollute_grad_and_retains_full_loss_graph(self):
        module, optimizer, transport = self._transport(self._saved(torch.ones(1, 2)))
        source = torch.tensor([[1.0, -2.0]])
        target = torch.tensor([[0.25]])
        loss_cur = F.mse_loss(module(source), target)
        gradients = torch.autograd.grad(
            loss_cur, tuple(module.parameters()), retain_graph=True, allow_unused=True)
        self.assertIsNone(module.weight.grad)
        transport.gate(gradients)
        full_loss = loss_cur + 0.1 * module.weight.pow(2).sum()
        full_loss.backward()
        optimizer.step()
        self.assertIsNotNone(module.weight.grad)
        self.assertTrue(bool(torch.isfinite(module.weight).all()))

    def test_h6_ar_only_config_registration(self):
        self.assertFalse(H6InvariantConfig().use_aligned_momentum_transport)
        self.assertTrue(candidate_h6_config("H6-AR").use_aligned_momentum_transport)
        self.assertIsNone(candidate_h6_config("legacy"))
        self.assertFalse(candidate_h6_config("QMC-GC-C003").use_aligned_momentum_transport)
        self.assertTrue(candidate_h6_config("H6-AR").use_apg_support_refresh)
        self.assertEqual(candidate_h6_config("H6-AR").quadrature_state_mode,
                         "qmc_gaussian_closure")

    def test_both_deployed_paths_and_serialized_event_are_wired(self):
        source = (ROOT / "src" / "approach" / "bicyc_lebt.py").read_text(encoding="utf-8")
        apg_source = (ROOT / "src" / "approach" / "bicyc_lebt_apg.py").read_text(encoding="utf-8")
        self.assertEqual(source.count("BoundaryMomentumTransport("), 2)
        self.assertEqual(source.count("_c020.gate(_c020_grads)"), 2)
        self.assertEqual(source.count("_c020.finish("), 2)
        self.assertIn('"event": "h6_c020_aligned_momentum"', apg_source)
        self.assertIn('"aligned_momentum_events"', apg_source)


if __name__ == "__main__":
    unittest.main()

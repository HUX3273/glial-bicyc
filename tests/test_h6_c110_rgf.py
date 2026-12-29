import math
import os
import sys
import unittest
from dataclasses import asdict

import torch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from approach.h6_c110_rgf import readout_geometry_fisher
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids
from approach.pgq_state import VARIANT_TO_MODE, validate_quadrature_config


class TestReadoutGeometryFisher(unittest.TestCase):
    def test_scale_invariance_and_bounds(self):
        torch.manual_seed(0)
        z = torch.randn(24, 8, dtype=torch.float64)
        y = torch.tensor([0] * 8 + [1] * 8 + [2] * 8)
        loss_a, stats_a = readout_geometry_fisher(z, y)
        loss_b, stats_b = readout_geometry_fisher(3.7 * z, y)
        self.assertEqual(stats_a["rgf_active"], 1.0)
        self.assertEqual(stats_a["rgf_classes"], 3.0)
        self.assertEqual(stats_a["rgf_samples"], 24.0)
        self.assertAlmostEqual(float(loss_a), float(loss_b), places=6)
        self.assertAlmostEqual(stats_a["rgf_loss"], stats_b["rgf_loss"], places=6)
        self.assertGreater(stats_a["rgf_within"], 0.0)
        self.assertGreater(stats_a["rgf_between"], 0.0)
        self.assertLessEqual(stats_a["rgf_within"], 2.0)
        self.assertLessEqual(stats_a["rgf_between"], 2.0)
        self.assertAlmostEqual(
            stats_a["rgf_loss"], stats_a["rgf_within"] + stats_a["rgf_between"], places=6)
        for k, v in stats_a.items():
            self.assertTrue(math.isfinite(v), k)

    def test_singleton_classes_are_excluded_and_gradients_flow(self):
        z = torch.randn(7, 4, dtype=torch.float64, requires_grad=True)
        # class 0 has 3 samples, class 1 has 3 samples, class 2 has 1 sample
        y = torch.tensor([0, 0, 0, 1, 1, 1, 2])
        loss, stats = readout_geometry_fisher(z, y)
        self.assertEqual(stats["rgf_active"], 1.0)
        self.assertEqual(stats["rgf_classes"], 2.0)
        self.assertEqual(stats["rgf_samples"], 6.0)
        self.assertGreater(float(loss), 0.0)
        loss.backward()
        self.assertIsNotNone(z.grad)
        self.assertTrue(torch.isfinite(z.grad).all())
        # The singleton sample is not part of the valid class set, so its
        # gradient is exactly zero.
        self.assertTrue(torch.equal(z.grad[6], torch.zeros_like(z.grad[6])))

    def test_degenerate_single_class_returns_zero_connected(self):
        z = torch.randn(6, 4, requires_grad=True)
        y = torch.zeros(6, dtype=torch.long)
        loss, stats = readout_geometry_fisher(z, y)
        self.assertEqual(stats["rgf_active"], 0.0)
        self.assertEqual(stats["rgf_classes"], 0.0)
        self.assertEqual(float(loss.detach()), 0.0)
        loss.backward()
        self.assertIsNotNone(z.grad)
        self.assertTrue(torch.equal(z.grad, torch.zeros_like(z)))

    def test_compact_features_have_zero_within_and_positive_between(self):
        protos = torch.tensor([[1.0, 0.0, 0.0],
                               [0.0, 1.0, 0.0],
                               [0.0, 0.0, 1.0]], dtype=torch.float64)
        z = torch.cat([protos[i].unsqueeze(0).repeat(4, 1) for i in range(3)], dim=0)
        y = torch.tensor([0] * 4 + [1] * 4 + [2] * 4)
        loss, stats = readout_geometry_fisher(z, y)
        self.assertEqual(stats["rgf_active"], 1.0)
        self.assertAlmostEqual(stats["rgf_within"], 0.0, places=10)
        self.assertAlmostEqual(stats["rgf_between"], 1.0, places=10)
        self.assertAlmostEqual(float(loss), 1.0, places=10)

    def test_gradient_descent_reduces_loss(self):
        torch.manual_seed(4)
        z = torch.randn(30, 6, dtype=torch.float64)
        y = torch.tensor([0] * 10 + [1] * 10 + [2] * 10)
        z = z.clone().requires_grad_(True)
        opt = torch.optim.SGD([z], lr=0.5)
        start, _ = readout_geometry_fisher(z, y)
        for _ in range(20):
            opt.zero_grad()
            loss, _ = readout_geometry_fisher(z, y)
            loss.backward()
            opt.step()
        end, _ = readout_geometry_fisher(z, y)
        self.assertLess(float(end), float(start))

    def test_validation_errors(self):
        with self.assertRaises(ValueError):
            readout_geometry_fisher(torch.zeros(2, 3, 4), torch.zeros(2, dtype=torch.long))
        with self.assertRaises(ValueError):
            readout_geometry_fisher(torch.zeros(2, 3), torch.zeros(3, dtype=torch.long))
        with self.assertRaises(FloatingPointError):
            readout_geometry_fisher(torch.tensor([[float("nan"), 1.0]]), torch.zeros(1, dtype=torch.long))

    def test_controller_entry_enables_switch_and_alias_is_identical(self):
        self.assertIn("H6-AR-RGF", candidate_h6_config_ids())
        base = asdict(candidate_h6_config("H6-AR"))
        cand = asdict(candidate_h6_config("H6-AR-RGF"))
        self.assertTrue(base.get("use_readout_geometry_fisher"))
        self.assertTrue(cand.get("use_readout_geometry_fisher"))
        self.assertEqual(cand, base)
        self.assertEqual(cand["rgf_weight"], 1.0)
        # Parent C074/H6-AR stack fields are untouched.
        self.assertEqual(base["spectral_basis_mode"], "whitened_centers_fisher")
        self.assertEqual(base["quadrature_state_mode"], "qmc_gaussian_closure")
        self.assertTrue(base["use_two_view_flip_consistent_readout"])
        self.assertTrue(base["use_apg_support_refresh"])
        self.assertEqual(VARIANT_TO_MODE["H6-AR"], "qmc_gaussian_closure")
        self.assertEqual(VARIANT_TO_MODE["H6-AR-RGF"], "qmc_gaussian_closure")
        resolved = validate_quadrature_config(
            "H6-AR-RGF", "qmc_gaussian_closure", 10000, 64, "full", "0", "0")
        self.assertEqual(resolved["variant"], "H6-AR-RGF")

    def test_default_config_switch_is_off(self):
        from approach.h6_invariant_ops import H6InvariantConfig
        cfg = H6InvariantConfig()
        self.assertFalse(cfg.use_readout_geometry_fisher)
        self.assertEqual(cfg.rgf_weight, 1.0)

    def test_production_wiring_and_telemetry(self):
        with open(os.path.join(ROOT, "src", "approach", "bicyc_apg.py"),
                  "r", encoding="utf-8") as fh:
            source = fh.read()
        self.assertIn("readout_geometry_fisher", source)
        self.assertIn("use_readout_geometry_fisher", source)
        self.assertIn('"event": "h6_c110_rgf"', source)
        self.assertIn('"rgf_loss_cummean"', source)
        self.assertIn('"rgf_within_cummean"', source)
        self.assertIn('"rgf_between_cummean"', source)
        with open(os.path.join(ROOT, "fsccl74", "run_h6_reset.py"),
                  "r", encoding="utf-8") as fh:
            runner = fh.read()
        self.assertIn('"H6-AR-RGF"', runner)


if __name__ == "__main__":
    unittest.main()

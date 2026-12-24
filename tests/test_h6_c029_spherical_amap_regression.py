"""C029 target-norm spherical A-map regression regressions.

These tests establish mathematical and dispatch correctness only.  Algorithmic
benefit remains Controller-owned v3_strict 10ep/30ep/200ep evidence.
"""
import inspect
import sys
import types
import unittest
from pathlib import Path

import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from approach.bicyc_lebt import Appr as LEBTAppr  # noqa: E402
from approach.glia61.config import candidate_h6_config  # noqa: E402
from approach.h6_invariant_ops import (  # noqa: E402
    H6InvariantConfig, target_norm_spherical_regression,
)


class TestH6C029SphericalAMapRegression(unittest.TestCase):
    def test_config_scope_default_off_h6_ar_on(self):
        self.assertTrue(candidate_h6_config("H6-AR").use_spherical_amap_regression)
        self.assertFalse(candidate_h6_config("QMC-GC-C003").use_spherical_amap_regression)
        self.assertFalse(candidate_h6_config("C015").use_spherical_amap_regression)
        self.assertFalse(H6InvariantConfig().use_spherical_amap_regression)
        self.assertIsNone(candidate_h6_config("legacy"))

    def test_positive_radial_rescaling_is_an_exact_null_direction(self):
        y = torch.tensor([[2.0, 0.0], [0.0, -3.0]], requires_grad=True)
        z = torch.tensor([[1.0, 0.0], [0.0, -1.0]])
        loss, stats = target_norm_spherical_regression(y, z)
        self.assertAlmostEqual(float(loss), 0.0, places=7)
        self.assertGreater(stats["raw_mse"], 0.0)
        self.assertEqual(stats["non_unit_scale"], 1)
        self.assertEqual(stats["nonzero_chord"], 0)
        loss.backward()
        self.assertTrue(torch.allclose(y.grad, torch.zeros_like(y), atol=1e-7))

    def test_target_norm_preserves_loss_units(self):
        y = torch.tensor([[1.0, 1.0], [0.5, -0.25]], dtype=torch.float32)
        z1 = torch.tensor([[1.0, 0.0], [0.0, 1.0]], dtype=torch.float32)
        loss1, _ = target_norm_spherical_regression(y, z1)
        loss3, _ = target_norm_spherical_regression(y, 3.0 * z1)
        self.assertAlmostEqual(float(loss3 / loss1), 9.0, places=5)

    def test_gradient_is_tangent_to_prediction_ray(self):
        y = torch.tensor([[1.0, 1.0], [0.5, -0.25]], requires_grad=True)
        z = torch.tensor([[1.0, 0.0], [0.0, 1.0]])
        loss, stats = target_norm_spherical_regression(y, z)
        self.assertGreater(float(loss), 0.0)
        self.assertEqual(stats["nonzero_chord"], 1)
        loss.backward()
        radial_derivative = (y.grad * y).sum(dim=1)
        self.assertTrue(torch.allclose(
            radial_derivative, torch.zeros_like(radial_derivative), atol=2e-6))
        self.assertGreater(float(y.grad.norm()), 0.0)

    def test_target_is_detached_and_prediction_gets_gradient(self):
        y = torch.randn(5, 4, requires_grad=True)
        z = torch.randn(5, 4, requires_grad=True)
        loss, _ = target_norm_spherical_regression(y, z)
        loss.backward()
        self.assertIsNone(z.grad)
        self.assertIsNotNone(y.grad)
        self.assertTrue(torch.isfinite(y.grad).all())

    def test_invalid_shapes_and_nonfinite_values_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "shape mismatch"):
            target_norm_spherical_regression(torch.ones(2, 3), torch.ones(3, 2))
        with self.assertRaisesRegex(ValueError, "nonempty"):
            target_norm_spherical_regression(torch.ones(0, 3), torch.ones(0, 3))
        bad = torch.ones(2, 3)
        bad[0, 0] = float("nan")
        with self.assertRaisesRegex(RuntimeError, "non-finite"):
            target_norm_spherical_regression(bad, torch.ones(2, 3))

    def test_real_dispatch_changes_only_direct_a_regression(self):
        backbone = inspect.getsource(LEBTAppr._distill_routed)
        adapt = inspect.getsource(LEBTAppr._adapt_routed)
        self.assertIn("target_norm_spherical_regression(", backbone)
        self.assertIn("target_norm_spherical_regression(", adapt)
        self.assertIn('self._c029_record_spherical_amap(t, "backbone"', backbone)
        self.assertIn('self._c029_record_spherical_amap(t, "adapt"', adapt)
        self.assertIn("r_new = A_g(z_old_hat.detach()) - z_new.detach()", backbone)
        self.assertIn("r_old = D_g(z_new_hat.detach()) - z_old.detach()", backbone)
        self.assertIn("L_new2old = F.mse_loss(z_old_hat, z_old)", backbone)

    def test_bounded_task_diagnostics_count_real_calls_and_effects(self):
        obj = LEBTAppr.__new__(LEBTAppr)
        _, first = target_norm_spherical_regression(
            torch.tensor([[2.0, 0.0]]), torch.tensor([[1.0, 0.0]]))
        _, second = target_norm_spherical_regression(
            torch.tensor([[1.0, 1.0]]), torch.tensor([[1.0, 0.0]]))
        obj._c029_record_spherical_amap(1, "adapt", first)
        rec = obj._c029_record_spherical_amap(1, "adapt", second)
        self.assertEqual(rec["calls"], 2)
        self.assertEqual(rec["non_unit_scale"], 2)
        self.assertEqual(rec["nonzero_chord"], 1)
        self.assertAlmostEqual(rec["chord_first"], 0.0, places=7)
        self.assertGreater(rec["chord_last"], 0.0)
        self.assertEqual(len(obj._h6_c029_spherical_stats), 1)

    def test_enabled_mechanism_requires_normalized_readout(self):
        obj = LEBTAppr.__new__(LEBTAppr)
        obj._h6_hooks = types.SimpleNamespace(
            cfg=types.SimpleNamespace(use_spherical_amap_regression=True))
        obj.is_normalization = False
        with self.assertRaisesRegex(RuntimeError, "normalized readout"):
            obj._c029_spherical_amap_enabled()
        obj.is_normalization = True
        self.assertTrue(obj._c029_spherical_amap_enabled())
        obj._h6_hooks = None
        self.assertFalse(obj._c029_spherical_amap_enabled())


if __name__ == "__main__":
    unittest.main()

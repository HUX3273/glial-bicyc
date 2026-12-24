"""C030 identity-risk-normalized A-map regression regressions.

These tests establish mathematical and dispatch correctness only. Algorithmic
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
    H6InvariantConfig, identity_normalized_amap_regression,
)


class TestH6C030IdentityNormalizedAMap(unittest.TestCase):
    def test_config_scope_default_off_h6_ar_on(self):
        self.assertTrue(candidate_h6_config("H6-AR").use_identity_normalized_amap)
        self.assertFalse(candidate_h6_config("QMC-GC-C003").use_identity_normalized_amap)
        self.assertFalse(candidate_h6_config("C015").use_identity_normalized_amap)
        self.assertFalse(H6InvariantConfig().use_identity_normalized_amap)
        self.assertIsNone(candidate_h6_config("legacy"))

    def test_perfect_map_is_zero_and_identity_map_is_one(self):
        source = torch.tensor([[1.0, 0.0], [0.0, -2.0]])
        target = torch.tensor([[2.0, 1.0], [1.0, -1.0]])
        perfect, _ = identity_normalized_amap_regression(target.clone(), source, target)
        identity, stats = identity_normalized_amap_regression(source.clone(), source, target)
        self.assertAlmostEqual(float(perfect), 0.0, places=7)
        self.assertAlmostEqual(float(identity), 1.0, places=6)
        self.assertEqual(stats["nonzero_relative"], 1)

    def test_common_positive_rescaling_preserves_relative_loss(self):
        source = torch.tensor([[1.0, 0.5], [-0.25, 1.0]])
        target = torch.tensor([[2.0, 0.0], [0.5, -1.0]])
        prediction = torch.tensor([[1.5, 1.0], [0.0, -0.5]])
        first, _ = identity_normalized_amap_regression(prediction, source, target)
        scaled, stats = identity_normalized_amap_regression(
            3.0 * prediction, 3.0 * source, 3.0 * target)
        self.assertAlmostEqual(float(first), float(scaled), places=6)
        self.assertAlmostEqual(stats["identity_mse"],
                               float(F.mse_loss(3.0 * source, 3.0 * target)), places=6)

    def test_radial_error_remains_supervised(self):
        source = torch.tensor([[0.5, 0.0], [0.0, 0.5]])
        target = torch.tensor([[1.0, 0.0], [0.0, -1.0]])
        prediction = (2.0 * target).requires_grad_(True)
        loss, stats = identity_normalized_amap_regression(prediction, source, target)
        loss.backward()
        radial = (prediction.grad * prediction.detach()).sum(dim=1)
        self.assertGreater(float(loss), 0.0)
        self.assertTrue(bool((radial.abs() > 0).all()))
        self.assertEqual(stats["nonzero_relative"], 1)

    def test_gradient_matches_raw_mse_divided_by_detached_scale(self):
        source = torch.tensor([[1.0, 0.5], [-0.25, 1.0]])
        target = torch.tensor([[2.0, 0.0], [0.5, -1.0]])
        prediction = torch.tensor([[1.5, 1.0], [0.0, -0.5]], requires_grad=True)
        loss, stats = identity_normalized_amap_regression(prediction, source, target)
        actual = torch.autograd.grad(loss, prediction, retain_graph=True)[0]
        expected = torch.autograd.grad(
            F.mse_loss(prediction, target) / stats["scale"], prediction)[0]
        self.assertTrue(torch.allclose(actual, expected, atol=1e-7))

    def test_source_and_target_do_not_receive_gradients(self):
        source = torch.randn(5, 4, requires_grad=True)
        target = torch.randn(5, 4, requires_grad=True)
        prediction = torch.randn(5, 4, requires_grad=True)
        loss, _ = identity_normalized_amap_regression(prediction, source, target)
        loss.backward()
        self.assertIsNone(source.grad)
        self.assertIsNone(target.grad)
        self.assertIsNotNone(prediction.grad)
        self.assertTrue(torch.isfinite(prediction.grad).all())

    def test_near_zero_identity_risk_uses_unit_scale(self):
        source = torch.zeros(2, 3)
        target = torch.zeros(2, 3)
        prediction = torch.full((2, 3), 0.25)
        loss, stats = identity_normalized_amap_regression(prediction, source, target)
        self.assertAlmostEqual(float(loss), float(F.mse_loss(prediction, target)), places=7)
        self.assertEqual(stats["identity_fallback"], 1)
        self.assertEqual(stats["scale"], 1.0)

    def test_invalid_shapes_and_nonfinite_values_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "shape mismatch"):
            identity_normalized_amap_regression(
                torch.ones(2, 3), torch.ones(3, 2), torch.ones(2, 3))
        with self.assertRaisesRegex(ValueError, "nonempty"):
            identity_normalized_amap_regression(
                torch.ones(0, 3), torch.ones(0, 3), torch.ones(0, 3))
        bad = torch.ones(2, 3)
        bad[0, 0] = float("nan")
        with self.assertRaisesRegex(RuntimeError, "non-finite"):
            identity_normalized_amap_regression(bad, torch.ones(2, 3), torch.ones(2, 3))

    def test_real_dispatch_changes_only_direct_a_regression(self):
        backbone = inspect.getsource(LEBTAppr._distill_routed)
        adapt = inspect.getsource(LEBTAppr._adapt_routed)
        self.assertIn("identity_normalized_amap_regression(", backbone)
        self.assertIn("identity_normalized_amap_regression(", adapt)
        self.assertIn('self._c030_record_identity_amap(t, "backbone"', backbone)
        self.assertIn('self._c030_record_identity_amap(t, "adapt"', adapt)
        self.assertIn("r_new = A_g(z_old_hat.detach()) - z_new.detach()", backbone)
        self.assertIn("r_old = D_g(z_new_hat.detach()) - z_old.detach()", backbone)
        self.assertIn("L_new2old = F.mse_loss(z_old_hat, z_old)", backbone)

    def test_bounded_task_diagnostics_count_real_calls_and_effects(self):
        obj = LEBTAppr.__new__(LEBTAppr)
        obj._h6_hooks = types.SimpleNamespace(
            cfg=types.SimpleNamespace(use_identity_normalized_amap=True))
        self.assertTrue(obj._c030_identity_normalized_amap_enabled())
        source = torch.tensor([[1.0, 0.0]])
        target = torch.tensor([[2.0, 0.0]])
        _, first = identity_normalized_amap_regression(source, source, target)
        _, second = identity_normalized_amap_regression(target, source, target)
        obj._c030_record_identity_amap(1, "adapt", first)
        rec = obj._c030_record_identity_amap(1, "adapt", second)
        self.assertEqual(rec["calls"], 2)
        self.assertEqual(rec["non_unit_scale"], 2)
        self.assertEqual(rec["nonzero_relative"], 1)
        self.assertAlmostEqual(rec["relative_first"], 1.0, places=6)
        self.assertAlmostEqual(rec["relative_last"], 0.0, places=7)
        self.assertEqual(len(obj._h6_c030_identity_stats), 1)


if __name__ == "__main__":
    unittest.main()

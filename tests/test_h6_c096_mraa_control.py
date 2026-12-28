# -*- coding: utf-8 -*-
"""C096 MRAA-CTRL — verification contract tests.

C096 is the fixed-unit-cardinality ablation control for C095 MRAA-CC.  Tests
cover flag gating (V1), exact fixed-scale cosine-profile formula (V2), exact
analytical feature-gradient telemetry vs autograd in both normalized and raw
modes (V3), gradient path (V4), zero condition (V5), rescaling invariance
(V6), class-count averaging (V7), validation (V8), H6-AR production wiring
(V9-V10), hook accumulation with a run-fixed reference count (V11), and
source-level dispatch checks (V12).
"""
import os
import pathlib
import unittest
from dataclasses import asdict
from types import SimpleNamespace

import torch

from approach.h6_c096_mraa_control import (
    ANCHOR_WEIGHT,
    flag_enabled,
    memory_referenced_anchor_control,
)
from approach.bicyc_lebt import Appr as LEBTAppr
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids
from approach.pgq_state import VARIANT_TO_MODE, validate_quadrature_config

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent


class TestMRAAControlGeometry(unittest.TestCase):
    def test_flag_gating_and_kill_switch(self):
        self.assertFalse(flag_enabled(SimpleNamespace(
            use_mraa_anchor=False, use_mraa_cardinality_control=True)))
        self.assertFalse(flag_enabled(SimpleNamespace(
            use_mraa_anchor=True, use_mraa_cardinality_control=False)))
        self.assertTrue(flag_enabled(SimpleNamespace(
            use_mraa_anchor=True, use_mraa_cardinality_control=True)))
        os.environ["GLIA_H6_C096"] = "0"
        try:
            self.assertFalse(flag_enabled(SimpleNamespace(
                use_mraa_anchor=True, use_mraa_cardinality_control=True)))
        finally:
            os.environ.pop("GLIA_H6_C096", None)
        self.assertTrue(flag_enabled(SimpleNamespace(
            use_mraa_anchor=True, use_mraa_cardinality_control=True)))

    def test_exact_cosine_profile_formula(self):
        torch.manual_seed(0)
        z_new = torch.randn(5, 8)
        z_old = torch.randn(5, 8)
        means = torch.randn(4, 8)
        loss, st = memory_referenced_anchor_control(
            z_new, z_old, means, normalize=True, weight=1.0)
        un = torch.nn.functional.normalize(z_new, dim=-1)
        uo = torch.nn.functional.normalize(z_old, dim=-1)
        um = torch.nn.functional.normalize(means, dim=-1)
        expected = ((un @ um.t() - uo @ um.t()) ** 2).mean()
        self.assertAlmostEqual(float(loss), float(expected), places=6)
        self.assertAlmostEqual(float(loss), float(ANCHOR_WEIGHT) * float(expected),
                               places=6)
        self.assertEqual(st["mraa_samples"], 5)
        self.assertEqual(st["mraa_classes"], 4)
        self.assertEqual(st["mraa_pairs"], 20)
        self.assertAlmostEqual(st["mraa_cardinality_scale_fixed"], 1.0, places=6)
        self.assertAlmostEqual(st["mraa_counterfactual_scale"], 1.0, places=6)
        self.assertGreater(st["mraa_absdiff_mean"], 0.0)
        self.assertGreaterEqual(st["mraa_absdiff_max"], st["mraa_absdiff_mean"])
        self.assertGreater(st["mraa_feature_grad_norm"], 0.0)
        self.assertGreater(st["mraa_feature_grad_norm_per_sample"], 0.0)

    def test_applied_multiplier_is_fixed_at_one_while_counterfactual_reported(self):
        torch.manual_seed(41)
        z_new = torch.randn(4, 7)
        z_old = torch.randn(4, 7)
        means = torch.randn(8, 7)
        loss, st = memory_referenced_anchor_control(
            z_new, z_old, means, normalize=True, reference_classes=2)
        un = torch.nn.functional.normalize(z_new, dim=-1)
        uo = torch.nn.functional.normalize(z_old, dim=-1)
        um = torch.nn.functional.normalize(means, dim=-1)
        raw = ((un @ um.t() - uo @ um.t()) ** 2).mean()
        # Ablation: loss is NOT rescaled by sqrt(8/2) = 2.0.
        self.assertAlmostEqual(float(loss), float(raw), places=6)
        self.assertAlmostEqual(float(loss), st["mraa_effective_loss"], places=6)
        self.assertAlmostEqual(st["mraa_cardinality_scale_fixed"], 1.0, places=6)
        self.assertAlmostEqual(st["mraa_counterfactual_scale"], 2.0, places=6)
        self.assertEqual(st["mraa_reference_classes"], 2)
        # Counterfactual gradient norm is the applied grad norm times sqrt(C/C0).
        self.assertAlmostEqual(
            st["mraa_feature_grad_norm_counterfactual"],
            st["mraa_feature_grad_norm"] * 2.0, places=5)

    def test_feature_gradient_norm_telemetry_matches_autograd_normalized(self):
        torch.manual_seed(42)
        z_new = torch.randn(6, 9, requires_grad=True)
        z_old = torch.randn(6, 9)
        means = torch.randn(7, 9)
        loss, st = memory_referenced_anchor_control(
            z_new, z_old, means, normalize=True, reference_classes=3)
        grad = torch.autograd.grad(loss, z_new)[0]
        self.assertAlmostEqual(float(grad.norm()), st["mraa_feature_grad_norm"], places=5)
        self.assertAlmostEqual(
            float(grad.norm(dim=-1).mean()),
            st["mraa_feature_grad_norm_per_sample"], places=5)

    def test_feature_gradient_norm_telemetry_matches_autograd_raw(self):
        torch.manual_seed(43)
        z_new = torch.randn(5, 8, requires_grad=True)
        z_old = torch.randn(5, 8)
        means = torch.randn(6, 8)
        loss, st = memory_referenced_anchor_control(
            z_new, z_old, means, normalize=False, reference_classes=2)
        grad = torch.autograd.grad(loss, z_new)[0]
        self.assertAlmostEqual(float(grad.norm()), st["mraa_feature_grad_norm"], places=5)
        self.assertAlmostEqual(
            float(grad.norm(dim=-1).mean()),
            st["mraa_feature_grad_norm_per_sample"], places=5)

    def test_zero_when_features_equal_old_model(self):
        torch.manual_seed(1)
        z = torch.randn(6, 8)
        means = torch.randn(3, 8)
        loss, st = memory_referenced_anchor_control(z, z.clone(), means, normalize=True)
        self.assertEqual(float(loss), 0.0)
        self.assertEqual(st["mraa_absdiff_mean"], 0.0)
        self.assertEqual(st["mraa_absdiff_max"], 0.0)

    def test_gradient_flows_only_through_new_features(self):
        torch.manual_seed(2)
        z_new = torch.randn(4, 6, requires_grad=True)
        z_old = torch.randn(4, 6)
        means = torch.randn(3, 6)
        loss, _ = memory_referenced_anchor_control(z_new, z_old, means, normalize=True)
        loss.backward()
        self.assertIsNotNone(z_new.grad)
        self.assertTrue(bool(torch.isfinite(z_new.grad).all()))
        self.assertGreater(float(z_new.grad.abs().sum()), 0.0)
        self.assertIsNone(z_old.grad)
        self.assertIsNone(means.grad)

    def test_positive_rescaling_invariance_matches_normalised_readout(self):
        torch.manual_seed(3)
        z_new = torch.randn(5, 7)
        z_old = torch.randn(5, 7)
        means = torch.randn(4, 7)
        base, _ = memory_referenced_anchor_control(z_new, z_old, means, normalize=True)
        scaled, _ = memory_referenced_anchor_control(
            z_new * 3.5, z_old * 0.2, means * 2.0, normalize=True)
        self.assertAlmostEqual(float(base), float(scaled), places=6)
        raw_base, _ = memory_referenced_anchor_control(
            z_new, z_old, means, normalize=False)
        raw_scaled, _ = memory_referenced_anchor_control(
            z_new * 3.5, z_old * 0.2, means * 2.0, normalize=False)
        self.assertNotAlmostEqual(float(raw_base), float(raw_scaled), places=4)

    def test_class_count_averaging_is_invariant_to_mean_duplication(self):
        torch.manual_seed(4)
        z_new = torch.randn(5, 7)
        z_old = torch.randn(5, 7)
        means = torch.randn(3, 7)
        l1, _ = memory_referenced_anchor_control(z_new, z_old, means, normalize=True)
        l2, _ = memory_referenced_anchor_control(
            z_new, z_old, torch.cat([means, means], 0), normalize=True)
        self.assertAlmostEqual(float(l1), float(l2), places=6)

    def test_reference_classes_must_be_positive(self):
        z = torch.randn(2, 4)
        with self.assertRaises(ValueError):
            memory_referenced_anchor_control(z, z.clone(), torch.randn(3, 4),
                                             normalize=True, reference_classes=0)

    def test_shape_validation(self):
        z = torch.randn(3, 5)
        means = torch.randn(2, 5)
        with self.assertRaises(ValueError):
            memory_referenced_anchor_control(z, torch.randn(4, 5), means, True)
        with self.assertRaises(ValueError):
            memory_referenced_anchor_control(z, z.clone(), torch.randn(2, 6), True)
        with self.assertRaises(ValueError):
            memory_referenced_anchor_control(z, z.clone(), torch.randn(0, 5), True)


class TestMRAAControlProductionWiring(unittest.TestCase):
    def test_variant_is_exact_h6_ar_clone_with_control_flags(self):
        self.assertIn("H6-AR-MRAA-CTRL", candidate_h6_config_ids())
        base = asdict(candidate_h6_config("H6-AR"))
        alias = asdict(candidate_h6_config("H6-AR-MRAA-CTRL"))
        self.assertTrue(base["use_mraa_anchor"])
        self.assertTrue(base["use_mraa_cardinality_control"])
        self.assertEqual(alias, base)
        resolved_alias = validate_quadrature_config(
            "H6-AR-MRAA-CTRL", "qmc_gaussian_closure", 10000, 64, "full", "0", "0")
        self.assertEqual(resolved_alias["variant"], "H6-AR-MRAA-CTRL")
        self.assertEqual(VARIANT_TO_MODE["H6-AR"], "qmc_gaussian_closure")
        self.assertEqual(VARIANT_TO_MODE["H6-AR-MRAA-CTRL"], "qmc_gaussian_closure")
        resolved_ar = validate_quadrature_config(
            "H6-AR", "qmc_gaussian_closure", 10000, 64, "full", "0", "0")
        self.assertEqual(resolved_ar["variant"], "H6-AR")

    def test_hook_returns_none_when_flag_off(self):
        fake = LEBTAppr.__new__(LEBTAppr)
        fake._h6_hooks = SimpleNamespace(cfg=SimpleNamespace(
            use_mraa_anchor=False, use_mraa_cardinality_control=True))
        fake.means = torch.randn(3, 6)
        fake.is_normalization = True
        z_new = torch.randn(4, 6, requires_grad=True)
        z_old = torch.randn(4, 6)
        out = LEBTAppr._c096_mraa_control_term(fake, 3, z_new, z_old)
        self.assertIsNone(out)
        self.assertFalse(hasattr(fake, "_c096_stats"))

    def test_hook_is_inert_without_stored_old_classes(self):
        fake = LEBTAppr.__new__(LEBTAppr)
        fake._h6_hooks = SimpleNamespace(cfg=SimpleNamespace(
            use_mraa_anchor=True, use_mraa_cardinality_control=True))
        fake.means = torch.zeros(0, 6)
        fake.is_normalization = True
        out = LEBTAppr._c096_mraa_control_term(fake, 0, torch.randn(2, 6), torch.randn(2, 6))
        self.assertIsNone(out)

    def test_hook_accumulates_stats_and_keeps_run_fixed_reference(self):
        torch.manual_seed(5)
        fake = LEBTAppr.__new__(LEBTAppr)
        fake._h6_hooks = SimpleNamespace(cfg=SimpleNamespace(
            use_mraa_anchor=True, use_mraa_cardinality_control=True))
        fake.means = torch.randn(3, 6)
        fake.is_normalization = True
        z_new = torch.randn(4, 6, requires_grad=True)
        z_old = torch.randn(4, 6)
        loss = LEBTAppr._c096_mraa_control_term(fake, 3, z_new, z_old)
        self.assertIsNotNone(loss)
        self.assertTrue(bool(torch.isfinite(loss)))
        self.assertEqual(fake._c096_stats["c096_mraa_batches"], 1.0)
        self.assertEqual(fake._c096_stats["c096_mraa_pairs"], 12.0)
        self.assertGreater(fake._c096_stats["c096_mraa_loss_sum"], 0.0)
        self.assertEqual(fake._c096_mraa_reference_classes, 3)
        self.assertAlmostEqual(
            fake._c096_stats["c096_mraa_counterfactual_scale_sum"], 1.0, places=6)
        self.assertAlmostEqual(
            fake._c096_stats["c096_mraa_effective_loss_sum"],
            fake._c096_stats["c096_mraa_loss_sum"], places=6)
        # Growing memory: applied scale stays 1, counterfactual scale = sqrt(12/3)=2.
        fake.means = torch.randn(12, 6)
        LEBTAppr._c096_mraa_control_term(fake, 3, z_new, z_old)
        self.assertAlmostEqual(
            fake._c096_stats["c096_mraa_counterfactual_scale_sum"], 3.0, places=6)
        self.assertAlmostEqual(
            fake._c096_stats["c096_mraa_effective_loss_sum"],
            fake._c096_stats["c096_mraa_loss_sum"], places=6)
        # Task change resets per-task stats but keeps the run-fixed reference C0.
        LEBTAppr._c096_mraa_control_term(fake, 4, z_new, z_old)
        self.assertEqual(fake._c096_task, 4)
        self.assertEqual(fake._c096_stats["c096_mraa_batches"], 1.0)
        self.assertEqual(fake._c096_mraa_reference_classes, 3)
        self.assertAlmostEqual(
            fake._c096_stats["c096_mraa_counterfactual_scale_sum"], 2.0, places=6)

    def test_source_dispatch_and_telemetry_wiring(self):
        lebt = (ROOT / "src" / "approach" / "bicyc_lebt.py").read_text(
            encoding="utf-8")
        fused = (ROOT / "src" / "approach" / "bicyc_lebt_apg.py").read_text(
            encoding="utf-8")
        self.assertIn("def _c096_mraa_control_term", lebt)
        self.assertIn("_mraa_ctrl_term = _mraa_ctrl_fn(t, z_new, z_old)", lebt)
        self.assertIn("kd = kd + _mraa_ctrl_term", lebt)
        self.assertIn('"event": "h6_c096_mraa_control"', fused)
        self.assertIn("c096_mraa_loss_mean", fused)


if __name__ == "__main__":
    unittest.main()

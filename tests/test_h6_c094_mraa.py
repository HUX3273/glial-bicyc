# -*- coding: utf-8 -*-
"""C094 MRAA — verification contract tests.

Covers the mechanism algebra (V2-V3), gradient path (V4), readout-geometry
invariance (V5-V6), input validation (V7), H6-AR production wiring (V8-V9)
and source-level dispatch checks (V10).
"""
import os
import pathlib
import unittest
from dataclasses import asdict
from types import SimpleNamespace

import torch

from approach.h6_c094_mraa import (
    ANCHOR_WEIGHT,
    flag_enabled,
    memory_referenced_anchor,
)
from approach.bicyc_lebt import Appr as LEBTAppr
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids
from approach.pgq_state import VARIANT_TO_MODE, validate_quadrature_config

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent


class TestMRAAGeometry(unittest.TestCase):
    def test_flag_gating_and_kill_switch(self):
        self.assertFalse(flag_enabled(SimpleNamespace(use_mraa_anchor=False)))
        self.assertTrue(flag_enabled(SimpleNamespace(use_mraa_anchor=True)))
        os.environ["GLIA_H6_C094"] = "0"
        try:
            self.assertFalse(flag_enabled(SimpleNamespace(use_mraa_anchor=True)))
        finally:
            os.environ.pop("GLIA_H6_C094", None)
        self.assertTrue(flag_enabled(SimpleNamespace(use_mraa_anchor=True)))

    def test_exact_cosine_profile_formula(self):
        torch.manual_seed(0)
        z_new = torch.randn(5, 8)
        z_old = torch.randn(5, 8)
        means = torch.randn(4, 8)
        loss, st = memory_referenced_anchor(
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
        self.assertGreater(st["mraa_absdiff_mean"], 0.0)
        self.assertGreaterEqual(st["mraa_absdiff_max"], st["mraa_absdiff_mean"])
        self.assertGreater(st["mraa_feature_grad_norm"], 0.0)
        self.assertGreater(st["mraa_feature_grad_norm_per_sample"], 0.0)

    def test_feature_gradient_norm_telemetry_matches_autograd(self):
        torch.manual_seed(42)
        z_new = torch.randn(6, 9, requires_grad=True)
        z_old = torch.randn(6, 9)
        means = torch.randn(7, 9)
        loss, st = memory_referenced_anchor(
            z_new, z_old, means, normalize=True, reference_classes=3)
        grad = torch.autograd.grad(loss, z_new)[0]
        self.assertAlmostEqual(float(grad.norm()), st["mraa_feature_grad_norm"], places=5)
        self.assertAlmostEqual(
            float(grad.norm(dim=-1).mean()),
            st["mraa_feature_grad_norm_per_sample"], places=5)

    def test_zero_when_features_equal_old_model(self):
        torch.manual_seed(1)
        z = torch.randn(6, 8)
        means = torch.randn(3, 8)
        loss, st = memory_referenced_anchor(z, z.clone(), means, normalize=True)
        self.assertEqual(float(loss), 0.0)
        self.assertEqual(st["mraa_absdiff_mean"], 0.0)
        self.assertEqual(st["mraa_absdiff_max"], 0.0)

    def test_gradient_flows_only_through_new_features(self):
        torch.manual_seed(2)
        z_new = torch.randn(4, 6, requires_grad=True)
        z_old = torch.randn(4, 6)
        means = torch.randn(3, 6)
        loss, _ = memory_referenced_anchor(z_new, z_old, means, normalize=True)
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
        base, _ = memory_referenced_anchor(z_new, z_old, means, normalize=True)
        scaled, _ = memory_referenced_anchor(
            z_new * 3.5, z_old * 0.2, means * 2.0, normalize=True)
        self.assertAlmostEqual(float(base), float(scaled), places=6)
        raw_base, _ = memory_referenced_anchor(z_new, z_old, means, normalize=False)
        raw_scaled, _ = memory_referenced_anchor(
            z_new * 3.5, z_old * 0.2, means * 2.0, normalize=False)
        self.assertNotAlmostEqual(float(raw_base), float(raw_scaled), places=4)

    def test_class_count_averaging_is_invariant_to_mean_duplication(self):
        torch.manual_seed(4)
        z_new = torch.randn(5, 7)
        z_old = torch.randn(5, 7)
        means = torch.randn(3, 7)
        l1, _ = memory_referenced_anchor(z_new, z_old, means, normalize=True)
        l2, _ = memory_referenced_anchor(
            z_new, z_old, torch.cat([means, means], 0), normalize=True)
        self.assertAlmostEqual(float(l1), float(l2), places=6)

    def test_cardinality_compensation_uses_sqrt_relative_class_count(self):
        torch.manual_seed(41)
        z_new = torch.randn(4, 7, requires_grad=True)
        z_old = torch.randn(4, 7)
        means = torch.randn(8, 7)
        loss, st = memory_referenced_anchor(
            z_new, z_old, means, normalize=True, reference_classes=2)
        un = torch.nn.functional.normalize(z_new, dim=-1)
        uo = torch.nn.functional.normalize(z_old, dim=-1)
        um = torch.nn.functional.normalize(means, dim=-1)
        raw = ((un @ um.t() - uo @ um.t()) ** 2).mean()
        self.assertAlmostEqual(float(loss), float(raw) * 2.0, places=6)
        self.assertAlmostEqual(st["mraa_cardinality_scale"], 2.0, places=6)
        self.assertAlmostEqual(float(loss), st["mraa_effective_loss"], places=6)
        self.assertEqual(st["mraa_reference_classes"], 2)

    def test_cardinality_reference_must_be_positive(self):
        z = torch.randn(2, 4)
        with self.assertRaises(ValueError):
            memory_referenced_anchor(z, z.clone(), torch.randn(3, 4),
                                     normalize=True, reference_classes=0)

    def test_shape_validation(self):
        z = torch.randn(3, 5)
        means = torch.randn(2, 5)
        with self.assertRaises(ValueError):
            memory_referenced_anchor(z, torch.randn(4, 5), means, True)
        with self.assertRaises(ValueError):
            memory_referenced_anchor(z, z.clone(), torch.randn(2, 6), True)
        with self.assertRaises(ValueError):
            memory_referenced_anchor(z, z.clone(), torch.randn(0, 5), True)


class TestMRAAProductionWiring(unittest.TestCase):
    def test_variant_is_exact_h6_ar_clone_plus_one_flag(self):
        self.assertIn("H6-AR-MRAA", candidate_h6_config_ids())
        base = asdict(candidate_h6_config("H6-AR"))
        alias = asdict(candidate_h6_config("H6-AR-MRAA"))
        # The Controller runs --h6-variant H6-AR: MRAA must be active on the
        # registered H6-AR entry itself; H6-AR-MRAA is an identical alias.
        self.assertTrue(base["use_mraa_anchor"])
        self.assertTrue(base["use_mraa_cardinality_compensation"])
        self.assertEqual(alias, base)
        cc_alias = asdict(candidate_h6_config("H6-AR-MRAA-CC"))
        self.assertEqual(cc_alias, base)
        resolved_cc = validate_quadrature_config(
            "H6-AR-MRAA-CC", "qmc_gaussian_closure", 10000, 64, "full", "0", "0")
        self.assertEqual(resolved_cc["variant"], "H6-AR-MRAA-CC")
        self.assertEqual(VARIANT_TO_MODE["H6-AR"], "qmc_gaussian_closure")
        self.assertEqual(VARIANT_TO_MODE["H6-AR-MRAA"], "qmc_gaussian_closure")
        resolved = validate_quadrature_config(
            "H6-AR-MRAA", "qmc_gaussian_closure", 10000, 64, "full", "0", "0")
        self.assertEqual(resolved["variant"], "H6-AR-MRAA")
        resolved_ar = validate_quadrature_config(
            "H6-AR", "qmc_gaussian_closure", 10000, 64, "full", "0", "0")
        self.assertEqual(resolved_ar["variant"], "H6-AR")

    def test_hook_returns_none_when_flag_off(self):
        fake = LEBTAppr.__new__(LEBTAppr)
        fake._h6_hooks = SimpleNamespace(cfg=SimpleNamespace(use_mraa_anchor=False))
        fake.means = torch.randn(3, 6)
        fake.is_normalization = True
        z_new = torch.randn(4, 6, requires_grad=True)
        z_old = torch.randn(4, 6)
        out = LEBTAppr._c094_mraa_term(fake, 3, z_new, z_old)
        self.assertIsNone(out)
        self.assertFalse(hasattr(fake, "_c094_stats"))

    def test_hook_accumulates_stats_and_resets_per_task(self):
        fake = LEBTAppr.__new__(LEBTAppr)
        fake._h6_hooks = SimpleNamespace(cfg=SimpleNamespace(
            use_mraa_anchor=True, use_mraa_cardinality_compensation=True))
        fake.means = torch.randn(3, 6)
        fake.is_normalization = True
        z_new = torch.randn(4, 6, requires_grad=True)
        z_old = torch.randn(4, 6)
        loss = LEBTAppr._c094_mraa_term(fake, 3, z_new, z_old)
        self.assertIsNotNone(loss)
        self.assertTrue(bool(torch.isfinite(loss)))
        self.assertEqual(fake._c094_stats["c094_mraa_batches"], 1.0)
        self.assertEqual(fake._c094_stats["c094_mraa_pairs"], 12.0)
        self.assertGreater(fake._c094_stats["c094_mraa_loss_sum"], 0.0)
        self.assertEqual(fake._c095_mraa_reference_classes, 3)
        self.assertAlmostEqual(fake._c094_stats["c095_mraa_cardinality_scale_sum"], 1.0)
        fake.means = torch.randn(12, 6)
        LEBTAppr._c094_mraa_term(fake, 3, z_new, z_old)
        self.assertAlmostEqual(fake._c094_stats["c095_mraa_cardinality_scale_sum"], 3.0)
        LEBTAppr._c094_mraa_term(fake, 3, z_new, z_old)
        self.assertEqual(fake._c094_stats["c094_mraa_batches"], 3.0)
        LEBTAppr._c094_mraa_term(fake, 4, z_new, z_old)
        self.assertEqual(fake._c094_task, 4)
        self.assertEqual(fake._c094_stats["c094_mraa_batches"], 1.0)

    def test_hook_is_inert_without_stored_old_classes(self):
        fake = LEBTAppr.__new__(LEBTAppr)
        fake._h6_hooks = SimpleNamespace(cfg=SimpleNamespace(use_mraa_anchor=True))
        fake.means = torch.zeros(0, 6)
        fake.is_normalization = True
        out = LEBTAppr._c094_mraa_term(fake, 0, torch.randn(2, 6), torch.randn(2, 6))
        self.assertIsNone(out)

    def test_source_dispatch_and_telemetry_wiring(self):
        lebt = (ROOT / "src" / "approach" / "bicyc_lebt.py").read_text(
            encoding="utf-8")
        fused = (ROOT / "src" / "approach" / "bicyc_lebt_apg.py").read_text(
            encoding="utf-8")
        self.assertIn("def _c094_mraa_term", lebt)
        self.assertIn("_mraa_term = _mraa_fn(t, z_new, z_old)", lebt)
        self.assertIn("kd = kd + _mraa_term", lebt)
        self.assertIn('"event": "h6_c094_mraa"', fused)
        self.assertIn("c094_mraa_loss_mean", fused)


if __name__ == "__main__":
    unittest.main()

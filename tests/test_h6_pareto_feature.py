import os
import sys
import unittest
from dataclasses import asdict

import torch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from approach.h6_pareto_feature import pareto_feature_merge
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids
from approach.pgq_state import VARIANT_TO_MODE, validate_quadrature_config


class TestParetoFeatureMerge(unittest.TestCase):
    def test_nonconflicting_gradients_are_exact_identity(self):
        ce = torch.tensor([[1.0, 0.0], [0.0, 2.0]])
        kd = torch.tensor([[0.5, 0.0], [0.0, 1.0]])
        merged, stats = pareto_feature_merge(ce, kd)
        self.assertTrue(torch.equal(merged, ce + kd))
        self.assertEqual(stats["pareto_active"], 0.0)
        self.assertAlmostEqual(stats["pareto_norm_ratio"], 1.0, places=7)

    def test_conflicting_gradients_get_common_descent_direction(self):
        ce = torch.tensor([[1.0, 0.0]], dtype=torch.float64)
        kd = torch.tensor([[-0.5, 1.0]], dtype=torch.float64)
        merged, stats = pareto_feature_merge(ce, kd)
        self.assertEqual(stats["pareto_active"], 1.0)
        self.assertLess(stats["pareto_cos"], 0.0)
        self.assertAlmostEqual(float(merged.norm()), float((ce + kd).norm()), places=10)
        self.assertGreater(float((merged * ce).sum()), 0.0)
        self.assertGreater(float((merged * kd).sum()), 0.0)

    def test_merge_is_symmetric_under_objective_swap(self):
        ce = torch.tensor([[1.0, 0.0], [0.0, 0.5]])
        kd = torch.tensor([[-0.5, 1.0], [0.0, -1.0]])
        a, sa = pareto_feature_merge(ce, kd)
        b, sb = pareto_feature_merge(kd, ce)
        self.assertTrue(torch.allclose(a, b, atol=1e-6, rtol=1e-6))
        self.assertAlmostEqual(sa["pareto_norm_ratio"], 1.0, places=6)
        self.assertAlmostEqual(sb["pareto_norm_ratio"], 1.0, places=6)

    def test_antiparallel_degenerate_case_fails_closed(self):
        ce = torch.tensor([[1.0, 0.0]])
        kd = torch.tensor([[-1.0, 0.0]])
        merged, stats = pareto_feature_merge(ce, kd)
        self.assertTrue(torch.equal(merged, ce + kd))
        self.assertEqual(stats["pareto_active"], 0.0)
        self.assertEqual(stats["pareto_degenerate"], 1.0)

    def test_zero_gradient_is_identity(self):
        ce = torch.zeros(2, 3)
        kd = torch.ones(2, 3)
        merged, stats = pareto_feature_merge(ce, kd)
        self.assertTrue(torch.equal(merged, ce + kd))
        self.assertEqual(stats["pareto_active"], 0.0)

    def test_shape_and_finite_validation(self):
        with self.assertRaises(ValueError):
            pareto_feature_merge(torch.zeros(2, 3), torch.zeros(2, 4))
        bad = torch.tensor([float("nan")])
        with self.assertRaises(FloatingPointError):
            pareto_feature_merge(bad, torch.ones_like(bad))

    def test_feature_hook_preserves_auxiliary_and_private_parameter_gradients(self):
        x = torch.tensor([[1.0, 2.0]], requires_grad=True)
        classifier_w = torch.nn.Parameter(torch.tensor([1.0, 0.0]))
        private_w = torch.nn.Parameter(torch.tensor([-0.5, 1.0]))
        ce = (x * classifier_w).sum()
        private_term = torch.tensor(0.7, requires_grad=True)
        kd = (x * private_w).sum() + 3.0 * private_term
        auxiliary = 0.25 * (x.square()).sum()

        g_ce = torch.autograd.grad(ce, x, retain_graph=True)[0]
        g_kd = torch.autograd.grad(kd, x, retain_graph=True)[0]
        merged, stats = pareto_feature_merge(g_ce, g_kd)
        self.assertEqual(stats["pareto_active"], 1.0)
        g_aux = torch.autograd.grad(auxiliary, x, retain_graph=True)[0]
        handle = x.register_hook(
            lambda incoming: incoming - g_ce.detach() - g_kd.detach() + merged.detach())
        (ce + kd + auxiliary).backward()
        handle.remove()

        self.assertTrue(torch.allclose(x.grad, merged + g_aux, atol=1e-6, rtol=1e-6))
        self.assertTrue(torch.equal(classifier_w.grad, x.detach().reshape(-1)))
        self.assertAlmostEqual(float(private_w.grad[0]), 1.0, places=7)
        self.assertAlmostEqual(float(private_w.grad[1]), 2.0, places=7)
        self.assertAlmostEqual(float(private_term.grad), 3.0, places=7)

        # After hook removal, a fresh graph must use the untouched sum path.
        x2 = torch.tensor([[1.0, 2.0]], requires_grad=True)
        (x2 * classifier_w.detach()).sum().backward()
        self.assertTrue(torch.equal(x2.grad, classifier_w.detach().reshape(1, -1)))

    def test_production_wiring_is_opt_in_and_feature_local(self):
        path = os.path.join(ROOT, "src", "approach", "bicyc_apg.py")
        with open(path, "r", encoding="utf-8") as fh:
            source = fh.read()
        self.assertIn("pareto_feature_merge", source)
        self.assertIn("use_pareto_feature_merge", source)
        self.assertIn("features.register_hook(_pareto_feature_hook)", source)
        self.assertIn("grad - _g_ce_fixed - _g_kd_fixed", source)
        self.assertIn("probe_cls.update(_pareto_stats)", source)

    def test_variant_identity_and_pgq_resolution(self):
        self.assertIn("H6-AR-PARETO", candidate_h6_config_ids())
        # Controller runs the stable H6-AR entry, so the candidate arm must
        # carry the flag there; the taskbook alias resolves to the same arm.
        base = candidate_h6_config("H6-AR")
        alias = candidate_h6_config("H6-AR-PARETO")
        self.assertTrue(base.use_pareto_feature_merge)
        self.assertTrue(alias.use_pareto_feature_merge)
        alias_fields = asdict(alias)
        base_fields = asdict(base)
        self.assertTrue(alias_fields.pop("use_pareto_feature_merge"))
        self.assertTrue(base_fields.pop("use_pareto_feature_merge"))
        self.assertEqual(alias_fields, base_fields)
        self.assertEqual(VARIANT_TO_MODE["H6-AR-PARETO"], "qmc_gaussian_closure")
        self.assertEqual(VARIANT_TO_MODE["H6-AR"], "qmc_gaussian_closure")
        resolved = validate_quadrature_config(
            "H6-AR-PARETO", alias.quadrature_state_mode, 10000, 64,
            "full", "0", "0")
        self.assertEqual(resolved["variant"], "H6-AR-PARETO")

    def test_frozen_h6_eff_config_hash_unchanged(self):
        import hashlib
        import json
        from approach.glia61.config import FROZEN_H6_EFF, config_hash
        h = config_hash(FROZEN_H6_EFF)
        self.assertEqual(
            h,
            "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287")


if __name__ == "__main__":
    unittest.main()

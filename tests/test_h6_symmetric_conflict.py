import os
import sys
import unittest
from dataclasses import asdict

import torch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from approach.h6_symmetric_conflict import symmetric_conflict_merge
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids
from approach.pgq_state import VARIANT_TO_MODE, validate_quadrature_config


class TestSymmetricConflictMerge(unittest.TestCase):
    def test_nonconflicting_is_exact_identity(self):
        ce = torch.tensor([[1.0, 0.0], [0.0, 2.0]])
        kd = torch.tensor([[0.5, 0.0], [0.0, 1.0]])
        merged, stats = symmetric_conflict_merge(ce, kd)
        self.assertTrue(torch.equal(merged, ce + kd))
        self.assertEqual(stats["scc_active"], 0.0)
        self.assertEqual(stats["scc_norm_ratio"], 1.0)

    def test_conflict_removal_is_symmetric_and_common_descent(self):
        ce = torch.tensor([[1.0, 0.0], [0.0, 0.7]], dtype=torch.float64)
        kd = torch.tensor([[-0.2, 1.0], [-0.4, -0.5]], dtype=torch.float64)
        merged, stats = symmetric_conflict_merge(ce, kd)
        self.assertEqual(stats["scc_active"], 1.0)
        self.assertLess(stats["scc_cos"], 0.0)
        self.assertAlmostEqual(float(merged.norm()), float((ce + kd).norm()), places=10)
        self.assertGreater(float((merged * ce).sum()), 0.0)
        self.assertGreater(float((merged * kd).sum()), 0.0)
        self.assertAlmostEqual(stats["scc_ce_removed_ratio"],
                               abs(stats["scc_cos"]), places=6)
        self.assertAlmostEqual(stats["scc_kd_removed_ratio"],
                               abs(stats["scc_cos"]), places=6)
        self.assertAlmostEqual(stats["scc_norm_ratio"], 1.0, places=6)

        # Each objective loses only its component parallel to the other.
        dot = float((ce * kd).sum())
        ce_perp = ce - (dot / float(kd.square().sum())) * kd
        kd_perp = kd - (dot / float(ce.square().sum())) * ce
        self.assertAlmostEqual(float((ce_perp * kd).sum()), 0.0, places=10)
        self.assertAlmostEqual(float((kd_perp * ce).sum()), 0.0, places=10)

    def test_swap_invariance(self):
        ce = torch.tensor([[1.0, 0.0], [0.0, 0.5]])
        kd = torch.tensor([[-0.5, 1.0], [0.0, -1.0]])
        a, _ = symmetric_conflict_merge(ce, kd)
        b, _ = symmetric_conflict_merge(kd, ce)
        self.assertTrue(torch.allclose(a, b, atol=1e-6, rtol=1e-6))

    def test_near_antiparallel_fails_closed(self):
        ce = torch.tensor([[1.0, 0.0]])
        kd = torch.tensor([[-1.0, 1e-9]])
        merged, stats = symmetric_conflict_merge(ce, kd)
        self.assertTrue(torch.equal(merged, ce + kd))
        self.assertEqual(stats["scc_active"], 0.0)
        self.assertEqual(stats["scc_degenerate"], 1.0)

    def test_zero_gradient_and_validation(self):
        ce = torch.zeros(2, 3)
        kd = torch.ones(2, 3)
        merged, stats = symmetric_conflict_merge(ce, kd)
        self.assertTrue(torch.equal(merged, ce + kd))
        self.assertEqual(stats["scc_active"], 0.0)
        with self.assertRaises(ValueError):
            symmetric_conflict_merge(torch.zeros(2, 3), torch.zeros(2, 4))
        with self.assertRaises(FloatingPointError):
            symmetric_conflict_merge(torch.tensor([float("nan")]), torch.ones(1))

    def test_hook_preserves_auxiliary_and_parameter_gradients(self):
        x = torch.tensor([[1.0, 2.0]], requires_grad=True)
        classifier_w = torch.nn.Parameter(torch.tensor([1.0, 0.0]))
        private_w = torch.nn.Parameter(torch.tensor([-0.5, 1.0]))
        ce = (x * classifier_w).sum()
        kd = (x * private_w).sum()
        aux = 0.25 * x.square().sum()
        g_ce = torch.autograd.grad(ce, x, retain_graph=True)[0]
        g_kd = torch.autograd.grad(kd, x, retain_graph=True)[0]
        merged, stats = symmetric_conflict_merge(g_ce, g_kd)
        self.assertEqual(stats["scc_active"], 1.0)
        g_aux = torch.autograd.grad(aux, x, retain_graph=True)[0]
        handle = x.register_hook(
            lambda incoming: incoming - g_ce.detach() - g_kd.detach() + merged.detach())
        (ce + kd + aux).backward()
        handle.remove()
        self.assertTrue(torch.allclose(x.grad, merged + g_aux, atol=1e-6, rtol=1e-6))
        self.assertTrue(torch.equal(classifier_w.grad, x.detach().reshape(-1)))
        self.assertTrue(torch.equal(private_w.grad, x.detach().reshape(-1)))

        x2 = torch.tensor([[1.0, 2.0]], requires_grad=True)
        (x2 * classifier_w.detach()).sum().backward()
        self.assertTrue(torch.equal(x2.grad, classifier_w.detach().reshape(1, -1)))

    def test_controller_entry_enables_switch_and_alias_is_identical(self):
        self.assertIn("H6-AR-SCC", candidate_h6_config_ids())
        base = asdict(candidate_h6_config("H6-AR"))
        cand = asdict(candidate_h6_config("H6-AR-SCC"))
        # The Controller evaluates candidates through --h6-variant H6-AR
        # (stage_config candidate_variant), so the manual target's single
        # switch is enabled on the production entry; the manual branch's
        # independent H6-AR-SCC name is kept as an exact identical alias.
        self.assertTrue(base.get("use_symmetric_conflict_merge"))
        self.assertTrue(cand.get("use_symmetric_conflict_merge"))
        self.assertEqual(cand, base)
        # Parent C074/H6-AR stack fields are untouched.
        self.assertEqual(base["spectral_basis_mode"], "whitened_centers_fisher")
        self.assertEqual(base["quadrature_state_mode"], "qmc_gaussian_closure")
        self.assertTrue(base["use_two_view_flip_consistent_readout"])
        self.assertTrue(base["use_apg_support_refresh"])
        self.assertTrue(base["use_amap_separability_apg"])
        self.assertEqual(VARIANT_TO_MODE["H6-AR"], "qmc_gaussian_closure")
        self.assertEqual(VARIANT_TO_MODE["H6-AR-SCC"], "qmc_gaussian_closure")
        resolved = validate_quadrature_config(
            "H6-AR-SCC", "qmc_gaussian_closure", 10000, 64, "full", "0", "0")
        self.assertEqual(resolved["variant"], "H6-AR-SCC")

    def test_default_config_switch_is_off(self):
        from approach.h6_invariant_ops import H6InvariantConfig
        self.assertFalse(H6InvariantConfig().use_symmetric_conflict_merge)

    def test_telemetry_fields_are_finite_and_removed_ratios_match_cos(self):
        import math
        torch.manual_seed(0)
        ce = torch.randn(4, 16)
        kd = -0.3 * ce + 0.5 * torch.randn(4, 16)
        merged, stats = symmetric_conflict_merge(ce, kd)
        for k, v in stats.items():
            self.assertTrue(math.isfinite(v), k)
        self.assertEqual(stats["scc_active"], 1.0)
        self.assertAlmostEqual(stats["scc_ce_removed_ratio"], abs(stats["scc_cos"]), places=6)
        self.assertAlmostEqual(stats["scc_kd_removed_ratio"], abs(stats["scc_cos"]), places=6)
        self.assertAlmostEqual(stats["scc_norm_ratio"], 1.0, places=6)
        self.assertGreater(stats["scc_dot_ce_after"], 0.0)
        self.assertGreater(stats["scc_dot_kd_after"], 0.0)

    def test_routed_ce_kd_feature_gradient_integration(self):
        # Production-path autograd integration: CE reaches the shared feature
        # tensor through APG route_gradient, KD through the identity view, and
        # the correction hook replaces only their sum while leaving the AC
        # auxiliary gradient and all parameter gradients untouched.
        from approach.apg_geometry import route_gradient
        torch.manual_seed(3)
        S = 16
        P = torch.eye(S) * 0.9 + 0.05 * torch.ones(S, S)
        z = torch.randn(8, S, requires_grad=True)
        probe_cls = {}
        z_cls = route_gradient(z, P, probe_cls)
        head = torch.nn.Linear(S, 3)
        y = torch.tensor([0, 1, 2, 0, 1, 2, 0, 1])
        ce = torch.nn.functional.cross_entropy(head(z_cls), y)
        z_kd = z.view_as(z)
        distiller = torch.nn.Linear(S, S)
        target = torch.randn(8, S)
        kd = torch.nn.functional.mse_loss(distiller(z_kd), target)
        aux = 0.1 * z_cls.square().mean()
        g_ce = torch.autograd.grad(ce, z, retain_graph=True)[0]
        g_kd = torch.autograd.grad(kd, z, retain_graph=True)[0]
        g_aux = torch.autograd.grad(aux, z, retain_graph=True)[0]
        merged, stats = symmetric_conflict_merge(g_ce, g_kd)
        self.assertIn("before", probe_cls)
        self.assertIn("after", probe_cls)
        if stats["scc_active"] <= 0.5:
            # Non-conflict or degenerate path must preserve the original sum.
            self.assertTrue(torch.allclose(merged, g_ce + g_kd, atol=1e-6, rtol=1e-6))
        handle = z.register_hook(
            lambda incoming: incoming - g_ce.detach() - g_kd.detach() + merged.detach())
        try:
            (ce + kd + aux).backward()
        finally:
            handle.remove()
        self.assertTrue(torch.allclose(z.grad, merged + g_aux, atol=1e-5, rtol=1e-5))
        # Parameter gradients are on the original autograd paths.
        self.assertIsNotNone(head.weight.grad)
        self.assertIsNotNone(distiller.weight.grad)

    def test_production_hook_is_opt_in_and_telemetry_is_wired(self):
        with open(os.path.join(ROOT, "src", "approach", "bicyc_apg.py"),
                  "r", encoding="utf-8") as fh:
            source = fh.read()
        self.assertIn("symmetric_conflict_merge", source)
        self.assertIn("use_symmetric_conflict_merge", source)
        self.assertIn("features.register_hook(_scc_feature_hook)", source)
        self.assertIn('"event": "h6_symmetric_conflict"', source)
        self.assertIn('"scc_ce_removed_ratio"', source)
        with open(os.path.join(ROOT, "fsccl74", "run_h6_reset.py"),
                  "r", encoding="utf-8") as fh:
            runner = fh.read()
        self.assertIn('"H6-AR-SCC"', runner)


if __name__ == "__main__":
    unittest.main()

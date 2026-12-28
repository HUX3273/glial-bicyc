import unittest
from dataclasses import asdict
import numpy as np
from types import SimpleNamespace

import torch
from torch import nn

from approach.h6_dabc_clip import (
    dominance_aware_block_clip,
    validate_parameter_partition,
)
from approach.bicyc_apg import Appr as APGAppr
from approach.glia61.config import candidate_h6_config, candidate_h6_config_ids
from approach.pgq_state import VARIANT_TO_MODE, validate_quadrature_config


def _parameter_with_grad(values):
    p = nn.Parameter(torch.zeros(len(values), dtype=torch.float64))
    p.grad = torch.tensor(values, dtype=torch.float64)
    return p


class TestDABCGeometry(unittest.TestCase):
    def test_private_dominance_reallocates_budget_without_exceeding_global_bound(self):
        shared = [_parameter_with_grad([3.0, 4.0])]   # norm 5
        private = [_parameter_with_grad([6.0, 8.0])]  # norm 10
        flat = shared + private
        trace = dominance_aware_block_clip(flat, shared, private, max_norm=1.0)

        self.assertEqual(trace["strategy"], "private_dominant_balanced")
        self.assertAlmostEqual(trace["block_radius"], 2 ** -0.5, places=10)
        self.assertAlmostEqual(trace["shared_post_norm"], 2 ** -0.5, places=6)
        self.assertAlmostEqual(trace["private_post_norm"], 2 ** -0.5, places=6)
        self.assertLessEqual(trace["global_post_norm"], 1.0 + 1e-6)
        # Each block is scaled isotropically; its gradient direction is intact.
        torch.testing.assert_close(shared[0].grad / shared[0].grad.norm(),
                                   torch.tensor([0.6, 0.8], dtype=torch.float64))
        torch.testing.assert_close(private[0].grad / private[0].grad.norm(),
                                   torch.tensor([0.6, 0.8], dtype=torch.float64))
        self.assertGreater(trace["shared_scale"], trace["global_reference_scale"])
        self.assertLess(trace["private_scale"], trace["global_reference_scale"])

    def test_shared_dominance_keeps_original_global_clip(self):
        shared = [_parameter_with_grad([6.0, 8.0])]  # norm 10
        private = [_parameter_with_grad([3.0, 4.0])]  # norm 5
        trace = dominance_aware_block_clip(shared + private, shared, private)
        self.assertEqual(trace["strategy"], "global")
        self.assertAlmostEqual(trace["shared_scale"], trace["global_reference_scale"])
        self.assertAlmostEqual(trace["private_scale"], trace["global_reference_scale"])
        self.assertAlmostEqual(trace["global_post_norm"], 1.0, places=6)

    def test_no_clip_when_combined_norm_is_inside_original_ball(self):
        shared = [_parameter_with_grad([0.3, 0.0])]
        private = [_parameter_with_grad([0.0, 0.4])]
        before = [p.grad.clone() for p in shared + private]
        trace = dominance_aware_block_clip(shared + private, shared, private)
        self.assertEqual(trace["strategy"], "no_clip")
        for p, old in zip(shared + private, before):
            torch.testing.assert_close(p.grad, old)

    def test_single_active_block_uses_original_full_radius(self):
        shared = [_parameter_with_grad([0.0, 0.0])]
        private = [_parameter_with_grad([0.0, 2.0])]
        trace = dominance_aware_block_clip(shared + private, shared, private)
        self.assertEqual(trace["strategy"], "global")
        self.assertAlmostEqual(trace["private_post_norm"], 1.0, places=6)

    def test_equal_norm_boundary_matches_global_projection(self):
        shared = [_parameter_with_grad([3.0, 4.0])]
        private = [_parameter_with_grad([0.0, 5.0])]
        trace = dominance_aware_block_clip(shared + private, shared, private)
        self.assertEqual(trace["strategy"], "global")
        self.assertAlmostEqual(trace["shared_post_norm"], 2 ** -0.5, places=6)
        self.assertAlmostEqual(trace["private_post_norm"], 2 ** -0.5, places=6)

    def test_shared_only_uses_original_full_radius(self):
        shared = [_parameter_with_grad([0.0, 2.0])]
        private = [_parameter_with_grad([0.0, 0.0])]
        trace = dominance_aware_block_clip(shared + private, shared, private)
        self.assertEqual(trace["strategy"], "global")
        self.assertAlmostEqual(trace["shared_post_norm"], 1.0, places=6)

    def test_nonfinite_gradient_fails_before_scaling(self):
        shared = [_parameter_with_grad([float("nan"), 1.0])]
        private = [_parameter_with_grad([1.0, 0.0])]
        with self.assertRaises(RuntimeError):
            dominance_aware_block_clip(shared + private, shared, private)

    def test_partition_is_disjoint_and_exhaustive(self):
        model = nn.Linear(3, 4)
        criterion = nn.Linear(4, 2)
        distiller = nn.Linear(4, 4)
        adapter = nn.Linear(4, 4)
        shared = list(model.parameters()) + list(criterion.parameters())
        private = list(distiller.parameters()) + list(adapter.parameters())
        flat = shared + private
        report = validate_parameter_partition(flat, shared, private)
        self.assertEqual(report["flat_parameter_tensors"], len(flat))
        with self.assertRaises(ValueError):
            validate_parameter_partition(flat, shared, shared)


class TestDABCProductionWiring(unittest.TestCase):
    def test_variant_is_exact_h6_ar_clone_plus_one_flag(self):
        self.assertIn("H6-AR-DABC", candidate_h6_config_ids())
        base = asdict(candidate_h6_config("H6-AR"))
        candidate = asdict(candidate_h6_config("H6-AR-DABC"))
        # The Controller runs --h6-variant H6-AR: DABC must be active on the
        # registered H6-AR entry itself, and H6-AR-DABC is an identical alias.
        self.assertTrue(base["use_dominance_aware_block_clip"])
        self.assertEqual(candidate, base)
        self.assertEqual(VARIANT_TO_MODE["H6-AR"], "qmc_gaussian_closure")
        self.assertEqual(VARIANT_TO_MODE["H6-AR-DABC"], "qmc_gaussian_closure")
        resolved = validate_quadrature_config(
            "H6-AR-DABC", "qmc_gaussian_closure", 10000, 64, "full", "0", "0"
        )
        self.assertEqual(resolved["variant"], "H6-AR-DABC")
        resolved_ar = validate_quadrature_config(
            "H6-AR", "qmc_gaussian_closure", 10000, 64, "full", "0", "0"
        )
        self.assertEqual(resolved_ar["variant"], "H6-AR")

    def test_production_clip_dispatch_uses_dabc_only_when_flagged(self):
        appr = APGAppr.__new__(APGAppr)
        appr.model = nn.Linear(2, 2)
        criterion = nn.Linear(2, 1)
        distiller = nn.Linear(2, 2)
        adapter = nn.Linear(2, 2)
        flat = (list(appr.model.parameters()) + list(criterion.parameters())
                + list(distiller.parameters()) + list(adapter.parameters()))
        for p in flat:
            p.grad = torch.ones_like(p)
        appr._h6_cfg = SimpleNamespace(use_dominance_aware_block_clip=True)
        appr._dabc_partition_validated = False
        appr._dabc_task_traces = []
        trace = APGAppr._clip_training_gradients(
            appr, flat, criterion, distiller, adapter, 3, 0, 0
        )
        self.assertEqual(trace["strategy"], "private_dominant_balanced")
        self.assertEqual(trace["task"], 3)
        self.assertEqual(trace["batch"], 0)
        self.assertTrue(appr._dabc_partition_validated)

    def test_batch_record_binds_dabc_clip_to_enclosing_batch_identity(self):
        appr = APGAppr.__new__(APGAppr)
        appr.S = 2
        appr._apg = SimpleNamespace(K=np.zeros((2, 2)))
        appr._apg_prev_P = None
        appr._apg_group_metrics = None
        appr._dabc_last_clip = {
            "task": 4, "epoch": 6, "batch": 7,
            "strategy": "private_dominant_balanced",
        }
        rec = APGAppr._apg_batch_record(
            appr, 4, 6, 7, np.zeros(2), np.eye(2), {}, {}, 0
        )
        self.assertEqual(rec["dabc_clip"]["task"], rec["task"])
        self.assertEqual(rec["dabc_clip"]["epoch"], rec["epoch"])
        self.assertEqual(rec["dabc_clip"]["batch"], rec["batch"])

    def test_legacy_dispatch_remains_global_and_inert(self):
        appr = APGAppr.__new__(APGAppr)
        appr.model = nn.Linear(2, 2)
        criterion = nn.Linear(2, 1)
        distiller = nn.Linear(2, 2)
        adapter = nn.Linear(2, 2)
        flat = (list(appr.model.parameters()) + list(criterion.parameters())
                + list(distiller.parameters()) + list(adapter.parameters()))
        for p in flat:
            p.grad = torch.ones_like(p)
        appr._h6_cfg = SimpleNamespace(use_dominance_aware_block_clip=False)
        trace = APGAppr._clip_training_gradients(
            appr, flat, criterion, distiller, adapter, 1, 0, 0
        )
        self.assertIsNone(trace)
        self.assertIsNone(appr._dabc_last_clip)
        total = torch.sqrt(sum(p.grad.pow(2).sum() for p in flat))
        self.assertLessEqual(float(total), 1.0 + 1e-6)


if __name__ == "__main__":
    unittest.main()

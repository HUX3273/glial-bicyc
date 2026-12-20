"""R362 tests for QMC-GC decision-sufficient adapter training.

Run: PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_qmc_decision_transport.py' -v
"""
from __future__ import annotations

import math
import unittest

import torch
import torch.nn as nn

from approach.glia61.config import candidate_h6_config
from approach.h6_qmc_decision_transport import (
    backward_with_decision_budget,
    qmc_decision_transport_loss,
)
from approach.pgq_state import QuadratureState, validate_quadrature_config


def _spd(dim: int, seed: int) -> torch.Tensor:
    g = torch.Generator().manual_seed(seed)
    a = torch.randn(dim, dim, generator=g) / math.sqrt(dim)
    return a @ a.T + 0.2 * torch.eye(dim)


class _ReadoutState:
    def __init__(self, means, covs, precision):
        self.covs_inverted = precision
        self.shrink = 0.0
        self.adaptation_strategy = "full"
        self.is_normalization = True
        self._qds_step = 0


class TestQMCDecisionTransport(unittest.TestCase):
    def test_variant_registration(self):
        cfg = candidate_h6_config("QMC-GC-DS")
        self.assertEqual(cfg.quadrature_state_mode, "qmc_gaussian_closure")
        self.assertTrue(cfg.use_qmc_decision_transport_loss)
        validated = validate_quadrature_config(
            "QMC-GC-DS", "qmc_gaussian_closure", 512, 8, "full", "3", "0")
        self.assertEqual(validated["mode"], "qmc_gaussian_closure")
        self.assertEqual(validated["run_seed"], 3)

    def test_loss_is_finite_and_adapter_gradient_is_live(self):
        torch.manual_seed(11)
        dim, n_cls, n_nodes = 8, 6, 512
        means = torch.randn(n_cls, dim)
        covs = torch.stack([_spd(dim, 20 + k) for k in range(n_cls)])
        precision = torch.stack([torch.linalg.inv(c) for c in covs])
        appr = _ReadoutState(means, covs, precision)
        pgq = QuadratureState(
            "qmc_gaussian_closure", n_nodes, dim, 3, torch.device("cpu"))
        adapter = nn.Sequential(
            nn.Linear(dim, 32), nn.GELU(), nn.Linear(32, dim))
        z_new = torch.randn(24, dim)

        rng_before = torch.get_rng_state().clone()
        loss, meta = qmc_decision_transport_loss(
            appr, adapter, means, covs, z_new, pgq)
        self.assertIsNotNone(loss)
        self.assertTrue(torch.isfinite(loss))
        self.assertTrue(meta["enabled"])
        self.assertEqual(meta["sampled_old_classes"], n_cls)
        self.assertEqual(appr._qds_step, 1)
        self.assertTrue(torch.equal(rng_before, torch.get_rng_state()))

        base = sum((p.square().sum() for p in adapter.parameters()))
        grad_meta = backward_with_decision_budget(
            base, loss, adapter.parameters())
        self.assertGreater(float(grad_meta["base_grad_norm"]), 0.0)
        self.assertGreater(float(grad_meta["decision_grad_norm"]), 0.0)
        self.assertAlmostEqual(
            float(grad_meta["decision_gradient_fraction"]), 0.25, places=7)
        self.assertTrue(all(
            p.grad is not None and torch.isfinite(p.grad).all()
            for p in adapter.parameters()))

    def test_no_old_class_path_is_inert(self):
        dim = 8
        means = torch.randn(1, dim)
        covs = torch.eye(dim).unsqueeze(0)
        appr = _ReadoutState(means, covs, torch.eye(dim).unsqueeze(0))
        pgq = QuadratureState(
            "qmc_gaussian_closure", 512, dim, 0, torch.device("cpu"))
        loss, meta = qmc_decision_transport_loss(
            appr, nn.Identity(), means, covs, torch.randn(4, dim), pgq)
        self.assertIsNone(loss)
        self.assertFalse(meta["enabled"])
        self.assertEqual(appr._qds_step, 0)


if __name__ == "__main__":
    unittest.main()

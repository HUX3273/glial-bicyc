"""R363 tests for QMC-GC joint old/new decision learning."""
from __future__ import annotations

import math
import unittest

import torch
import torch.nn as nn

from approach.glia61.config import candidate_h6_config
from approach.h6_qmc_joint_decision import (
    CurrentTaskSupport,
    qmc_joint_decision_loss,
    backward_with_conflict_projection,
)
from approach.pgq_state import QuadratureState


def _spd(dim: int, seed: int) -> torch.Tensor:
    g = torch.Generator().manual_seed(seed)
    a = torch.randn(dim, dim, generator=g) / math.sqrt(dim)
    return a @ a.T + 0.2 * torch.eye(dim)


class _Appr:
    def __init__(self, dim, means, covs):
        self.shrink = 0.05
        self.adaptation_strategy = "full"
        self.is_normalization = True
        self._qjd_step = 0
        self.covs_inverted = torch.stack([torch.linalg.inv(c) for c in covs])
        self.device = torch.device("cpu")


class TestQMCJointDecision(unittest.TestCase):
    def test_variant_registration(self):
        cfg = candidate_h6_config("QMC-GC-JD")
        self.assertEqual(cfg.quadrature_state_mode, "qmc_gaussian_closure")
        self.assertTrue(cfg.use_qmc_joint_decision_loss)
        self.assertFalse(cfg.use_qmc_decision_transport_loss)

    def test_full_class_joint_loss_is_finite_and_differentiable(self):
        torch.manual_seed(17)
        dim, n_old, n_new = 8, 5, 2
        old_means = torch.randn(n_old, dim)
        old_covs = torch.stack([_spd(dim, 40 + k) for k in range(n_old)])
        new_means = torch.randn(n_new, dim) + 0.4
        new_covs = torch.stack([_spd(dim, 80 + k) for k in range(n_new)])
        new_queries = torch.randn(n_new, 8, dim) + new_means.unsqueeze(1)
        current = CurrentTaskSupport(
            means=new_means,
            covs_raw=new_covs,
            queries=new_queries,
            class_ids=torch.tensor([20, 21]),
        )
        appr = _Appr(dim, old_means, old_covs)
        pgq = QuadratureState(
            "qmc_gaussian_closure", 512, dim, 3, torch.device("cpu")
        )
        adapter = nn.Sequential(
            nn.Linear(dim, 24), nn.Tanh(), nn.Linear(24, dim)
        )

        rng_before = torch.get_rng_state().clone()
        loss, meta = qmc_joint_decision_loss(
            appr, adapter, old_means, old_covs, current, pgq
        )
        self.assertIsNotNone(loss)
        self.assertTrue(torch.isfinite(loss))
        self.assertEqual(meta["old_classes"], n_old)
        self.assertEqual(meta["new_classes"], n_new)
        self.assertEqual(meta["query_count"], n_old * 8 + n_new * 8)
        self.assertEqual(appr._qjd_step, 1)
        self.assertTrue(torch.equal(rng_before, torch.get_rng_state()))

        loss.backward()
        grads = [p.grad for p in adapter.parameters()]
        self.assertTrue(any(g is not None and g.abs().sum() > 0 for g in grads))
        self.assertTrue(all(g is None or torch.isfinite(g).all() for g in grads))

    def test_conflict_projection_preserves_base_descent_direction(self):
        p = nn.Parameter(torch.tensor([0.5, 0.5]))
        base = (p[0] - 1.0).square()
        decision = (p[0] + 1.0).square() + (p[1] - 1.0).square()
        meta = backward_with_conflict_projection(base, decision, [p])
        self.assertTrue(meta["gradient_conflict_projected"])
        self.assertAlmostEqual(float(meta["decision_gradient_fraction"]), 0.25, places=6)
        g_base = torch.autograd.grad(base, [p], retain_graph=True)[0]
        self.assertGreaterEqual(float(torch.dot(g_base, p.grad)), -1e-7)
        self.assertTrue(torch.isfinite(p.grad).all())


if __name__ == "__main__":
    unittest.main()

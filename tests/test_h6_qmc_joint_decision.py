"""R363 tests for QMC-GC joint old/new decision learning."""
from __future__ import annotations

import math
import unittest
from types import SimpleNamespace

import numpy as np

import torch
import torch.nn as nn

from approach.glia61.config import candidate_h6_config
from approach.h6_qmc_joint_decision import (
    CurrentTaskSupport,
    build_current_task_support,
    qmc_joint_decision_loss,
    backward_with_conflict_projection,
    _lowrank_old_scores,
)
from approach.pgq_state import QuadratureState
from approach.h6_qmc_decision_transport import _classifier_precision, _official_scores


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
        gb = candidate_h6_config("QMC-GC-GBJD")
        self.assertEqual(gb.quadrature_state_mode, "qmc_gaussian_closure")
        self.assertTrue(gb.use_qmc_joint_decision_loss)
        self.assertTrue(gb.use_qmc_joint_decision_group_balance)
        self.assertFalse(gb.use_qmc_decision_transport_loss)

    def test_full_class_joint_loss_is_finite_and_differentiable(self):
        torch.manual_seed(17)
        dim, n_old, n_new = 8, 5, 2
        old_means = torch.randn(n_old, dim)
        old_covs = torch.stack([_spd(dim, 40 + k) for k in range(n_old)])
        new_means = torch.randn(n_new, dim) + 0.4
        new_covs = torch.stack([_spd(dim, 80 + k) for k in range(n_new)])
        new_queries = torch.randn(n_new, 8, dim) + new_means.unsqueeze(1)
        appr = _Appr(dim, old_means, old_covs)
        current = CurrentTaskSupport(
            means=new_means,
            covs_raw=new_covs,
            precision=_classifier_precision(appr, new_covs),
            queries=new_queries,
            class_ids=torch.tensor([20, 21]),
        )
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
        self.assertFalse(meta["group_balance"])
        self.assertTrue(torch.isfinite(meta["old_group_loss"]))
        self.assertTrue(torch.isfinite(meta["new_group_loss"]))
        self.assertEqual(appr._qjd_step, 1)
        self.assertTrue(torch.equal(rng_before, torch.get_rng_state()))

        loss.backward()
        grads = [p.grad for p in adapter.parameters()]
        self.assertTrue(any(g is not None and g.abs().sum() > 0 for g in grads))
        self.assertTrue(all(g is None or torch.isfinite(g).all() for g in grads))

        # R366: explicit group balancing must average the two group means,
        # not weight them by their different class counts.
        appr_gb = _Appr(dim, old_means, old_covs)
        loss_gb, meta_gb = qmc_joint_decision_loss(
            appr_gb, adapter, old_means, old_covs, current, pgq,
            group_balance=True)
        self.assertTrue(meta_gb["group_balance"])
        expected = 0.5 * (meta_gb["old_group_loss"] + meta_gb["new_group_loss"])
        self.assertTrue(torch.allclose(loss_gb.detach(), expected, atol=1e-7, rtol=1e-6))
        self.assertTrue(torch.isfinite(loss_gb))


    def test_current_task_support_is_balanced_and_rng_neutral(self):
        class _Images:
            def __init__(self):
                self.images = np.arange(4 * 4 * 4 * 3, dtype=np.uint8).reshape(4, 4, 4, 3)
                self.labels = np.asarray([5, 5, 9, 9], dtype=np.int64)

        class _Flatten(nn.Module):
            def forward(self, x):
                return x.flatten(1)

        transform = lambda im: torch.from_numpy(
            np.asarray(im).copy()
        ).permute(2, 0, 1).float()
        dataset = _Images()
        appr = SimpleNamespace(
            model=_Flatten(), device=torch.device("cpu"),
            adaptation_strategy="full",
        )
        trn_loader = SimpleNamespace(dataset=dataset, num_workers=0)
        val_loader = SimpleNamespace(
            dataset=SimpleNamespace(transform=transform)
        )

        rng_before = torch.get_rng_state().clone()
        support = build_current_task_support(appr, trn_loader, val_loader)
        self.assertTrue(torch.equal(rng_before, torch.get_rng_state()))
        self.assertEqual(support.class_ids.tolist(), [5, 9])
        self.assertEqual(tuple(support.means.shape), (2, 48))
        self.assertEqual(tuple(support.covs_raw.shape), (2, 48, 48))
        self.assertEqual(tuple(support.precision.shape), (2, 48, 48))
        self.assertEqual(tuple(support.queries.shape), (2, 8, 48))


    def test_woodbury_old_scores_match_dense_official_precision(self):
        torch.manual_seed(23)
        dim, n_cls, n_support = 12, 4, 64
        means = torch.randn(n_cls, dim)
        raw = torch.randn(n_cls, n_support, dim)
        centered = raw - raw.mean(dim=1, keepdim=True)
        queries = torch.randn(19, dim)
        appr = _Appr(dim, means, torch.stack([_spd(dim, 90 + k) for k in range(n_cls)]))

        covs = torch.bmm(centered.transpose(1, 2), centered) / float(n_support - 1)
        precision = _classifier_precision(appr, covs)
        dense = _official_scores(queries, means, precision, True)
        woodbury = _lowrank_old_scores(appr, queries, means, centered)
        self.assertLess(float((dense - woodbury).abs().max()), 2e-5)

        appr.adaptation_strategy = "diag"
        precision_diag = _classifier_precision(appr, covs)
        dense_diag = _official_scores(queries, means, precision_diag, True)
        woodbury_diag = _lowrank_old_scores(appr, queries, means, centered)
        self.assertLess(float((dense_diag - woodbury_diag).abs().max()), 2e-5)

    def test_conflict_projection_preserves_base_descent_direction(self):
        p = nn.Parameter(torch.tensor([0.5, 0.5]))
        base = (p[0] - 1.0).square()
        decision = (p[0] + 1.0).square() + (p[1] - 1.0).square()
        meta = backward_with_conflict_projection(base, decision, [p])
        self.assertTrue(meta["gradient_conflict_projected"])
        self.assertAlmostEqual(float(meta["decision_gradient_fraction"]), 0.25, places=6)
        g_base = torch.tensor([-1.0, 0.0])
        self.assertGreaterEqual(float(torch.dot(g_base, p.grad)), -1e-7)
        self.assertTrue(torch.isfinite(p.grad).all())


if __name__ == "__main__":
    unittest.main()

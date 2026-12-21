# -*- coding: utf-8 -*-
import unittest

import torch
from torch import nn

from approach.glia61.config import candidate_h6_config
from approach.pgq_state import validate_quadrature_config

from approach.h6_margin_transport import (
    build_margin_reference,
    balanced_readout_margin_cycle_loss,
)


class BalancedReadoutMarginTests(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(376)
        self.means = torch.randn(8, 6) * 1.7
        raw = torch.randn(8, 6, 6)
        self.precision = raw @ raw.transpose(1, 2) + 0.5 * torch.eye(6)
        self.reference = build_margin_reference(self.means, self.precision)

    def test_candidate_registry_and_qmc_identity(self):
        cfg = candidate_h6_config("QMC-GC-C016-RMT-LBMT")
        self.assertEqual(cfg.quadrature_state_mode, "qmc_gaussian_closure")
        self.assertEqual(cfg.spectral_basis_mode, "mahalanobis_predictive_fisher")
        self.assertTrue(cfg.use_readout_moment_transport)
        self.assertTrue(cfg.use_long_horizon_margin_transport)
        self.assertFalse(cfg.disable_apg_routing)
        ident = validate_quadrature_config(
            "QMC-GC-C016-RMT-LBMT", "qmc_gaussian_closure", 10000, 64,
            "full", "2", "0")
        self.assertEqual(ident["run_seed"], 2)

    def test_identity_cycle_has_zero_margin_error(self):
        ident = nn.Identity()
        loss, stats = balanced_readout_margin_cycle_loss(
            ident, ident, self.reference, {}, torch.tensor(1.0)
        )
        self.assertLess(float(loss), 1e-10)
        self.assertLess(stats["lbmt_class_loss_max"], 1e-10)

    def test_class_specific_distortion_is_detected(self):
        class ScaleMap(nn.Module):
            def forward(self, x):
                y = x.clone()
                y[0] = 1.8 * y[0]
                return y
        ident = nn.Identity()
        loss, stats = balanced_readout_margin_cycle_loss(
            ScaleMap(), ident, self.reference, {}, torch.tensor(1.0)
        )
        self.assertGreater(float(loss), 0.0)
        self.assertGreater(stats["lbmt_class_loss_std"], 0.0)

    def test_gradients_flow_through_both_maps(self):
        a = nn.Linear(6, 6, bias=False)
        d = nn.Linear(6, 6, bias=False)
        with torch.no_grad():
            a.weight.copy_(torch.eye(6) + 0.05 * torch.randn(6, 6))
            d.weight.copy_(torch.eye(6) + 0.05 * torch.randn(6, 6))
        loss, _ = balanced_readout_margin_cycle_loss(
            a, d, self.reference, {}, torch.tensor(1.0)
        )
        loss.backward()
        self.assertIsNotNone(a.weight.grad)
        self.assertIsNotNone(d.weight.grad)
        self.assertTrue(torch.isfinite(a.weight.grad).all())
        self.assertTrue(torch.isfinite(d.weight.grad).all())
        self.assertGreater(float(a.weight.grad.norm()), 0.0)
        self.assertGreater(float(d.weight.grad.norm()), 0.0)

    def test_reference_has_no_self_competitors(self):
        idx = self.reference["neighbor_idx"]
        for i in range(idx.shape[0]):
            self.assertFalse(bool((idx[i] == i).any()))
        self.assertEqual(idx.shape[1], 4)

    def test_class_permutation_equivariance(self):
        perm = torch.tensor([3, 0, 6, 2, 7, 1, 5, 4])
        ref_a = build_margin_reference(self.means, self.precision)
        ref_b = build_margin_reference(self.means[perm], self.precision[perm])
        ident = nn.Identity()
        loss_a, _ = balanced_readout_margin_cycle_loss(
            ident, ident, ref_a, {}, torch.tensor(1.0)
        )
        loss_b, _ = balanced_readout_margin_cycle_loss(
            ident, ident, ref_b, {}, torch.tensor(1.0)
        )
        self.assertAlmostEqual(float(loss_a), float(loss_b), places=7)


if __name__ == "__main__":
    unittest.main()

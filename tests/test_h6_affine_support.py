import unittest

import torch

from approach.h6_affine_support import (
    fit_ridge_affine,
    gaussian_support_probes,
    support_anchor_loss,
    support_observation_weight,
)


class H6AffineSupportTests(unittest.TestCase):
    def test_fits_paired_affine_map(self):
        torch.manual_seed(7)
        source = torch.randn(128, 5)
        expected_weight = torch.randn(5, 5) * 0.2
        expected_bias = torch.randn(5)
        target = source @ expected_weight + expected_bias

        weight, bias = fit_ridge_affine(source, target)

        self.assertLess(float((source @ weight + bias - target).abs().max()), 2e-3)

    def test_anchor_is_zero_when_adapter_matches_teacher(self):
        centres = torch.randn(12, 4)
        weight = torch.randn(4, 4)
        bias = torch.randn(4)
        support = torch.randn(12, 2, 4)
        adapter = torch.nn.Linear(4, 4)
        with torch.no_grad():
            adapter.weight.copy_(weight.t())
            adapter.bias.copy_(bias)

        loss = support_anchor_loss(adapter, centres, weight, bias, support)

        self.assertLess(float(loss), 1e-10)

    def test_gaussian_support_probes_are_antithetic_and_covariance_aware(self):
        centres = torch.zeros(2, 3)
        covariances = torch.stack((
            torch.eye(3),
            torch.diag(torch.tensor([4.0, 1.0, 0.25])),
        ))
        probes = gaussian_support_probes(
            centres, covariances, torch.tensor([1.0, 0.0, 0.0]))

        self.assertEqual(tuple(probes.shape), (2, 2, 3))
        self.assertTrue(torch.allclose(probes.sum(dim=1), centres))
        self.assertAlmostEqual(float(probes[0, 0, 0]), 1.0, places=5)
        self.assertAlmostEqual(float(probes[1, 0, 0]), 2.0, places=5)

    def test_support_weight_matches_observation_count_ratio(self):
        self.assertEqual(support_observation_weight(50, 5000), 0.01)
        self.assertEqual(support_observation_weight(0, 5000), 0.0)

    def test_rejects_malformed_paired_features(self):
        with self.assertRaises(ValueError):
            fit_ridge_affine(torch.randn(8, 4), torch.randn(8, 3))

    def test_rejects_malformed_support_points(self):
        with self.assertRaises(ValueError):
            support_anchor_loss(
                torch.nn.Linear(4, 4), torch.randn(3, 4), torch.eye(4),
                torch.zeros(4), torch.randn(3, 4))


if __name__ == "__main__":
    unittest.main()

import unittest

import torch

from approach.h6_affine_support import (
    affine_covariance_blend,
    fit_ridge_affine,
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
        adapter = torch.nn.Linear(4, 4)
        with torch.no_grad():
            adapter.weight.copy_(weight.t())
            adapter.bias.copy_(bias)

        loss = support_anchor_loss(adapter, centres, weight, bias)

        self.assertLess(float(loss), 1e-10)

    def test_support_weight_matches_observation_count_ratio(self):
        self.assertEqual(support_observation_weight(50, 5000), 0.01)
        self.assertEqual(support_observation_weight(0, 5000), 0.0)

    def test_covariance_blend_uses_row_vector_affine_transform_and_count_ratio(self):
        mapped = torch.tensor([[2.0, 0.4], [0.4, 3.0]])
        source = torch.tensor([[1.0, 0.0], [0.0, 2.0]])
        weight = torch.tensor([[2.0, 0.5], [0.0, 1.0]])
        ratio = 0.25
        affine = weight.t() @ source @ weight
        expected = (mapped + ratio * affine) / (1.0 + ratio)

        actual = affine_covariance_blend(mapped, source, weight, ratio)

        self.assertTrue(torch.allclose(actual, expected, atol=1e-6, rtol=1e-6))
        self.assertTrue(torch.allclose(actual, actual.t(), atol=1e-7, rtol=0.0))

    def test_covariance_blend_zero_support_keeps_mapped_covariance(self):
        mapped = torch.tensor([[2.0, 0.4], [0.2, 3.0]])
        source = torch.eye(2)
        weight = torch.tensor([[3.0, 0.0], [0.0, 0.5]])

        actual = affine_covariance_blend(mapped, source, weight, 0.0)

        expected = 0.5 * (mapped + mapped.t())
        self.assertTrue(torch.equal(actual, expected))

    def test_covariance_blend_rejects_invalid_inputs(self):
        with self.assertRaises(ValueError):
            affine_covariance_blend(torch.ones(2, 3), torch.eye(2), torch.eye(2), 0.1)
        with self.assertRaises(ValueError):
            affine_covariance_blend(torch.eye(2), torch.eye(2), torch.eye(2), -0.1)

    def test_rejects_malformed_paired_features(self):
        with self.assertRaises(ValueError):
            fit_ridge_affine(torch.randn(8, 4), torch.randn(8, 3))


if __name__ == "__main__":
    unittest.main()

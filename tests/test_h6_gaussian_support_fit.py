"""Tests for class-conditional Gaussian support regularization of H6 A."""
import unittest
from types import SimpleNamespace

import torch

from approach import h6_gaussian_support_fit as GSF


class _QuadratureStub:
    def __init__(self):
        self.design = torch.tensor([
            [0.0, 0.0], [1.0, 0.0], [0.0, 1.0], [-1.0, 0.0],
            [0.0, -1.0], [1.0, 1.0], [-1.0, 1.0], [1.0, -1.0],
        ])

    def _Z_on(self, device):
        return self.design.to(device)


class TestH6GaussianSupportFit(unittest.TestCase):
    def test_constant_within_class_translation_has_zero_loss(self):
        x0 = torch.tensor([[0.0, 1.0], [2.0, -1.0]])
        x1 = torch.tensor([[1.0, 2.0], [-1.0, 3.0]])
        shift = torch.tensor([0.4, -0.2])
        loss = GSF.pair_displacement_variance(x0, x1, x0 + shift, x1 + shift)
        self.assertAlmostEqual(float(loss), 0.0, places=7)

    def test_loss_measures_relative_nontranslation_displacement(self):
        x0 = torch.tensor([[0.0, 1.0], [2.0, -1.0]])
        x1 = torch.tensor([[1.0, 2.0], [-1.0, 3.0]])
        scale = 0.25
        loss = GSF.pair_displacement_variance(
            x0, x1, (1.0 + scale) * x0, (1.0 + scale) * x1)
        self.assertAlmostEqual(float(loss), scale ** 2, places=6)

    def test_stream_is_differentiable_and_uses_paired_gaussian_points(self):
        means = torch.zeros(2, 2)
        covs = torch.eye(2).repeat(2, 1, 1)
        stream = GSF.GaussianSupportPairStream(_QuadratureStub(), means, covs)
        scale = torch.tensor(0.25, requires_grad=True)
        loss = stream.loss(lambda x: x + scale * x, batch_size=4)
        self.assertAlmostEqual(float(loss), float(scale.detach()) ** 2, places=6)
        loss.backward()
        self.assertTrue(torch.isfinite(scale.grad))
        self.assertGreater(float(scale.grad), 0.0)

    def test_weight_tracks_class_mass_and_current_label_count(self):
        dataset = SimpleNamespace(labels=torch.tensor([11, 11, 29, 29, 29]))
        self.assertEqual(GSF.current_class_count(dataset), 2)
        self.assertAlmostEqual(GSF.class_mass_weight(3, 2), 0.6)
        self.assertEqual(GSF.class_mass_weight(0, 2), 0.0)


if __name__ == "__main__":
    unittest.main()

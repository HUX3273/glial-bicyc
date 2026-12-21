import unittest

import torch
from torch import nn
import torch.nn.functional as F

from approach.h6_gaussian_cycle import (
    gaussian_support_cycle_loss,
    has_gaussian_support,
    make_support_generator,
)


class TestGaussianSupportCycle(unittest.TestCase):
    def test_robust_cycle_bounds_large_support_residual_gradient(self):
        means = torch.tensor([[0.0, 0.0], [1.0, -1.0]])
        cov = torch.eye(2).repeat(2, 1, 1)
        stats = {"mu": means, "chol": cov, "cov": cov}
        adapter = nn.Linear(2, 2, bias=False)
        distiller = nn.Linear(2, 2, bias=False)
        with torch.no_grad():
            adapter.weight.copy_(torch.eye(2))
            distiller.weight.copy_(100.0 * torch.eye(2))
        distiller.requires_grad_(False)

        robust = gaussian_support_cycle_loss(
            adapter, distiller, stats, make_support_generator(7, means.device))
        robust.backward()
        robust_grad = adapter.weight.grad.norm().item()
        self.assertTrue(torch.isfinite(robust))
        self.assertTrue(torch.isfinite(adapter.weight.grad).all())

        adapter.zero_grad(set_to_none=True)
        generator = make_support_generator(7, means.device)
        eps = torch.randn(means.shape, generator=generator)
        support = means + torch.bmm(cov, eps.unsqueeze(-1)).squeeze(-1)
        raw_mse = F.mse_loss(distiller(adapter(support)), support)
        raw_mse.backward()
        raw_grad = adapter.weight.grad.norm().item()
        self.assertGreater(raw_grad, robust_grad)

    def test_projector_is_applied_with_seeded_support(self):
        means = torch.tensor([[1.0, 2.0], [-1.0, 0.5]])
        cov = torch.eye(2).repeat(2, 1, 1)
        stats = {"mu": means, "chol": cov, "cov": cov}
        adapter = nn.Identity()
        distiller = nn.Linear(2, 2, bias=False)
        with torch.no_grad():
            distiller.weight.zero_()
        projector = torch.diag(torch.tensor([1.0, 0.0]))

        first = gaussian_support_cycle_loss(
            adapter, distiller, stats, make_support_generator(19, means.device), projector)
        second = gaussian_support_cycle_loss(
            adapter, distiller, stats, make_support_generator(19, means.device), projector)
        self.assertTrue(torch.equal(first, second))
        eps = torch.randn(means.shape, generator=make_support_generator(19, means.device))
        support = means + torch.bmm(cov, eps.unsqueeze(-1)).squeeze(-1)
        abs_residual = support[:, 0].abs()
        expected = torch.where(abs_residual <= 1.0,
                               0.5 * abs_residual.square(), abs_residual - 0.5).sum() / 4.0
        self.assertTrue(torch.allclose(first, expected))

    def test_empty_support_is_inactive_and_finite(self):
        means = torch.empty((0, 2))
        cov = torch.empty((0, 2, 2))
        stats = {"mu": means, "chol": cov, "cov": cov}
        self.assertFalse(has_gaussian_support(means, cov))
        loss = gaussian_support_cycle_loss(
            nn.Identity(), nn.Identity(), stats, make_support_generator(3, means.device))
        self.assertTrue(torch.isfinite(loss))
        self.assertEqual(float(loss), 0.0)


if __name__ == "__main__":
    unittest.main()

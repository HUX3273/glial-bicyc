import unittest

import torch
from torch import nn

from approach.h6_gaussian_cycle import (
    gaussian_support_cycle_loss,
    make_support_generator,
)


class TestGaussianSupportCycle(unittest.TestCase):
    def test_cycle_loss_updates_adapter_through_frozen_distiller(self):
        means = torch.tensor([[0.0, 0.0], [1.0, -1.0]])
        chol = torch.eye(2).repeat(2, 1, 1)
        stats = {"mu": means, "chol": chol}
        adapter = nn.Linear(2, 2, bias=False)
        with torch.no_grad():
            adapter.weight.copy_(0.5 * torch.eye(2))
        distiller = nn.Identity()
        generator = make_support_generator(7, means.device)

        loss = gaussian_support_cycle_loss(adapter, distiller, stats, generator)
        self.assertGreater(float(loss), 0.0)
        loss.backward()
        self.assertIsNotNone(adapter.weight.grad)
        self.assertGreater(float(adapter.weight.grad.norm()), 0.0)

    def test_support_draw_is_seeded_and_projector_is_applied(self):
        means = torch.tensor([[1.0, 2.0], [-1.0, 0.5]])
        chol = torch.eye(2).repeat(2, 1, 1)
        stats = {"mu": means, "chol": chol}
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
        support = means + torch.bmm(chol, eps.unsqueeze(-1)).squeeze(-1)
        expected = support[:, 0].pow(2).mean() / 2.0
        self.assertTrue(torch.allclose(first, expected))


if __name__ == "__main__":
    unittest.main()

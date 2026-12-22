"""CPU checks for H6-AR A-map momentum continuity across adapter boundaries."""
import unittest

import torch

from approach.h6_a_optimizer_continuity import (
    capture_momentum_state,
    restore_momentum_state,
)


class TestH6AOptimizerContinuity(unittest.TestCase):
    def test_restores_buffers_without_carrying_group_hyperparameters(self):
        first = torch.nn.Linear(3, 2)
        first_optimizer = torch.optim.SGD(first.parameters(), lr=0.1, momentum=0.9)
        x = torch.tensor([[1.0, -2.0, 0.5], [0.5, 0.25, -1.0]])
        target = torch.tensor([[0.2, 0.4], [-0.3, 0.1]])
        for _ in range(3):
            first_optimizer.zero_grad()
            torch.nn.functional.mse_loss(first(x), target).backward()
            first_optimizer.step()
        saved = capture_momentum_state(first_optimizer)

        second = torch.nn.Linear(3, 2)
        second_optimizer = torch.optim.SGD(second.parameters(), lr=0.02, momentum=0.9)
        count, norm = restore_momentum_state(second_optimizer, saved)

        self.assertEqual(count, 2)
        self.assertGreater(norm, 0.0)
        self.assertEqual(second_optimizer.param_groups[0]["lr"], 0.02)
        for group, saved_group in zip(second_optimizer.param_groups, saved["param_groups"]):
            self.assertEqual(len(group["params"]), len(saved_group["params"]))
        for parameter in second.parameters():
            self.assertIn("momentum_buffer", second_optimizer.state[parameter])

    def test_incompatible_adapter_shape_fails_closed(self):
        first = torch.nn.Linear(3, 2)
        first_optimizer = torch.optim.SGD(first.parameters(), lr=0.1, momentum=0.9)
        first_optimizer.zero_grad()
        first(torch.ones(1, 3)).sum().backward()
        first_optimizer.step()
        saved = capture_momentum_state(first_optimizer)

        second = torch.nn.Linear(4, 2)
        second_optimizer = torch.optim.SGD(second.parameters(), lr=0.02, momentum=0.9)
        count, norm = restore_momentum_state(second_optimizer, saved)
        self.assertEqual((count, norm), (0, 0.0))
        self.assertFalse(second_optimizer.state)


if __name__ == "__main__":
    unittest.main()

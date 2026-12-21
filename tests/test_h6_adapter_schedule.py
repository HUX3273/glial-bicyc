"""Tests for scheduler-only continuity across H6 adapter boundaries."""
import unittest

import torch

from approach.h6_adapter_schedule import (
    capture_scheduler_state,
    restore_scheduler_state,
)


class TestH6AdapterSchedulerContinuity(unittest.TestCase):
    def _scheduler(self):
        parameter = torch.nn.Parameter(torch.tensor(1.0))
        optimizer = torch.optim.SGD([parameter], lr=0.1)
        scheduler = torch.optim.lr_scheduler.MultiStepLR(
            optimizer, milestones=(2, 4), gamma=0.1)
        return parameter, optimizer, scheduler

    def test_restores_progress_and_active_learning_rate(self):
        parameter, optimizer, scheduler = self._scheduler()
        for _ in range(2):
            optimizer.zero_grad()
            parameter.grad = torch.ones_like(parameter)
            optimizer.step()
            scheduler.step()
        self.assertEqual(scheduler.last_epoch, 2)
        self.assertAlmostEqual(optimizer.param_groups[0]["lr"], 0.01)

        state = capture_scheduler_state(scheduler)
        parameter2, optimizer2, scheduler2 = self._scheduler()
        self.assertTrue(restore_scheduler_state(scheduler2, state))
        self.assertEqual(scheduler2.last_epoch, 2)
        self.assertAlmostEqual(optimizer2.param_groups[0]["lr"], 0.01)

        optimizer2.zero_grad()
        parameter2.grad = torch.ones_like(parameter2)
        optimizer2.step()
        scheduler2.step()
        self.assertEqual(scheduler2.last_epoch, 3)
        self.assertAlmostEqual(optimizer2.param_groups[0]["lr"], 0.01)

    def test_none_state_keeps_a_fresh_scheduler(self):
        _, optimizer, scheduler = self._scheduler()
        self.assertFalse(restore_scheduler_state(scheduler, None))
        self.assertEqual(scheduler.last_epoch, 0)
        self.assertAlmostEqual(optimizer.param_groups[0]["lr"], 0.1)


if __name__ == "__main__":
    unittest.main()

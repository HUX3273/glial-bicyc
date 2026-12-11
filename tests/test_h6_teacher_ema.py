import math
import unittest

import torch

from approach.bicyc_lebt_apg import (
    build_h6_teacher_ema_decay,
    update_h6_teacher_ema_state,
)


class H6TeacherEMATests(unittest.TestCase):
    def test_decay_normalizes_task0_weight_across_horizons(self):
        for tasks in (10, 20):
            decay = build_h6_teacher_ema_decay(tasks)
            self.assertAlmostEqual(decay ** (tasks - 2), math.exp(-1.0), places=12)

    def test_decay_rejects_invalid_horizon(self):
        with self.assertRaises(ValueError):
            build_h6_teacher_ema_decay(1)

    def test_state_ema_averages_float_tensors(self):
        teacher = torch.nn.Linear(2, 2, bias=True)
        source = torch.nn.Linear(2, 2, bias=True)
        with torch.no_grad():
            for p in teacher.parameters():
                p.fill_(0.0)
            for p in source.parameters():
                p.fill_(2.0)
        update_h6_teacher_ema_state(teacher, source, 0.75)
        for p in teacher.parameters():
            self.assertTrue(torch.allclose(p, torch.full_like(p, 0.5)))

    def test_integer_buffers_copy_latest_checkpoint(self):
        teacher = torch.nn.BatchNorm1d(2)
        source = torch.nn.BatchNorm1d(2)
        with torch.no_grad():
            teacher.running_mean.fill_(0.0)
            source.running_mean.fill_(2.0)
            teacher.num_batches_tracked.fill_(1)
            source.num_batches_tracked.fill_(7)
        update_h6_teacher_ema_state(teacher, source, 0.75)
        self.assertTrue(torch.allclose(teacher.running_mean, torch.full((2,), 0.5)))
        self.assertEqual(int(teacher.num_batches_tracked), 7)


if __name__ == "__main__":
    unittest.main()

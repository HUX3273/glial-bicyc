"""C28: the APG activation index, and what a class-count rule does to it.

Frozen behaviour is an absolute task index (GLIA_APG_START_TASK=6). The same number
acts at 50% of a 10-task chain and 30% of a 20-task chain, so it denotes a different
thing in each protocol. This test pins the arithmetic of the replacement and of the
one value that reproduces today's behaviour on P0.
"""
import unittest

from approach.bicyc_apg import apg_gate_open


def first_task(classes_per_task, need, k):
    """First task index at which >= need old class means exist (0-indexed)."""
    for t in range(k):
        n_old = t * classes_per_task
        if apg_gate_open(n_old, need, 10 ** 6, t):
            return t
    return None


class ApgOnset(unittest.TestCase):
    def test_frozen_index_means_different_fractions(self):
        # frozen index 6 on the two protocols, expressed as classes seen at that task
        self.assertEqual(6 * 10, 60)   # P0: 60 of 100 classes = 50% of the chain at t=6
        self.assertEqual(6 * 5, 30)    # P3: 30 of 100 classes = 30% of the chain at t=6

    def test_count_60_reproduces_p0_and_moves_p3(self):
        self.assertEqual(first_task(10, 60, 10), 6)    # P0 identity with the frozen index
        self.assertEqual(first_task(5, 60, 20), 12)    # P3: same count, much later task

    def test_count_20_activates_together_with_lebt(self):
        self.assertEqual(first_task(10, 20, 10), 2)
        self.assertEqual(first_task(5, 20, 20), 4)

    def test_unreachable_target_never_opens(self):
        # 'never' is implemented by a target larger than any possible class count
        for t in range(20):
            self.assertFalse(apg_gate_open(t * 5, 10 ** 6, 10 ** 6, t))

    def test_gate_respects_end_task(self):
        self.assertFalse(apg_gate_open(100, 20, end_task=5, t=6))
        self.assertTrue(apg_gate_open(100, 20, end_task=6, t=6))


if __name__ == "__main__":
    unittest.main()

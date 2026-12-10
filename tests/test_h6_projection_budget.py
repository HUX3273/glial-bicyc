import math
import unittest

from approach.bicyc_lebt_apg import build_h6_projection_budget


class H6ProjectionBudgetTests(unittest.TestCase):
    def assert_budget(self, old_count, incoming_count, want_rank, want_strength):
        rank, strength, record = build_h6_projection_budget(
            old_count, incoming_count,
            reference_ratio=6.0, base_rank=16,
            base_strength=0.5, feature_dim=64,
        )
        self.assertEqual(rank, want_rank)
        self.assertAlmostEqual(strength, want_strength, places=10)
        self.assertAlmostEqual(record["scheduled_trace_budget"], 8.0, places=10)
        self.assertAlmostEqual(record["trace_budget_error"], 0.0, places=10)
        return record

    def test_t10_ratio_schedule(self):
        self.assert_budget(60, 10, 16, 0.5)
        self.assert_budget(70, 10, 19, 8.0 / 19.0)
        self.assert_budget(80, 10, 21, 8.0 / 21.0)
        self.assert_budget(90, 10, 24, 1.0 / 3.0)

    def test_t20_ratio_schedule(self):
        self.assert_budget(60, 5, 32, 0.25)
        self.assert_budget(65, 5, 35, 8.0 / 35.0)
        self.assert_budget(70, 5, 37, 8.0 / 37.0)
        self.assert_budget(95, 5, 51, 8.0 / 51.0)

    def test_unequal_task_sizes_use_actual_old_new_ratio(self):
        rank, strength, record = build_h6_projection_budget(
            65, 5, reference_ratio=6.0, base_rank=16,
            base_strength=0.5, feature_dim=64,
        )
        self.assertEqual(record["old_new_ratio"], 13.0)
        self.assertEqual(rank, 35)
        self.assertAlmostEqual(strength, 8.0 / 35.0)
        self.assertEqual(record["requested_rank"], 35)

    def test_rank_is_capped_by_available_centered_old_class_rank(self):
        rank, strength, record = build_h6_projection_budget(
            10, 1, reference_ratio=6.0, base_rank=16,
            base_strength=0.5, feature_dim=64,
        )
        self.assertEqual(rank, 9)
        self.assertEqual(record["available_rank"], 9)
        self.assertAlmostEqual(strength, 8.0 / 9.0)
        self.assertAlmostEqual(strength * rank, 8.0)

    def test_requested_rank_never_falls_below_frozen_h6_rank(self):
        rank, strength, record = build_h6_projection_budget(
            10, 10, reference_ratio=6.0, base_rank=16,
            base_strength=0.5, feature_dim=64,
        )
        self.assertEqual(rank, 9)  # available old-class rank is the limiting bound
        self.assertEqual(record["requested_rank"], 16)

    def test_invalid_inputs_fail_closed(self):
        invalid = [
            (-1, 10, 16, 0.5, 6.0, 64),
            (10, 0, 16, 0.5, 6.0, 64),
            (10, 1, 0, 0.5, 6.0, 64),
            (10, 1, 65, 0.5, 6.0, 64),
            (10, 1, 16, 0.0, 6.0, 64),
            (10, 1, 16, 1.5, 6.0, 64),
            (10, 1, 16, 0.5, math.inf, 64),
            (10, 1, 16, 0.5, 6.0, 0),
        ]
        for old_n, new_n, k, lam, ref, dim in invalid:
            with self.subTest(values=(old_n, new_n, k, lam, ref, dim)):
                with self.assertRaises(ValueError):
                    build_h6_projection_budget(
                        old_n, new_n, reference_ratio=ref,
                        base_rank=k, base_strength=lam, feature_dim=dim,
                    )


if __name__ == "__main__":
    unittest.main()

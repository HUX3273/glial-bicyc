import math
import unittest

from approach.bicyc_lebt_apg import (
    build_h6_retention_scales,
    build_observed_task_offsets,
)


class H6RetentionScheduleTests(unittest.TestCase):
    def test_t10_preserves_reference_and_scales_only_after_reference(self):
        offsets = list(range(0, 101, 10))
        scales, records = build_h6_retention_scales(offsets)
        self.assertEqual(len(scales), 10)
        self.assertEqual(scales[:6], [1.0] * 6)
        self.assertAlmostEqual(scales[6], 1.0 + 0.35 * math.log(6.0 / 5.0))
        self.assertAlmostEqual(scales[-1], 1.0 + 0.35 * math.log(9.0 / 5.0))
        self.assertEqual(records[5]["old_new_ratio"], 5.0)

    def test_t20_uses_actual_five_class_task_offsets(self):
        offsets = list(range(0, 101, 5))
        scales, records = build_h6_retention_scales(offsets)
        self.assertEqual(len(scales), 20)
        self.assertEqual(scales[:6], [1.0] * 6)
        self.assertAlmostEqual(scales[10], 1.0 + 0.35 * math.log(10.0 / 5.0))
        self.assertAlmostEqual(scales[19], 1.0 + 0.35 * math.log(19.0 / 5.0))
        self.assertTrue(all(x <= 1.5 for x in scales))

    def test_nonuniform_task_sizes_use_real_class_counts(self):
        offsets = [0, 8, 20, 35, 50, 70, 100]
        base = [1.0, 0.9, 1.1, 1.0, 0.8, 1.2]
        scales, records = build_h6_retention_scales(
            offsets, base_scales=base, reference_ratio=5.0,
            alpha=0.35, max_scale=1.5,
        )
        self.assertEqual(len(scales), 6)
        self.assertAlmostEqual(records[3]["old_new_ratio"], 35.0 / 15.0)
        self.assertAlmostEqual(scales[3], base[3])

    def test_incremental_prefix_matches_full_schedule_for_observed_tasks(self):
        full_offsets = list(range(0, 101, 5))
        full_scales, _ = build_h6_retention_scales(full_offsets)
        prefix_offsets = full_offsets[:6]
        prefix_scales, prefix_records = build_h6_retention_scales(
            prefix_offsets, base_scales=[1.0] * (len(prefix_offsets) - 1)
        )
        self.assertEqual(len(prefix_records), 5)
        self.assertEqual(prefix_scales, full_scales[:5])

    def test_base_scales_are_preserved_below_reference_ratio(self):
        offsets = [0, 10, 20, 30, 40]
        base = [0.8, 0.9, 1.0, 1.1]
        scales, _ = build_h6_retention_scales(offsets, base_scales=base)
        self.assertEqual(scales, base)

    def test_budget_cap_and_zero_alpha(self):
        offsets = list(range(0, 101, 1))
        scales, _ = build_h6_retention_scales(offsets, alpha=10.0, max_scale=1.5)
        self.assertEqual(max(scales), 1.5)
        scales0, _ = build_h6_retention_scales(offsets, alpha=0.0)
        self.assertEqual(scales0, [1.0] * 100)

    def test_live_task_offset_prefix_is_completed_with_incoming_task(self):
        self.assertEqual(build_observed_task_offsets([0], 10), [0, 10])
        self.assertEqual(build_observed_task_offsets([0, 10], 10), [0, 10, 20])
        self.assertEqual(build_observed_task_offsets([0, 5, 10], 5), [0, 5, 10, 15])
        for prefix, incoming in (([], 10), ([1], 10), ([0, 10], 0), ([0, 10, 10], 10)):
            with self.subTest(prefix=prefix, incoming=incoming):
                with self.assertRaises(ValueError):
                    build_observed_task_offsets(prefix, incoming)

    def test_live_prefix_schedule_matches_full_schedule(self):
        offsets = build_observed_task_offsets([0], 10)
        scales, records = build_h6_retention_scales(offsets)
        self.assertEqual(scales, [1.0])
        self.assertEqual(records[0]["old_new_ratio"], 0.0)

    def test_invalid_inputs_fail_closed(self):
        for offsets in ([1, 10], [0], [0, 10, 10], [0, 20, 10]):
            with self.subTest(offsets=offsets):
                with self.assertRaises(ValueError):
                    build_h6_retention_scales(offsets)
        with self.assertRaises(ValueError):
            build_h6_retention_scales([0, 10], base_scales=[1.0, 1.0])
        with self.assertRaises(ValueError):
            build_h6_retention_scales([0, 10], alpha=-0.1)


if __name__ == "__main__":
    unittest.main()

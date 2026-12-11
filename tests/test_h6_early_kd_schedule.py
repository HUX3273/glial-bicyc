import math
import unittest

from approach.bicyc_lebt_apg import build_h6_early_kd_scales


class H6EarlyKDScheduleTests(unittest.TestCase):
    def test_t10_anchors_only_pre_lebt_tasks(self):
        scales, records = build_h6_early_kd_scales(
            [1.0] * 10, lambda_bi=2.95, target_lambda_bi=5.0,
            lebt_start_task=5,
        )
        expected = [1.0] + [5.0 / 2.95] * 4 + [1.0] * 5
        self.assertEqual(len(scales), 10)
        for got, want in zip(scales, expected):
            self.assertAlmostEqual(got, want, places=12)
        self.assertFalse(records[0]["active"])
        self.assertTrue(all(records[i]["active"] for i in range(1, 5)))
        self.assertTrue(all(not records[i]["active"] for i in range(5, 10)))

    def test_t20_uses_phase20_lebt_boundary(self):
        scales, records = build_h6_early_kd_scales(
            [1.0] * 20, lambda_bi=2.95, target_lambda_bi=5.0,
            lebt_start_task=10,
        )
        self.assertEqual(len(scales), 20)
        self.assertTrue(all(records[i]["active"] for i in range(1, 10)))
        self.assertTrue(all(not records[i]["active"] for i in [0, *range(10, 20)]))
        self.assertTrue(all(abs(records[i]["effective_lambda_bi"] - 5.0) < 1e-10
                            for i in range(1, 10)))
        self.assertTrue(all(abs(scales[i] - 1.0) < 1e-12
                            for i in range(10, 20)))

    def test_preserves_nonunit_h6_base_scales(self):
        base = [0.8, 0.9, 1.1, 1.2, 1.3, 0.7]
        scales, records = build_h6_early_kd_scales(
            base, lambda_bi=2.95, target_lambda_bi=5.0,
            lebt_start_task=4,
        )
        self.assertAlmostEqual(scales[0], base[0])
        for i in range(1, 4):
            self.assertAlmostEqual(scales[i], base[i] * 5.0 / 2.95)
            self.assertAlmostEqual(records[i]["effective_lambda_bi"], 5.0 * base[i])
        self.assertEqual(scales[4:], base[4:])

    def test_task_zero_is_never_scaled(self):
        scales, records = build_h6_early_kd_scales(
            [1.25] * 5, lambda_bi=2.95, target_lambda_bi=5.0,
            lebt_start_task=4,
        )
        self.assertEqual(scales[0], 1.25)
        self.assertFalse(records[0]["active"])
        self.assertEqual(records[0]["reason"], "frozen_h6")

    def test_invalid_inputs_fail_closed(self):
        bad = [
            ([], 2.95, 5.0, 5),
            ([1.0], 0.0, 5.0, 1),
            ([1.0], 2.95, 0.0, 1),
            ([1.0], 2.95, 5.0, 0),
            ([1.0], 2.95, 5.0, 2),
            ([1.0, float("nan")], 2.95, 5.0, 1),
        ]
        for args in bad:
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    build_h6_early_kd_scales(*args)


if __name__ == "__main__":
    unittest.main()

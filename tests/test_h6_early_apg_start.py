import unittest

from approach.bicyc_lebt_apg import resolve_h6_early_apg_start_task


class H6EarlyAPGStartTests(unittest.TestCase):
    def test_empty_override_preserves_frozen_t10_boundary(self):
        self.assertEqual(resolve_h6_early_apg_start_task(6, ""), 6)

    def test_empty_override_preserves_frozen_t20_boundary(self):
        self.assertEqual(resolve_h6_early_apg_start_task(12, ""), 12)

    def test_registered_candidate_starts_at_first_incremental_task(self):
        self.assertEqual(resolve_h6_early_apg_start_task(6, "1"), 1)
        self.assertEqual(resolve_h6_early_apg_start_task(12, "1"), 1)

    def test_other_overrides_are_rejected(self):
        for value in ("0", "2", "5", "6", "12", "1.0", "auto"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    resolve_h6_early_apg_start_task(6, value)


if __name__ == "__main__":
    unittest.main()

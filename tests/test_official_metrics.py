import unittest
import numpy as np

from official_metrics import compute_official_metrics


class CanonicalMetricTests(unittest.TestCase):
    def test_weighted_metrics_and_positive_forgetting(self):
        a = np.array([
            [0.8, np.nan, np.nan],
            [0.7, 0.6, np.nan],
            [0.5, 0.7, 0.9],
        ])
        m = compute_official_metrics(a, [2, 1, 3])
        self.assertAlmostEqual(m["A_last"], (2*0.5 + 1*0.7 + 3*0.9)/6)
        expected_stage = [0.8, (2*0.7 + 1*0.6)/3, (2*0.5 + 0.7 + 3*0.9)/6]
        self.assertAlmostEqual(m["A_inc"], sum(expected_stage)/3)
        self.assertAlmostEqual(m["F_last"], (2*0.3)/6)
        for got, expected in zip(m["per_task_forgetting"], [0.3, 0.0, 0.0]):
            self.assertAlmostEqual(got, expected)

    def test_rejects_incomplete_defined_triangle(self):
        a = np.array([[np.nan, 0, 0], [0.5, 0.5, 0], [0.4, 0.4, 0.4]])
        with self.assertRaises(ValueError):
            compute_official_metrics(a, [1, 1, 1])

    def test_rejects_invalid_class_counts(self):
        with self.assertRaises(ValueError):
            compute_official_metrics(np.eye(2), [1, 0])


if __name__ == "__main__":
    unittest.main()

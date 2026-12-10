#!/usr/bin/env python3
"""CPU unit tests for FSCCL-76 audit helpers."""
from __future__ import annotations

import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fsccl76 import audit as A


class TestConfigIdentity(unittest.TestCase):
    def test_h6_profile_hash(self):
        identity = A.load_json(ROOT / "FSCCL76/protocol/CONFIG_IDENTITY.json")
        h6 = identity["stage3_h6_reset"]["effective_config"]
        A.assert_h6_profile(h6, A.EXPECTED_H6_HASH, "H6_eff")
        self.assertEqual(h6["GLIA_LEBT_START_TASK"], "5")
        self.assertEqual(h6["GLIA_APG_START_TASK"], "6")
        self.assertEqual(h6["GLIA_LEBT_LAMBDA_TASK_SCALES"], ",".join(["1.0"] * 10))

    def test_phase20_profile_hash(self):
        identity = A.load_json(ROOT / "FSCCL76/protocol/CONFIG_IDENTITY.json")
        h6 = identity["stage3_h6_reset"]["effective_config"]
        p20 = A.phase20_from_h6(h6)
        A.assert_phase20(p20)
        self.assertEqual(p20["GLIA_LEBT_START_TASK"], "10")
        self.assertEqual(p20["GLIA_APG_START_TASK"], "12")
        self.assertEqual(len(p20["GLIA_LEBT_LAMBDA_TASK_SCALES"].split(",")), 20)

    def test_task_proj_guard(self):
        A.assert_task_proj_disabled("unset", {})
        A.assert_task_proj_disabled("zero", {"GLIA_APG_TASK_PROJ": "0"})
        with self.assertRaises(ValueError):
            A.assert_task_proj_disabled("nonzero", {"GLIA_APG_TASK_PROJ": "0.5"})


class TestProtocols(unittest.TestCase):
    def test_p3_is_20x5(self):
        p = A.load_json(ROOT / "FSCCL76/protocol/P3_CANONICAL_T20.json")
        info = A.validate_protocol(p)
        self.assertEqual(info["num_tasks"], 20)
        self.assertEqual(info["classes_per_task"], 5)
        self.assertEqual(len(info["task_order"]), 20)
        self.assertTrue(all(len(x) == 5 for x in info["task_order"]))
        self.assertEqual(sorted(p["flat_order"]), list(range(100)))

    def test_p1_p2_sha(self):
        for name, sha in [
            ("P1_PERMUTATION_A_T10.json", "f6d9351e79d81d152bc787be2d81e584b87afe4f40539051f1981759dae7d3d4"),
            ("P2_PERMUTATION_B_T10.json", "3fa848d6b7d4fa05ae03031b5cc3e64f69734af92f5c5090f8b5940c582d7297"),
        ]:
            p = A.load_json(ROOT / "FSCCL76/protocol" / name)
            info = A.validate_protocol(p)
            self.assertEqual(info["flat_order_csv_sha256"], sha)
            self.assertEqual(info["num_tasks"], 10)
            self.assertEqual(info["classes_per_task"], 10)


class TestMetrics(unittest.TestCase):
    @staticmethod
    def _matrix(t: int) -> list[list[float]]:
        m = [[0.0] * t for _ in range(t)]
        for i in range(t):
            m[i][i] = 50.0
            for j in range(i):
                m[i][j] = 55.0 - 2.0 * (i - j)
        return m

    def test_t10_metrics(self):
        m = self._matrix(10)
        out = A.matrix_metrics(m, scale=1.0)
        self.assertEqual(out["T"], 10)
        self.assertAlmostEqual(out["A_last"], 45.5)
        self.assertAlmostEqual(out["A_inc"], 50.0)
        self.assertAlmostEqual(out["F9"], sum(
            max(m[k][i] for k in range(i + 1)) - m[9][i] for i in range(9)) / 9)
        self.assertAlmostEqual(out["F10"], sum(
            max(m[k][i] for k in range(i + 1)) - m[9][i] for i in range(10)) / 10)
        self.assertIn("F9", out)
        self.assertIn("F10", out)

    def test_t20_metrics(self):
        m = self._matrix(20)
        out = A.matrix_metrics(m, scale=1.0)
        self.assertEqual(out["T"], 20)
        self.assertIn("F19", out)
        self.assertIn("F20", out)
        self.assertAlmostEqual(out["F20"], sum(
            max(m[k][i] for k in range(i + 1)) - m[19][i] for i in range(20)) / 20)
        self.assertAlmostEqual(out["F19"], sum(
            max(m[k][i] for k in range(i + 1)) - m[19][i] for i in range(19)) / 19)

    def test_wrong_dimension_rejected(self):
        with self.assertRaises(ValueError):
            A.matrix_metrics([[1.0, 0.0]])

    def test_upper_triangle_rejected(self):
        m = self._matrix(10)
        m[0][1] = 1.0
        with self.assertRaises(ValueError):
            A.matrix_metrics(m)


if __name__ == "__main__":
    unittest.main(verbosity=2)

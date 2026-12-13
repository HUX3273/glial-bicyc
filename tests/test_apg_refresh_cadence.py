"""C14 horizon-relative operator refresh: cadence and wiring tests.

Locks the R71 prediction table and the APG rebuild count so that any future edit
that silently changes the cadence fails here instead of in a 200-episode run.
"""
from __future__ import annotations

import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from approach.apg_geometry import APG, calibrate_time_constant  # noqa: E402

# R71 table: (label, batches_per_task, expected rebuilds per task, expected refresh_eff)
# Corrected by R84: a P3 task has 2,250 train samples, so batches_per_epoch
# is floor(2250/256) = 8, not 9.  The first version of this table used 9 and
# was falsified by the instrumented C14 smoke (rebuilds_expected_per_task = 80
# on P3/10ep, which only matches 8 batches per epoch).
R71 = [
    ("P0 10ep", 170, 170, 1),
    ("P0 30ep", 510, 255, 2),
    ("P0 200ep", 3400, 340, 10),
    ("P3 10ep", 80, 80, 1),
    ("P3 30ep", 240, 240, 1),
    ("P3 200ep", 1600, 320, 5),
]

N_REFRESH = 340


def refresh_eff(batches_per_task: int, n_refresh: int = N_REFRESH) -> int:
    """Mirror of bicyc_apg.Appr horizon branch (no torch needed)."""
    H = float(batches_per_task) * 1.0
    return max(1, int(round(H / float(n_refresh))))


class TestHorizonRefreshFormula(unittest.TestCase):
    def test_r71_table(self):
        for label, bpt, want_rebuilds, want_eff in R71:
            eff = refresh_eff(bpt)
            self.assertEqual(eff, want_eff, msg=f"{label}: refresh_eff")
            self.assertEqual(bpt // eff, want_rebuilds, msg=f"{label}: rebuilds")

    def test_verified_cell_is_identity(self):
        # P0/200ep must be untouched: this is the only verified H6 reference cell.
        self.assertEqual(refresh_eff(3400), 10)

    def test_never_below_one(self):
        for bpt in (1, 5, 90, 170):
            self.assertGreaterEqual(refresh_eff(bpt), 1)
            self.assertLessEqual(refresh_eff(bpt), bpt)


class TestAPGRebuildCount(unittest.TestCase):
    def _run(self, refresh: int, steps: int) -> int:
        apg = APG(dim=8, rho=0.99, alpha=0.1, beta=1.0, refresh=refresh, top_k=4)
        rng = np.random.default_rng(0)
        for _ in range(steps):
            h = rng.standard_normal((16, 8))
            q = rng.random(8)
            apg.form(h, q)
        return apg.refresh_count

    def test_rebuild_count_is_floor_steps_over_refresh(self):
        for refresh, steps in ((10, 25), (5, 25), (1, 4), (3, 9)):
            self.assertEqual(self._run(refresh, steps), steps // refresh,
                             msg=f"refresh={refresh} steps={steps}")

    def test_frozen_cadence_reproduces_r52_spread(self):
        # With refresh=10 the rebuild count per task is exactly floor(bpt/10).
        for _, bpt, _, _ in R71:
            self.assertEqual(self._run(10, bpt), bpt // 10)


class TestTimeConstantInvariance(unittest.TestCase):
    def test_steady_state_gain_is_constant(self):
        gains = []
        for _, bpt, _, _ in R71:
            rho, alpha = calibrate_time_constant(bpt, horizon_tasks=1.0)
            gains.append(alpha / (1.0 - rho))
        self.assertAlmostEqual(max(gains) - min(gains), 0.0, places=6)
        self.assertAlmostEqual(gains[0], 500.0, places=3)

    def test_horizon_is_one_task(self):
        for _, bpt, _, _ in R71:
            rho, _ = calibrate_time_constant(bpt, horizon_tasks=1.0)
            self.assertAlmostEqual(-1.0 / np.log(rho), float(bpt), places=3)


if __name__ == "__main__":
    unittest.main()

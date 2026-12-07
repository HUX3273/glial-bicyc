"""FSCCL-61 Stage 1D: full promotion-path tests at the stage aggregator level.

Brain's Stage 1D task book requires seven positive/negative promotion cases.
The selector-level cases already live in ``test_stage1d_server.py`` and
``test_pipeline61_server.py``.  This module closes the remaining gap: it drives
the *real* stage-level aggregator end to end (immutable synthetic run dirs ->
cross-seed consistency -> dose-matched state-shuffled pairing -> strict
selector) for 10ep / 30ep / 200ep, with no training and no GPU.

Every record here is synthetic.  Nothing in this file is reported as a real
experimental result.
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from aggregate61 import aggregate_stage
from behavior_audit import BASE_ACTION, behavior_audit
from test_stage1d_server import (KEYS, PROTOCOL, base_files, make_run,
                                 write_action_log)

MECH_ACTION = [1.0, 0.20, 1.0]          # non-neutral: real behaviour delta
SHUF_MARGIN = 1.0                       # candidate A_last beats replay by 1.0pp


def _paired_shuffle(root, arm, seed, stage, source_run_id, source_audit,
                    a_last, final, mech_values, task_end=None):
    """Build an immutable dose-matched state-shuffled control run."""
    shuffled = list(reversed(mech_values))  # same multiset, broken ordering
    return make_run(
        root, arm + "-SHUF", seed, stage, a_last, 50.0, 5.0, final,
        values=shuffled, task_end=task_end,
        shuffle={"source_run_id": source_run_id,
                 "source_action_log_sha256": source_audit["candidate_action_log_sha256"],
                 "dose_bank_sha256": source_audit["dose_bank_sha256"],
                 "n_bank_steps": source_audit["n_steps"]},
    )


def _official_baseline(root, final_30=None):
    """Official5-style baseline: 5-seed means + seeds 0/1/2 paired values."""
    base = base_files(root)
    final = final_30 or [30.0] * 10
    with open(base, "w", encoding="utf-8") as f:
        json.dump({
            "A_last": 34.5, "A_inc": 43.25, "Forget": 8.74,
            "config_hash": "cfg1",
            "mean_final": list(final),
            "seeds": {s: {"final": list(final), "task_end": [50.0] * 10}
                      for s in ("0", "1", "2")},
        }, f, indent=2, sort_keys=True)
    return base


class PromotionPathTest(unittest.TestCase):
    def test_10ep_two_seed_full_positive_path(self):
        """10ep: seeds 0/1 + paired shuffle -> aggregator + selector Keep."""
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            cand = {}
            for seed in ("0", "1"):
                cand[seed] = make_run(
                    d, "R61-M01", seed, "10ep", 40.0, 50.0, 5.0, [40.0] * 10,
                    values=[MECH_ACTION] * 20)
            for seed in ("0", "1"):
                _paired_shuffle(d, "R61-M01", seed, "10ep",
                                cand[seed][1], cand[seed][2],
                                40.0 - SHUF_MARGIN, [39.0] * 10,
                                [MECH_ACTION] * 20)
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["status"], "COMPLETE", out["reason"])
            self.assertEqual(out["candidate"]["n_seeds"], 2)
            self.assertTrue(out["candidate"]["state_shuffled"]["complete"])
            self.assertEqual(out["selector"]["keep"], ["R61-M01"], out["selector"])

    def test_10ep_missing_seed_rejected(self):
        """10ep: only seed 0 present -> INCOMPLETE, no selector verdict."""
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            make_run(d, "R61-M01", "0", "10ep", 40.0, 50.0, 5.0, [40.0] * 10,
                     values=[MECH_ACTION] * 20)
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["status"], "INCOMPLETE")
            self.assertEqual(out["missing_seeds"], ["1"])
            self.assertIsNone(out["selector"])

    def test_30ep_three_seed_full_positive_path(self):
        """30ep: seeds 0/1/2 + paired shuffle -> aggregator + selector Keep."""
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            final = [40.0] * 10
            final[2] = 40.3  # short-task improvement at t2
            # task_end must not regress vs baseline's 50.0 on any task.
            task_end = [60.0] * 10
            task_end[2] = 60.3
            cand = {}
            for seed in ("0", "1", "2"):
                cand[seed] = make_run(
                    d, "R61-M02", seed, "30ep", 40.0, 50.0, 5.0, final,
                    values=[MECH_ACTION] * 20, task_end=task_end)
            for seed in ("0", "1", "2"):
                _paired_shuffle(d, "R61-M02", seed, "30ep",
                                cand[seed][1], cand[seed][2],
                                40.0 - SHUF_MARGIN, [39.0] * 10,
                                [MECH_ACTION] * 20, task_end=task_end)
            out = aggregate_stage("30ep", "R61-M02", d, base)
            self.assertEqual(out["status"], "COMPLETE", out["reason"])
            self.assertEqual(out["candidate"]["n_seeds"], 3)
            self.assertTrue(out["candidate"]["state_shuffled"]["complete"])
            self.assertEqual(out["selector"]["keep"], ["R61-M02"], out["selector"])

    def test_30ep_config_mismatch_rejected(self):
        """30ep: three seeds, one with different config hash -> REJECTED."""
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            for seed in ("0", "1"):
                make_run(d, "R61-M02", seed, "30ep", 40.0, 50.0, 5.0,
                         [40.0] * 10, values=[MECH_ACTION] * 20)
            make_run(d, "R61-M02", "2", "30ep", 40.0, 50.0, 5.0,
                     [40.0] * 10, values=[MECH_ACTION] * 20,
                     config_hash="cfg9")
            out = aggregate_stage("30ep", "R61-M02", d, base)
            self.assertEqual(out["status"], "REJECTED")
            self.assertIn("cross_seed_config_hash_mismatch", out["reason"])
            self.assertIsNone(out["selector"])

    def test_200ep_task_mean_and_paired_seed_positive_path(self):
        """200ep: all task means > Official5 and >=2/3 paired seeds win."""
        with tempfile.TemporaryDirectory() as d:
            base = _official_baseline(d)
            cand_final = [31.0] * 10
            cand = {}
            for seed in ("0", "1", "2"):
                cand[seed] = make_run(
                    d, "R61-M03", seed, "200ep", 40.0, 50.0, 5.0, cand_final,
                    values=[MECH_ACTION] * 20)
                _paired_shuffle(d, "R61-M03", seed, "200ep",
                                cand[seed][1], cand[seed][2],
                                40.0 - SHUF_MARGIN, [30.0] * 10,
                                [MECH_ACTION] * 20)
            out = aggregate_stage("200ep", "R61-M03", d, base)
            self.assertEqual(out["status"], "COMPLETE", out["reason"])
            why = out["selector"]["reasons"]["R61-M03"]
            self.assertTrue(why["all_task_means"], why)
            self.assertTrue(why["all_paired_wins"], why)
            self.assertEqual(out["selector"]["keep"], ["R61-M03"], out["selector"])

    def test_state_shuffled_not_beaten_rejected(self):
        """Replay wins on A_last for one seed -> candidate rejected."""
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            cand = {}
            for seed in ("0", "1"):
                cand[seed] = make_run(
                    d, "R61-M01", seed, "10ep", 40.0, 50.0, 5.0, [40.0] * 10,
                    values=[MECH_ACTION] * 20)
            for seed in ("0", "1"):
                ctrl_a = 41.0 if seed == "0" else 39.0  # seed 0 replay wins
                _paired_shuffle(d, "R61-M01", seed, "10ep",
                                cand[seed][1], cand[seed][2],
                                ctrl_a, [39.0] * 10,
                                [MECH_ACTION] * 20)
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["selector"]["keep"], [])
            why = out["selector"]["reasons"]["R61-M01"]
            self.assertEqual(
                why["checks"]["state_shuffled"]["per_seed"]["0"],
                "A_last_not_above_counterfactual")

    def test_fixed_base_no_behavior_difference_rejected(self):
        """Candidate action log is neutral (no real deviation) -> rejected."""
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            neutral = [[1.0, 0.10, 1.0]] * 20  # equals BASE_ACTION
            cand = {}
            for seed in ("0", "1"):
                cand[seed] = make_run(
                    d, "R61-M01", seed, "10ep", 40.0, 50.0, 5.0, [40.0] * 10,
                    values=neutral)
            for seed in ("0", "1"):
                _paired_shuffle(d, "R61-M01", seed, "10ep",
                                cand[seed][1], cand[seed][2],
                                39.0, [39.0] * 10, neutral)
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["selector"]["keep"], [])
            why = out["selector"]["reasons"]["R61-M01"]
            self.assertEqual(why["checks"]["fixed_base_behavior"], "no_difference")
            self.assertEqual(out["candidate"]["fixed_base_behavior_delta"], 0.0)


if __name__ == "__main__":
    unittest.main()

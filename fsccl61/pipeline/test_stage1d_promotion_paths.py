"""FSCCL-61 Stage 1E: full promotion-path + shuffle-authenticity tests.

Drives the real stage-level aggregator end to end (immutable synthetic run dirs
-> cross-seed consistency -> dose-matched state-shuffled pairing -> strict
selector) for 10ep / 30ep / 200ep, with no training and no GPU.

Stage 1E fixes two Stage 1D test defects identified by Brain:

  1. The action vectors now use the FULL 7-component schema (three scalars +
     four layer_scales), so layer-wise gradient actions are audited/replayed.
  2. Actions are NON-CONSTANT across steps and the shuffle uses a real
     permutation, so the state->action pairing is genuinely broken.  Constant
     sequences and identity permutations are covered as NEGATIVE tests and
     must be rejected.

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
from behavior_audit import behavior_audit
from test_stage1d_server import (PROTOCOL, base_files, make_run,
                                 write_action_log)
from approach.glia61.action_schema import (
    SCALAR_KEYS, LAYER_BASE, FULL_N, FULL_KEYS, bank_sha256, sequence_sha256,
    schema_fingerprint,
)

SHUF_MARGIN = 1.0  # candidate A_last beats replay by 1.0pp


def nonconstant_actions(n=20, variant=0):
    """A state-varying, NON-CONSTANT 7-component action sequence.

    All scalars stay non-neutral relative to Fixed-base, and layer_scales vary
    per step but remain mean-normalised to 1 (matching the runtime controller).
    The sequence is deterministic in ``variant`` for reproducible tests.
    """
    out = []
    for i in range(n):
        apg = 0.12 + 0.008 * ((i + variant) % 12)   # 0.12 .. 0.208, non-constant
        distill = 1.0 + 0.01 * ((i + variant) % 5)   # 1.00 .. 1.04
        lr = 1.0 - 0.005 * ((i + variant) % 4)       # 1.000 .. 0.985
        phase = (i + variant) % 4
        layers = [1.0] * 4
        layers[phase] = 1.2
        layers[(phase + 2) % 4] = 0.8
        out.append([float(distill), float(apg), float(lr)] + layers)
    return out


def _paired_shuffle(root, arm, seed, stage, source_run_id, source_audit,
                    a_last, final, mech_values, task_end=None,
                    force_values=None, bad_bank=False, drop_layers=False):
    """Build an immutable dose-matched state-shuffled control run.

    By default the replay uses a real permutation (reverse) of the candidate's
    FULL action sequence, so the multiset is identical but the temporal order
    changes.  Test hooks let us inject a non-shuffle / bad bank / dropped layer
    dimension for negative cases.
    """
    replay = force_values if force_values is not None else list(reversed(mech_values))
    if drop_layers:
        replay = [v[:3] + list(LAYER_BASE) for v in replay]
    shuffle = {
        "source_run_id": source_run_id,
        "source_action_log_sha256": source_audit["candidate_action_log_sha256"],
        "dose_bank_sha256": source_audit["dose_bank_sha256"],
        "dose_sequence_sha256": source_audit["dose_sequence_sha256"],
        "n_bank_steps": source_audit["n_steps"],
    }
    if bad_bank:
        shuffle["dose_bank_sha256"] = "f" * 64
    return make_run(
        root, arm + "-SHUF", seed, stage, a_last, 50.0, 5.0, final,
        values=replay, task_end=task_end, shuffle=shuffle,
    )


def _official_baseline(root, final_30=None):
    base = base_files(root)
    final = final_30 or [30.0] * 10
    with open(base, "w", encoding="utf-8") as f:
        json.dump({
            "A_last": 34.5, "A_inc": 43.25, "Forget": 8.74,
            "config_hash": "cfg1", "mean_final": list(final),
            "seeds": {s: {"final": list(final), "task_end": [50.0] * 10}
                      for s in ("0", "1", "2")},
        }, f, indent=2, sort_keys=True)
    return base


class ShuffleAuthenticityTest(unittest.TestCase):
    """Stage 1E: the replay must change order, keep the FULL dose, fail closed."""

    def test_replay_changes_order_but_keeps_full_multiset(self):
        actions = nonconstant_actions()
        replay = list(reversed(actions))
        self.assertNotEqual(actions, replay)
        self.assertNotEqual(sequence_sha256(actions), sequence_sha256(replay))
        self.assertEqual(bank_sha256(actions), bank_sha256(replay))
        # all four layer components are present in both
        self.assertTrue(all(len(v) == FULL_N for v in actions + replay))

    def test_identity_permutation_rejected(self):
        """A replay identical to the candidate is rejected as a non-shuffle."""
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            actions = nonconstant_actions()
            cand = {}
            for seed in ("0", "1"):
                cand[seed] = make_run(d, "R61-M01", seed, "10ep",
                                      40.0, 50.0, 5.0, [40.0] * 10,
                                      values=actions)
            for seed in ("0", "1"):
                _paired_shuffle(d, "R61-M01", seed, "10ep",
                                cand[seed][1], cand[seed][2],
                                39.0, [39.0] * 10, actions,
                                force_values=actions)  # NO reordering
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["selector"]["keep"], [])
            why = out["selector"]["reasons"]["R61-M01"]
            self.assertEqual(
                why["checks"]["state_shuffled"]["per_seed"]["0"], "dose_invalid")
            dc = out["candidate"]["state_shuffled"]["seeds"]["0"]["dose_check"]
            self.assertFalse(dc["sequence_changed"])

    def test_layer_scales_dropped_rejected(self):
        """A replay that dropped layer_scales changes the bank -> rejected."""
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            actions = nonconstant_actions()
            cand = {}
            for seed in ("0", "1"):
                cand[seed] = make_run(d, "R61-M01", seed, "10ep",
                                      40.0, 50.0, 5.0, [40.0] * 10,
                                      values=actions)
            for seed in ("0", "1"):
                _paired_shuffle(d, "R61-M01", seed, "10ep",
                                cand[seed][1], cand[seed][2],
                                39.0, [39.0] * 10, actions,
                                drop_layers=True)
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["selector"]["keep"], [])
            dc = out["candidate"]["state_shuffled"]["seeds"]["0"]["dose_check"]
            self.assertFalse(dc["bank_multiset_match"])

    def test_candidate_audit_missing_explicit_layers_rejected(self):
        """Stage 1F: an audit with n_layer_explicit < n_steps -> REJECTED.

        Simulates a legacy audit that defaulted missing layer_scales to
        neutral.  The authoritative audit file is tampered to n_layer_explicit
        = 0 and its SHA references are refreshed; the aggregator must fail
        closed instead of promoting a run whose action dimensions were invented.
        """
        import hashlib
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            for seed in ("0", "1"):
                make_run(d, "R61-M01", seed, "10ep", 40.0, 50.0, 5.0,
                         [40.0] * 10, values=nonconstant_actions())
            run_dir = os.path.join(d, "R61-M01_s0_cfg1")
            audit_path = os.path.join(run_dir, "behavior_audit.json")
            with open(audit_path, encoding="utf-8") as fh:
                audit = json.load(fh)
            audit["n_layer_explicit"] = 0  # dimensions were not explicitly logged
            with open(audit_path, "w", encoding="utf-8") as fh:
                json.dump(audit, fh, indent=2, sort_keys=True)
            with open(audit_path, "rb") as fh:
                new_sha = hashlib.sha256(fh.read()).hexdigest()
            for fname in ("run_record.json", "summary.json"):
                fp = os.path.join(run_dir, fname)
                with open(fp, encoding="utf-8") as fh:
                    obj = json.load(fh)
                obj["behavior_audit_sha256"] = new_sha
                with open(fp, "w", encoding="utf-8") as fh:
                    json.dump(obj, fh, indent=2, sort_keys=True)
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["status"], "REJECTED", out["reason"])
            self.assertIsNone(out["selector"])
            self.assertTrue(
                any("incomplete_action_log" in r for r in out["rejected_reasons"]),
                out["rejected_reasons"])

    def test_bank_mismatch_rejected(self):
        """A declared bank hash that does not match the candidate -> rejected."""
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            actions = nonconstant_actions()
            cand = {}
            for seed in ("0", "1"):
                cand[seed] = make_run(d, "R61-M01", seed, "10ep",
                                      40.0, 50.0, 5.0, [40.0] * 10,
                                      values=actions)
            for seed in ("0", "1"):
                _paired_shuffle(d, "R61-M01", seed, "10ep",
                                cand[seed][1], cand[seed][2],
                                39.0, [39.0] * 10, actions,
                                bad_bank=True)
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["selector"]["keep"], [])
            dc = out["candidate"]["state_shuffled"]["seeds"]["0"]["dose_check"]
            self.assertFalse(dc["bank_multiset_match"])


class PromotionPathTest(unittest.TestCase):
    def test_10ep_two_seed_full_positive_path(self):
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            cand = {}
            for seed in ("0", "1"):
                cand[seed] = make_run(
                    d, "R61-M01", seed, "10ep", 40.0, 50.0, 5.0, [40.0] * 10,
                    values=nonconstant_actions(variant=int(seed)))
            for seed in ("0", "1"):
                _paired_shuffle(d, "R61-M01", seed, "10ep",
                                cand[seed][1], cand[seed][2],
                                40.0 - SHUF_MARGIN, [39.0] * 10,
                                nonconstant_actions(variant=int(seed)))
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["status"], "COMPLETE", out["reason"])
            self.assertEqual(out["candidate"]["n_seeds"], 2)
            self.assertTrue(out["candidate"]["state_shuffled"]["complete"])
            self.assertEqual(out["selector"]["keep"], ["R61-M01"], out["selector"])
            for seed in ("0", "1"):
                dc = out["candidate"]["state_shuffled"]["seeds"][seed]["dose_check"]
                self.assertTrue(dc["sequence_changed"], dc)
                self.assertTrue(dc["bank_multiset_match"], dc)
                self.assertEqual(dc["schema_fingerprint"], schema_fingerprint())

    def test_10ep_missing_seed_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            make_run(d, "R61-M01", "0", "10ep", 40.0, 50.0, 5.0, [40.0] * 10,
                     values=nonconstant_actions())
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["status"], "INCOMPLETE")
            self.assertEqual(out["missing_seeds"], ["1"])
            self.assertIsNone(out["selector"])

    def test_30ep_three_seed_full_positive_path(self):
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            final = [40.0] * 10
            final[2] = 40.3
            task_end = [60.0] * 10
            task_end[2] = 60.3
            cand = {}
            for seed in ("0", "1", "2"):
                cand[seed] = make_run(
                    d, "R61-M02", seed, "30ep", 40.0, 50.0, 5.0, final,
                    values=nonconstant_actions(variant=int(seed)),
                    task_end=task_end)
            for seed in ("0", "1", "2"):
                _paired_shuffle(d, "R61-M02", seed, "30ep",
                                cand[seed][1], cand[seed][2],
                                40.0 - SHUF_MARGIN, [39.0] * 10,
                                nonconstant_actions(variant=int(seed)),
                                task_end=task_end)
            out = aggregate_stage("30ep", "R61-M02", d, base)
            self.assertEqual(out["status"], "COMPLETE", out["reason"])
            self.assertEqual(out["candidate"]["n_seeds"], 3)
            self.assertTrue(out["candidate"]["state_shuffled"]["complete"])
            self.assertEqual(out["selector"]["keep"], ["R61-M02"], out["selector"])

    def test_30ep_config_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            for seed in ("0", "1"):
                make_run(d, "R61-M02", seed, "30ep", 40.0, 50.0, 5.0,
                         [40.0] * 10, values=nonconstant_actions())
            make_run(d, "R61-M02", "2", "30ep", 40.0, 50.0, 5.0,
                     [40.0] * 10, values=nonconstant_actions(),
                     config_hash="cfg9")
            out = aggregate_stage("30ep", "R61-M02", d, base)
            self.assertEqual(out["status"], "REJECTED")
            self.assertIn("cross_seed_config_hash_mismatch", out["reason"])
            self.assertIsNone(out["selector"])

    def test_200ep_task_mean_and_paired_seed_positive_path(self):
        with tempfile.TemporaryDirectory() as d:
            base = _official_baseline(d)
            cand_final = [31.0] * 10
            cand = {}
            for seed in ("0", "1", "2"):
                cand[seed] = make_run(
                    d, "R61-M03", seed, "200ep", 40.0, 50.0, 5.0, cand_final,
                    values=nonconstant_actions(variant=int(seed)))
                _paired_shuffle(d, "R61-M03", seed, "200ep",
                                cand[seed][1], cand[seed][2],
                                40.0 - SHUF_MARGIN, [30.0] * 10,
                                nonconstant_actions(variant=int(seed)))
            out = aggregate_stage("200ep", "R61-M03", d, base)
            self.assertEqual(out["status"], "COMPLETE", out["reason"])
            why = out["selector"]["reasons"]["R61-M03"]
            self.assertTrue(why["all_task_means"], why)
            self.assertTrue(why["all_paired_wins"], why)
            self.assertEqual(out["selector"]["keep"], ["R61-M03"], out["selector"])

    def test_state_shuffled_not_beaten_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            cand = {}
            for seed in ("0", "1"):
                cand[seed] = make_run(
                    d, "R61-M01", seed, "10ep", 40.0, 50.0, 5.0, [40.0] * 10,
                    values=nonconstant_actions())
            for seed in ("0", "1"):
                ctrl_a = 41.0 if seed == "0" else 39.0
                _paired_shuffle(d, "R61-M01", seed, "10ep",
                                cand[seed][1], cand[seed][2],
                                ctrl_a, [39.0] * 10, nonconstant_actions())
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["selector"]["keep"], [])
            why = out["selector"]["reasons"]["R61-M01"]
            self.assertEqual(
                why["checks"]["state_shuffled"]["per_seed"]["0"],
                "A_last_not_above_counterfactual")

    def test_fixed_base_no_behavior_difference_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            neutral = [[1.0, 0.10, 1.0]] * 20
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

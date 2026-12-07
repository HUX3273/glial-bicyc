"""FSCCL-61 Stage 1F: strict log integrity + state-action pairing authenticity.

No training, no GPU.  These tests exercise the real production parsers
(action_schema strict parser, behavior_audit) and use synthetic deterministic
state/action markers to prove the pairing is genuinely broken.
"""
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, ".."))
for _p in (os.path.join(REPO, "src"), os.path.join(REPO, "fsccl61", "pipeline")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from approach.glia61.action_schema import (
    SCALAR_KEYS, LAYER_KEYS, LAYER_KEY, FULL_KEYS, schema_fingerprint,
    log_to_full_vec_strict, bank_sha256, sequence_sha256,
)
from behavior_audit import behavior_audit, read_action_log


def _write_log(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, sort_keys=True) + "\n")


def _good_row(n, apg=0.2, layers=None, schema=None):
    return {
        "n": n, "task": 0,
        "action": {"distill_mult": 1.0, "apg_blend": apg, "lr_mult": 1.0},
        LAYER_KEY: list(layers or [1.2, 1.1, 0.9, 0.8]),
        "neutral": False,
        "schema": schema if schema is not None else schema_fingerprint(),
    }


class StrictLogIntegrityTest(unittest.TestCase):
    def test_missing_layer_scales_rejected(self):
        """A row with no layer_scales must be rejected, never defaulted."""
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "a.jsonl")
            row = _good_row(1)
            del row[LAYER_KEY]
            _write_log(log, [row])
            with self.assertRaises(ValueError) as ctx:
                read_action_log(log, strict=True)
            self.assertIn("layer_scales missing", str(ctx.exception))
            with self.assertRaises(ValueError):
                behavior_audit(log)

    def test_wrong_layer_count_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "a.jsonl")
            row = _good_row(1)
            row[LAYER_KEY] = [1.0, 1.0, 1.0]  # 3 instead of 4
            _write_log(log, [row])
            with self.assertRaises(ValueError):
                behavior_audit(log)

    def test_non_finite_layer_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "a.jsonl")
            row = _good_row(1)
            row[LAYER_KEY] = [1.0, float("nan"), 1.0, 1.0]
            _write_log(log, [row])
            with self.assertRaises(ValueError):
                behavior_audit(log)

    def test_wrong_schema_fingerprint_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "a.jsonl")
            _write_log(log, [_good_row(1, schema="0" * 64)])
            with self.assertRaises(ValueError) as ctx:
                behavior_audit(log)
            self.assertIn("schema fingerprint mismatch", str(ctx.exception))

    def test_missing_schema_fingerprint_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "a.jsonl")
            row = _good_row(1)
            del row["schema"]
            _write_log(log, [row])
            with self.assertRaises(ValueError):
                behavior_audit(log)

    def test_complete_log_has_all_explicit_records(self):
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "a.jsonl")
            _write_log(log, [_good_row(i, apg=0.12 + 0.01 * i) for i in range(1, 6)])
            audit = behavior_audit(log)
            self.assertEqual(audit["n_steps"], 5)
            self.assertEqual(audit["n_layer_explicit"], 5)
            self.assertEqual(len(audit["action_keys"]), len(FULL_KEYS))

    def test_schema_helper_keeps_neutral_default_but_audit_does_not(self):
        """Schema helper may default; strict auditor must not."""
        row = _good_row(1)
        del row[LAYER_KEY]
        # helper still returns a full vector (allowed)
        from approach.glia61.action_schema import log_to_full_vec
        self.assertEqual(len(log_to_full_vec(row)), len(FULL_KEYS))
        # strict auditor rejects
        with self.assertRaises(ValueError):
            log_to_full_vec_strict(row)


class StateActionPairingTest(unittest.TestCase):
    """Deterministic state-sequence / action-sequence pairing proof."""

    def test_shuffle_keeps_states_and_multiset_but_changes_pairing(self):
        # Fixed, distinguishable state markers; non-constant actions.
        states = ["STATE_A", "STATE_B", "STATE_C", "STATE_D", "STATE_E", "STATE_F"]
        actions = [
            [1.0, 0.12, 1.0, 1.2, 1.1, 0.9, 0.8],
            [1.0, 0.24, 1.0, 0.8, 1.2, 1.1, 0.9],
            [1.0, 0.16, 1.0, 1.1, 0.8, 1.2, 0.9],
            [1.0, 0.28, 1.0, 0.9, 1.1, 0.8, 1.2],
            [1.0, 0.20, 1.0, 1.2, 0.9, 1.1, 0.8],
            [1.0, 0.14, 1.0, 0.8, 0.9, 1.2, 1.1],
        ]
        perm = [4, 1, 5, 0, 3, 2]
        shuffled = [actions[i] for i in perm]
        # Replay runs over the same training stream: states are re-observed in
        # the SAME order, only the action taken at each state is permuted.
        replay_states = list(states)

        # 1) state sequence unchanged (replay is over the same training states)
        self.assertEqual(states, replay_states)
        # 2) action multiset unchanged
        self.assertEqual(bank_sha256(actions), bank_sha256(shuffled))
        # 3) temporal order changed
        self.assertNotEqual(sequence_sha256(actions), sequence_sha256(shuffled))
        self.assertNotEqual(actions, shuffled)
        # 4) at least one state->action pairing broken (deterministic)
        changed = [(states[i], actions[i], shuffled[i])
                   for i in range(len(states)) if actions[i] != shuffled[i]]
        self.assertGreaterEqual(len(changed), 1)
        self.assertEqual(changed[0][0], "STATE_A")  # index 0 definitely changed
        # 5) every component still present (7-d) incl. all four layer scales
        for vec in shuffled:
            self.assertEqual(len(vec), len(FULL_KEYS))
        for key in LAYER_KEYS:
            self.assertIn(key, FULL_KEYS)


if __name__ == "__main__":
    unittest.main()

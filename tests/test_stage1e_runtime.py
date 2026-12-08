"""FSCCL-61 Stage 1E: runtime integration checks (no training, no GPU).

These tests instantiate the real policy registry and the real behaviour audit
on a real actions.jsonl produced through the FULL schema.  They are synthetic
in the sense that no network training is run, but they exercise production
code paths (build_policy61, DoseMatchedShufflePolicy61, behavior_audit).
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
    FULL_N, FULL_KEYS, LAYER_KEYS, SCALAR_KEYS, neutral_full_vec,
    bank_sha256, sequence_sha256, schema_fingerprint,
)
from approach.glia61.policies import build_policy61
from approach.glia61.controller import Glia61Controller
from behavior_audit import behavior_audit, read_action_log

KEYS3 = SCALAR_KEYS
ENV_PREFIX = "GLIA_FSCCL61_"


def _clear_env():
    for k in list(os.environ):
        if k.startswith(ENV_PREFIX):
            del os.environ[k]


def _make_log(path, vectors):
    with open(path, "w", encoding="utf-8") as f:
        for i, vec in enumerate(vectors, 1):
            f.write(json.dumps({
                "n": i, "task": 0,
                "action": {k: float(v) for k, v in zip(KEYS3, vec[:3])},
                "layer_scales": [float(v) for v in vec[3:]],
                "neutral": False, "schema": schema_fingerprint(),
            }, sort_keys=True) + "\n")


class RuntimeSchemaTest(unittest.TestCase):
    def setUp(self):
        _clear_env()

    def tearDown(self):
        _clear_env()

    def test_candidate_shuffle_requires_real_source(self):
        """M*-SHUF with no candidate action log must fail closed (no fallback)."""
        with self.assertRaises(ValueError) as ctx:
            build_policy61("R61-M12-SHUF", seed=0)
        msg = str(ctx.exception)
        self.assertIn("REQUIRES", msg)
        self.assertIn("synthetic fallback is forbidden", msg)

    def test_candidate_shuffle_replays_full_seven_components(self):
        """A real candidate log's 4 layer scales must survive into the bank."""
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "candidate.jsonl")
            vectors = [
                [1.0, 0.2, 1.0, 1.3, 1.1, 0.9, 0.7],
                [1.0, 0.1, 1.0, 0.7, 0.9, 1.1, 1.3],
                [1.0, 0.25, 1.0, 1.2, 0.8, 1.2, 0.8],
            ]
            _make_log(log, vectors)
            os.environ["GLIA_FSCCL61_SHUFFLE_SOURCE"] = log
            os.environ["GLIA_FSCCL61_SHUFFLE_REQUIRE_SOURCE"] = "1"
            policy = build_policy61("R61-M12-SHUF", seed=0)
            self.assertEqual(policy.bank.shape[1], FULL_N)
            # Bank hash equals the audited candidate dose bank exactly.
            audit = behavior_audit(log)
            self.assertEqual(policy.bank_sha256, audit["dose_bank_sha256"])
            # Every emitted action carries all 4 layer scales.
            emitted = [policy.act(None) for _ in range(6)]
            for a in emitted:
                self.assertIn("layer_scales", a)
                self.assertEqual(len(a["layer_scales"]), 4)
                self.assertEqual(len(a), 3 + 1)  # 3 scalars + layer_scales key

    def test_controller_replay_preserves_applied_multiset_exactly(self):
        """A real SHUF action must bypass the second dose/normalisation pass."""
        with tempfile.TemporaryDirectory() as d:
            source = os.path.join(d, "candidate.jsonl")
            run_dir = os.path.join(d, "shuffle_run")
            os.makedirs(run_dir, exist_ok=True)
            replay_log = os.path.join(run_dir, "actions.jsonl")
            vectors = [
                [1.00, 0.14, 1.00, 1.2, 1.1, 0.9, 0.8],
                [1.02, 0.18, 0.98, 0.8, 1.2, 1.1, 0.9],
                [0.99, 0.11, 1.01, 1.1, 0.8, 1.2, 0.9],
                [1.00, 0.10, 1.00, 1.0, 1.0, 1.0, 1.0],
                [1.00, 0.10, 1.00, 1.0 + 2e-13, 1.0 - 2e-13, 1.0, 1.0],
                [0.98, 0.22, 1.02, 0.9, 1.1, 0.8, 1.2],
            ]
            _make_log(source, vectors)
            mechanism = {
                "GLIA_FSCCL61_MECHANISM_ID": "M12",
                "GLIA_FSCCL61_LR": "0.02",
                "GLIA_FSCCL61_EPS": "0.35",
                "GLIA_FSCCL61_GRAD_EVERY": "4",
            }
            os.environ.update({
                "GLIA_FSCCL61_ARM": "R61-M12-SHUF",
                "GLIA_FSCCL61_MECHANISM_JSON": json.dumps(mechanism),
                "GLIA_FSCCL61_REPO": REPO,
                "GLIA_FSCCL61_RUNTIME_COMMIT": "cpu-shuffle-replay-test",
                "GLIA_FSCCL61_RUN_DIR": run_dir,
                "GLIA_FSCCL61_ACTION_LOG": replay_log,
                "GLIA_FSCCL61_SHUFFLE_SOURCE": source,
            })
            controller = Glia61Controller(
                arm="R61-M12-SHUF", seed=0, log_path="")
            for _ in vectors:
                controller.act(None, None)

            source_audit = behavior_audit(source)
            replay_audit = behavior_audit(replay_log)
            self.assertEqual(
                replay_audit["dose_bank_sha256"],
                source_audit["dose_bank_sha256"])
            self.assertNotEqual(
                replay_audit["dose_sequence_sha256"],
                source_audit["dose_sequence_sha256"])
            self.assertEqual(
                replay_audit["dose"]["intervention_fraction"],
                source_audit["dose"]["intervention_fraction"])
            self.assertAlmostEqual(
                replay_audit["dose"]["mean_step_l1"],
                source_audit["dose"]["mean_step_l1"], places=12)
            self.assertEqual(controller.dose.n, len(vectors))
            self.assertEqual(controller.dose.mean_dev.tolist(), [0.0, 0.0, 0.0])

    def test_layer_scales_only_action_counts_as_intervention(self):
        """A layer-scales-only deviation is a real intervention in the log."""
        from approach.glia61.action_schema import action_to_full_vec, is_neutral_full
        neutral = {"distill_mult": 1.0, "apg_blend": 0.10, "lr_mult": 1.0,
                   "layer_scales": [1.0, 1.0, 1.0, 1.0]}
        scaled = dict(neutral)
        scaled["layer_scales"] = [1.3, 1.1, 0.9, 0.7]
        self.assertTrue(is_neutral_full(action_to_full_vec(neutral)))
        self.assertFalse(is_neutral_full(action_to_full_vec(scaled)))

    def test_audit_log_full_schema_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "a.jsonl")
            vec = [1.0, 0.2, 1.0, 1.2, 1.1, 0.9, 0.8]
            _make_log(log, [vec] * 5)
            steps = read_action_log(log)
            self.assertEqual(len(steps[0]["vec"]), FULL_N)
            audit = behavior_audit(log)
            self.assertEqual(audit["schema"], "fsccl61_full_action_v1")
            self.assertEqual(len(audit["action_keys"]), FULL_N)
            self.assertIn("dose_sequence_sha256", audit)


# FSCCL-68-FIX1 lifecycle coverage.  Imported into this already-CI-listed
# module so the CPU workflow executes the new tests without a workflow edit.
import sys as _sys
if HERE not in _sys.path:
    _sys.path.insert(0, HERE)
from test_m07_lifecycle import (  # noqa: E402
    TestM07ControllerLifecycle, TestM07MainLifecycle,
)

if __name__ == "__main__":
    unittest.main()

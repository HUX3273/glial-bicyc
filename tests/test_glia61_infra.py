import json
import os
import tempfile
import unittest

import numpy as np

from approach.glia61.base import (BASE_ACTION, BASE_ACTION_VEC, action_delta,
                                  clip_action, is_neutral)
from approach.glia61.config import (FROZEN_H6_EFF, apply_policy61,
                                    config_hash, effective_config,
                                    parse_mechanism_config)
from approach.glia61.policies import build_policy61
from approach.glia61.controller import Glia61Controller
from approach.glia61.identity import IdentityError, validate_activation


class BaseActionTest(unittest.TestCase):
    def test_neutral(self):
        self.assertTrue(is_neutral(BASE_ACTION))
        self.assertAlmostEqual(float(np.linalg.norm(np.array(list(action_delta(BASE_ACTION).values())))), 0.0)

    def test_clip(self):
        a = clip_action({"distill_mult": 9.0, "apg_blend": -1.0, "lr_mult": 0.0})
        self.assertEqual(a["distill_mult"], 1.50)
        self.assertEqual(a["apg_blend"], 0.0)
        self.assertEqual(a["lr_mult"], 0.50)


class ConfigTest(unittest.TestCase):
    VALID = {
        "GLIA_FSCCL61_MECHANISM_ID": "M01",
        "GLIA_FSCCL61_LR": "0.02",
        "GLIA_FSCCL61_EPS": "0.35",
        "GLIA_FSCCL61_GRAD_EVERY": "4",
    }

    def test_rejects_h6_and_legacy_mechanism_keys(self):
        with self.assertRaises(ValueError):
            parse_mechanism_config('{"GLIA_APG_BLEND": "0.2"}')
        with self.assertRaises(ValueError):
            parse_mechanism_config('{"GLIA_FSCCL61_SOURCE_RULE": "R41"}')
        with self.assertRaises(ValueError):
            parse_mechanism_config('{"GLIA_FSCCL61_FOO": "1"}')

    def test_accepts_only_canonical_mechanism_config(self):
        cfg = parse_mechanism_config(json.dumps(self.VALID))
        self.assertEqual(cfg, self.VALID)

    def test_precedence_and_hash(self):
        cfg = effective_config(self.VALID)
        self.assertEqual(cfg["GLIA_APG_BLEND"], "0.10")
        self.assertEqual(cfg["GLIA_FSCCL61_MECHANISM_ID"], "M01")
        self.assertEqual(config_hash(cfg), config_hash(dict(cfg)))

    def test_apply_writes_effective(self):
        with tempfile.TemporaryDirectory() as d:
            old_arm = os.environ.get("GLIA_FSCCL61_ARM")
            os.environ["GLIA_FSCCL61_ARM"] = "R61-M01"
            os.environ["GLIA_FSCCL61_RUN_DIR"] = d
            os.environ["GLIA_FSCCL61_MECHANISM_JSON"] = json.dumps(self.VALID)
            try:
                cfg = apply_policy61()
                self.assertEqual(os.environ["GLIA_APG_BLEND"], "0.10")
                self.assertEqual(cfg["GLIA_FSCCL61_MECHANISM_ID"], "M01")
                for name in ("requested_config.json", "effective_config.json",
                             "config_hash.json"):
                    self.assertTrue(os.path.isfile(os.path.join(d, name)))
            finally:
                os.environ.pop("GLIA_FSCCL61_RUN_DIR", None)
                os.environ.pop("GLIA_FSCCL61_MECHANISM_JSON", None)
                if old_arm is None:
                    os.environ.pop("GLIA_FSCCL61_ARM", None)
                else:
                    os.environ["GLIA_FSCCL61_ARM"] = old_arm


class PolicyTest(unittest.TestCase):
    def test_fixed_and_zero_hook(self):
        p = build_policy61("R61-FIXED")
        self.assertEqual(p.act(np.zeros(32)), BASE_ACTION)
        z = build_policy61("R61-ZEROHOOK")
        self.assertEqual(z.act(np.zeros(32)), BASE_ACTION)
        self.assertEqual(z.last_hooks, ["zero_probe"])

    def test_all_twenty_pass_real_controller_identity_and_act_smoke(self):
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        original = {k: os.environ.get(k) for k in (
            "GLIA_FSCCL61_ARM", "GLIA_FSCCL61_RUN_DIR",
            "GLIA_FSCCL61_ACTION_LOG", "GLIA_FSCCL61_REPO",
            "GLIA_FSCCL61_RUNTIME_COMMIT", "GLIA_FSCCL61_MECHANISM_JSON",
            "GLIA_FSCCL61_CONFIG_HASH", "GLIA_FSCCL61_EFFECTIVE_CONFIG",
        )}
        try:
            with tempfile.TemporaryDirectory() as root:
                for i in range(1, 21):
                    arm = "R61-M%02d" % i
                    run_dir = os.path.join(root, arm)
                    os.makedirs(run_dir, exist_ok=True)
                    os.environ["GLIA_FSCCL61_ARM"] = arm
                    os.environ["GLIA_FSCCL61_RUN_DIR"] = run_dir
                    os.environ["GLIA_FSCCL61_ACTION_LOG"] = os.path.join(
                        run_dir, "actions.jsonl")
                    os.environ["GLIA_FSCCL61_REPO"] = repo_root
                    os.environ["GLIA_FSCCL61_RUNTIME_COMMIT"] = "cpu-smoke"
                    mechanism_cfg = {
                        "GLIA_FSCCL61_MECHANISM_ID": "M%02d" % i,
                        "GLIA_FSCCL61_LR": "0.02",
                        "GLIA_FSCCL61_EPS": "0.35",
                        "GLIA_FSCCL61_GRAD_EVERY": "4",
                    }
                    if i in (7, 20):
                        mechanism_cfg["GLIA_FSCCL61_STATE_CONDITIONED"] = "1"
                    os.environ["GLIA_FSCCL61_MECHANISM_JSON"] = json.dumps(
                        mechanism_cfg, sort_keys=True)
                    os.environ.pop("GLIA_FSCCL61_CONFIG_HASH", None)
                    os.environ.pop("GLIA_FSCCL61_EFFECTIVE_CONFIG", None)
                    controller = Glia61Controller(arm=arm, seed=2, log_path="")
                    action = controller.act(None, np.zeros((1, 1), dtype=np.float64))
                    self.assertEqual(controller.policy.mechanism_id, "M%02d" % i)
                    effective = controller.identity["effective_config"]
                    self.assertEqual(effective["GLIA_FSCCL61_MECHANISM_ID"], "M%02d" % i)
                    self.assertEqual(controller.identity["config_hash"],
                                     config_hash(effective))
                    self.assertEqual("GLIA_FSCCL61_STATE_CONDITIONED" in effective, i in (7, 20))
                    if i in (7, 20):
                        self.assertEqual(effective["GLIA_FSCCL61_STATE_CONDITIONED"], "1")
                    manifest = controller.identity["source_sha256"]
                    self.assertIn("src/approach/glia61/mechanism_base.py", manifest)
                    self.assertIn("src/approach/glia61/mechanism_advanced.py", manifest)
                    self.assertIn("src/approach/bicyc_lebt.py", manifest)
                    self.assertIn("fsccl61/pipeline/transition_audit.py", manifest)
                    self.assertIn(controller.policy.__class__.__module__, (
                        "approach.glia61.mechanisms",
                        "approach.glia61.mechanism_advanced",
                    ))
                    self.assertTrue(os.path.isfile(os.environ["GLIA_FSCCL61_ACTION_LOG"]))
                    self.assertTrue(np.isfinite([
                        action["distill_mult"], action["apg_blend"],
                        action["lr_mult"]]).all())
        finally:
            for key, value in original.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_controller_identity_rejects_stale_config_attestations(self):
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        keys = (
            "GLIA_FSCCL61_ARM", "GLIA_FSCCL61_RUN_DIR",
            "GLIA_FSCCL61_ACTION_LOG", "GLIA_FSCCL61_REPO",
            "GLIA_FSCCL61_RUNTIME_COMMIT", "GLIA_FSCCL61_MECHANISM_JSON",
            "GLIA_FSCCL61_CONFIG_HASH", "GLIA_FSCCL61_EFFECTIVE_CONFIG",
        )
        original = {key: os.environ.get(key) for key in keys}
        try:
            with tempfile.TemporaryDirectory() as run_dir:
                os.environ["GLIA_FSCCL61_ARM"] = "R61-M20"
                os.environ["GLIA_FSCCL61_RUN_DIR"] = run_dir
                os.environ["GLIA_FSCCL61_ACTION_LOG"] = os.path.join(
                    run_dir, "actions.jsonl")
                os.environ["GLIA_FSCCL61_REPO"] = repo_root
                os.environ["GLIA_FSCCL61_RUNTIME_COMMIT"] = "cpu-smoke"
                mechanism = {
                    "GLIA_FSCCL61_MECHANISM_ID": "M20",
                    "GLIA_FSCCL61_LR": "0.02",
                    "GLIA_FSCCL61_EPS": "0.35",
                    "GLIA_FSCCL61_GRAD_EVERY": "4",
                    "GLIA_FSCCL61_STATE_CONDITIONED": "1",
                }
                os.environ["GLIA_FSCCL61_MECHANISM_JSON"] = json.dumps(
                    mechanism, sort_keys=True)
                complete = effective_config(mechanism)
                os.environ["GLIA_FSCCL61_CONFIG_HASH"] = "stale-hash"
                os.environ.pop("GLIA_FSCCL61_EFFECTIVE_CONFIG", None)
                with self.assertRaisesRegex(IdentityError, "CONFIG_HASH"):
                    Glia61Controller(arm="R61-M20", seed=0, log_path="")

                os.environ["GLIA_FSCCL61_CONFIG_HASH"] = config_hash(complete)
                os.environ["GLIA_FSCCL61_EFFECTIVE_CONFIG"] = json.dumps(
                    dict(complete, GLIA_FSCCL61_STATE_CONDITIONED="0"),
                    sort_keys=True)
                with self.assertRaisesRegex(IdentityError, "EFFECTIVE_CONFIG"):
                    Glia61Controller(arm="R61-M20", seed=0, log_path="")
        finally:
            for key, value in original.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

    def test_hook_active_neutral_candidate_is_valid_negative_result(self):
        snapshot = {
            "act_count": 10, "observe_count": 10, "intervention_count": 0,
            "mechanism_hook_counts": {"functional_state_prediction": 10},
        }
        validate_activation(snapshot, require_intervention=True)
        snapshot["mechanism_hook_counts"] = {}
        with self.assertRaises(IdentityError):
            validate_activation(snapshot, require_intervention=True)

    def test_mxx_builds_independent_authoritative_learners(self):
        for mid in ("R61-M01", "R61-M12", "R61-M20"):
            policy = build_policy61(mid)
            self.assertEqual(policy.mechanism_id, mid[4:])
            self.assertNotEqual(policy.__class__.__module__,
                                "approach.glia61.policies")
        with self.assertRaises(KeyError):
            build_policy61("R61-M99")
        with self.assertRaises(KeyError):
            build_policy61("R61-M99-SHUF")


if __name__ == "__main__":
    unittest.main()


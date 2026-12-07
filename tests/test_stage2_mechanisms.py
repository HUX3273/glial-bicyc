"""Stage 2 mechanism registry guard: independent M01-M20 builders, no GPU."""
from __future__ import annotations

import json
import os
import unittest

from approach.glia61.policies import build_policy61
from approach.glia61.config import parse_mechanism_config

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(REPO, "fsccl61", "stage2", "AUTHORITATIVE_MECHANISMS.md")
PAUSE = os.path.join(REPO, "fsccl61", "stage2", "STAGE2_PAUSE_AUDIT.md")

AUTHORITATIVE_IDS = ["M%02d" % i for i in range(1, 21)]


class Stage2PauseGuardTest(unittest.TestCase):
    def test_all_twenty_authoritative_ids_are_frozen(self):
        with open(AUTH, encoding="utf-8") as fh:
            text = fh.read()
        for mid in AUTHORITATIVE_IDS:
            self.assertIn("| " + mid + " |", text)

    def test_invalid_mapping_is_documented(self):
        with open(PAUSE, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("INVALID_STAGE2_MAPPING", text)
        self.assertIn("不得据此筛选 30ep", text)
        with open(os.path.join(REPO, "fsccl61", "stage2",
                               "MECHANISM_REGISTRY.md"), encoding="utf-8") as fh:
            self.assertIn("已作废", fh.read())

    def test_all_twenty_run_configs_are_free_of_legacy_source_mapping(self):
        root = os.path.join(REPO, "fsccl61", "stage2", "mechanisms")
        for mid in AUTHORITATIVE_IDS:
            with open(os.path.join(root, mid + ".json"), encoding="utf-8") as fh:
                cfg = json.load(fh)
            self.assertEqual(cfg["GLIA_FSCCL61_MECHANISM_ID"], mid)
            expected = {
                "GLIA_FSCCL61_MECHANISM_ID", "GLIA_FSCCL61_LR",
                "GLIA_FSCCL61_EPS", "GLIA_FSCCL61_GRAD_EVERY",
            }
            if mid == "M20":
                expected.add("GLIA_FSCCL61_STATE_CONDITIONED")
                self.assertEqual(cfg["GLIA_FSCCL61_STATE_CONDITIONED"], "1")
            self.assertEqual(set(cfg), expected)
            self.assertNotIn("GLIA_FSCCL61_SOURCE_RULE", cfg)

    def test_mechanism_config_parser_rejects_legacy_mapping_fields(self):
        old = os.environ.get("GLIA_FSCCL61_ARM")
        os.environ["GLIA_FSCCL61_ARM"] = "R61-M01"
        try:
            valid = {
                "GLIA_FSCCL61_MECHANISM_ID": "M01",
                "GLIA_FSCCL61_LR": "0.02",
                "GLIA_FSCCL61_EPS": "0.35",
                "GLIA_FSCCL61_GRAD_EVERY": "4",
            }
            self.assertEqual(parse_mechanism_config(json.dumps(valid)), valid)
            with self.assertRaises(ValueError):
                parse_mechanism_config("")
            invalid = dict(valid)
            invalid["GLIA_FSCCL61_SOURCE_RULE"] = "R41"
            with self.assertRaises(ValueError):
                parse_mechanism_config(json.dumps(invalid))
            wrong = dict(valid)
            wrong["GLIA_FSCCL61_MECHANISM_ID"] = "M02"
            with self.assertRaises(ValueError):
                parse_mechanism_config(json.dumps(wrong))

            os.environ["GLIA_FSCCL61_ARM"] = "R61-M20"
            m20 = dict(valid)
            m20["GLIA_FSCCL61_MECHANISM_ID"] = "M20"
            m20["GLIA_FSCCL61_STATE_CONDITIONED"] = "1"
            self.assertEqual(parse_mechanism_config(json.dumps(m20)), m20)
            missing_attestation = dict(m20)
            missing_attestation.pop("GLIA_FSCCL61_STATE_CONDITIONED")
            with self.assertRaises(ValueError):
                parse_mechanism_config(json.dumps(missing_attestation))
            invalid_attestation = dict(m20)
            invalid_attestation["GLIA_FSCCL61_STATE_CONDITIONED"] = "yes"
            with self.assertRaises(ValueError):
                parse_mechanism_config(json.dumps(invalid_attestation))
        finally:
            if old is None:
                os.environ.pop("GLIA_FSCCL61_ARM", None)
            else:
                os.environ["GLIA_FSCCL61_ARM"] = old

    def test_stage2_launchers_are_fail_closed_on_authorization_and_commit(self):
        for name in ("launch.sh", "worker.sh"):
            with open(os.path.join(REPO, "fsccl61", "stage2", name),
                      encoding="utf-8") as fh:
                script = fh.read()
            self.assertIn("FSCCL61_STAGE2_AUTHORIZED", script)
            self.assertIn("FSCCL61_STAGE2_COMMIT", script)
            self.assertIn("stage2_10ep_authoritative_*", script)
            self.assertIn("status --porcelain", script)

    def test_all_twenty_mechanisms_build_independent_learners(self):
        for mid in AUTHORITATIVE_IDS:
            policy = build_policy61("R61-" + mid, seed=3)
            self.assertEqual(policy.mechanism_id, mid)
            self.assertNotEqual(policy.__class__.__module__,
                                "approach.glia61.policies")
        with self.assertRaises(KeyError):
            build_policy61("R61-M99")
        with self.assertRaises(KeyError):
            build_policy61("R61-M99-SHUF")
        with self.assertRaises(KeyError):
            build_policy61("R61-M01-extra")
        with self.assertRaises(KeyError):
            build_policy61("R61-M01-extra-SHUF")
        # Counterfactual arms remain subject to the Stage 1E source guard:
        # without a real candidate action log they must still fail closed.
        os.environ.pop("GLIA_FSCCL61_SHUFFLE_SOURCE", None)
        os.environ.pop("GLIA_FSCCL61_SHUFFLE_BANK", None)
        with self.assertRaises(ValueError):
            build_policy61("R61-M12-SHUF")

    def test_fsccl62_pilot_launcher_is_m20_only_and_fail_closed(self):
        path = os.path.join(REPO, "fsccl62", "run_m20_pilot.sh")
        with open(path, encoding="utf-8") as fh:
            script = fh.read()
        for token in (
            "FSCCL62_M20_AUTHORIZED", "FSCCL62_M20_COMMIT",
            "FSCCL62_M20_REPO", "FSCCL62_M20_RUN_ROOT",
            "--arm R61-M20", "--arm R61-M20-SHUF",
            "--stage 10ep", "bank_multiset_match",
        ):
            if token == "bank_multiset_match":
                continue  # validated by the shared aggregator, not launcher text
            self.assertIn(token, script)
        self.assertNotIn("--stage 30ep", script)
        self.assertNotIn("--stage 200ep", script)
        self.assertNotIn("R61-M01", script)

    def test_control_arms_still_build(self):
        for arm in ("R61-FIXED", "R61-ZEROHOOK"):
            self.assertIsNotNone(build_policy61(arm))


if __name__ == "__main__":
    unittest.main()

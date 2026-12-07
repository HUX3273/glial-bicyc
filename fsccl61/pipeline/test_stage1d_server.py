"""FSCCL-61 Stage 1D tests: aggregation, behaviour audit, promotion gates.

No training, no GPU: every candidate / control here is a synthetic immutable
run directory or an in-memory summary.  Nothing in this file is reported as a
real experimental result.
"""
import hashlib
import json
import os
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
API = os.path.dirname(HERE)
REPO_SRC = os.path.abspath(os.path.join(HERE, "..", "..", "src"))
for _p in (API, REPO_SRC):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from behavior_audit import (BASE_ACTION, bank_sha256, behavior_audit,
                            read_action_log)
from aggregate61 import DOSE_FRAC_TOL, DOSE_L1_TOL, aggregate_stage
from selector61 import check_10ep, check_200ep, check_30ep, SCHEMA_FINGERPRINT
from approach.glia61.action_schema import (
    SCALAR_KEYS, LAYER_BASE, FULL_N, schema_fingerprint,
    action_to_full_vec, neutral_full_vec,
)

KEYS = SCALAR_KEYS
PROTOCOL = "dose_matched_state_replay_v1"


def write_json(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
        f.write("\n")


def write_action_log(path, vectors):
    """Write a FULL-schema actions.jsonl.

    ``vectors`` may be 3-tuples (scalars only -> explicit neutral layer_scales)
    or 7-tuples (three scalars + four layer scales).  The layer dimension is
    NEVER silently omitted.
    """
    with open(path, "w", encoding="utf-8") as f:
        for i, vec in enumerate(vectors, 1):
            if len(vec) == 3:
                full = list(vec) + list(LAYER_BASE)
            elif len(vec) == FULL_N:
                full = [float(v) for v in vec]
            else:
                raise ValueError("vector must be 3 or 7 components")
            action = {k: float(v) for k, v in zip(SCALAR_KEYS, full[:3])}
            layers = [float(v) for v in full[3:]]
            neutral = all(abs(full[k] - b) <= 1e-12
                          for k, b in enumerate(neutral_full_vec()))
            f.write(json.dumps({
                "n": i, "task": 0, "action": action,
                "layer_scales": layers, "neutral": neutral,
                "schema": schema_fingerprint(),
            }, sort_keys=True) + "\n")


def make_run(root, arm, seed, stage, a_last, a_inc, forget, final,
             config_hash="cfg1", commit="c" * 40, manifest="m" * 64,
             mech="e" * 64, values=None, shuffle=None, failed=False,
             status="COMPLETED", task_end=None):
    run_id = f"{arm}_s{seed}_{config_hash[:6]}"
    run_dir = os.path.join(root, run_id)
    os.makedirs(run_dir, exist_ok=True)
    log = os.path.join(run_dir, "actions.jsonl")
    write_action_log(log, values or [[1.0, 0.2, 1.0]] * 20)
    audit = behavior_audit(log)
    audit_path = os.path.join(run_dir, "behavior_audit.json")
    write_json(audit_path, audit)
    with open(audit_path, "rb") as f:
        audit_sha = hashlib.sha256(f.read()).hexdigest()
    ident = {
        "requested_arm": arm, "instantiated_arm": arm,
        "controller_class": "Glia61Controller",
        "policy_class": "Synthetic", "run_dir": run_dir,
        "runtime_commit": commit, "config_hash": config_hash,
        "act_count": 20, "observe_count": 20, "intervention_count": 20,
        "mechanism_hook_counts": {"synthetic": 20},
    }
    write_json(os.path.join(run_dir, "runtime_identity.json"), ident)
    summary = {
        "arm": arm, "stage": stage, "seed": int(seed),
        "seeds": {str(seed): {"final": list(final),
                              "task_end": list(task_end or final),
                              "diag": list(task_end or final),
                              "acc_tag_sha256": "a" * 64}},
        "A_last": a_last, "A_inc": a_inc, "Forget": forget,
        "mean_final": list(final),
        "config_hash": config_hash,
        "runtime_identity": os.path.join(run_dir, "runtime_identity.json"),
        "runtime_identity_ok": True, "identity_reason": "ok",
        "behavior_audit": {k: audit[k] for k in
                           ("method", "schema", "schema_fingerprint",
                            "action_keys", "n_steps", "mean_abs_delta",
                            "candidate_action_log", "candidate_action_log_sha256",
                            "dose_bank_sha256", "dose_sequence_sha256",
                            "reference_provenance", "per_step_sha256", "dose")},
        "behavior_audit_sha256": audit_sha,
        "fixed_base_behavior_delta": audit["mean_abs_delta"],
        "state_conditioned": True,
    }
    write_json(os.path.join(run_dir, "summary.json"), summary)
    # Stage 1E: a shuffle control must declare the source's full-schema dose
    # bank AND sequence hash.  Fill them from this run's audit so every paired
    # control test carries verifiable provenance.
    shuffle_rec = dict(shuffle or {})
    if shuffle_rec:
        shuffle_rec.setdefault("dose_bank_sha256", audit["dose_bank_sha256"])
        shuffle_rec.setdefault("dose_sequence_sha256", audit["dose_sequence_sha256"])
        shuffle_rec.setdefault("schema_fingerprint", schema_fingerprint())
    record = {
        "status": status, "run_id": run_id, "arm": arm, "seed": int(seed),
        "commit": commit, "config_hash": config_hash, "stage": stage,
        "summary": os.path.join(run_dir, "summary.json"),
        "runtime_identity": os.path.join(run_dir, "runtime_identity.json"),
        "source_manifest_sha256": manifest,
        "mechanism_config_sha256": mech,
        "behavior_audit": os.path.join(run_dir, "behavior_audit.json"),
        "behavior_audit_sha256": audit_sha,
        "action_log": log, "action_log_sha256": audit["candidate_action_log_sha256"],
        "dose_bank_sha256": audit["dose_bank_sha256"],
        "dose_sequence_sha256": audit["dose_sequence_sha256"],
        "schema_fingerprint": schema_fingerprint(),
        "shuffle": shuffle_rec,
    }
    write_json(os.path.join(run_dir, "run_record.json"), record)
    if failed:
        write_json(os.path.join(run_dir, "failure.json"),
                   {"status": "FAILED", "error": "synthetic"})
    return run_dir, run_id, audit, record


def base_files(root):
    base = {
        "A_last": 34.5, "A_inc": 43.25, "Forget": 8.74, "config_hash": "cfg1",
        "mean_final": [30.0] * 10,
        "seeds": {s: {"final": [30.0] * 10, "task_end": [50.0] * 10}
                  for s in ("0", "1", "2")},
    }
    path = os.path.join(root, "baseline.json")
    write_json(path, base)
    return path


class BehaviorAuditTest(unittest.TestCase):
    def test_neutral_log_has_zero_delta(self):
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "a.jsonl")
            write_action_log(log, [[1.0, 0.10, 1.0]] * 12)
            audit = behavior_audit(log)
            self.assertEqual(audit["mean_abs_delta"], 0.0)
            self.assertEqual(audit["n_changed"], 0)
            self.assertEqual(audit["reference_provenance"], "BASE_ACTION_CONSTANT")
            self.assertEqual(len(audit["per_step"]), 12)

    def test_deviation_is_not_variance(self):
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "a.jsonl")
            write_action_log(log, [[1.05, 0.20, 0.95]] * 10)
            audit = behavior_audit(log)
            self.assertAlmostEqual(audit["mean_abs_delta"], 0.05 + 0.10 + 0.05)
            self.assertEqual(audit["n_changed"], 10)
            self.assertEqual(audit["dose"]["intervention_count"], 10)
            self.assertEqual(audit["schema"], "fsccl61_full_action_v1")
            self.assertEqual(len(audit["action_keys"]), FULL_N)

    def test_layer_scales_only_is_real_behavior_change(self):
        """Stage 1E: changing only layer_scales must register as behaviour."""
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "ls.jsonl")
            # 3 scalars neutral; only the 4 layer scales deviate.
            write_action_log(log, [[1.0, 0.10, 1.0, 1.3, 1.1, 0.9, 0.7]] * 8)
            audit = behavior_audit(log)
            # |1.3-1|+|1.1-1|+|0.9-1|+|0.7-1| = 0.3+0.1+0.1+0.3 = 0.8
            self.assertAlmostEqual(audit["mean_abs_delta"], 0.8)
            self.assertEqual(audit["dose"]["intervention_count"], 8)
            self.assertAlmostEqual(
                audit["mean_abs_component"]["layer_scale_0"], 0.3)
            self.assertAlmostEqual(
                audit["mean_abs_component"]["distill_mult"], 0.0)

    def test_non_neutral_reference_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            cand = os.path.join(d, "c.jsonl")
            ref = os.path.join(d, "r.jsonl")
            write_action_log(cand, [[1.0, 0.2, 1.0]] * 6)
            write_action_log(ref, [[1.0, 0.2, 1.0]] * 6)
            with self.assertRaises(ValueError):
                behavior_audit(cand, ref)
            write_action_log(ref, [[1.0, 0.10, 1.0]] * 6)
            audit = behavior_audit(cand, ref)
            self.assertEqual(audit["reference_provenance"], "FIXED_BASE_ACTION_LOG")

    def test_bank_hash_is_order_independent(self):
        la = [1.0, 1.0, 1.0, 1.0]
        a = [[1.0, 0.2, 1.0] + la, [1.0, 0.1, 1.0] + la]
        b = [[1.0, 0.1, 1.0] + la, [1.0, 0.2, 1.0] + la]
        self.assertEqual(bank_sha256(a), bank_sha256(b))
        from approach.glia61.policies import action_bank_sha256
        self.assertEqual(bank_sha256(a), action_bank_sha256(a))

    def test_layer_scales_change_bank_hash(self):
        """Stage 1E: dropping layer_scales from the bank changes its hash."""
        la = [1.0, 1.0, 1.0, 1.0]
        ld = [1.3, 1.1, 0.9, 0.7]
        a = [[1.0, 0.2, 1.0] + la]
        b = [[1.0, 0.2, 1.0] + ld]
        self.assertNotEqual(bank_sha256(a), bank_sha256(b))

    def test_sequence_hash_detects_reordering(self):
        """Stage 1E: same multiset, different order -> different sequence hash."""
        from approach.glia61.action_schema import sequence_sha256
        la = [1.0, 1.0, 1.0, 1.0]
        a = [[1.0, 0.2, 1.0] + la, [1.0, 0.1, 1.0] + la]
        b = [a[1], a[0]]
        self.assertEqual(bank_sha256(a), bank_sha256(b))
        self.assertNotEqual(sequence_sha256(a), sequence_sha256(b))


def cand_row(stage="10ep", arm="R61-M01", a_last=40.0, a_inc=50.0,
             forget=5.0, final=None, counterfactual=True):
    seeds = ("0", "1") if stage == "10ep" else ("0", "1", "2")
    final = final or [40.0] * 10
    out = {"arm": arm, "stage": stage, "A_last": a_last, "A_inc": a_inc,
           "Forget": forget, "mean_final": list(final),
           "seeds": {s: {"final": list(final), "task_end": [60.0] * 10}
                     for s in seeds},
           "runtime_identity_ok": True, "mechanism_active": True,
           "state_conditioned": True, "functional_prediction_valid": True,
           "fixed_base_behavior_delta": 0.05}
    if counterfactual:
        out["state_shuffled"] = {
            "protocol": PROTOCOL, "control_arm": arm + "-SHUF",
            "seeds": {s: {"paired_run_record_verified": True,
                          "identity_matches_candidate": True,
                          "dose_check": {"dose_valid": True,
                                         "sequence_changed": True,
                                         "schema_fingerprint": SCHEMA_FINGERPRINT},
                          "candidate_metrics": {"A_last": a_last, "A_inc": a_inc,
                                                "Forget": forget},
                          "control_metrics": {"A_last": a_last - 1.0,
                                              "A_inc": a_inc, "Forget": forget}}
                      for s in seeds},
        }
    return out


BASE = {"A_last": 34.5, "A_inc": 43.25, "Forget": 8.74,
        "mean_final": [30.0] * 10,
        "seeds": {s: {"final": [30.0] * 10, "task_end": [50.0] * 10}
                  for s in ("0", "1", "2")}}


class PromotionGateTest(unittest.TestCase):
    def test_10ep_two_seed_positive(self):
        ok, why = check_10ep(cand_row("10ep"), BASE)
        self.assertTrue(ok, why)

    def test_10ep_missing_counterfactual(self):
        ok, why = check_10ep(cand_row("10ep", counterfactual=False), BASE)
        self.assertFalse(ok)
        self.assertEqual(why["checks"]["state_shuffled"]["error"],
                         "missing_state_shuffled")

    def test_10ep_counterfactual_not_beaten(self):
        c = cand_row("10ep")
        for s in ("0", "1"):
            c["state_shuffled"]["seeds"][s]["control_metrics"]["A_last"] = 41.0
        ok, why = check_10ep(c, BASE)
        self.assertFalse(ok)
        self.assertEqual(
            why["checks"]["state_shuffled"]["per_seed"]["0"],
            "A_last_not_above_counterfactual")

    def test_10ep_dose_invalid(self):
        c = cand_row("10ep")
        c["state_shuffled"]["seeds"]["1"]["dose_check"]["dose_valid"] = False
        ok, why = check_10ep(c, BASE)
        self.assertFalse(ok)
        self.assertEqual(why["checks"]["state_shuffled"]["per_seed"]["1"],
                         "dose_invalid")

    def test_10ep_missing_authenticity_fields_rejected(self):
        """Stage 1F: selector rejects missing sequence_changed/schema fields."""
        c = cand_row("10ep")
        del c["state_shuffled"]["seeds"]["0"]["dose_check"]["sequence_changed"]
        ok, why = check_10ep(c, BASE)
        self.assertFalse(ok)
        self.assertEqual(
            why["checks"]["state_shuffled"]["per_seed"]["0"],
            "sequence_unchanged")

        c = cand_row("10ep")
        del c["state_shuffled"]["seeds"]["0"]["dose_check"]["schema_fingerprint"]
        ok, why = check_10ep(c, BASE)
        self.assertFalse(ok)
        self.assertEqual(
            why["checks"]["state_shuffled"]["per_seed"]["0"],
            "schema_mismatch")

    def test_10ep_wrong_field_types_and_fingerprint_rejected(self):
        """Stage 1F: wrong type / wrong fingerprint must be rejected."""
        c = cand_row("10ep")
        c["state_shuffled"]["seeds"]["0"]["dose_check"]["sequence_changed"] = 1
        ok, why = check_10ep(c, BASE)
        self.assertFalse(ok)
        self.assertEqual(
            why["checks"]["state_shuffled"]["per_seed"]["0"],
            "sequence_unchanged")

        c = cand_row("10ep")
        c["state_shuffled"]["seeds"]["0"]["dose_check"]["schema_fingerprint"] = "0" * 64
        ok, why = check_10ep(c, BASE)
        self.assertFalse(ok)
        self.assertEqual(
            why["checks"]["state_shuffled"]["per_seed"]["0"],
            "schema_mismatch")

    def test_30ep_three_seed_positive(self):
        c = cand_row("30ep")
        c["mean_final"][2] = 40.3
        for s in ("0", "1", "2"):
            c["seeds"][s]["final"][2] = 40.3
            c["seeds"][s]["task_end"][2] = 60.3
        ok, why = check_30ep(c, BASE)
        self.assertTrue(ok, why)

    def test_200ep_positive(self):
        official = {"A_last": 30.0, "A_inc": 30.0, "Forget": 0.0,
                    "mean_final": [30.0] * 10,
                    "seeds": {s: {"final": [30.0] * 10} for s in ("0", "1", "2")}}
        ok, why = check_200ep(cand_row("30ep"), official)
        self.assertTrue(ok, why)

    def test_fixed_base_zero_rejected(self):
        c = cand_row("10ep")
        c["fixed_base_behavior_delta"] = 0.0
        ok, why = check_10ep(c, BASE)
        self.assertFalse(ok)
        self.assertEqual(why["checks"]["fixed_base_behavior"], "no_difference")


class AggregationTest(unittest.TestCase):
    def test_complete_two_seed_aggregates_but_control_required(self):
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            for seed in ("0", "1"):
                make_run(d, "R61-M01", seed, "10ep", 40.0, 50.0, 5.0,
                         [40.0] * 10)
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["status"], "COMPLETE", out["reason"])
            self.assertTrue(out["eligible"])
            self.assertEqual(out["candidate"]["n_seeds"], 2)
            # A complete seed set alone is not a promotion: the paired
            # state-shuffled counterfactual is still missing.
            self.assertEqual(out["selector"]["keep"], [])
            self.assertFalse(out["selector"]["fallback_used"])
            self.assertEqual(
                out["selector"]["reasons"]["R61-M01"]["checks"]["state_shuffled"]
                ["per_seed"]["0"], "missing_seed")

    def test_missing_seed_is_not_eligible(self):
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            make_run(d, "R61-M01", "0", "10ep", 40.0, 50.0, 5.0, [40.0] * 10)
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["status"], "INCOMPLETE")
            self.assertFalse(out["eligible"])
            self.assertEqual(out["missing_seeds"], ["1"])
            self.assertIsNone(out["selector"])

    def test_duplicate_seed_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            make_run(d, "R61-M01", "0", "10ep", 40.0, 50.0, 5.0, [40.0] * 10)
            make_run(d, "R61-M01", "0", "10ep", 40.0, 50.0, 5.0, [40.0] * 10,
                     config_hash="cfg2")
            make_run(d, "R61-M01", "1", "10ep", 40.0, 50.0, 5.0, [40.0] * 10)
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["status"], "REJECTED")
            self.assertIn("0", out["duplicate_seeds"])

    def test_config_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            make_run(d, "R61-M01", "0", "10ep", 40.0, 50.0, 5.0, [40.0] * 10)
            make_run(d, "R61-M01", "1", "10ep", 40.0, 50.0, 5.0, [40.0] * 10,
                     config_hash="cfg9")
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["status"], "REJECTED")
            self.assertIn("cross_seed_config_hash_mismatch", out["reason"])

    def test_failed_run_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            make_run(d, "R61-M01", "0", "10ep", 40.0, 50.0, 5.0, [40.0] * 10)
            make_run(d, "R61-M01", "1", "10ep", 40.0, 50.0, 5.0, [40.0] * 10,
                     failed=True)
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["status"], "REJECTED")
            self.assertEqual(out["failed_seeds"], {"1": "failed_run"})

    def test_manifest_mismatch_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            make_run(d, "R61-M01", "0", "10ep", 40.0, 50.0, 5.0, [40.0] * 10)
            make_run(d, "R61-M01", "1", "10ep", 40.0, 50.0, 5.0, [40.0] * 10,
                     manifest="x" * 64)
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["status"], "REJECTED")
            self.assertIn("cross_seed_source_manifest_sha256_mismatch", out["reason"])

    def test_no_control_blocks_promotion(self):
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            for seed in ("0", "1"):
                make_run(d, "R61-M01", seed, "10ep", 40.0, 50.0, 5.0, [40.0] * 10)
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["status"], "COMPLETE")
            self.assertEqual(out["selector"]["keep"], [])
            why = out["selector"]["reasons"]["R61-M01"]
            self.assertEqual(why["checks"]["state_shuffled"]["per_seed"]["0"],
                             "missing_seed")
            self.assertEqual(out["candidate"]["state_shuffled"]["missing_seeds"],
                             ["0", "1"])

    def test_paired_control_enables_promotion(self):
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            cand_dirs = {}
            cand_audits = {}
            # Stage 1E: non-constant actions + real permutation.  A constant
            # sequence reversed is an identity permutation and is NOT a valid
            # state-shuffled counterfactual.
            vals = [[1.0, 0.12 + 0.008 * (i % 12), 1.0] for i in range(20)]
            for seed in ("0", "1"):
                run_dir, run_id, audit, _ = make_run(
                    d, "R61-M01", seed, "10ep", 40.0, 50.0, 5.0, [40.0] * 10,
                    values=vals)
                cand_dirs[seed] = run_dir
                cand_audits[seed] = (run_id, audit, vals)
            for seed in ("0", "1"):
                src_id, src_audit, vals = cand_audits[seed]
                shuffled = [vals[i] for i in np.random.RandomState(7).permutation(len(vals))]
                make_run(d, "R61-M01-SHUF", seed, "10ep", 39.0, 50.0, 5.0,
                         [39.0] * 10, values=shuffled,
                         shuffle={"source_run_id": src_id,
                                  "source_action_log_sha256":
                                      src_audit["candidate_action_log_sha256"],
                                  "dose_bank_sha256": src_audit["dose_bank_sha256"],
                                  "dose_sequence_sha256":
                                      src_audit["dose_sequence_sha256"],
                                  "n_bank_steps": src_audit["n_steps"]})
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["status"], "COMPLETE", out["reason"])
            self.assertEqual(out["selector"]["keep"], ["R61-M01"], out["selector"])
            self.assertTrue(out["candidate"]["state_shuffled"]["complete"])
            for seed in ("0", "1"):
                rec = out["candidate"]["state_shuffled"]["seeds"][seed]
                self.assertTrue(rec["dose_check"]["dose_valid"])
                self.assertLessEqual(rec["dose_check"]["intervention_fraction_gap"],
                                     DOSE_FRAC_TOL)
                self.assertLessEqual(rec["dose_check"]["mean_step_l1_gap"],
                                     DOSE_L1_TOL)

    def test_unpaired_control_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            base = base_files(d)
            for seed in ("0", "1"):
                make_run(d, "R61-M01", seed, "10ep", 40.0, 50.0, 5.0, [40.0] * 10,
                         values=[[1.0, 0.20, 1.0]] * 20)
            # control exists but declares a different source run
            make_run(d, "R61-M01-SHUF", "0", "10ep", 39.0, 50.0, 5.0, [39.0] * 10,
                     values=[[1.0, 0.20, 1.0]] * 20,
                     shuffle={"source_run_id": "not-the-candidate",
                              "source_action_log_sha256": "0" * 64,
                              "dose_bank_sha256": "0" * 64, "n_bank_steps": 20})
            out = aggregate_stage("10ep", "R61-M01", d, base)
            self.assertEqual(out["candidate"]["state_shuffled"]["missing_seeds"],
                             ["0", "1"])
            self.assertEqual(out["selector"]["keep"], [])


if __name__ == "__main__":
    unittest.main()

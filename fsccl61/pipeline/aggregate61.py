"""FSCCL-61 Stage 1D: stage-level cross-seed aggregation.

A single-seed run may never decide its own promotion.  This module collects the
complete seed set for one stage/arm, proves that all seeds share one immutable
identity, builds the dose-matched State-shuffled counterfactual block, and only
then hands the aggregated candidate to the strict selector.

Status semantics
----------------
COMPLETE   the full seed set exists and is internally consistent; the selector
           has been invoked and its verdict is attached.
INCOMPLETE fewer seeds exist than the stage requires and nothing is corrupt.
           The candidate is NOT promoted and NOT marked as failed.
REJECTED   duplicate seed, failed run, conflicting identity, missing or corrupt
           evidence.  Fail-closed: the candidate cannot be promoted.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from datetime import datetime, timezone

from approach.glia61.action_schema import (
    FULL_KEYS, schema_fingerprint, bank_sha256, sequence_sha256,
)
from approach.glia61.m07_contract import M07_POLICY
from selector61 import check_200ep, select_10ep, select_30ep
from transition_audit import audit_transition_log

STAGE_SEEDS = {"10ep": ("0", "1"), "30ep": ("0", "1", "2"), "200ep": ("0", "1", "2")}
SHUFFLE_SUFFIX = "-SHUF"
PROTOCOL = "dose_matched_state_replay_v1"
DOSE_FRAC_TOL = 0.02
DOSE_L1_TOL = 0.02
METRIC_KEYS = ("A_last", "A_inc", "Forget")


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _finite(x) -> bool:
    try:
        return math.isfinite(float(x))
    except Exception:
        return False


def _sha_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _sha_obj(obj) -> str:
    payload = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def _mean(values) -> float:
    return float(sum(values) / len(values))


def iter_run_dirs(root: str):
    """Yield every directory that carries a run_record.json."""
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        if "run_record.json" in filenames:
            yield dirpath


def _collect(stage: str, root: str):
    entries = []
    for run_dir in iter_run_dirs(root):
        record_path = os.path.join(run_dir, "run_record.json")
        try:
            record = _read(record_path)
        except Exception:
            continue
        if str(record.get("stage", "")) != stage:
            continue
        entries.append({
            "run_dir": run_dir,
            "run_id": str(record.get("run_id") or os.path.basename(run_dir)),
            "record": record,
            "record_sha256": _sha_file(record_path),
            "failed": os.path.isfile(os.path.join(run_dir, "failure.json")),
        })
    entries.sort(key=lambda e: (str(e["record"].get("arm")), str(e["record"].get("seed")),
                                e["run_id"]))
    return entries


def _identity_checks(run_dir: str, record: dict, summary: dict, arm: str) -> dict:
    path = summary.get("runtime_identity") or os.path.join(run_dir, "runtime_identity.json")
    checks = {"path": path, "exists": os.path.isfile(path)}
    if not checks["exists"]:
        return checks
    ident = _read(path)
    checks.update({
        "requested_arm": ident.get("requested_arm"),
        "instantiated_arm": ident.get("instantiated_arm"),
        "arm_match": ident.get("requested_arm") == ident.get("instantiated_arm") == arm,
        "config_hash_match": ident.get("config_hash") == record.get("config_hash"),
        "commit_match": ident.get("runtime_commit") == record.get("commit"),
        "act_count": int(ident.get("act_count", 0)),
        "observe_count": int(ident.get("observe_count", 0)),
        "transition_count": int(ident.get("transition_count", 0)),
        "intervention_count": int(ident.get("intervention_count", 0)),
        "hook_counts": dict(ident.get("mechanism_hook_counts") or {}),
        "run_dir": ident.get("run_dir"),
    })
    return checks


def validate_run(entry: dict, stage: str, arm: str,
                 require_intervention: bool = True) -> dict:
    """Validate one completed run; returns {ok, reason, checks, data}."""
    out = {"ok": False, "reason": "", "checks": {}, "data": {}}
    checks = out["checks"]
    run_dir = entry["run_dir"]
    record = entry["record"]

    if entry["failed"] or os.path.isfile(os.path.join(run_dir, "failure.json")):
        out["reason"] = "failed_run"
        return out
    status = str(record.get("status", ""))
    if status in ("RESERVED", "STARTED"):
        # A run that is still training is not a failure: it is simply not part
        # of a complete seed set yet.
        out["pending"] = True
        out["reason"] = f"pending_run:{status}"
        return out
    if status != "COMPLETED":
        out["reason"] = f"record_status:{record.get('status')}"
        return out
    if str(record.get("arm")) != arm:
        out["reason"] = f"arm_mismatch:{record.get('arm')}"
        return out
    if str(record.get("stage")) != stage:
        out["reason"] = f"stage_mismatch:{record.get('stage')}"
        return out
    checks["record_status"] = "COMPLETED"

    summary_path = record.get("summary") or os.path.join(run_dir, "summary.json")
    if not os.path.isfile(summary_path):
        out["reason"] = "missing_summary"
        return out
    summary = _read(summary_path)
    checks["summary_path"] = summary_path
    checks["summary_sha256"] = _sha_file(summary_path)
    if summary.get("arm") != arm:
        out["reason"] = f"summary_arm_mismatch:{summary.get('arm')}"
        return out
    if str(summary.get("stage")) != stage:
        out["reason"] = f"summary_stage_mismatch:{summary.get('stage')}"
        return out
    if summary.get("config_hash") != record.get("config_hash"):
        out["reason"] = "summary_record_config_hash_mismatch"
        return out

    seed = str(record.get("seed"))
    seed_block = (summary.get("seeds") or {})
    if set(seed_block) != {seed}:
        out["reason"] = f"seed_block:{sorted(seed_block)}"
        return out
    block = seed_block[seed]
    final = block.get("final")
    task_end = block.get("task_end") or block.get("diag")
    if not isinstance(final, list) or len(final) != 10:
        out["reason"] = "final_not_10_tasks"
        return out
    if not isinstance(task_end, list) or len(task_end) != 10:
        out["reason"] = "task_end_not_10_tasks"
        return out
    if not all(_finite(v) for v in final) or not all(_finite(v) for v in task_end):
        out["reason"] = "non_finite_task_metrics"
        return out
    for key in METRIC_KEYS:
        if not _finite(summary.get(key)):
            out["reason"] = f"missing_or_nonfinite:{key}"
            return out

    ident = _identity_checks(run_dir, record, summary, arm)
    checks["identity"] = ident
    if not ident.get("exists"):
        out["reason"] = "missing_runtime_identity"
        return out
    for key in ("arm_match", "config_hash_match", "commit_match"):
        if not ident.get(key):
            out["reason"] = f"identity_{key}"
            return out
    if ident["act_count"] <= 0 or ident["observe_count"] <= 0:
        out["reason"] = "identity_no_act_observe"
        return out
    if ident["act_count"] != ident["observe_count"]:
        out["reason"] = "identity_act_observe_count_mismatch"
        return out
    if require_intervention and not any(
            int(v) > 0 for v in (ident.get("hook_counts") or {}).values()):
        out["reason"] = "identity_no_mechanism_hook"
        return out
    if ident["transition_count"] <= 0 or ident["transition_count"] != ident["observe_count"]:
        out["reason"] = "identity_transition_count_mismatch"
        return out
    transition_path = (record.get("transition_log")
                       or summary.get("transition_log")
                       or os.path.join(run_dir, "transitions61.jsonl"))
    if not os.path.isfile(transition_path):
        out["reason"] = "missing_transition_log"
        return out
    try:
        transition_audit = audit_transition_log(
            transition_path, expected_count=ident["observe_count"],
            required_intervention_policy=(M07_POLICY if arm == "R61-M07" else None))
    except Exception as exc:
        out["reason"] = "transition_audit_failed:%s" % str(exc)
        return out
    transition_sha = _sha_file(transition_path)
    checks["transition_audit"] = {
        **transition_audit,
        "path": transition_path,
        "sha256": transition_sha,
    }
    if summary.get("runtime_identity_ok") is not True:
        out["reason"] = f"summary_identity_not_ok:{summary.get('identity_reason')}"
        return out

    audit = summary.get("behavior_audit")
    checks["behavior_audit"] = {}
    if not isinstance(audit, dict):
        out["reason"] = "missing_behavior_audit"
        return out
    audit_path = record.get("behavior_audit") or ""
    audit_sha = record.get("behavior_audit_sha256") or ""
    if not audit_path or not os.path.isfile(audit_path):
        out["reason"] = "missing_behavior_audit_file"
        return out
    if not audit_sha or _sha_file(audit_path) != audit_sha:
        out["reason"] = "behavior_audit_sha_mismatch"
        return out
    action_log = audit.get("candidate_action_log") or ""
    if not action_log or not os.path.isfile(action_log):
        out["reason"] = "missing_action_log"
        return out
    if _sha_file(action_log) != audit.get("candidate_action_log_sha256"):
        out["reason"] = "action_log_sha_mismatch"
        return out
    if not _finite(audit.get("mean_abs_delta")):
        out["reason"] = "non_finite_behavior_delta"
        return out
    declared = summary.get("fixed_base_behavior_delta")
    if not _finite(declared) or abs(float(declared) - float(audit["mean_abs_delta"])) > 1e-9:
        out["reason"] = "declared_behavior_delta_not_from_audit"
        return out
    # Stage 1E: the audit must use the single full 7-component schema.  A run
    # audited with the old 3-scalar schema cannot be promoted.
    if audit.get("schema") != "fsccl61_full_action_v1":
        out["reason"] = "behavior_audit_schema_not_full"
        return out
    if audit.get("schema_fingerprint") != schema_fingerprint():
        out["reason"] = "behavior_audit_schema_fingerprint_mismatch"
        return out
    if set(audit.get("action_keys") or []) != set(FULL_KEYS):
        out["reason"] = "behavior_audit_action_keys_incomplete"
        return out
    if not audit.get("dose_sequence_sha256"):
        out["reason"] = "behavior_audit_missing_sequence_sha256"
        return out
    # Stage 1F: every logged act must have explicitly recorded all four
    # layer_scales.  A log that omitted dimensions and was defaulted to
    # neutral cannot be promoted (applies to candidates AND controls).
    # Read the authoritative full audit FILE (not the compact summary view,
    # which may omit n_layer_explicit).  The SHA check above already proved
    # this file is the one the run declared.
    full_audit = _read(audit_path)
    n_steps_audit = int(full_audit.get("n_steps") or 0)
    n_layer_explicit = int(full_audit.get("n_layer_explicit") or 0)
    if n_steps_audit <= 0 or n_layer_explicit != n_steps_audit:
        out["reason"] = ("incomplete_action_log:%d_of_%d_explicit"
                         % (n_layer_explicit, n_steps_audit))
        return out
    if n_steps_audit != ident["act_count"]:
        out["reason"] = "action_log_act_count_mismatch"
        return out
    checks["behavior_audit"] = {
        "method": audit.get("method"),
        "schema": audit.get("schema"),
        "schema_fingerprint": audit.get("schema_fingerprint"),
        "n_steps": audit.get("n_steps"),
        "mean_abs_delta": audit.get("mean_abs_delta"),
        "reference_provenance": audit.get("reference_provenance"),
        "dose_bank_sha256": audit.get("dose_bank_sha256"),
        "dose_sequence_sha256": audit.get("dose_sequence_sha256"),
        "per_step_sha256": audit.get("per_step_sha256"),
    }

    m07_diagnostics = None
    if arm == "R61-M07":
        if record.get("m07_diagnostics_applicable") is not True:
            out["reason"] = "m07_diagnostics_not_applicable"
            return out
        diagnostics_path = record.get("m07_diagnostics") or ""
        diagnostics_sha = record.get("m07_diagnostics_sha256") or ""
        if not diagnostics_path or not os.path.isfile(diagnostics_path):
            out["reason"] = "missing_m07_runtime_diagnostics"
            return out
        if not diagnostics_sha or _sha_file(diagnostics_path) != diagnostics_sha:
            out["reason"] = "m07_runtime_diagnostics_sha_mismatch"
            return out
        m07_diagnostics = _read(diagnostics_path)
        accounting = m07_diagnostics.get("credit_accounting") or {}
        if m07_diagnostics.get("schema") != "m07_runtime_diagnostics_v1":
            out["reason"] = "m07_runtime_diagnostics_schema_mismatch"
            return out
        if (m07_diagnostics.get("arm") != arm
                or m07_diagnostics.get("runtime_commit") != record.get("commit")
                or m07_diagnostics.get("config_hash") != record.get("config_hash")):
            out["reason"] = "m07_runtime_diagnostics_identity_mismatch"
            return out
        if (int(m07_diagnostics.get("act_count", -1)) != ident["act_count"]
                or int(m07_diagnostics.get("observe_count", -1)) != ident["observe_count"]
                or int(m07_diagnostics.get("transition_count", -1))
                   != ident["transition_count"]):
            out["reason"] = "m07_runtime_diagnostics_count_mismatch"
            return out
        if (accounting.get("accounting_valid") is not True
                or int(accounting.get("queued_actions", -1)) != ident["act_count"]
                or int(accounting.get("credited_actions", -1))
                   + int(accounting.get("right_censored_actions", -1))
                   != ident["act_count"]
                or int(accounting.get("actions_not_yet_observed", -1)) != 0):
            out["reason"] = "m07_credit_accounting_invalid"
            return out
        response = m07_diagnostics.get("response_model") or {}
        calibration = (response.get("prequential_calibration") or {}).get(
            "all_contrasts") or {}
        expected_channels = (
            "acquisition_training_proxy",
            "old_prototype_retention_training_proxy",
        )
        for channel in expected_channels:
            stats = calibration.get(channel) or {}
            if (int(stats.get("n", 0)) != int(accounting["credited_actions"])
                    or not _finite(stats.get("mae"))
                    or not _finite(stats.get("rmse"))
                    or not _finite(stats.get("ipw_weighted_mae"))
                    or not _finite(stats.get("ipw_weighted_rmse"))):
                out["reason"] = "m07_prequential_calibration_incomplete:" + channel
                return out
        by_contrast_counts = response.get("credited_samples_by_contrast") or {}
        by_contrast_calibration = (
            (response.get("prequential_calibration") or {}).get("by_contrast") or {})
        if set(by_contrast_counts) != {"0", "1", "2"} or set(
                by_contrast_calibration) != {"0", "1", "2"}:
            out["reason"] = "m07_per_contrast_calibration_missing"
            return out
        if sum(int(v) for v in by_contrast_counts.values()) != int(
                accounting["credited_actions"]):
            out["reason"] = "m07_per_contrast_credit_count_mismatch"
            return out
        for dim in ("0", "1", "2"):
            expected_n = int(by_contrast_counts[dim])
            for channel in expected_channels:
                stats = (by_contrast_calibration[dim] or {}).get(channel) or {}
                if (int(stats.get("n", -1)) != expected_n
                        or not _finite(stats.get("mae"))
                        or not _finite(stats.get("rmse"))
                        or not _finite(stats.get("ipw_weighted_mae"))
                        or not _finite(stats.get("ipw_weighted_rmse"))):
                    out["reason"] = (
                        "m07_per_contrast_calibration_incomplete:%s:%s"
                        % (dim, channel))
                    return out
        checks["m07_runtime_diagnostics"] = {
            "path": diagnostics_path,
            "sha256": diagnostics_sha,
            "credit_accounting": accounting,
            "prequential_calibration": calibration,
        }

    out["ok"] = True
    out["data"] = {
        "run_id": entry["run_id"],
        "run_dir": run_dir,
        "seed": seed,
        "final": [float(v) for v in final],
        "task_end": [float(v) for v in task_end],
        "A_last": float(summary["A_last"]),
        "A_inc": float(summary["A_inc"]),
        "Forget": float(summary["Forget"]),
        "config_hash": str(record.get("config_hash")),
        "commit": str(record.get("commit")),
        "source_manifest_sha256": str(record.get("source_manifest_sha256")),
        "mechanism_config_sha256": str(record.get("mechanism_config_sha256")),
        "acc_tag_sha256": str(block.get("acc_tag_sha256")),
        "action_log_sha256": str(audit.get("candidate_action_log_sha256")),
        "transition_log_sha256": transition_sha,
        "transition_log_path": transition_path,
        "dose_bank_sha256": str(audit.get("dose_bank_sha256")),
        "dose_sequence_sha256": str(audit.get("dose_sequence_sha256")),
        "schema_fingerprint": str(audit.get("schema_fingerprint")),
        "n_bank_steps": int(audit.get("n_steps")),
        "intervention_fraction": float(audit.get("dose", {}).get("intervention_fraction")),
        "mean_step_l1": float(audit.get("dose", {}).get("mean_step_l1")),
        "state_conditioned": bool(summary.get("state_conditioned", False)),
        "functional_prediction_valid": summary.get("functional_prediction_valid", True) is not False,
        "m07_diagnostics": m07_diagnostics,
        "record_sha256": entry["record_sha256"],
    }
    return out


def _select(stage: str, candidate: dict, base: dict):
    if stage == "10ep":
        return select_10ep([candidate], base)
    if stage == "30ep":
        return select_30ep([candidate], base)
    ok, why = check_200ep(candidate, base)
    return ([candidate["arm"]] if ok else []), {candidate["arm"]: why}


def _counterfactual(stage: str, arm: str, infos: dict, entries: list,
                    required: tuple, base: dict) -> dict:
    control_arm = arm + SHUFFLE_SUFFIX
    pool = {}
    for entry in entries:
        if str(entry["record"].get("arm")) != control_arm:
            continue
        seed = str(entry["record"].get("seed"))
        pool.setdefault(seed, []).append(entry)

    block = {
        "protocol": PROTOCOL,
        "control_arm": control_arm,
        "required_seeds": list(required),
        "complete": False,
        "missing_seeds": [],
        "invalid_seeds": {},
        "seeds": {},
        "tolerances": {"intervention_fraction": DOSE_FRAC_TOL,
                       "mean_step_l1": DOSE_L1_TOL},
        "note": ("State-shuffled replay keeps the candidate action multiset, "
                 "intervention frequency and total dose, and breaks only the "
                 "state-to-memory pairing. R44 template banks are not used."),
    }
    for seed in required:
        cand = infos.get(seed)
        if cand is None:
            block["missing_seeds"].append(seed)
            continue
        candidates = [e for e in pool.get(seed, [])
                      if (e["record"].get("shuffle") or {}).get("source_run_id")
                      == cand["run_id"]]
        if not candidates:
            block["missing_seeds"].append(seed)
            continue
        if len(candidates) > 1:
            block["invalid_seeds"][seed] = "duplicate_control"
            continue
        entry = candidates[0]
        ctrl = validate_run(entry, stage, control_arm, require_intervention=True)
        if not ctrl["ok"]:
            block["invalid_seeds"][seed] = ctrl["reason"]
            continue
        data = ctrl["data"]
        shuffle = entry["record"].get("shuffle") or {}
        dose = {
            "source_run_id": shuffle.get("source_run_id"),
            "source_action_log_sha256": shuffle.get("source_action_log_sha256"),
            "dose_bank_sha256": shuffle.get("dose_bank_sha256"),
            "dose_sequence_sha256": shuffle.get("dose_sequence_sha256", ""),
            "n_bank_steps": shuffle.get("n_bank_steps"),
        }
        bank_ok = (dose["source_action_log_sha256"] == cand["action_log_sha256"]
                   and dose["dose_bank_sha256"] == cand["dose_bank_sha256"]
                   and int(dose["n_bank_steps"] or -1) == cand["n_bank_steps"]
                   and data["dose_bank_sha256"] == cand["dose_bank_sha256"]
                   and data["schema_fingerprint"] == cand["schema_fingerprint"]
                   == schema_fingerprint())
        # Stage 1E: prove the replay actually broke the state->action pairing.
        # Same multiset (dose) but a DIFFERENT temporal order.  A constant
        # action sequence or an identity permutation yields the same sequence
        # hash and must be rejected as a non-shuffle.
        seq_changed = bool(data["dose_sequence_sha256"] != cand["dose_sequence_sha256"])
        frac_gap = abs(data["intervention_fraction"] - cand["intervention_fraction"])
        l1_gap = abs(data["mean_step_l1"] - cand["mean_step_l1"])
        dose_valid = bool(bank_ok and seq_changed
                          and frac_gap <= DOSE_FRAC_TOL and l1_gap <= DOSE_L1_TOL)
        identity_ok = (
            data["config_hash"] == cand["config_hash"]
            and data["commit"] == cand["commit"]
            and data["source_manifest_sha256"] == cand["source_manifest_sha256"]
            and data["mechanism_config_sha256"] == cand["mechanism_config_sha256"])
        block["seeds"][seed] = {
            "control_run_id": data["run_id"],
            "control_run_dir": data["run_dir"],
            "control_run_record_sha256": data["record_sha256"],
            "paired_run_record_verified": True,
            "identity_matches_candidate": identity_ok,
            "dose": dose,
            "dose_check": {
                "bank_multiset_match": bank_ok,
                "sequence_changed": seq_changed,
                "candidate_sequence_sha256": cand["dose_sequence_sha256"],
                "control_sequence_sha256": data["dose_sequence_sha256"],
                "schema_fingerprint": schema_fingerprint(),
                "intervention_fraction_gap": frac_gap,
                "mean_step_l1_gap": l1_gap,
                "dose_valid": dose_valid,
            },
            "candidate_metrics": {k: cand[k] for k in METRIC_KEYS},
            "control_metrics": {k: data[k] for k in METRIC_KEYS},
            "control_behavior": {
                "mean_abs_delta": data["mean_step_l1"],
                "intervention_fraction": data["intervention_fraction"],
                "n_steps": data["n_bank_steps"],
            },
        }
    block["complete"] = (not block["missing_seeds"] and not block["invalid_seeds"]
                         and len(block["seeds"]) == len(required))
    return block


def _verdict(stage: str, candidate: dict, base: dict):
    keep, reasons = _select(stage, candidate, base)
    return {
        "invoked": True,
        "stage": stage,
        "keep": keep,
        "reasons": reasons,
        "fallback_used": False,
    }


def aggregate_stage(stage: str, arm: str, run_root: str, baseline: str = "",
                    baseline_config_hash: str = "", run_ids: dict | None = None) -> dict:
    required = STAGE_SEEDS.get(stage)
    if not required:
        raise ValueError(f"unknown stage: {stage}")
    arm = str(arm).upper()
    entries = _collect(stage, run_root)
    entries = [e for e in entries
               if str(e["record"].get("arm")) in (arm, arm + SHUFFLE_SUFFIX)]
    by_seed = {s: [] for s in required}
    foreign = []
    for entry in entries:
        if str(entry["record"].get("arm")) != arm:
            continue
        seed = str(entry["record"].get("seed"))
        if seed in by_seed:
            by_seed[seed].append(entry)
        else:
            foreign.append({"seed": seed, "run_id": entry["run_id"]})

    result = {
        "stage": stage,
        "arm": arm,
        "run_root": os.path.abspath(run_root),
        "generated_utc": _utc(),
        "required_seeds": list(required),
        "present_seeds": [],
        "missing_seeds": [],
        "pending_seeds": {},
        "duplicate_seeds": {},
        "failed_seeds": {},
        "rejected_reasons": [],
        "checks": {},
        "runs": {},
        "candidate": None,
        "selector": None,
        "fallback_used": False,
    }

    selected = {}
    if run_ids:
        for seed in required:
            rid = run_ids.get(seed) or run_ids.get(str(seed))
            if not rid:
                result["rejected_reasons"].append(f"selection_missing_seed:{seed}")
                continue
            match = [e for e in by_seed[seed] if e["run_id"] == rid]
            if len(match) != 1:
                result["rejected_reasons"].append(f"selection_no_unique_run:{seed}:{rid}")
                continue
            selected[seed] = match[0]
    else:
        for seed in required:
            runs_here = by_seed[seed]
            if not runs_here:
                result["missing_seeds"].append(seed)
                continue
            if len(runs_here) > 1:
                result["duplicate_seeds"][seed] = [e["run_id"] for e in runs_here]
                continue
            selected[seed] = runs_here[0]

    if foreign:
        result["checks"]["foreign_seed_runs"] = foreign

    infos = {}
    for seed in required:
        entry = selected.get(seed)
        if entry is None:
            continue
        verdict = validate_run(entry, stage, arm, require_intervention=True)
        result["runs"][seed] = {
            "run_id": entry["run_id"],
            "run_dir": entry["run_dir"],
            "status": entry["record"].get("status"),
            "failed": entry["failed"],
            "config_hash": entry["record"].get("config_hash"),
            "commit": entry["record"].get("commit"),
            "source_manifest_sha256": entry["record"].get("source_manifest_sha256"),
            "ok": verdict["ok"],
            "reason": verdict["reason"],
            "record_sha256": entry["record_sha256"],
        }
        if not verdict["ok"]:
            if verdict.get("pending"):
                result["pending_seeds"][seed] = verdict["reason"]
            elif verdict["reason"] == "failed_run":
                result["failed_seeds"][seed] = verdict["reason"]
            else:
                result["rejected_reasons"].append(f"seed_{seed}:{verdict['reason']}")
            continue
        infos[seed] = verdict["data"]

    result["present_seeds"] = sorted(infos)

    if result["rejected_reasons"] or result["duplicate_seeds"] or result["failed_seeds"]:
        result["status"] = "REJECTED"
        result["eligible"] = False
        result["reason"] = "integrity_violation"
        return result
    if len(infos) < len(required):
        reason = "missing_seeds:" + ",".join(result["missing_seeds"])
        if result["pending_seeds"]:
            reason += ";pending_seeds:" + ",".join(sorted(result["pending_seeds"]))
        result["status"] = "INCOMPLETE"
        result["eligible"] = False
        result["reason"] = reason
        return result

    for key in ("config_hash", "commit", "source_manifest_sha256",
                "mechanism_config_sha256"):
        values = {infos[s][key] for s in required}
        result["checks"][f"{key}_consistent"] = len(values) == 1
        if len(values) != 1:
            result["status"] = "REJECTED"
            result["eligible"] = False
            result["reason"] = f"cross_seed_{key}_mismatch:{sorted(values)}"
            return result
    if baseline_config_hash:
        got = infos[required[0]]["config_hash"]
        if str(got) != str(baseline_config_hash):
            result["status"] = "REJECTED"
            result["eligible"] = False
            result["reason"] = f"config_hash_not_baseline:{got}"
            return result

    if not baseline or not os.path.isfile(baseline):
        raise FileNotFoundError(f"baseline not found: {baseline}")
    base = _read(baseline)

    candidate = {
        "arm": arm,
        "stage": stage,
        "A_last": _mean([infos[s]["A_last"] for s in required]),
        "A_inc": _mean([infos[s]["A_inc"] for s in required]),
        "Forget": _mean([infos[s]["Forget"] for s in required]),
        "mean_final": [_mean([infos[s]["final"][i] for s in required]) for i in range(10)],
        "config_hash": infos[required[0]]["config_hash"],
        "commit": infos[required[0]]["commit"],
        "source_manifest_sha256": infos[required[0]]["source_manifest_sha256"],
        "mechanism_config_sha256": infos[required[0]]["mechanism_config_sha256"],
        "runtime_identity_ok": True,
        "mechanism_active": True,
        "state_conditioned": all(infos[s]["state_conditioned"] for s in required),
        "functional_prediction_valid": all(
            infos[s]["functional_prediction_valid"] for s in required),
        "fixed_base_behavior_delta": min(infos[s]["mean_step_l1"] for s in required),
        "behavior_audit": {
            "method": "per_act_l1_vs_fixed_base_sequence",
            "min_mean_abs_delta": min(infos[s]["mean_step_l1"] for s in required),
            "per_seed": {s: {"mean_abs_delta": infos[s]["mean_step_l1"],
                             "dose_bank_sha256": infos[s]["dose_bank_sha256"],
                             "action_log_sha256": infos[s]["action_log_sha256"]}
                         for s in required},
        },
        "seeds": {s: {"final": infos[s]["final"], "task_end": infos[s]["task_end"],
                      "A_last": infos[s]["A_last"], "A_inc": infos[s]["A_inc"],
                      "Forget": infos[s]["Forget"], "run_id": infos[s]["run_id"],
                      "acc_tag_sha256": infos[s]["acc_tag_sha256"]}
                  for s in required},
        "n_seeds": len(required),
    }
    candidate["state_shuffled"] = _counterfactual(stage, arm, infos, entries,
                                                  required, base)
    result["candidate"] = candidate
    result["selector"] = _verdict(stage, candidate, base)
    result["status"] = "COMPLETE"
    result["eligible"] = True
    result["reason"] = "ok"
    return result


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=list(STAGE_SEEDS), required=True)
    ap.add_argument("--arm", required=True)
    ap.add_argument("--runs-root", required=True)
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--baseline-config-hash", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--run-ids", default="",
                    help="explicit selection, format 0=<run_id>,1=<run_id>")
    args = ap.parse_args(argv)
    run_ids = {}
    if args.run_ids:
        for part in args.run_ids.split(","):
            if not part.strip():
                continue
            seed, _, rid = part.partition("=")
            run_ids[seed.strip()] = rid.strip()
    out = aggregate_stage(args.stage, args.arm, args.runs_root, args.baseline,
                          args.baseline_config_hash, run_ids or None)
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, sort_keys=True)
            f.write("\n")
    print(json.dumps({"stage": out["stage"], "arm": out["arm"],
                      "status": out["status"], "eligible": out["eligible"],
                      "reason": out["reason"],
                      "keep": (out["selector"] or {}).get("keep", [])}))
    return 0 if out["status"] == "COMPLETE" else 2


if __name__ == "__main__":
    sys.exit(main())

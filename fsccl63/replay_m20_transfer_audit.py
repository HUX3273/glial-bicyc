#!/usr/bin/env python3
"""Replay M20 v2 decisions from existing Transition61 logs, without GPU training.

The replay feeds each recorded state to M20.act(), then feeds the matching
recorded transition to M20.observe(). It diagnoses why transfer proposals were
not accepted while checking that the policy's seven-dimensional output matches
the action actually recorded during training.

This is an audit utility only: it does not change the policy or training runs.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np


AUTHORIZED_POLICY_COMMIT = "4fd15df1497327250916d070883f77e030790ae1"
CORE_POLICY_FILES = (
    "src/approach/glia61/mechanism_advanced.py",
    "src/approach/glia61/mechanism_base.py",
    "src/approach/glia61/policies.py",
    "src/approach/glia61/transition.py",
    "src/approach/glia61/action_schema.py",
)
BASELINE_ACTION = np.asarray([1.0, 0.10, 1.0, 1.0, 1.0, 1.0, 1.0],
                             dtype=np.float64)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_output(repo: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(repo), *args], text=True, stderr=subprocess.STDOUT
    ).strip()


def verify_policy_sources(repo: Path) -> dict:
    """Ensure the M20 implementation is byte-identical to the authorized run."""
    comparisons = {}
    for path in CORE_POLICY_FILES:
        authorized_blob = git_output(
            repo, "rev-parse", f"{AUTHORIZED_POLICY_COMMIT}:{path}"
        )
        current_blob = git_output(repo, "rev-parse", f"HEAD:{path}")
        comparisons[path] = {
            "authorized_blob": authorized_blob,
            "current_blob": current_blob,
            "match": authorized_blob == current_blob,
        }
    if not all(item["match"] for item in comparisons.values()):
        raise RuntimeError(
            "Core policy source differs from the authorized M20 v2 runtime: "
            + ", ".join(k for k, v in comparisons.items() if not v["match"])
        )
    return comparisons


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: invalid JSON: {exc}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_no}: expected a JSON object")
            rows.append(row)
    return rows


def action_dict_to_vec(record: dict) -> np.ndarray:
    action = record.get("action")
    if not isinstance(action, dict):
        raise ValueError("actions.jsonl record is missing action object")
    layers = record.get("layer_scales", action.get("layer_scales",
                                                    [1.0, 1.0, 1.0, 1.0]))
    vec = np.asarray([
        action.get("distill_mult", 1.0),
        action.get("apg_blend", 0.10),
        action.get("lr_mult", 1.0),
        *layers,
    ], dtype=np.float64).reshape(7)
    if not np.all(np.isfinite(vec)):
        raise ValueError("actions.jsonl contains a non-finite action")
    return vec


def transition_from_record(record, Transition61, transition_schema):
    required = ("state", "action", "next_state", "outcome_proxy")
    missing = [key for key in required if key not in record]
    if missing:
        raise ValueError(f"transition record missing fields: {missing}")
    return Transition61(
        state=record["state"],
        action=record["action"],
        reward=record.get("reward_proxy", 0.0),
        next_state=record["next_state"],
        outcome=record["outcome_proxy"],
        arm=record.get("arm", "R61-M20"),
        info=record.get("info") or {},
        layer_signals=record.get("layer_signals") or {},
        class_signals=record.get("class_signals") or {},
        gradient_sketch=record.get("gradient_sketch"),
        jacobian_sketch=record.get("jacobian_sketch"),
        feature_gradient_sketch=record.get("feature_gradient_sketch"),
        kd_feature_gradient_sketch=record.get("kd_feature_gradient_sketch"),
        schema=record.get("schema", transition_schema),
    )


def support_diagnostic(policy, target_node: dict, action: np.ndarray,
                       base_action: np.ndarray) -> dict:
    """Mirror the exact support checks in M20._predict_target_outcome()."""
    samples = target_node.get("samples", ())
    n_samples = len(samples)
    if n_samples < policy.MIN_NODE_SAMPLES:
        return {
            "supported": False, "reason": "minimum_node_samples",
            "n_samples": n_samples, "n_within_radius": 0, "n_eff": 0.0,
        }

    deltas = np.asarray([row[0] for row in samples], dtype=np.float64)
    distances = np.linalg.norm(
        (deltas - (np.asarray(action, dtype=np.float64) - base_action)[None, :])
        / policy.ACTION_SCALE[None, :],
        axis=1,
    )
    keep = distances <= 1.25
    n_near = int(keep.sum())
    if n_near < 3:
        return {
            "supported": False, "reason": "too_few_nearby_samples",
            "n_samples": n_samples, "n_within_radius": n_near, "n_eff": 0.0,
        }

    d = distances[keep]
    weights = np.exp(-0.5 * (d / policy.LOCAL_BANDWIDTH) ** 2)
    sum_w = float(weights.sum())
    sum_w2 = float(np.dot(weights, weights))
    n_eff = sum_w * sum_w / max(sum_w2, 1e-12)
    if n_eff < policy.MIN_LOCAL_EFFECTIVE_N:
        return {
            "supported": False, "reason": "effective_sample_size",
            "n_samples": n_samples, "n_within_radius": n_near,
            "n_eff": float(n_eff),
        }
    return {
        "supported": True, "reason": "supported",
        "n_samples": n_samples, "n_within_radius": n_near,
        "n_eff": float(n_eff),
    }


def run_replay(args) -> dict:
    repo = Path(args.repo).resolve()
    transition_path = Path(args.transition_log).resolve()
    actions_path = Path(args.actions_log).resolve()
    identity_path = (Path(args.runtime_identity).resolve()
                     if args.runtime_identity else None)

    try:
        git_root = Path(git_output(repo, "rev-parse", "--show-toplevel")).resolve()
    except subprocess.CalledProcessError as exc:
        raise ValueError(f"not a Git checkout: {repo}") from exc
    if git_root != repo:
        raise ValueError(f"--repo must be the checkout root: got {repo}, root is {git_root}")
    for required_path in (transition_path, actions_path):
        if not required_path.is_file():
            raise FileNotFoundError(f"required input log not found: {required_path}")
    if identity_path is not None and not identity_path.is_file():
        raise FileNotFoundError(f"runtime identity not found: {identity_path}")
    source_comparison = verify_policy_sources(repo)

    sys.path.insert(0, str(repo / "src"))
    from approach.glia61 import mechanism_advanced as advanced
    from approach.glia61.transition import Transition61, TRANSITION_SCHEMA
    from approach.glia61.base import BASE_ACTION_VEC
    from approach.glia61.action_schema import project_layer_scales
    from approach.glia40.state import DoseBalancer

    policy_class = advanced.M20CrossStateFunctionalTransfer
    base_action = np.asarray(advanced._BASE7, dtype=np.float64).reshape(7)
    neutral_center = np.asarray(BASE_ACTION_VEC, dtype=np.float64).reshape(3)
    transition_rows = load_jsonl(transition_path)
    action_rows = load_jsonl(actions_path)
    if not transition_rows:
        raise ValueError("transition log is empty")
    if identity_path is not None:
        identity_preflight = json.loads(identity_path.read_text(encoding="utf-8"))
        if identity_preflight.get("runtime_commit") != AUTHORIZED_POLICY_COMMIT:
            raise RuntimeError(
                "runtime_identity commit does not match the authorized policy commit: "
                f"{identity_preflight.get('runtime_commit')!r}"
            )
        if int(identity_preflight.get("act_count", -1)) != len(action_rows):
            raise RuntimeError("runtime_identity act_count does not match actions log")
        if int(identity_preflight.get("observe_count", -1)) != len(transition_rows):
            raise RuntimeError("runtime_identity observe_count does not match transitions log")
        runtime_cfg = identity_preflight.get("effective_config") or {}
        if str(runtime_cfg.get("GLIA_FSCCL61_MECHANISM_ID", "")).upper() != "M20":
            raise RuntimeError("runtime_identity does not attest mechanism M20")
        if str(runtime_cfg.get("GLIA_FSCCL61_STATE_CONDITIONED", "")) != "1":
            raise RuntimeError("runtime_identity does not attest state-conditioned M20")
        if not np.isclose(float(runtime_cfg.get("GLIA_FSCCL61_LR", float("nan"))),
                          args.lr, rtol=0.0, atol=1e-12):
            raise RuntimeError("CLI lr does not match runtime_identity")
        if not np.isclose(float(runtime_cfg.get("GLIA_FSCCL61_EPS", float("nan"))),
                          args.eps, rtol=0.0, atol=1e-12):
            raise RuntimeError("CLI eps does not match runtime_identity")
    if len(transition_rows) != len(action_rows):
        raise ValueError(
            f"transition/action count mismatch: {len(transition_rows)} vs "
            f"{len(action_rows)}"
        )

    policy = policy_class(seed=args.seed, lr=args.lr, eps=args.eps)
    # Match Glia40Controller exactly: the policy action is transformed by a
    # stateful scalar-dose EMA balancer, then optional layer scales are clipped
    # and re-normalized. Transition61 stores this applied action, not the raw
    # policy proposal.
    dose_balancer = DoseBalancer(center=neutral_center)
    decision_counts = Counter()
    neutral_support_counts = Counter()
    candidate_support_counts = Counter()
    action_mode_counts = Counter()
    target_sample_counts = []
    accepted_edges = []
    action_match_count = 0
    action_mismatch_count = 0
    max_action_abs_diff = 0.0
    predicted_acceptance_mismatch = 0

    for index, (record, action_record) in enumerate(
            zip(transition_rows, action_rows), 1):
        transition = transition_from_record(
            record, Transition61, TRANSITION_SCHEMA
        )
        state = np.asarray(record["state"], dtype=np.float64).reshape(32)

        # Pre-compute the same pure support/prediction queries that act() will
        # make. No policy state or RNG is changed by these calculations.
        target = policy._node(state, create=False)
        neutral_prediction = None
        neutral_support = None
        eligible_edges = []
        candidate_rows = []
        nonfinite_candidates = 0

        if target is None:
            decision_reason = "cold_start"
        else:
            target_node = policy.nodes[target]
            target_sample_counts.append(len(target_node.get("samples", ())))
            neutral_support = support_diagnostic(
                policy, target_node, base_action, base_action
            )
            neutral_support_counts[neutral_support["reason"]] += 1
            neutral_prediction = policy._predict_target_outcome(
                target_node, base_action
            )

            for (source, destination), relation in policy.maps.items():
                if (destination != target or source == target
                        or policy.nodes[source]["count"] < 2):
                    continue
                eligible_edges.append((source, destination, relation))
                source_delta = policy.nodes[source]["action"]
                candidate = policy._canonical_candidate(
                    base_action + relation["T"] @ source_delta
                )
                if candidate is None:
                    nonfinite_candidates += 1
                    continue
                support = support_diagnostic(
                    policy, target_node, candidate, base_action
                )
                candidate_support_counts[support["reason"]] += 1
                prediction = policy._predict_target_outcome(
                    target_node, candidate
                )
                row = {
                    "edge": [int(source), int(destination)],
                    "map_confidence": float(
                        relation["count"] / (relation["count"] + 4.0)
                    ),
                    "support": support,
                    "prediction": prediction,
                }
                if prediction is not None and neutral_prediction is not None:
                    row["margin_over_neutral"] = float(
                        prediction["lcb"] - neutral_prediction["lcb"]
                        - policy.TRANSFER_MARGIN
                    )
                candidate_rows.append(row)

            supported_candidates = [
                row for row in candidate_rows if row["prediction"] is not None
            ]
            accepted_candidates = [
                row for row in supported_candidates
                if row.get("margin_over_neutral", -float("inf")) > 0.0
                and row["map_confidence"] >= 0.25
            ]

            if neutral_prediction is None:
                decision_reason = "neutral_" + neutral_support["reason"]
            elif not eligible_edges:
                decision_reason = "no_eligible_relation_edge"
            elif not candidate_rows:
                decision_reason = "all_transfer_candidates_nonfinite"
            elif not supported_candidates:
                failures = [row["support"]["reason"] for row in candidate_rows]
                decision_reason = "candidate_" + Counter(failures).most_common(1)[0][0]
            elif accepted_candidates:
                decision_reason = "transfer_accepted"
                chosen = max(
                    accepted_candidates,
                    key=lambda row: row["margin_over_neutral"],
                )
                accepted_edges.append(chosen["edge"])
            else:
                positive_but_low_confidence = any(
                    row.get("margin_over_neutral", -float("inf")) > 0.0
                    and row["map_confidence"] < 0.25
                    for row in supported_candidates
                )
                decision_reason = (
                    "relation_confidence_below_gate"
                    if positive_but_low_confidence
                    else "target_lcb_not_better_than_neutral"
                )

        # Run the actual policy decision after the read-only diagnostics.
        policy_action = policy.act(state)
        action = dose_balancer.balance(policy_action)
        scales = action.get("layer_scales") if isinstance(action, dict) else None
        if scales is not None:
            try:
                normalized_scales = np.asarray(scales, dtype=np.float64).reshape(-1)
                if (normalized_scales.size == 4
                        and np.all(np.isfinite(normalized_scales))):
                    normalized_scales = np.clip(normalized_scales, 0.50, 1.50)
                    normalized_scales = normalized_scales / max(
                        float(normalized_scales.mean()), 1e-8
                    )
                    action["layer_scales"] = [
                        float(value) for value in normalized_scales
                    ]
                    # Glia61Controller applies its final canonical projection
                    # after the Glia40Controller normalise step above.
                    action["layer_scales"] = project_layer_scales(
                        action["layer_scales"]
                    )
            except Exception:
                action.pop("layer_scales", None)
        hooks = list(getattr(policy, "last_hooks", []) or [])
        audit = getattr(policy, "last_transfer_audit", None) or {}
        actual_mode = (
            "cold_start" if "cross_state_transfer_cold_start" in hooks else
            "source_policy_exploration"
            if "cross_state_source_policy_exploration" in hooks else
            "transfer_accepted"
            if "cross_state_target_outcome_validation" in hooks else
            "neutral_fallback"
            if "cross_state_transfer_rejected_target_evidence" in hooks else
            "other"
        )
        action_mode_counts[actual_mode] += 1
        decision_counts[decision_reason] += 1

        recorded_action = np.asarray(record["action"], dtype=np.float64).reshape(7)
        replayed_action = np.asarray([
            action.get("distill_mult", 1.0),
            action.get("apg_blend", 0.10),
            action.get("lr_mult", 1.0),
            *action.get("layer_scales", [1.0, 1.0, 1.0, 1.0]),
        ], dtype=np.float64).reshape(7)
        transition_diff = float(np.max(np.abs(
            replayed_action - recorded_action
        )))
        action_record_vec = action_dict_to_vec(action_record)
        action_log_diff = float(np.max(np.abs(
            recorded_action - action_record_vec
        )))
        step_diff = max(transition_diff, action_log_diff)
        max_action_abs_diff = max(max_action_abs_diff, step_diff)
        if step_diff <= args.action_tolerance:
            action_match_count += 1
        else:
            action_mismatch_count += 1

        actual_accepted = audit.get("status") == "accepted"
        predicted_accepted = decision_reason == "transfer_accepted"
        if actual_accepted != predicted_accepted:
            predicted_acceptance_mismatch += 1

        policy.observe(transition)

    n_steps = len(transition_rows)
    result = {
        "status": "COMPLETE",
        "audit_type": "offline_exact_policy_replay",
        "authorized_policy_commit": AUTHORIZED_POLICY_COMMIT,
        "seed": int(args.seed),
        "lr": float(args.lr),
        "eps": float(args.eps),
        "n_steps": n_steps,
        "transition_log": str(transition_path),
        "transition_log_sha256": sha256_file(transition_path),
        "actions_log": str(actions_path),
        "actions_log_sha256": sha256_file(actions_path),
        "source_policy_files_match_authorized_commit": source_comparison,
        "controller_action_transform": {
            "dose_balancer": "Glia40Controller DoseBalancer.balance (center=H6_eff BASE_ACTION_VEC)",
            "layer_scale_normalization": "Glia40Controller clip[0.50,1.50] then divide by mean",
        },
        "action_replay": {
            "match_count": action_match_count,
            "mismatch_count": action_mismatch_count,
            "max_abs_diff": max_action_abs_diff,
            "tolerance": float(args.action_tolerance),
            "exact_within_tolerance": action_mismatch_count == 0,
        },
        "decision_reason_counts": dict(sorted(decision_counts.items())),
        "action_mode_counts": dict(sorted(action_mode_counts.items())),
        "neutral_prediction_support_counts": dict(
            sorted(neutral_support_counts.items())
        ),
        "candidate_prediction_support_counts": dict(
            sorted(candidate_support_counts.items())
        ),
        "target_node_samples": {
            "n_observations": len(target_sample_counts),
            "min": min(target_sample_counts) if target_sample_counts else None,
            "median": float(np.median(target_sample_counts))
            if target_sample_counts else None,
            "p90": float(np.percentile(target_sample_counts, 90))
            if target_sample_counts else None,
            "max": max(target_sample_counts) if target_sample_counts else None,
        },
        "accepted_edges_observed": accepted_edges,
        "predicted_vs_actual_acceptance_mismatch": predicted_acceptance_mismatch,
    }

    if identity_path:
        identity = json.loads(identity_path.read_text(encoding="utf-8"))
        observed = identity.get("mechanism_hook_counts") or {}
        expected_hooks = {
            "cross_state_transfer_cold_start": action_mode_counts["cold_start"],
            "cross_state_source_policy_exploration":
                action_mode_counts["source_policy_exploration"],
            "cross_state_target_outcome_validation":
                action_mode_counts["transfer_accepted"],
            "cross_state_transfer_rejected_target_evidence":
                action_mode_counts["neutral_fallback"],
        }
        hook_match = {
            key: {
                "recorded": int(observed.get(key, 0)),
                "replayed": int(value),
                "match": int(observed.get(key, 0)) == int(value),
            }
            for key, value in expected_hooks.items()
        }
        result["runtime_identity"] = {
            "path": str(identity_path),
            "runtime_commit": identity.get("runtime_commit"),
            "act_count": identity.get("act_count"),
            "observe_count": identity.get("observe_count"),
            "mechanism_hook_counts": observed,
            "hook_replay_match": hook_match,
            "all_hook_counts_match": all(v["match"] for v in hook_match.values()),
        }

    result["decision_replay_consistent"] = (
        action_mismatch_count == 0
        and predicted_acceptance_mismatch == 0
        and (
            "runtime_identity" not in result
            or result["runtime_identity"]["all_hook_counts_match"]
        )
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True,
                        help="clean checkout containing the FSCCL-62/63 code")
    parser.add_argument("--seed", type=int, required=True, choices=(0, 1))
    parser.add_argument("--transition-log", required=True,
                        help="candidate run's transitions61.jsonl")
    parser.add_argument("--actions-log", required=True,
                        help="same candidate run's actions.jsonl")
    parser.add_argument("--runtime-identity",
                        help="same candidate run's runtime_identity.json")
    parser.add_argument("--output", required=True)
    parser.add_argument("--lr", type=float, default=0.02)
    parser.add_argument("--eps", type=float, default=0.35)
    parser.add_argument("--action-tolerance", type=float, default=1e-8)
    args = parser.parse_args()

    output = Path(args.output).resolve()
    if output.exists():
        print(f"ERROR: refusing to overwrite existing audit output: {output}",
              file=sys.stderr)
        return 2
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        result = run_replay(args)
        output.write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(json.dumps({
            "status": result["status"],
            "seed": result["seed"],
            "n_steps": result["n_steps"],
            "decision_replay_consistent": result["decision_replay_consistent"],
            "decision_reason_counts": result["decision_reason_counts"],
            "action_mode_counts": result["action_mode_counts"],
            "candidate_prediction_support_counts":
                result["candidate_prediction_support_counts"],
            "output": str(output),
        }, sort_keys=True))
        return 0
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

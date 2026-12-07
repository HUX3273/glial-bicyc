"""FSCCL-61 formal pipeline: strict selection, no fallback.

This module is intentionally a thin orchestration layer.  It does not launch
training; it consumes result summaries written by the runner and applies the
Task Book gates.  The 20 mechanisms are not implemented yet, so the only valid
arms in Stage 1B are the controls.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from selector61 import check_200ep, select_10ep, select_30ep

H6_EFF_30EP = {
    "A_last": 34.5033,
    "A_inc": 43.2467,
    "Forget": 8.7433,
    "mean_final": [
        54.70, 23.5667, 33.2667, 23.4667, 45.00,
        25.4333, 39.6333, 33.3667, 37.70, 28.90,
    ],
    "seeds": {},
}


def _read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _identity_ok(path, require_intervention):
    if not path or not os.path.isfile(path):
        return False, "missing_runtime_identity"
    d = _read(path)
    if d.get("requested_arm") != d.get("instantiated_arm"):
        return False, "arm_mismatch"
    if int(d.get("act_count", 0)) <= 0 or int(d.get("observe_count", 0)) <= 0:
        return False, "no_act_observe"
    if require_intervention and int(d.get("intervention_count", 0)) <= 0:
        return False, "no_intervention"
    if not d.get("mechanism_hook_counts"):
        return False, "no_hook_counts"
    return True, "ok"


def candidate_from_summary(arm, rec, identity_path="", require_intervention=True,
                           state_conditioned=False, fixed_base_behavior_delta=None):
    out = {
        "arm": arm,
        "A_last": rec["A_last"],
        "A_inc": rec["A_inc"],
        "Forget": rec["Forget"],
        "mean_final": rec["mean_final"],
        "seeds": {
            s: {"final": v["final"], "task_end": v.get("diag", v["final"])}
            for s, v in rec.get("seeds", {}).items()
        },
        "state_conditioned": bool(state_conditioned),
    }
    ok, why = _identity_ok(identity_path, require_intervention)
    out["runtime_identity_ok"] = ok
    out["identity_reason"] = why
    out["mechanism_active"] = bool(
        ok and _read(identity_path).get("mechanism_hook_counts"))
    if fixed_base_behavior_delta is None:
        fixed_base_behavior_delta = rec.get("action", {}).get("mean_abs", [0.0])
        if isinstance(fixed_base_behavior_delta, list):
            fixed_base_behavior_delta = max(
                [abs(float(x)) for x in fixed_base_behavior_delta] or [0.0])
    out["fixed_base_behavior_delta"] = float(fixed_base_behavior_delta)
    return out


def verify_baseline(path, expected_hash=""):
    if not os.path.isfile(path):
        raise FileNotFoundError(f"baseline not found: {path}")
    d = _read(path)
    if expected_hash:
        got = d.get("config_hash")
        if not got:
            raise ValueError("baseline has no config_hash")
        if str(got) != str(expected_hash):
            raise ValueError(
                f"baseline config hash mismatch: got {got!r}, expected {expected_hash!r}")
    return d


def run(stage, summary_path, base_path, out_path, identity_dir="",
        expected_baseline_hash=""):
    summary = _read(summary_path)
    base = verify_baseline(base_path, expected_baseline_hash)
    arms = summary.get("arms", summary)
    candidates = []
    for arm, rec in arms.items():
        if str(arm).upper() in ("H6", "H6_EFF", "R61-FIXED", "R61-SHUFFLE"):
            continue
        ident = os.path.join(identity_dir, arm, "runtime_identity.json") if identity_dir else ""
        candidates.append(candidate_from_summary(
            arm, rec, ident, require_intervention=True,
            state_conditioned=bool(rec.get("state_conditioned", False)),
            fixed_base_behavior_delta=rec.get("fixed_base_behavior_delta"),
        ))
    if stage == "10ep":
        keep, reasons = select_10ep(candidates, base)
    elif stage == "30ep":
        keep, reasons = select_30ep(candidates, base)
    elif stage == "200ep":
        keep, reasons = [], {}
        for c in candidates:
            ok, why = check_200ep(c, base)
            reasons[c["arm"]] = why
            if ok:
                keep.append(c["arm"])
    else:
        raise ValueError(f"unknown stage: {stage}")
    out = {"stage": stage, "keep": keep, "reasons": reasons,
           "fallback_used": False, "n_candidates": len(candidates)}
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, sort_keys=True)
        f.write("\n")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["10ep", "30ep", "200ep"], required=True)
    ap.add_argument("--summary", required=True)
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--identity-dir", default="")
    ap.add_argument("--baseline-config-hash", default="")
    args = ap.parse_args(argv)
    out = run(args.stage, args.summary, args.baseline, args.out,
              args.identity_dir, args.baseline_config_hash)
    print(json.dumps({"stage": out["stage"], "keep": out["keep"],
                      "fallback_used": out["fallback_used"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())

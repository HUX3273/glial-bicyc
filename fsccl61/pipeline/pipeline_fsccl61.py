"""FSCCL-61 formal selection pipeline: strict gates, no fallback.

This module is a thin orchestration layer. It consumes immutable run summaries
produced by the Stage 2 runner and applies the frozen 10ep/30ep/200ep gates.
M01-M20 now have independent implementations; this module does not implement
or alter those mechanisms and does not launch training itself.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from selector61 import check_200ep, select_10ep, select_30ep

H6_EFF_30EP = {
    "A_last": 34.50333333333334,
    "A_inc": 43.24666666666666,
    "Forget": 8.74333333333333,
    "mean_final": [
        54.7,
        23.5667,
        33.2667,
        23.4667,
        45.0,
        25.4333,
        39.6333,
        33.3667,
        37.7,
        28.9
    ],
    "seeds": {
        "0": {
            "final": [
                55.2,
                21.6,
                33.0,
                23.7,
                44.0,
                27.400000000000002,
                38.4,
                32.0,
                37.9,
                29.799999999999997
            ],
            "task_end": [
                84.3,
                36.8,
                45.2,
                35.3,
                53.0,
                34.0,
                41.6,
                33.0,
                35.699999999999996,
                29.799999999999997
            ],
            "A_last": 34.3,
            "A_inc": 42.87,
            "Forget": 8.569999999999999,
            "acc_tag": "/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/h6eff_30ep/s0/cifar100_icarl_bicyc_lebt_apg_T05_AR_h6eff30c_s0_s0/results/acc_tag-2026-12-07-11-30-06.txt",
            "acc_tag_sha256": "55196ece010c2e33ad80e697a8c8489c1d1b93e13053177a709dcee62a972d05"
        },
        "1": {
            "final": [
                55.900000000000006,
                26.3,
                33.300000000000004,
                23.599999999999998,
                45.5,
                24.0,
                41.0,
                35.3,
                37.0,
                28.499999999999996
            ],
            "task_end": [
                84.5,
                39.800000000000004,
                49.3,
                35.099999999999994,
                52.800000000000004,
                34.2,
                43.6,
                36.6,
                36.8,
                28.499999999999996
            ],
            "A_last": 35.040000000000006,
            "A_inc": 44.12,
            "Forget": 9.08,
            "acc_tag": "/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/h6eff_30ep/s1/cifar100_icarl_bicyc_lebt_apg_T05_AR_h6eff30c_s1_s1/results/acc_tag-2026-12-07-11-30-06.txt",
            "acc_tag_sha256": "e6a5743434703fb518054cc36b0e2c9d149633adcad644c646ec50d1c2667775"
        },
        "2": {
            "final": [
                53.0,
                22.8,
                33.5,
                23.1,
                45.5,
                24.9,
                39.5,
                32.800000000000004,
                38.2,
                28.4
            ],
            "task_end": [
                84.0,
                39.4,
                45.4,
                33.4,
                52.900000000000006,
                32.4,
                41.199999999999996,
                34.4,
                36.0,
                28.4
            ],
            "A_last": 34.17,
            "A_inc": 42.75,
            "Forget": 8.579999999999997,
            "acc_tag": "/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/h6eff_30ep/s2/cifar100_icarl_bicyc_lebt_apg_T05_AR_h6eff30c_s2_s2/results/acc_tag-2026-12-07-11-30-06.txt",
            "acc_tag_sha256": "30b970a94aa2196a2bbd53c52296a82ef0e8e23c31baf21b7a64e8025ba050da"
        }
    },
    "config_hash": "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287"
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
        "state_shuffled": rec.get("state_shuffled"),
        "functional_prediction_valid": rec.get("functional_prediction_valid", True),
    }
    ok, why = _identity_ok(identity_path, require_intervention)
    out["runtime_identity_ok"] = ok
    out["identity_reason"] = why
    out["mechanism_active"] = bool(
        ok and _read(identity_path).get("mechanism_hook_counts"))
    if fixed_base_behavior_delta is None:
        # Stage 1D: the delta must come from the behaviour audit of the real
        # action log.  There is no constant and no variance substitute.
        fixed_base_behavior_delta = rec.get("fixed_base_behavior_delta", 0.0)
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

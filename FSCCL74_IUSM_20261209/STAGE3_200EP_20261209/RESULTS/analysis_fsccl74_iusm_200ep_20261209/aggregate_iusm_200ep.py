#!/usr/bin/env python3
"""Aggregate FSCCL-74 Stage 3 200ep RESET/IUSM and evaluate Gate A/B separately."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import pathlib
import statistics
from typing import Dict, List

import numpy as np

ARMS = ("H6-RESET", "H6-IUSM")
TASKS = list(range(10))
EXPECTED_BASE = "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287"
EXPECTED_RESET = "c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6"
EXPECTED_IUSM = "b5aa234e6b051474e2efc50797964a34142aad946645e7934e979e13556675db"


def load_json(path: pathlib.Path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mean(xs: List[float]) -> float:
    return float(sum(xs) / len(xs))


def sd(xs: List[float]) -> float:
    return float(statistics.pstdev(xs))


def metrics_from_acc(path: pathlib.Path) -> dict:
    a = np.loadtxt(path) * 100.0
    if a.ndim != 2 or a.shape[0] < 2 or a.shape[1] != 10:
        raise RuntimeError(f"{path}: expected 10-column task matrix, got {a.shape}")
    final = a[-1]
    diag = np.diag(a)
    forget_task = [float(a[: t + 1, t].max() - a[-1, t]) for t in TASKS]
    return {
        "A_last": float(final.mean()),
        "A_inc": float(diag.mean()),
        # Official 200ep baseline uses the 9-task convention (exclude current
        # task 9). Candidate summaries use the 10-task convention; keep both
        # so the comparison is like-for-like and auditable.
        "Forget": float(np.mean(forget_task[:-1])),
        "Forget10": float(np.mean(forget_task)),
        "cur9": float(a[9, 9]),
        "final": [float(x) for x in final],
        "diag": [float(x) for x in diag],
        "forget_task": forget_task,
        "matrix": [[float(x) for x in row] for row in a],
    }


def collect_runs(run_root: pathlib.Path) -> Dict[str, Dict[int, dict]]:
    out = {a: {} for a in ARMS}
    for summary_path in sorted(run_root.rglob("summary.json")):
        run_dir = summary_path.parent
        rec_path = run_dir / "run_record.json"
        if not rec_path.is_file():
            continue
        rec = load_json(rec_path)
        if rec.get("status") != "COMPLETED":
            continue
        s = load_json(summary_path)
        arm = str(s.get("arm"))
        if arm not in out:
            continue
        seed = int(s["seed"])
        if seed in out[arm]:
            raise RuntimeError(f"duplicate completed summary for {arm} seed {seed}")
        m = metrics_from_acc(pathlib.Path(s["acc_tag"]))
        for k in ("A_last", "A_inc"):
            if abs(float(s[k]) - float(m[k])) > 1e-6:
                raise RuntimeError(f"{summary_path}: summary {k} does not match acc_tag")
        # The runner summary uses 10-task Forget; official 200ep uses 9-task.
        if abs(float(s["Forget"]) - float(m["Forget10"])) > 1e-6:
            raise RuntimeError(f"{summary_path}: summary Forget10 does not match acc_tag")
        s.update({
            "_run_dir": str(run_dir),
            "_summary_path": str(summary_path),
            "_status": rec.get("status"),
            "_commit": rec.get("commit"),
            "_run_id": rec.get("run_id"),
            "_source_manifest_sha256": rec.get("source_manifest_sha256"),
            "_source_manifest_n_files": rec.get("source_manifest_n_files"),
            "_forget10": m["Forget10"],
            "_cur9": m["cur9"],
            "_acc_tag_sha256": sha(pathlib.Path(s["acc_tag"])),
            "_matrix": m["matrix"],
        })
        # Replace the summary's 10-task Forget with the official 9-task
        # convention used by the 200ep baseline.
        s["Forget"] = m["Forget"]
        out[arm][seed] = s
    for arm in ARMS:
        if sorted(out[arm]) != [0, 1, 2]:
            raise RuntimeError(f"{arm}: expected seeds 0/1/2, got {sorted(out[arm])}")
    return out


def collect_official(path: pathlib.Path) -> dict:
    d = load_json(path)
    if d.get("protocol") != "official5_200ep_full_budget_cifar100_icarl":
        raise RuntimeError(f"unexpected official protocol: {d.get('protocol')!r}")
    seeds = sorted(d.get("seeds", {}), key=int)
    if seeds != ["0", "1", "2", "3", "4"]:
        raise RuntimeError(f"official: expected seeds 0..4, got {seeds}")
    per_seed = []
    for seed in seeds:
        rec = d["seeds"][seed]
        p = pathlib.Path(rec["acc_tag"])
        m = metrics_from_acc(p)
        for k in ("A_last", "A_inc", "Forget"):
            if abs(float(rec[k]) - float(m[k])) > 1e-6:
                raise RuntimeError(f"official s{seed}: {k} JSON/acc_tag mismatch")
        per_seed.append({
            "seed": int(seed), "A_last": m["A_last"], "A_inc": m["A_inc"],
            "Forget": m["Forget"], "Forget10": m["Forget10"], "cur9": m["cur9"],
            "mean_final": m["final"], "mean_diag": m["diag"],
            "acc_tag": str(p), "acc_tag_sha256": sha(p),
        })
    out = {
        "path": str(path), "sha256": sha(path),
        "protocol": d.get("protocol"), "n_seeds": len(per_seed),
        "per_seed": per_seed,
        "mean_final": [mean([r["mean_final"][t] for r in per_seed]) for t in TASKS],
        "mean_diag": [mean([r["mean_diag"][t] for r in per_seed]) for t in TASKS],
    }
    for k in ("A_last", "A_inc", "Forget", "Forget10", "cur9"):
        out[k] = {"mean": mean([r[k] for r in per_seed]),
                  "sd": sd([r[k] for r in per_seed]),
                  "values": [r[k] for r in per_seed]}
    # Same-seed 0/1/2 subset is a secondary, paired reference.
    sub = [r for r in per_seed if r["seed"] in (0, 1, 2)]
    out["three_seed_subset"] = {
        "seeds": [r["seed"] for r in sub],
        "A_last": mean([r["A_last"] for r in sub]),
        "A_inc": mean([r["A_inc"] for r in sub]),
        "Forget": mean([r["Forget"] for r in sub]),
        "cur9": mean([r["cur9"] for r in sub]),
        "mean_final": [mean([r["mean_final"][t] for r in sub]) for t in TASKS],
    }
    return out


def collect_historical(run_root: pathlib.Path) -> dict:
    per_seed = []
    for seed in (0, 1, 2):
        cand = sorted(
            (run_root / f"gate_h6_200ep_s{seed}").glob("*/results/acc_tag-*.txt"),
            key=lambda p: p.stat().st_mtime,
        )
        if len(cand) != 1:
            raise RuntimeError(f"historical H6 s{seed}: expected one acc_tag, got {len(cand)}")
        m = metrics_from_acc(cand[0])
        per_seed.append({
            "seed": seed, "A_last": m["A_last"], "A_inc": m["A_inc"],
            "Forget": m["Forget"], "Forget10": m["Forget10"], "cur9": m["cur9"],
            "mean_final": m["final"], "mean_diag": m["diag"],
            "acc_tag": str(cand[0]), "acc_tag_sha256": sha(cand[0]),
        })
    out = {
        "source": str(run_root / "gate_h6_200ep_s{0,1,2}"),
        "n_seeds": 3, "per_seed": per_seed,
        "mean_final": [mean([r["mean_final"][t] for r in per_seed]) for t in TASKS],
        "mean_diag": [mean([r["mean_diag"][t] for r in per_seed]) for t in TASKS],
    }
    for k in ("A_last", "A_inc", "Forget", "Forget10", "cur9"):
        out[k] = {"mean": mean([r[k] for r in per_seed]),
                  "sd": sd([r[k] for r in per_seed]),
                  "values": [r[k] for r in per_seed]}
    return out


def arm_summary(runs: Dict[int, dict]) -> dict:
    out = {}
    for k in ("A_last", "A_inc", "Forget", "cur9"):
        vals = [float(runs[s].get(k if k != "cur9" else "_cur9")) for s in (0, 1, 2)]
        out[k] = {"mean": mean(vals), "sd": sd(vals), "values": vals}
    out["Forget10"] = {
        "mean": mean([float(runs[s]["_forget10"]) for s in (0, 1, 2)]),
        "sd": sd([float(runs[s]["_forget10"]) for s in (0, 1, 2)]),
        "values": [float(runs[s]["_forget10"]) for s in (0, 1, 2)],
    }
    out["final_task_mean"] = [mean([float(runs[s]["mean_final"][t]) for s in (0, 1, 2)]) for t in TASKS]
    out["diag_task_mean"] = [mean([float(runs[s]["mean_diag"][t]) for s in (0, 1, 2)]) for t in TASKS]
    return out


def benchmark_status(arm: dict, official5: dict, forget_tol: float = 0.1) -> dict:
    al = arm["A_last"]["mean"] > official5["A_last"]["mean"]
    ai = arm["A_inc"]["mean"] > official5["A_inc"]["mean"]
    fo = arm["Forget"]["mean"] <= official5["Forget"]["mean"] + forget_tol
    cur = arm["cur9"]["mean"] >= official5["cur9"]["mean"] - forget_tol
    if al and ai and fo:
        status = "BENCHMARK_ADVANTAGE"
    elif (not al) and (not ai):
        status = "BENCHMARK_REGRESSION"
    else:
        status = "BENCHMARK_NOT_ESTABLISHED"
    return {
        "status": status,
        "signals": {
            "A_last_above_official": bool(al),
            "A_inc_above_official": bool(ai),
            "Forget_within_tolerance": bool(fo),
            "cur9_within_tolerance": bool(cur),
        },
        "forget_tie_tolerance": forget_tol,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--official-baseline", required=True)
    ap.add_argument("--historical-h6-root", required=True)
    ap.add_argument("--stage", default="200ep")
    args = ap.parse_args()

    run_root = pathlib.Path(args.run_root).resolve()
    out = pathlib.Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    runs = collect_runs(run_root)
    official = collect_official(pathlib.Path(args.official_baseline).resolve())
    hist = collect_historical(pathlib.Path(args.historical_h6_root).resolve())

    arms = {arm: arm_summary(runs[arm]) for arm in ARMS}
    all_commits = sorted({runs[a][s]["_commit"] for a in ARMS for s in (0, 1, 2)})
    identity = {
        "all_commits": all_commits,
        "single_commit": len(all_commits) == 1,
        "run_commits": {a: {s: runs[a][s]["_commit"] for s in (0, 1, 2)} for a in ARMS},
        "run_config_hashes": {a: {s: runs[a][s].get("config_hash") for s in (0, 1, 2)} for a in ARMS},
        "run_ids": {a: {s: runs[a][s]["_run_id"] for s in (0, 1, 2)} for a in ARMS},
        "source_manifest_sha256": {a: {s: runs[a][s].get("_source_manifest_sha256") for s in (0, 1, 2)} for a in ARMS},
        "source_manifest_n_files": {a: {s: runs[a][s].get("_source_manifest_n_files") for s in (0, 1, 2)} for a in ARMS},
        "expected_hashes": {"base": EXPECTED_BASE, "reset": EXPECTED_RESET, "iusm": EXPECTED_IUSM},
    }
    manifests = {runs[a][s].get("_source_manifest_sha256") for a in ARMS for s in (0, 1, 2)}
    identity["single_source_manifest"] = len(manifests) == 1
    identity["source_manifest_134_files"] = all(
        runs[a][s].get("_source_manifest_n_files") == 134 for a in ARMS for s in (0, 1, 2))
    config_ok = all(
        runs["H6-RESET"][s].get("config_hash") == EXPECTED_RESET for s in (0, 1, 2)
    ) and all(
        runs["H6-IUSM"][s].get("config_hash") == EXPECTED_IUSM for s in (0, 1, 2)
    )
    identity["config_hashes_match"] = bool(config_ok)

    # Run-level and per-task tables.
    per_seed_rows = []
    for arm in ARMS:
        for s in (0, 1, 2):
            r = runs[arm][s]
            per_seed_rows.append({
                "arm": arm, "seed": s, "A_last": float(r["A_last"]),
                "A_inc": float(r["A_inc"]), "Forget": float(r["Forget"]),
                "Forget10": float(r["_forget10"]),
                "cur9": float(r["_cur9"]), "run_id": r["_run_id"],
                "commit": r["_commit"], "config_hash": r.get("config_hash"),
                "acc_tag": r["acc_tag"], "acc_tag_sha256": r["_acc_tag_sha256"],
                "stage": r.get("stage"), "nepochs": 200,
            })
    write_csv(out / "PER_SEED.csv", per_seed_rows)

    per_task_rows = []
    for t in TASKS:
        per_task_rows.append({
            "task": t,
            "official5_final": official["mean_final"][t],
            "historical_h6_final": hist["mean_final"][t],
            "reset_final": arms["H6-RESET"]["final_task_mean"][t],
            "iusm_final": arms["H6-IUSM"]["final_task_mean"][t],
            "reset_minus_official5": arms["H6-RESET"]["final_task_mean"][t] - official["mean_final"][t],
            "iusm_minus_official5": arms["H6-IUSM"]["final_task_mean"][t] - official["mean_final"][t],
            "reset_minus_historical": arms["H6-RESET"]["final_task_mean"][t] - hist["mean_final"][t],
            "iusm_minus_historical": arms["H6-IUSM"]["final_task_mean"][t] - hist["mean_final"][t],
            "reset_diag": arms["H6-RESET"]["diag_task_mean"][t],
            "iusm_diag": arms["H6-IUSM"]["diag_task_mean"][t],
        })
    write_csv(out / "PER_TASK.csv", per_task_rows)

    # Long per-seed per-task final/diag.
    long_rows = []
    for arm in ARMS:
        for s in (0, 1, 2):
            for t in TASKS:
                long_rows.append({
                    "arm": arm, "seed": s, "task": t,
                    "final": float(runs[arm][s]["mean_final"][t]),
                    "diag": float(runs[arm][s]["mean_diag"][t]),
                })
    write_csv(out / "PER_SEED_TASK.csv", long_rows)

    paired_rows = []
    for s in (0, 1, 2):
        row = {"seed": s}
        for k in ("A_last", "A_inc", "Forget", "Forget10", "cur9"):
            rv = float(runs["H6-RESET"][s][k] if k not in ("cur9", "Forget10")
                       else runs["H6-RESET"][s][{"cur9": "_cur9", "Forget10": "_forget10"}[k]])
            iv = float(runs["H6-IUSM"][s][k] if k not in ("cur9", "Forget10")
                       else runs["H6-IUSM"][s][{"cur9": "_cur9", "Forget10": "_forget10"}[k]])
            row[f"reset_{k}"] = rv
            row[f"iusm_{k}"] = iv
            row[f"delta_{k}"] = iv - rv
        paired_rows.append(row)
    write_csv(out / "PAIRED_DELTA.csv", paired_rows)

    comparison_rows = []
    for arm in ARMS:
        row = {"arm": arm}
        for k in ("A_last", "A_inc", "Forget", "cur9"):
            row[f"official5_{k}"] = official[k]["mean"]
            row[f"official3_{k}"] = official["three_seed_subset"][k]
            row[f"historical_{k}"] = hist[k]["mean"]
            row[f"arm_{k}"] = arms[arm][k]["mean"]
            row[f"delta_official5_{k}"] = arms[arm][k]["mean"] - official[k]["mean"]
            row[f"delta_official3_{k}"] = arms[arm][k]["mean"] - official["three_seed_subset"][k]
            row[f"delta_historical_{k}"] = arms[arm][k]["mean"] - hist[k]["mean"]
        comparison_rows.append(row)
    write_csv(out / "OFFICIAL_COMPARISON.csv", comparison_rows)

    hist_rows = []
    for arm in ARMS:
        hist_rows.append({
            "arm": arm,
            "historical_A_last": hist["A_last"]["mean"],
            "historical_A_inc": hist["A_inc"]["mean"],
            "historical_Forget": hist["Forget"]["mean"],
            "historical_cur9": hist["cur9"]["mean"],
            "arm_A_last": arms[arm]["A_last"]["mean"],
            "arm_A_inc": arms[arm]["A_inc"]["mean"],
            "arm_Forget": arms[arm]["Forget"]["mean"],
            "arm_cur9": arms[arm]["cur9"]["mean"],
            "delta_A_last": arms[arm]["A_last"]["mean"] - hist["A_last"]["mean"],
            "delta_A_inc": arms[arm]["A_inc"]["mean"] - hist["A_inc"]["mean"],
            "delta_Forget": arms[arm]["Forget"]["mean"] - hist["Forget"]["mean"],
            "delta_cur9": arms[arm]["cur9"]["mean"] - hist["cur9"]["mean"],
        })
    write_csv(out / "HISTORICAL_H6_COMPARISON.csv", hist_rows)

    manifest_rows = []
    for arm in ARMS:
        for s in (0, 1, 2):
            r = runs[arm][s]
            manifest_rows.append({"kind": "candidate", "arm": arm, "seed": s,
                                  "acc_tag": r["acc_tag"], "sha256": r["_acc_tag_sha256"]})
    for r in official["per_seed"]:
        manifest_rows.append({"kind": "official5", "arm": "Official-B0", "seed": r["seed"],
                              "acc_tag": r["acc_tag"], "sha256": r["acc_tag_sha256"]})
    for r in hist["per_seed"]:
        manifest_rows.append({"kind": "historical_h6", "arm": "H6-historical", "seed": r["seed"],
                              "acc_tag": r["acc_tag"], "sha256": r["acc_tag_sha256"]})
    write_csv(out / "ACC_TAG_MANIFEST.csv", manifest_rows)

    # IUSM lifecycle and RESET negative-control audit.
    lifecycle = []
    reset_audit = []
    state_checksum_rows = []
    save_restore_rows = []
    for s in (0, 1, 2):
        r = runs["H6-IUSM"][s]
        audit_path = pathlib.Path(r["_summary_path"]).parent / "iusm_audit.jsonl"
        recs = [json.loads(x) for x in audit_path.read_text(encoding="utf-8").splitlines() if x.strip()]
        saves = [x for x in recs if x.get("event") == "save"]
        restores = [x for x in recs if x.get("event") == "restore"]
        skipped = [x for x in recs if x.get("event") == "restore_skipped"]
        lifecycle.append({
            "seed": s, "audit_path": str(audit_path), "n_events": len(recs),
            "saves": len(saves), "restores": len(restores), "restore_skipped": len(skipped),
            "save_tasks": [int(x["task"]) for x in saves],
            "restore_tasks": [int(x["task"]) for x in restores],
            "restore_from_tasks": [int(x["from_task"]) for x in restores],
            "n_state_params": sorted({int(x["n_state_params"]) for x in saves}),
            "n_state_tensors": sorted({int(x["n_state_tensors"]) for x in saves}),
            "checksums_match": all(x.get("state_checksum") == x.get("restored_checksum") for x in restores),
            "all_state_files_exist": all(pathlib.Path(x["state_file"]).is_file() for x in saves),
        })
        for x in saves + restores:
            row = {"seed": s, "event": x.get("event"), "task": x.get("task"),
                   "from_task": x.get("from_task"), "n_state_params": x.get("n_state_params"),
                   "n_state_tensors": x.get("n_state_tensors"),
                   "state_checksum": x.get("state_checksum"),
                   "restored_checksum": x.get("restored_checksum"),
                   "state_file": x.get("state_file")}
            save_restore_rows.append(row)
            if x.get("event") == "save":
                state_checksum_rows.append({
                    "seed": s, "event": "save", "task": x.get("task"),
                    "state_file": x.get("state_file"),
                    "exists": pathlib.Path(x["state_file"]).is_file(),
                    "sha256": sha(pathlib.Path(x["state_file"])) if pathlib.Path(x["state_file"]).is_file() else None,
                    "state_checksum": x.get("state_checksum"),
                })
        rr = runs["H6-RESET"][s]
        reset_audit.append({
            "seed": s, "run_id": rr["_run_id"], "iusm_enabled": bool(rr.get("iusm_enabled")),
            "iusm_audit_exists": (pathlib.Path(rr["_summary_path"]).parent / "iusm_audit.jsonl").exists(),
            "iusm_state_dir_exists": (pathlib.Path(rr["_summary_path"]).parent / "iusm_states").exists(),
            "note": "RESET arm must not restore backbone momentum state.",
        })
    write_csv(out / "IUSM_SAVE_RESTORE.csv", save_restore_rows)
    write_csv(out / "STATE_CHECKSUMS.csv", state_checksum_rows)
    write_csv(out / "RESET_STATE_AUDIT.csv", reset_audit)

    lifecycle_ok = all(
        x["saves"] == 10 and x["restores"] == 9 and x["restore_skipped"] == 1
        and x["save_tasks"] == TASKS and x["restore_tasks"] == list(range(1, 10))
        and x["n_state_params"] == [62] and x["n_state_tensors"] == [62]
        and x["checksums_match"] and x["all_state_files_exist"]
        for x in lifecycle
    )
    reset_ok = all(not x["iusm_enabled"] and not x["iusm_audit_exists"] and not x["iusm_state_dir_exists"]
                   for x in reset_audit)
    state_ok = bool(lifecycle_ok and reset_ok)

    # Gate B, exactly the pre-registered paired criteria.
    iusm = arms["H6-IUSM"]
    reset = arms["H6-RESET"]
    paired_a_last = sum(1 for s in (0, 1, 2)
                        if runs["H6-IUSM"][s]["A_last"] > runs["H6-RESET"][s]["A_last"])
    deltas = {
        k: iusm[k]["mean"] - reset[k]["mean"] for k in ("A_last", "A_inc", "Forget", "Forget10", "cur9")
    }
    paired_deltas = {
        "A_last": [float(runs["H6-IUSM"][s]["A_last"]) - float(runs["H6-RESET"][s]["A_last"]) for s in (0, 1, 2)],
        "A_inc": [float(runs["H6-IUSM"][s]["A_inc"]) - float(runs["H6-RESET"][s]["A_inc"]) for s in (0, 1, 2)],
        "Forget": [float(runs["H6-IUSM"][s]["Forget"]) - float(runs["H6-RESET"][s]["Forget"]) for s in (0, 1, 2)],
        "Forget10": [float(runs["H6-IUSM"][s]["_forget10"]) - float(runs["H6-RESET"][s]["_forget10"]) for s in (0, 1, 2)],
        "cur9": [float(runs["H6-IUSM"][s]["_cur9"]) - float(runs["H6-RESET"][s]["_cur9"]) for s in (0, 1, 2)],
    }
    min_task_delta = min(
        arms["H6-IUSM"]["final_task_mean"][t] - arms["H6-RESET"]["final_task_mean"][t] for t in TASKS)
    criteria_b = {
        "A_last_mean_improved": bool(deltas["A_last"] > 0),
        "A_inc_mean_improved": bool(deltas["A_inc"] > 0),
        "Forget_not_worse": bool(deltas["Forget"] <= 0),
        "paired_A_last_seed_count": paired_a_last,
        "paired_A_last_seed_fraction": paired_a_last / 3.0,
        "min_task_delta_final": min_task_delta,
        "task_sanity_ge_-1pt": bool(min_task_delta >= -1.0),
        "identity_config_ok": bool(identity["single_commit"] and identity["config_hashes_match"]
                                   and identity["single_source_manifest"] and identity["source_manifest_134_files"]),
        "state_lifecycle_ok": bool(state_ok),
    }
    core_b = all([
        criteria_b["A_last_mean_improved"], criteria_b["A_inc_mean_improved"],
        criteria_b["Forget_not_worse"], paired_a_last >= 2,
        criteria_b["task_sanity_ge_-1pt"], criteria_b["identity_config_ok"],
        criteria_b["state_lifecycle_ok"],
    ])
    if not (identity["single_commit"] and identity["config_hashes_match"]
            and identity["single_source_manifest"] and identity["source_manifest_134_files"] and state_ok):
        gate_b = "INVALID_RUN"
    elif core_b:
        gate_b = "PASS_200EP"
    else:
        gate_b = "NO-GO_200EP"

    # Gate A, separately; never overwritten by Gate B.
    gate_a_iusm = benchmark_status(iusm, official)
    gate_a_reset = benchmark_status(reset, official)
    benchmark = {
        "status": gate_a_iusm["status"],
        "primary_arm": "H6-IUSM",
        "official_n_seeds": official["n_seeds"],
        "candidate_n_seeds": 3,
        "strict_same_hyperparameters": False,
        "reference": "Official BiCyC B0 200ep (5 seeds)",
        "official_5seed": {k: official[k]["mean"] for k in ("A_last", "A_inc", "Forget", "cur9")},
        "official_3seed_subset": {k: official["three_seed_subset"][k]
                                  for k in ("A_last", "A_inc", "Forget", "cur9")},
        "iusm": {k: iusm[k]["mean"] for k in ("A_last", "A_inc", "Forget", "cur9")},
        "reset": {k: reset[k]["mean"] for k in ("A_last", "A_inc", "Forget", "cur9")},
        "iusm_version": gate_a_iusm,
        "reset_version": gate_a_reset,
        "forget_convention": {
            "official_baseline_json": "9-task mean (exclude current task 9), F9",
            "candidate_runner_summary": "10-task mean, F10",
            "comparison_used": "candidate F9 vs official F9",
            "official_F9": official["Forget"]["mean"],
            "official_F10": official["Forget10"]["mean"],
            "candidate_F9": iusm["Forget"]["mean"],
            "candidate_F10": iusm["Forget10"]["mean"],
            "reset_F9": reset["Forget"]["mean"],
            "reset_F10": reset["Forget10"]["mean"],
            "historical_F9": hist["Forget"]["mean"],
            "historical_F10": hist["Forget10"]["mean"],
            "task_book_historical_14.69_is": "F10; not directly comparable to official F9 16.431",
        },
        "note": "Benchmark advantage is an observed whole-configuration difference; official code/hyperparameters differ from H6_eff. It is not an IUSM causal gain.",
    }

    gate = {
        "analysis_stage": args.stage,
        "n_runs": 6,
        "n_epochs": 200,
        "identity": identity,
        "arms": arms,
        "official_b0_200ep": official,
        "historical_h6_200ep": hist,
        "paired": {
            "rows": paired_rows,
            "mean_deltas": deltas,
            "per_seed_deltas": paired_deltas,
            "positive_A_last_seeds": paired_a_last,
        },
        "gate_a_benchmark": benchmark,
        "gate_b_iusm_incremental": {
            "status": gate_b,
            "criteria": criteria_b,
            "mean_deltas": deltas,
            "per_seed_deltas": paired_deltas,
            "min_task_delta_final": min_task_delta,
        },
        "state_audit": {
            "iusm_lifecycle": lifecycle,
            "reset_negative_control": reset_audit,
            "lifecycle_ok": bool(lifecycle_ok),
            "reset_ok": bool(reset_ok),
            "state_ok": bool(state_ok),
            "backbone_params": 62,
            "optimizer_total_params": 72,
        },
        "verdicts": {
            "gate_a_benchmark": benchmark["status"],
            "gate_b_iusm_incremental": gate_b,
            "h6_eff_configuration_long_term": "PENDING_BRAIN_DECISION",
        },
    }
    gate["source_identity_ok"] = bool(
        identity["single_commit"] and identity["config_hashes_match"]
        and identity["single_source_manifest"] and identity["source_manifest_134_files"])
    gate["gate_a_benchmark"]["strict_same_hyperparameters"] = False
    write_json(out / "GATE.json", gate)
    write_json(out / "summary.json", {
        "stage": args.stage,
        "gate_a": benchmark["status"],
        "gate_b": gate_b,
        "verdicts": gate["verdicts"],
        "arms": arms,
        "official_b0_200ep": {k: official[k] for k in ("A_last", "A_inc", "Forget", "cur9")},
        "historical_h6_200ep": {k: hist[k] for k in ("A_last", "A_inc", "Forget", "cur9")},
        "identity": identity,
        "state_audit": gate["state_audit"],
    })

    # Plots, best-effort but deterministic from CSV/JSON above.
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        metrics = ("A_last", "A_inc", "Forget", "cur9")
        labels = ["Official5", "H6-hist", "RESET", "IUSM"]
        colors = ["#6b7280", "#9ca3af", "#2563eb", "#dc2626"]
        fig, axes = plt.subplots(1, 4, figsize=(14, 3.6))
        for i, k in enumerate(metrics):
            vals = [official[k]["mean"], hist[k]["mean"], reset[k]["mean"], iusm[k]["mean"]]
            errs = [official[k]["sd"], hist[k]["sd"], reset[k]["sd"], iusm[k]["sd"]]
            axes[i].bar(labels, vals, yerr=errs, capsize=3, color=colors)
            axes[i].set_title(k)
            axes[i].grid(axis="y", alpha=0.25)
            axes[i].tick_params(axis="x", rotation=20)
        fig.tight_layout()
        fig.savefig(out / "fig_metrics.png", dpi=180)
        plt.close(fig)

        fig, ax = plt.subplots(figsize=(10, 3.8))
        x = np.arange(10)
        ax.bar(x - 0.27, [r["iusm_final"] - r["official5_final"] for r in per_task_rows],
               width=0.27, label="IUSM - Official5", color="#dc2626")
        ax.bar(x, [r["reset_final"] - r["official5_final"] for r in per_task_rows],
               width=0.27, label="RESET - Official5", color="#2563eb")
        ax.bar(x + 0.27, [r["iusm_final"] - r["historical_h6_final"] for r in per_task_rows],
               width=0.27, label="IUSM - H6 historical", color="#9ca3af")
        ax.axhline(0, color="black", linewidth=0.8)
        ax.set_xticks(x)
        ax.set_xlabel("task")
        ax.set_ylabel("difference (points)")
        ax.set_title("Per-task final accuracy differences")
        ax.legend(fontsize=8)
        ax.grid(axis="y", alpha=0.25)
        fig.tight_layout()
        fig.savefig(out / "fig_per_task.png", dpi=180)
        plt.close(fig)

        fig, ax = plt.subplots(figsize=(6.5, 3.8))
        xs = np.arange(3)
        for i, k in enumerate(("A_last", "A_inc", "Forget", "cur9")):
            ax.bar(xs + (i - 1.5) * 0.2, paired_deltas[k], width=0.2, label=k)
        ax.axhline(0, color="black", linewidth=0.8)
        ax.set_xticks(xs)
        ax.set_xlabel("seed")
        ax.set_ylabel("IUSM - RESET (points)")
        ax.set_title("Paired deltas by seed")
        ax.set_xticklabels([f"s{s}" for s in (0, 1, 2)])
        ax.legend(fontsize=8, ncol=2)
        ax.grid(axis="y", alpha=0.25)
        fig.tight_layout()
        fig.savefig(out / "fig_paired_delta.png", dpi=180)
        plt.close(fig)

        fig, ax = plt.subplots(figsize=(4.5, 4))
        ax.scatter([reset["A_last"]["mean"], iusm["A_last"]["mean"]],
                   [reset["A_inc"]["mean"], iusm["A_inc"]["mean"]],
                   c=["#2563eb", "#dc2626"], s=80)
        for label, xv, yv in (("RESET", reset["A_last"]["mean"], reset["A_inc"]["mean"]),
                              ("IUSM", iusm["A_last"]["mean"], iusm["A_inc"]["mean"])):
            ax.annotate(label, (xv, yv), textcoords="offset points", xytext=(5, 5))
        ax.set_xlabel("A_last")
        ax.set_ylabel("A_inc")
        ax.set_title("Stability / plasticity")
        ax.grid(alpha=0.25)
        fig.tight_layout()
        fig.savefig(out / "fig_stability_plasticity.png", dpi=180)
        plt.close(fig)
    except Exception as exc:
        print(f"[aggregate200] figure generation skipped: {exc}")

    print("[aggregate200]", json.dumps({
        "gate_a": benchmark["status"], "gate_b": gate_b,
        "A_last": [reset["A_last"]["mean"], iusm["A_last"]["mean"]],
        "A_inc": [reset["A_inc"]["mean"], iusm["A_inc"]["mean"]],
        "Forget": [reset["Forget"]["mean"], iusm["Forget"]["mean"]],
        "cur9": [reset["cur9"]["mean"], iusm["cur9"]["mean"]],
        "identity_ok": gate["source_identity_ok"],
        "state_ok": state_ok,
    }, ensure_ascii=False))
    return 0


def write_csv(path: pathlib.Path, rows: List[dict]) -> None:
    if not rows:
        path.write_text("\n", encoding="utf-8")
        return
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def write_json(path: pathlib.Path, payload) -> None:
    path.write_text(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                    encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())

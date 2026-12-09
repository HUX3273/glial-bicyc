#!/usr/bin/env python3
"""Aggregate the six FSCCL-74 30ep runs and compare them with archived H6 30ep."""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import statistics
from typing import Dict, List

import numpy as np

ARMS = ("H6-RESET", "H6-IUSM")
TASKS = list(range(10))


def load_json(path: pathlib.Path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def sha256(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mean(xs: List[float]) -> float:
    return float(sum(xs) / len(xs))


def sd(xs: List[float]) -> float:
    return float(statistics.pstdev(xs))


def collect(run_root: pathlib.Path) -> Dict[str, Dict[int, dict]]:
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
        s["_run_dir"] = str(run_dir)
        s["_summary_path"] = str(summary_path)
        s["_status"] = rec.get("status")
        s["_commit"] = rec.get("commit")
        s["_run_id"] = rec.get("run_id")
        out[arm][seed] = s
    for arm in ARMS:
        if sorted(out[arm]) != [0, 1, 2]:
            raise RuntimeError(f"{arm}: expected seeds 0/1/2, got {sorted(out[arm])}")
    return out


def task_means(runs: Dict[int, dict], key: str) -> List[float]:
    return [mean([float(runs[s][key][t]) for s in (0, 1, 2)]) for t in TASKS]


def collect_official_b0(root: pathlib.Path, nepochs: int = 30) -> dict:
    """Load official BiCyC B0 30ep seeds 0/1/2 and validate their protocol identity."""
    per_seed = []
    for seed in (0, 1, 2):
        run_dir = root / f"cifar100_icarl_bicyc_B0_OFFICIAL_{nepochs}ep_s{seed}"
        if not run_dir.is_dir():
            raise RuntimeError(f"official B0 run missing: {run_dir}")
        acc_paths = sorted(run_dir.glob("results/acc_tag-*.txt"))
        if len(acc_paths) != 1:
            raise RuntimeError(f"{run_dir}: expected exactly one acc_tag, got {len(acc_paths)}")
        a = np.loadtxt(acc_paths[0]) * 100.0
        if a.ndim != 2 or a.shape[0] < 2 or a.shape[1] != 10:
            raise RuntimeError(f"{acc_paths[0]}: expected 10-column task matrix, got {a.shape}")
        final = a[-1]
        diag = np.diag(a)
        forget_task = [float(a[: t + 1, t].max() - a[-1, t]) for t in TASKS]
        meta_path = root / "_meta" / f"seed{seed}.json"
        meta = load_json(meta_path) if meta_path.is_file() else {}
        if meta:
            if int(meta.get("seed", -1)) != seed:
                raise RuntimeError(f"{meta_path}: seed mismatch")
            if int(meta.get("nepochs", -1)) != nepochs:
                raise RuntimeError(f"{meta_path}: nepochs mismatch")
            if meta.get("protocol") != "official_bicyc_cifar10x10_budget_adaptation":
                raise RuntimeError(f"{meta_path}: unexpected protocol {meta.get('protocol')!r}")
            if "train-val" not in str(meta.get("expected_validation", "")):
                raise RuntimeError(f"{meta_path}: expected train-val validation")
            if "official bicyc.eval" not in str(meta.get("expected_readout", "")):
                raise RuntimeError(f"{meta_path}: expected official bicyc.eval readout")
        per_seed.append({
            "seed": seed,
            "A_last": float(final.mean()),
            "A_inc": float(diag.mean()),
            "Forget": float(np.mean(forget_task)),
            "mean_final": [float(x) for x in final],
            "mean_diag": [float(x) for x in diag],
            "acc_tag_path": str(acc_paths[0]),
            "acc_tag_sha256": sha256(acc_paths[0]),
            "meta_path": str(meta_path),
            "meta_sha256": sha256(meta_path) if meta_path.is_file() else None,
            "meta": meta,
        })
    out = {
        "source_root": str(root),
        "n_seeds": 3,
        "nepochs": nepochs,
        "protocol": "official_bicyc_cifar10x10_budget_adaptation",
        "expected_validation": "train-val (validation=0.1, no --use-test-as-val)",
        "expected_readout": "official bicyc.eval()",
        "code_commit": per_seed[0]["meta"].get("repo", {}).get("commit") if per_seed[0]["meta"] else None,
        "data_md5": per_seed[0]["meta"].get("data") if per_seed[0]["meta"] else None,
        "per_seed": per_seed,
    }
    for k in ("A_last", "A_inc", "Forget"):
        vals = [float(x[k]) for x in per_seed]
        out[k] = {"mean": mean(vals), "sd": sd(vals), "values": vals}
    out["final_task_mean"] = [
        mean([float(x["mean_final"][t]) for x in per_seed]) for t in TASKS
    ]
    out["diag_task_mean"] = [
        mean([float(x["mean_diag"][t]) for x in per_seed]) for t in TASKS
    ]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--historical-h6", required=True)
    ap.add_argument("--official-b0-root", default=None,
                    help="official BiCyC B0 run root containing cifar100_icarl_bicyc_B0_OFFICIAL_30ep_s{0,1,2}")
    ap.add_argument("--stage", default="30ep")
    args = ap.parse_args()
    run_root = pathlib.Path(args.run_root).resolve()
    out = pathlib.Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    runs = collect(run_root)
    for arm in ARMS:
        for seed in (0, 1, 2):
            if str(runs[arm][seed].get("stage")) != args.stage:
                raise RuntimeError(
                    f"{arm} s{seed}: stage {runs[arm][seed].get('stage')!r} != {args.stage!r}")

    rows = []
    for arm in ARMS:
        for seed in (0, 1, 2):
            s = runs[arm][seed]
            rows.append({
                "arm": arm, "seed": seed, "A_last": float(s["A_last"]),
                "A_inc": float(s["A_inc"]), "Forget": float(s["Forget"]),
                "run_id": s["_run_id"], "commit": s["_commit"],
                "summary_sha256": sha256(pathlib.Path(s["_summary_path"])),
                "audit_saves": int(s.get("iusm_audit", {}).get("saves", 0)),
                "audit_restores": int(s.get("iusm_audit", {}).get("restores", 0)),
                "stage": s.get("stage"),
            })
    with open(out / "RUNS.csv", "w", encoding="utf-8") as fh:
        fh.write("arm,seed,A_last,A_inc,Forget,stage,run_id,commit,summary_sha256,audit_saves,audit_restores\n")
        for r in rows:
            fh.write("{arm},{seed},{A_last:.6f},{A_inc:.6f},{Forget:.6f},{stage},"
                     "{run_id},{commit},{summary_sha256},{audit_saves},{audit_restores}\n".format(**r))

    paired = []
    for seed in (0, 1, 2):
        b = runs["H6-RESET"][seed]
        c = runs["H6-IUSM"][seed]
        row = {"seed": seed}
        for k in ("A_last", "A_inc", "Forget"):
            row[f"reset_{k}"] = float(b[k])
            row[f"iusm_{k}"] = float(c[k])
            row[f"delta_{k}"] = float(c[k]) - float(b[k])
        paired.append(row)
    with open(out / "PAIRED.csv", "w", encoding="utf-8") as fh:
        fh.write("seed,reset_A_last,iusm_A_last,delta_A_last,reset_A_inc,iusm_A_inc,delta_A_inc,reset_Forget,iusm_Forget,delta_Forget\n")
        for r in paired:
            fh.write("{seed},{reset_A_last:.6f},{iusm_A_last:.6f},{delta_A_last:+.6f},"
                     "{reset_A_inc:.6f},{iusm_A_inc:.6f},{delta_A_inc:+.6f},"
                     "{reset_Forget:.6f},{iusm_Forget:.6f},{delta_Forget:+.6f}\n".format(**r))

    arm_summary = {}
    for arm in ARMS:
        vals = {k: [float(runs[arm][s][k]) for s in (0, 1, 2)]
                for k in ("A_last", "A_inc", "Forget")}
        arm_summary[arm] = {
            k: {"mean": mean(v), "sd": sd(v), "values": v} for k, v in vals.items()
        }
        arm_summary[arm]["final_task_mean"] = task_means(runs[arm], "mean_final")
        arm_summary[arm]["diag_task_mean"] = task_means(runs[arm], "mean_diag")

    per_task = []
    for t in TASKS:
        rf = arm_summary["H6-RESET"]["final_task_mean"][t]
        cf = arm_summary["H6-IUSM"]["final_task_mean"][t]
        rd = arm_summary["H6-RESET"]["diag_task_mean"][t]
        cd = arm_summary["H6-IUSM"]["diag_task_mean"][t]
        per_task.append({
            "task": t, "reset_final": rf, "iusm_final": cf, "delta_final": cf - rf,
            "reset_diag": rd, "iusm_diag": cd, "delta_diag": cd - rd,
        })
    with open(out / "PER_TASK.csv", "w", encoding="utf-8") as fh:
        fh.write("task,reset_final,iusm_final,delta_final,reset_diag,iusm_diag,delta_diag\n")
        for r in per_task:
            fh.write("{task},{reset_final:.6f},{iusm_final:.6f},{delta_final:+.6f},"
                     "{reset_diag:.6f},{iusm_diag:.6f},{delta_diag:+.6f}\n".format(**r))

    with open(out / "PER_SEED_TASK.csv", "w", encoding="utf-8") as fh:
        fh.write("arm,seed,task,final,diag\n")
        for arm in ARMS:
            for seed in (0, 1, 2):
                s = runs[arm][seed]
                for t in TASKS:
                    fh.write(f"{arm},{seed},{t},{float(s['mean_final'][t]):.6f},"
                             f"{float(s['mean_diag'][t]):.6f}\n")

    official = None
    official_per_task = []
    if args.official_b0_root:
        official_root = pathlib.Path(args.official_b0_root).resolve()
        official = collect_official_b0(official_root, nepochs=int(args.stage.replace("ep", "")))
        with open(out / "OFFICIAL_B0_30EP.csv", "w", encoding="utf-8") as fh:
            fh.write("seed,A_last,A_inc,Forget,acc_tag_path,acc_tag_sha256,meta_path,meta_sha256\n")
            for r in official["per_seed"]:
                fh.write(f"{r['seed']},{r['A_last']:.6f},{r['A_inc']:.6f},{r['Forget']:.6f},"
                         f"{r['acc_tag_path']},{r['acc_tag_sha256']},{r['meta_path']},{r['meta_sha256']}\n")
        for t in TASKS:
            of = official["final_task_mean"][t]
            rf = arm_summary["H6-RESET"]["final_task_mean"][t]
            cf = arm_summary["H6-IUSM"]["final_task_mean"][t]
            od = official["diag_task_mean"][t]
            rd = arm_summary["H6-RESET"]["diag_task_mean"][t]
            cd = arm_summary["H6-IUSM"]["diag_task_mean"][t]
            official_per_task.append({
                "task": t, "official_final": of, "reset_final": rf, "iusm_final": cf,
                "delta_reset_official": rf - of, "delta_iusm_official": cf - of,
                "official_diag": od, "reset_diag": rd, "iusm_diag": cd,
            })
        with open(out / "OFFICIAL_PER_TASK.csv", "w", encoding="utf-8") as fh:
            fh.write("task,official_final,reset_final,iusm_final,delta_reset_official,"
                     "delta_iusm_official,official_diag,reset_diag,iusm_diag\n")
            for r in official_per_task:
                fh.write("{task},{official_final:.6f},{reset_final:.6f},{iusm_final:.6f},"
                         "{delta_reset_official:+.6f},{delta_iusm_official:+.6f},"
                         "{official_diag:.6f},{reset_diag:.6f},{iusm_diag:.6f}\n".format(**r))
        comparison = []
        for arm in ARMS:
            row = {"arm": arm}
            for k in ("A_last", "A_inc", "Forget"):
                row[f"official_{k}"] = official[k]["mean"]
                row[f"arm_{k}"] = arm_summary[arm][k]["mean"]
                row[f"delta_{k}"] = arm_summary[arm][k]["mean"] - official[k]["mean"]
            comparison.append(row)
        with open(out / "OFFICIAL_COMPARISON.csv", "w", encoding="utf-8") as fh:
            fh.write("arm,official_A_last,arm_A_last,delta_A_last,official_A_inc,arm_A_inc,"
                     "delta_A_inc,official_Forget,arm_Forget,delta_Forget\n")
            for r in comparison:
                fh.write("{arm},{official_A_last:.6f},{arm_A_last:.6f},{delta_A_last:+.6f},"
                         "{official_A_inc:.6f},{arm_A_inc:.6f},{delta_A_inc:+.6f},"
                         "{official_Forget:.6f},{arm_Forget:.6f},{delta_Forget:+.6f}\n".format(**r))
        official["vs_arms"] = {
            "H6-RESET": {
                k: arm_summary["H6-RESET"][k]["mean"] - official[k]["mean"]
                for k in ("A_last", "A_inc", "Forget")
            },
            "H6-IUSM": {
                k: arm_summary["H6-IUSM"][k]["mean"] - official[k]["mean"]
                for k in ("A_last", "A_inc", "Forget")
            },
        }
        official["vs_arms"]["H6-RESET"]["final_task_delta"] = [
            arm_summary["H6-RESET"]["final_task_mean"][t] - official["final_task_mean"][t]
            for t in TASKS
        ]
        official["vs_arms"]["H6-IUSM"]["final_task_delta"] = [
            arm_summary["H6-IUSM"]["final_task_mean"][t] - official["final_task_mean"][t]
            for t in TASKS
        ]
        with open(out / "OFFICIAL_B0_30EP.json", "w", encoding="utf-8") as fh:
            json.dump(official, fh, indent=2, sort_keys=True, ensure_ascii=False)
            fh.write("\n")

    reset = arm_summary["H6-RESET"]
    iusm = arm_summary["H6-IUSM"]
    gate = {
        "analysis_stage": args.stage,
        "n_runs": 6,
        "arms": {"H6-RESET": reset, "H6-IUSM": iusm},
        "criteria": {
            "A_last_mean_improved": iusm["A_last"]["mean"] > reset["A_last"]["mean"],
            "A_inc_mean_improved": iusm["A_inc"]["mean"] > reset["A_inc"]["mean"],
            "Forget_not_worse": iusm["Forget"]["mean"] <= reset["Forget"]["mean"],
            "paired_A_last_seed_count": sum(
                1 for s in (0, 1, 2) if runs["H6-IUSM"][s]["A_last"] > runs["H6-RESET"][s]["A_last"]),
            "paired_A_last_seed_fraction": sum(
                1 for s in (0, 1, 2) if runs["H6-IUSM"][s]["A_last"] > runs["H6-RESET"][s]["A_last"]) / 3.0,
            "min_task_delta_final": min(r["delta_final"] for r in per_task),
            "max_task_delta_final": max(r["delta_final"] for r in per_task),
        },
    }
    a_last = gate["criteria"]["A_last_mean_improved"]
    a_inc = gate["criteria"]["A_inc_mean_improved"]
    forget = gate["criteria"]["Forget_not_worse"]
    seed_ok = gate["criteria"]["paired_A_last_seed_count"] >= 2
    task_sanity = gate["criteria"]["min_task_delta_final"] >= -1.0
    gate["criteria"]["task_sanity_bound_-1pt"] = bool(task_sanity)
    gate["core_gate_pass"] = bool(a_last and a_inc and forget and seed_ok and task_sanity)

    # Archived H6 30ep, exact Stage-1C H6_eff config (config hash 2d93...).
    hist_path = pathlib.Path(args.historical_h6).resolve()
    hist = load_json(hist_path)
    hist_seeds = sorted(hist, key=int)
    if hist_seeds != ["0", "1", "2"]:
        raise RuntimeError(f"historical H6: expected seeds 0/1/2, got {hist_seeds}")
    hist_arm = {}
    for k in ("A_last", "A_inc", "Forget"):
        vals = [float(hist[s][k]) for s in hist_seeds]
        hist_arm[k] = {"mean": mean(vals), "sd": sd(vals), "values": vals}
    hist_final_task_mean = [
        mean([float(hist[s]["final"][t]) for s in hist_seeds]) for t in TASKS
    ]
    hist_arm["final_task_mean"] = hist_final_task_mean
    hist_arm["diag_task_mean"] = [mean([float(hist[s]["task_end"][t]) for s in hist_seeds]) for t in TASKS]
    hist_deltas = {
        k: (0.0 if abs(float(iusm[k]["mean"]) - float(hist_arm[k]["mean"])) < 1e-9
            else float(iusm[k]["mean"]) - float(hist_arm[k]["mean"]))
        for k in ("A_last", "A_inc", "Forget")
    }
    hist_seed_a_last = sum(
        1 for s in hist_seeds
        if float(runs["H6-IUSM"][int(s)]["A_last"]) > float(hist[s]["A_last"]))
    hist_seed_a_inc = sum(
        1 for s in hist_seeds
        if float(runs["H6-IUSM"][int(s)]["A_inc"]) > float(hist[s]["A_inc"]))
    reset_hist_max_abs_final = max(
        abs(float(runs["H6-RESET"][int(s)]["mean_final"][t]) - float(hist[s]["final"][t]))
        for s in hist_seeds for t in TASKS)
    reset_hist_metric_max_abs = max(
        abs(float(runs["H6-RESET"][int(s)][k]) - float(hist[s][k]))
        for s in hist_seeds for k in ("A_last", "A_inc", "Forget"))
    historical = {
        "path": str(hist_path),
        "sha256": sha256(hist_path),
        "scope": "Stage-1C H6_eff 30ep, seeds 0/1/2; config hash 2d93f81d692d...",
        "H6_30ep": hist_arm,
        "IUSM_minus_H6_30ep": hist_deltas,
        "paired_A_last_seed_count_vs_hist": hist_seed_a_last,
        "paired_A_inc_seed_count_vs_hist": hist_seed_a_inc,
        "reset_matches_hist_max_abs_final": reset_hist_max_abs_final,
        "reset_matches_hist_max_abs_metrics": reset_hist_metric_max_abs,
        "reset_matches_hist_exactly": bool(reset_hist_max_abs_final == 0.0 and reset_hist_metric_max_abs == 0.0),
        "historical_positive": bool(
            hist_deltas["A_last"] > 0 and hist_deltas["A_inc"] > 0 and hist_deltas["Forget"] <= 0),
    }
    with open(out / "HISTORICAL_H6.json", "w", encoding="utf-8") as fh:
        json.dump({"source_path": str(hist_path), "sha256": sha256(hist_path),
                   "per_seed": hist}, fh, indent=2, sort_keys=True, ensure_ascii=False)
        fh.write("\n")
    with open(out / "HISTORICAL_H6.csv", "w", encoding="utf-8") as fh:
        fh.write("seed,hist_A_last,reset_A_last,iusm_A_last,hist_A_inc,reset_A_inc,iusm_A_inc,hist_Forget,reset_Forget,iusm_Forget\n")
        for s in hist_seeds:
            h = hist[s]
            b = runs["H6-RESET"][int(s)]
            c = runs["H6-IUSM"][int(s)]
            fh.write(f"{s},{float(h['A_last']):.6f},{float(b['A_last']):.6f},{float(c['A_last']):.6f},"
                     f"{float(h['A_inc']):.6f},{float(b['A_inc']):.6f},{float(c['A_inc']):.6f},"
                     f"{float(h['Forget']):.6f},{float(b['Forget']):.6f},{float(c['Forget']):.6f}\n")
    hist_task_rows = []
    for t in TASKS:
        h = hist_final_task_mean[t]
        rf = arm_summary["H6-RESET"]["final_task_mean"][t]
        cf = arm_summary["H6-IUSM"]["final_task_mean"][t]
        hist_task_rows.append({"task": t, "hist_final": h, "reset_final": rf,
                               "iusm_final": cf, "delta_reset_hist": rf - h,
                               "delta_iusm_hist": cf - h})
    with open(out / "HISTORICAL_PER_TASK.csv", "w", encoding="utf-8") as fh:
        fh.write("task,hist_final,reset_final,iusm_final,delta_reset_hist,delta_iusm_hist\n")
        for r in hist_task_rows:
            fh.write("{task},{hist_final:.6f},{reset_final:.6f},{iusm_final:.6f},"
                     "{delta_reset_hist:+.6f},{delta_iusm_hist:+.6f}\n".format(**r))

    # IUSM lifecycle audit, derived from actual event logs.
    lifecycle = []
    for seed in (0, 1, 2):
        s = runs["H6-IUSM"][seed]
        audit_path = pathlib.Path(s["_summary_path"]).parent / "iusm_audit.jsonl"
        recs = [json.loads(x) for x in audit_path.read_text(encoding="utf-8").splitlines() if x.strip()]
        saves = [r for r in recs if r.get("event") == "save"]
        restores = [r for r in recs if r.get("event") == "restore"]
        skipped = [r for r in recs if r.get("event") == "restore_skipped"]
        lifecycle.append({
            "seed": seed,
            "audit_path": str(audit_path),
            "n_events": len(recs),
            "saves": len(saves),
            "restores": len(restores),
            "restore_skipped": len(skipped),
            "save_tasks": [int(r["task"]) for r in saves],
            "restore_tasks": [int(r["task"]) for r in restores],
            "restore_from_tasks": [int(r["from_task"]) for r in restores],
            "n_state_params": sorted({int(r["n_state_params"]) for r in saves}),
            "n_state_tensors": sorted({int(r["n_state_tensors"]) for r in saves}),
            "checksums_match": all(
                r.get("state_checksum") == r.get("restored_checksum") for r in restores),
            "all_state_files_exist": all(pathlib.Path(r["state_file"]).is_file() for r in saves),
        })
    gate["iusm_lifecycle"] = {
        "seeds": lifecycle,
        "saves_10_restores_9": all(x["saves"] == 10 and x["restores"] == 9 for x in lifecycle),
        "all_checksums_match": all(x["checksums_match"] for x in lifecycle),
        "all_state_files_exist": all(x["all_state_files_exist"] for x in lifecycle),
        "backbone_params": 62,
        "optimizer_total_params": 72,
    }
    gate["historical_h6_30ep"] = historical
    if official is not None:
        gate["official_b0_30ep"] = official
        gate["official_b0_protocol"] = {
            "same_seeds": [0, 1, 2],
            "same_nepochs": 30,
            "same_dataset": "CIFAR-100 B0-Inc10",
            "same_validation": "train-val (validation=0.1)",
            "same_readout": "official bicyc.eval()",
            "official_code_commit": official.get("code_commit"),
            "official_hyperparameters": {
                "approach": "bicyc",
                "lambda_bi": 5.0,
                "lambda_cycle": 2.0,
                "lr": 0.1,
                "lr_backbone": 0.01,
                "batch_size": 256,
                "S": 64,
            },
            "strict_same_hyperparameters": False,
            "note": "official BiCyC B0 reference: same data/task/epoch/eval and seeds, but official code and official hyperparameters; not a same-hyperparameter ablation of H6.",
            "reset_positive_vs_official": bool(
                arm_summary["H6-RESET"]["A_last"]["mean"] > official["A_last"]["mean"]
                and arm_summary["H6-RESET"]["A_inc"]["mean"] > official["A_inc"]["mean"]),
            "iusm_positive_vs_official": bool(
                arm_summary["H6-IUSM"]["A_last"]["mean"] > official["A_last"]["mean"]
                and arm_summary["H6-IUSM"]["A_inc"]["mean"] > official["A_inc"]["mean"]),
        }
        bench_advantage = bool(
            iusm["A_last"]["mean"] > official["A_last"]["mean"]
            and iusm["A_inc"]["mean"] > official["A_inc"]["mean"]
            and iusm["Forget"]["mean"] <= official["Forget"]["mean"] + 0.1
        )
        gate["benchmark_reference"] = {
            "status": "BENCHMARK_REFERENCE_ADVANTAGE" if bench_advantage
            else "BENCHMARK_NOT_ESTABLISHED",
            "scope": "H6_eff/IUSM whole-configuration observation vs Official BiCyC B0 30ep",
            "strict_same_hyperparameters": False,
            "metrics": {
                "IUSM_minus_official": {
                    k: arm_summary["H6-IUSM"][k]["mean"] - official[k]["mean"]
                    for k in ("A_last", "A_inc", "Forget")
                },
                "RESET_minus_official": {
                    k: arm_summary["H6-RESET"][k]["mean"] - official[k]["mean"]
                    for k in ("A_last", "A_inc", "Forget")
                },
            },
            "forget_tie_tolerance": 0.1,
            "note": "This status is about the whole H6_eff configuration, not an IUSM mechanism gain; it does not override the paired IUSM gate.",
        }
    else:
        gate["benchmark_reference"] = {
            "status": "BENCHMARK_NOT_ESTABLISHED",
            "reason": "official B0 reference not supplied",
            "strict_same_hyperparameters": False,
        }
    gate["all_commits"] = sorted({r["commit"] for r in rows})
    gate["source_identity_ok"] = len(gate["all_commits"]) == 1
    if not gate["source_identity_ok"]:
        gate["core_gate_pass"] = False
        gate["verdict"] = "NO-GO"
        gate["next_action"] = "stop: mixed source commits"
    elif gate["core_gate_pass"] and historical["historical_positive"]:
        gate["verdict"] = "PASS_30EP"
        gate["next_action"] = "submit complete evidence; request 200ep authorization"
    elif gate["core_gate_pass"]:
        gate["verdict"] = "MIXED"
        gate["next_action"] = "Brain decides from per-task matrix; do not auto-start 200ep"
    else:
        gate["verdict"] = "NO-GO"
        gate["next_action"] = "stop this implementation; no tuning"

    gate["verdicts"] = {
        "iusm_incremental_gate": gate["verdict"],
        "benchmark_reference": gate["benchmark_reference"]["status"],
        "h6_eff_configuration_long_term": "PENDING_200EP",
    }

    with open(out / "GATE.json", "w", encoding="utf-8") as fh:
        json.dump(gate, fh, indent=2, sort_keys=True, ensure_ascii=False)
        fh.write("\n")
    with open(out / "summary.json", "w", encoding="utf-8") as fh:
        json.dump({
            "stage": args.stage,
            "verdict": gate["verdict"],
            "core_gate_pass": gate["core_gate_pass"],
            "A_last": {"reset": reset["A_last"], "iusm": iusm["A_last"]},
            "A_inc": {"reset": reset["A_inc"], "iusm": iusm["A_inc"]},
            "Forget": {"reset": reset["Forget"], "iusm": iusm["Forget"]},
            "criteria": gate["criteria"],
            "historical_h6_30ep": historical,
            "official_b0_30ep": official,
            "official_b0_protocol": gate.get("official_b0_protocol"),
            "benchmark_reference": gate.get("benchmark_reference"),
            "verdicts": gate.get("verdicts"),
            "iusm_lifecycle": gate["iusm_lifecycle"],
            "commits": gate["all_commits"],
        }, fh, indent=2, sort_keys=True, ensure_ascii=False)
        fh.write("\n")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 3, figsize=(11, 3.6))
        colors = ["#6b7280", "#9ca3af", "#2563eb"]
        for i, key in enumerate(("A_last", "A_inc", "Forget")):
            vals = [hist_arm[key]["mean"], reset[key]["mean"], iusm[key]["mean"]]
            errs = [hist_arm[key]["sd"], reset[key]["sd"], iusm[key]["sd"]]
            ax[i].bar(["H6-30ep", "RESET", "IUSM"], vals, yerr=errs, capsize=3, color=colors)
            ax[i].set_title(key)
            ax[i].grid(axis="y", alpha=0.25)
        fig.tight_layout()
        fig.savefig(out / "fig_arms.png", dpi=180)
        plt.close(fig)

        if official is not None:
            fig, ax = plt.subplots(1, 3, figsize=(11, 3.6))
            colors = ["#6b7280", "#9ca3af", "#2563eb"]
            for i, key in enumerate(("A_last", "A_inc", "Forget")):
                vals = [official[key]["mean"], reset[key]["mean"], iusm[key]["mean"]]
                errs = [official[key]["sd"], reset[key]["sd"], iusm[key]["sd"]]
                ax[i].bar(["Official B0", "H6-RESET", "H6-IUSM"], vals, yerr=errs,
                          capsize=3, color=colors)
                ax[i].set_title(key)
                ax[i].grid(axis="y", alpha=0.25)
            fig.tight_layout()
            fig.savefig(out / "fig_official_compare.png", dpi=180)
            plt.close(fig)

        fig, ax = plt.subplots(figsize=(10, 3.6))
        x = np.arange(10)
        ax.bar(x - 0.18, [r["delta_final"] for r in per_task], width=0.36,
               label="IUSM - RESET", color="#2563eb")
        ax.bar(x + 0.18, [r["delta_iusm_hist"] for r in hist_task_rows], width=0.36,
               label="IUSM - H6 30ep", color="#9ca3af")
        ax.axhline(0, color="black", linewidth=0.8)
        ax.set_xticks(x)
        ax.set_xlabel("task")
        ax.set_ylabel("difference (points)")
        ax.set_title("Per-task final accuracy differences")
        ax.legend()
        ax.grid(axis="y", alpha=0.25)
        fig.tight_layout()
        fig.savefig(out / "fig_per_task_delta.png", dpi=180)
        plt.close(fig)
    except Exception as exc:
        print(f"[aggregate30] figure generation skipped: {exc}")

    print("[aggregate30]", json.dumps({
        "verdict": gate["verdict"],
        "verdicts": gate.get("verdicts"),
        "A_last": [reset["A_last"]["mean"], iusm["A_last"]["mean"]],
        "A_inc": [reset["A_inc"]["mean"], iusm["A_inc"]["mean"]],
        "Forget": [reset["Forget"]["mean"], iusm["Forget"]["mean"]],
        "hist_deltas": hist_deltas,
        "official_deltas": official["vs_arms"] if official is not None else None,
        "official_means": {
            "A_last": official["A_last"]["mean"],
            "A_inc": official["A_inc"]["mean"],
            "Forget": official["Forget"]["mean"],
        } if official is not None else None,
        "reset_matches_hist_exactly": historical["reset_matches_hist_exactly"],
        "lifecycle_ok": gate["iusm_lifecycle"]["saves_10_restores_9"],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

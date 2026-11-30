#!/usr/bin/env python
"""Run a grid of LEBT x APG search configurations on the server.

Each config is one 30-epoch/task run.  The script only orchestrates; the
official training entry point and the frozen archived args are reused verbatim.
It never writes into the official baseline directories.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_ARCHIVED = "/data/hxz/official_repro/BiCyc/results_cf_lbi1/cifar100_icarl_bicyc_official_cf_lbi1_utv_s1993/args-2026-11-25-21-51-15.txt"
DEFAULT_PYTHON = "/home/hxz/miniconda3/envs/jittor_env/bin/python"


def load_archived(path):
    with open(path, "r", encoding="utf-8") as fh:
        d = json.load(fh)
    keys = [
        "lamb", "lambda_bi", "lambda_cycle", "lambda_pair",
        "alpha", "beta", "nepochs", "batch_size", "S",
        "num_tasks", "nc_first_task", "lr", "weight_decay",
        "lr_backbone", "lr_adapter", "momentum", "clipping",
        "normalize", "rotation", "pair_preserve", "use_test_as_val",
        "distillation", "classifier", "criterion",
    ]
    return {k: d[k] for k in keys}


def build_command(cfg, seed, gpu, archived, results_root, stop_at_task,
                  nepochs, python_bin):
    name = cfg["name"]
    approach = cfg.get("approach", "bicyc_lebt_apg")
    exp = f"{name}_s{seed}"
    run_dir = os.path.join(results_root, "raw_logs", exp)
    os.makedirs(run_dir, exist_ok=True)
    os.makedirs(os.path.join(results_root, "args"), exist_ok=True)

    cmd = [
        python_bin, "src/main_incremental.py",
        "--approach", approach,
        "--datasets", "cifar100_icarl",
        "--num-tasks", str(archived["num_tasks"]),
        "--nc-first-task", str(archived["nc_first_task"]),
        "--nepochs", str(nepochs),
        "--batch-size", str(archived["batch_size"]),
        "--criterion", str(archived["criterion"]),
        "--classifier", str(archived["classifier"]),
        "--S", str(archived["S"]),
        "--lamb", str(archived["lamb"]),
        "--lr", str(archived["lr"]),
        "--weight-decay", str(archived["weight_decay"]),
        "--distillation", str(archived["distillation"]),
        "--lambda-bi", str(cfg.get("lambda_bi", archived["lambda_bi"])),
        "--lambda-cycle", str(cfg.get("lambda_cycle", archived["lambda_cycle"])),
        "--lambda-pair", str(cfg.get("lambda_pair", archived["lambda_pair"])),
        "--alpha", str(cfg.get("alpha", archived["alpha"])),
        "--beta", str(cfg.get("beta", archived["beta"])),
        "--lr-backbone", str(archived["lr_backbone"]),
        "--lr-adapter", str(archived["lr_adapter"]),
        "--momentum", str(archived["momentum"]),
        "--clipping", str(archived["clipping"]),
        "--num-workers", str(cfg.get("num_workers", 4)),
        "--seed", str(seed),
        "--exp-name", exp + "/",
        "--results-path", os.path.join(results_root, "raw_logs"),
    ]
    if archived.get("pair_preserve"):
        cmd.append("--pair-preserve")
    if archived.get("normalize"):
        cmd.append("--normalize")
    if archived.get("rotation"):
        cmd.append("--rotation")
    if archived.get("use_test_as_val"):
        cmd.append("--use-test-as-val")
    if stop_at_task is not None:
        cmd += ["--stop-at-task", str(stop_at_task)]

    apg_mode = cfg.get("apg_mode")
    if apg_mode:
        cmd += [
            "--apg-mode", apg_mode,
            "--apg-beta", str(cfg.get("beta", 1.0)),
            "--apg-seed", str(seed),
            "--apg-horizon-tasks", str(cfg.get("horizon_tasks", 1.0)),
            "--apg-stage", "R1S4",
            "--apg-diag-path", os.path.join(results_root, "apg_diag", exp + ".jsonl"),
        ]

    env = os.environ.copy()
    env.update({
        "PYTHONUNBUFFERED": "1",
        "CUDA_VISIBLE_DEVICES": str(gpu),
        "PYTHONPATH": os.environ.get("RUN_PYTHONPATH", "shims:src"),
        "LD_LIBRARY_PATH": os.environ.get(
            "RUN_LD_LIBRARY_PATH", "/home/hxz/miniconda3/envs/jittor_env/lib"),
    })
    if cfg.get("lebt", True):
        env.update({
            "GLIA_VAR": "lebt",
            "GLIA_LEBT_SHARED": "1",
            "GLIA_LAMBDA_BI": "1",
            "GLIA_LEBT_R1": "off",
            "GLIA_LEBT_SHADOW": "1",
            "GLIA_GLIAL": "off",
        })
        env["GLIA_DIAG_PATH"] = os.path.join(results_root, "lebt_diag", exp + ".jsonl")
    else:
        env["GLIA_VAR"] = "base"
    for k, v in (cfg.get("env") or {}).items():
        env[str(k)] = str(v)

    return cmd, env, run_dir


def run_one(cfg, seed, gpu, archived, results_root, stop_at_task, nepochs,
            python_bin):
    cmd, env, run_dir = build_command(
        cfg, seed, gpu, archived, results_root, stop_at_task, nepochs, python_bin)
    with open(os.path.join(results_root, "args", f"{cfg['name']}_s{seed}.cmd.txt"),
              "w", encoding="utf-8") as fh:
        fh.write(" ".join(cmd) + "\n")
    log_path = os.path.join(run_dir, "stdout.log")
    t0 = time.time()
    with open(log_path, "w", encoding="utf-8") as log:
        proc = subprocess.run(cmd, cwd=REPO_ROOT, env=env, stdout=log,
                              stderr=subprocess.STDOUT)
    return {
        "name": cfg["name"], "seed": seed, "gpu": gpu, "returncode": proc.returncode,
        "seconds": round(time.time() - t0, 1), "log": log_path,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--configs", required=True)
    ap.add_argument("--seeds", default="1993")
    ap.add_argument("--gpu-ids", default="0 1 2 3 4 5 6 7")
    ap.add_argument("--results-root", default=os.path.join(REPO_ROOT, "results", "LEBT_APG_SEARCH"))
    ap.add_argument("--archived-args", default=DEFAULT_ARCHIVED)
    ap.add_argument("--python-bin", default=os.environ.get("PYTHON_BIN", DEFAULT_PYTHON))
    ap.add_argument("--stop-at-task", type=int, default=None)
    ap.add_argument("--nepochs", type=int, default=30)
    ap.add_argument("--max-workers", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    with open(args.configs, "r", encoding="utf-8") as fh:
        configs = json.load(fh)
    seeds = [int(x) for x in args.seeds.split()]
    gpus = [int(x) for x in args.gpu_ids.split()]
    archived = load_archived(args.archived_args)
    os.makedirs(args.results_root, exist_ok=True)
    for sub in ("raw_logs", "args", "metrics", "apg_diag", "lebt_diag", "tables", "logs"):
        os.makedirs(os.path.join(args.results_root, sub), exist_ok=True)

    jobs = []
    for seed in seeds:
        for cfg in configs:
            jobs.append((cfg, seed))
    if args.dry_run:
        for i, (cfg, seed) in enumerate(jobs):
            cmd, env, _ = build_command(
                cfg, seed, gpus[i % len(gpus)], archived, args.results_root,
                args.stop_at_task, args.nepochs, args.python_bin)
            print(f"[{cfg['name']}_s{seed}] CUDA_VISIBLE_DEVICES={gpus[i % len(gpus)]} " + " ".join(cmd))
        return 0

    max_workers = args.max_workers or len(gpus)
    results = []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futs = {}
        for i, (cfg, seed) in enumerate(jobs):
            gpu = gpus[i % len(gpus)]
            fut = pool.submit(run_one, cfg, seed, gpu, archived, args.results_root,
                              args.stop_at_task, args.nepochs, args.python_bin)
            futs[fut] = (cfg["name"], seed)
        for fut in as_completed(futs):
            name, seed = futs[fut]
            try:
                rec = fut.result()
            except Exception as exc:
                rec = {"name": name, "seed": seed, "returncode": -999, "error": repr(exc)}
            results.append(rec)
            print(json.dumps(rec, ensure_ascii=False), flush=True)

    out = os.path.join(args.results_root, "logs", "run_summary.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2)
    failed = [r for r in results if r.get("returncode") != 0]
    print(f"finished {len(results)} runs, failed={len(failed)}; summary={out}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""R1-FULL-F: Teacher-Target Adaptation x D-Path Stability (30ep).

2x2 design (A fixed at T05's setting):

    arm      early D/A   late D/A    teacher BN
    T0        1 / 1       3.05/3.05   frozen
    TD        5 / 1       5   /3.05   frozen
    T0-BN     1 / 1       3.05/3.05   adapted
    TD-BN     5 / 1       5   /3.05   adapted

``official`` is the external baseline (plain BiCyC, no LEBT/APG, no GLIA env).

T05's effective lambda_bi is 2.95 * 0.339 = 1.000 for tasks 1-4 and
2.95 * 1.0339 = 3.050005 for tasks 5-9, so a late target of 5 corresponds to
lambda_*_late = 5 / 3.050005 = 1.6393415.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "src"
DEFAULT_PYTHON = "/home/hxz/miniconda3/envs/jittor_env/bin/python"
DEFAULT_LD = "/home/hxz/miniconda3/envs/jittor_env/lib"
DEFAULT_DATA = "/data/hxz/official_repro/BiCyc_btapg_r1s/data/cifar100"

LATE_EFF = 2.95 * 1.0339          # 3.050005
LATE_MULT = 5.0 / LATE_EFF        # 1.6393415 -> effective 5.0

LOW = {"GLIA_LAMBDA_D_EARLY": "1", "GLIA_LAMBDA_A_EARLY": "1",
       "GLIA_LAMBDA_D_LATE": "1", "GLIA_LAMBDA_A_LATE": "1"}
HIGH = {"GLIA_LAMBDA_D_EARLY": "5", "GLIA_LAMBDA_A_EARLY": "1",
        "GLIA_LAMBDA_D_LATE": f"{LATE_MULT:.7f}", "GLIA_LAMBDA_A_LATE": "1"}

ARMS = {
    "official": {},
    "T0": dict(LOW),
    "TD": dict(HIGH),
    "T0-BN": dict(LOW, **{"GLIA_TEACHER_BN_ADAPT": "1"}),
    "TD-BN": dict(HIGH, **{"GLIA_TEACHER_BN_ADAPT": "1"}),
}

COMMON = [
    "--datasets", "cifar100_icarl", "--num-tasks", "10", "--nc-first-task", "10",
    "--batch-size", "256", "--criterion", "ce",
    "--classifier", "bayes", "--S", "64", "--lr", "0.1",
    "--weight-decay", "0.0005", "--normalize", "--rotation",
    "--distillation", "projected_bi", "--lambda-cycle", "2.0",
    "--lr-backbone", "0.01", "--lr-adapter", "0.01", "--momentum", "0.9",
    "--clipping", "1", "--pair-preserve", "--lambda-pair", "0.05",
    "--alpha", "1.0", "--beta", "1.0", "--num-workers", "4", "--log", "disk",
]


def sha256(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def exp_name(arm: str, seed: int, nepochs: int) -> str:
    return f"R1F{nepochs}_{arm.upper()}_s{seed}"


def build(arm: str, seed: int, nepochs: int, outroot: pathlib.Path,
          num_tasks: int = 10, env_override: dict | None = None):
    exp = exp_name(arm, seed, nepochs)
    argv = ["--approach", "bicyc" if arm == "official" else "bicyc_lebt_apg",
            *COMMON, "--num-tasks", str(num_tasks),
            "--nepochs", str(nepochs), "--seed", str(seed),
            "--exp-name", exp, "--results-path", str(outroot / "raw_logs")]
    env = {
        "PYTHONUNBUFFERED": "1",
        "PYTHONPATH": str(SRC),
        "LD_LIBRARY_PATH": DEFAULT_LD,
    }
    if arm == "official":
        argv += ["--lamb", "5.0", "--lambda-bi", "5.0"]
    else:
        if arm not in ARMS:
            raise ValueError(arm)
        argv += [
            "--lamb", "1.0", "--lambda-bi", "2.95",
            "--apg-mode", "lebt_apg_transport_aware", "--apg-beta", "1.0",
            "--apg-seed", str(seed), "--apg-horizon-tasks", "1.0",
            "--apg-stage", f"R1F{nepochs}",
            "--apg-diag-path", str(outroot / "apg_diag" / f"{exp}.jsonl"),
        ]
        env.update({
            "GLIA_VAR": "lebt", "GLIA_GLIAL": "off",
            "GLIA_LEBT_SHARED": "1", "GLIA_LAMBDA_BI": "1",
            "GLIA_LEBT_START_TASK": "5", "GLIA_LEBT_R1": "off",
            "GLIA_LEBT_SHADOW": "1",
            "GLIA_LEBT_LAMBDA_TASK_SCALES":
                "0.339,0.339,0.339,0.339,0.339,1.0339,1.0339,1.0339,1.0339,1.0339",
            "GLIA_LEBT_K": "8", "GLIA_LEBT_N": "512", "GLIA_LEBT_TAU": "0.5",
            "GLIA_LEBT_FLOOR_A": "0.15", "GLIA_LEBT_FLOOR_D": "0.15",
            "GLIA_LEBT_BRIDGE_D": "0.55", "GLIA_LEBT_CA_WIDTH": "0.7",
            "GLIA_LEBT_OV_WIDTH": "1.0", "GLIA_LEBT_SHUFFLE": "0",
            "GLIA_LEBT_SEED": "1993", "GLIA_LEBT_LAA": "off",
            "GLIA_TCTC_GEOM": "0", "GLIA_APG_START_TASK": "5",
            "GLIA_APG_BLEND": "0.25", "GLIA_APG_OLD_PROJ": "0.75",
            "GLIA_APG_OLD_MIX": "0.75", "GLIA_APG_OLD_K": "16",
            "GLIA_APG_TOPK": "0", "GLIA_APG_FREE_GAIN": "0.5",
            "GLIA_APG_REFRESH": "10",
            # unified evaluation: Official readout is the only primary matrix
            "GLIA_EVAL_PRIMARY": "official",
            "GLIA_DUAL_READOUT_PATH": str(outroot / "dual_readout" / f"{exp}.jsonl"),
            "GLIA_CLASS_ACC_PATH": str(outroot / "class_acc" / f"{exp}.jsonl"),
            "GLIA_LOSS_PROBE_PATH": str(outroot / "loss_probe" / f"{exp}.jsonl"),
            "GLIA_GRAD_PROBE_PATH": str(outroot / "grad_probe" / f"{exp}.jsonl"),
            "GLIA_GRAD_DECOMP_PATH": str(outroot / "grad_decomp" / f"{exp}.jsonl"),
            "GLIA_TEACHER_BN_PATH": str(outroot / "teacher_bn" / f"{exp}.jsonl"),
            "GLIA_PROBE_EVERY": "40",
            "GLIA_DIAG_PATH": str(outroot / "lebt_diag" / f"{exp}.jsonl"),
            "GLIA_APG_DIAG_PATH": str(outroot / "apg_diag" / f"{exp}.jsonl"),
            "GLIA_CHECKPOINT_DIR": str(outroot / "checkpoints" / exp),
            "GLIA_CHECKPOINT_TASKS": "1,4,5,9",
            "GLIA_PRINT_DIRECTION": "1",
        })
        env.update({k: v for k, v in ARMS[arm].items() if k != "GLIA_TEACHER_BN_ADAPT"})
        if "GLIA_TEACHER_BN_ADAPT" in ARMS[arm]:
            env["GLIA_TEACHER_BN_ADAPT"] = "1"
    if env_override:
        env.update({str(k): str(v) for k, v in env_override.items()})
    return exp, argv, env


def run_worker(arm: str, seed: int, nepochs: int, gpu: int,
               data_root: pathlib.Path, outroot: pathlib.Path,
               num_tasks: int = 10, env_override: dict | None = None):
    exp, argv, env = build(arm, seed, nepochs, outroot,
                           num_tasks=num_tasks, env_override=env_override)
    os.environ.update(env)
    os.environ["CUDA_VISIBLE_DEVICES"] = str(gpu)
    os.chdir(ROOT)
    sys.path.insert(0, str(SRC))
    from datasets.dataset_config import dataset_config
    dataset_config["cifar100_icarl"]["path"] = str(data_root)
    import main_incremental
    print(f"[R1F] arm={arm} seed={seed} nepochs={nepochs} gpu={gpu} exp={exp}",
          flush=True)
    print(f"[R1F] D/A: {json.dumps(ARMS.get(arm, {}))} "
          f"bn_adapt={env.get('GLIA_TEACHER_BN_ADAPT', '0')}", flush=True)
    main_incremental.main(argv)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True, choices=list(ARMS))
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--nepochs", type=int, default=30)
    ap.add_argument("--gpu", type=int, default=1)
    ap.add_argument("--data-root", default=DEFAULT_DATA)
    ap.add_argument("--results-root", required=True)
    ap.add_argument("--worker", action="store_true")
    ap.add_argument("--num-tasks", type=int, default=10,
                    help="smoke tests only; the R1-FULL-F matrix always uses 10")
    ap.add_argument("--env-override", default="",
                    help="smoke tests only: JSON object of extra env vars")
    args = ap.parse_args()
    env_override = json.loads(args.env_override) if args.env_override else None
    outroot = pathlib.Path(args.results_root).expanduser().resolve()
    data_root = pathlib.Path(args.data_root).expanduser().resolve()
    for sub in ("raw_logs", "args", "metrics", "apg_diag", "lebt_diag",
                "dual_readout", "class_acc", "loss_probe", "grad_probe",
                "grad_decomp", "teacher_bn", "checkpoints", "logs"):
        (outroot / sub).mkdir(parents=True, exist_ok=True)
    if args.worker:
        return run_worker(args.arm, args.seed, args.nepochs, args.gpu,
                          data_root, outroot, num_tasks=args.num_tasks,
                          env_override=env_override)

    exp, argv, env = build(args.arm, args.seed, args.nepochs, outroot,
                           num_tasks=args.num_tasks, env_override=env_override)
    (outroot / "args" / f"{exp}.json").write_text(
        json.dumps({"arm": args.arm, "seed": args.seed, "nepochs": args.nepochs,
                    "num_tasks": args.num_tasks,
                    "argv": argv, "env": env, "python": sys.executable,
                    "root": str(ROOT),
                    "src_sha256": sha256(SRC / "main_incremental.py"),
                    "bicyc_lebt_sha256": sha256(SRC / "approach" / "bicyc_lebt.py"),
                    "bicyc_apg_sha256": sha256(SRC / "approach" / "bicyc_apg.py"),
                    "bicyc_lebt_apg_sha256": sha256(SRC / "approach" / "bicyc_lebt_apg.py"),
                    "bicyc_sha256": sha256(SRC / "approach" / "bicyc.py"),
                    "git_head": subprocess.run(
                        ["git", "rev-parse", "HEAD"], cwd=ROOT,
                        capture_output=True, text=True).stdout.strip()},
                   indent=2), encoding="utf-8")
    log = outroot / "logs" / f"{exp}.stdout.log"
    cmd = [sys.executable, str(pathlib.Path(__file__).resolve()),
           "--worker", "--arm", args.arm, "--seed", str(args.seed),
           "--nepochs", str(args.nepochs), "--gpu", str(args.gpu),
           "--results-root", str(outroot), "--data-root", str(data_root),
           "--num-tasks", str(args.num_tasks)]
    if args.env_override:
        cmd += ["--env-override", args.env_override]
    t0 = time.time()
    with log.open("w", encoding="utf-8") as fh:
        proc = subprocess.run(cmd, cwd=ROOT, env=env, stdout=fh,
                              stderr=subprocess.STDOUT)
    print(json.dumps({"exp": exp, "returncode": proc.returncode,
                      "seconds": round(time.time() - t0, 1), "log": str(log)},
                     ensure_ascii=False), flush=True)
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())

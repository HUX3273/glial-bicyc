#!/usr/bin/env python3
"""R1-FULL-H: D dose x window causal matrix (30ep).

Arms (tasks 1-4; tasks 5-9 keep the original late effective D = 3.05):

    arm         D_eff   window (inclusive epoch index)   duration
    T0          1.0     none (baseline)                  -
    D25-Early   2.5     5-19                              15
    D25-Late    2.5     15-29                             15
    D5-Early    5.0     5-19                              15
    D5-Late     5.0     15-29                             15

Outside the window D returns to 1.  lambda_d_early is the multiplier on
lambda_bi_eff = 2.95 * 0.339 = 1.00005 for tasks 1-4, so D_eff = 1.00005 *
lambda_d_early.  D5-Late is the exact pulse form of R1-G G-fixed@15.

Per-epoch probes (representation drift on a fixed current-task batch, backbone
update norm, pre/post-clip gradient norm) are written by the training code to
GLIA_EPOCH_PROBE_PATH.  They are read-only: eval-mode forward, RNG restored.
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

LOW = {"GLIA_LAMBDA_D_EARLY": "1", "GLIA_LAMBDA_A_EARLY": "1",
       "GLIA_LAMBDA_D_LATE": "1", "GLIA_LAMBDA_A_LATE": "1"}


def pulse(d_high, start, end):
    return dict(LOW, GLIA_ACQ_MODE="pulse", GLIA_ACQ_D_LOW="1",
                GLIA_ACQ_D_HIGH=str(d_high),
                GLIA_ACQ_PULSE_START=str(start),
                GLIA_ACQ_PULSE_END=str(end),
                GLIA_ACQ_TASK_MAX="4")


ARMS = {
    "T0": dict(LOW),
    "D25-Early": pulse(2.5, 5, 19),
    "D25-Late": pulse(2.5, 15, 29),
    "D5-Early": pulse(5, 5, 19),
    "D5-Late": pulse(5, 15, 29),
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
    return f"R1H{nepochs}_{arm.upper()}_s{seed}"


def build(arm: str, seed: int, nepochs: int, outroot: pathlib.Path,
          num_tasks: int = 10, env_override: dict | None = None):
    exp = exp_name(arm, seed, nepochs)
    if arm not in ARMS:
        raise ValueError(arm)
    argv = ["--approach", "bicyc_lebt_apg",
            *COMMON, "--num-tasks", str(num_tasks),
            "--nepochs", str(nepochs), "--seed", str(seed),
            "--exp-name", exp, "--results-path", str(outroot / "raw_logs")]
    env = {
        "PYTHONUNBUFFERED": "1",
        "PYTHONPATH": str(SRC),
        "LD_LIBRARY_PATH": DEFAULT_LD,
    }
    argv += [
        "--lamb", "1.0", "--lambda-bi", "2.95",
        "--apg-mode", "lebt_apg_transport_aware", "--apg-beta", "1.0",
        "--apg-seed", str(seed), "--apg-horizon-tasks", "1.0",
        "--apg-stage", f"R1H{nepochs}",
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
        "GLIA_ACQ_TRACE_PATH": str(outroot / "acq_state" / f"{exp}.jsonl"),
        "GLIA_EPOCH_PROBE_PATH": str(outroot / "epoch_probe" / f"{exp}.jsonl"),
        "GLIA_PROBE_EVERY": "40",
        "GLIA_DIAG_PATH": str(outroot / "lebt_diag" / f"{exp}.jsonl"),
        "GLIA_APG_DIAG_PATH": str(outroot / "apg_diag" / f"{exp}.jsonl"),
        "GLIA_CHECKPOINT_DIR": str(outroot / "checkpoints" / exp),
        "GLIA_CHECKPOINT_TASKS": "1,4,5,9",
        "GLIA_PRINT_DIRECTION": "1",
    })
    env.update({k: v for k, v in ARMS[arm].items()})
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
    print(f"[R1H] arm={arm} seed={seed} nepochs={nepochs} gpu={gpu} exp={exp}",
          flush=True)
    print(f"[R1H] env: {json.dumps(ARMS.get(arm, {}))}", flush=True)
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
                    help="smoke tests only; the R1-FULL-H matrix always uses 10")
    ap.add_argument("--env-override", default="",
                    help="smoke tests only: JSON object of extra env vars")
    args = ap.parse_args()
    env_override = json.loads(args.env_override) if args.env_override else None
    outroot = pathlib.Path(args.results_root).expanduser().resolve()
    data_root = pathlib.Path(args.data_root).expanduser().resolve()
    for sub in ("raw_logs", "args", "metrics", "apg_diag", "lebt_diag",
                "dual_readout", "class_acc", "loss_probe", "grad_probe",
                "grad_decomp", "teacher_bn", "acq_state", "epoch_probe",
                "checkpoints", "logs"):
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
                    "bicyc_lebt_apg_sha256": sha256(SRC / "approach" / "bicyc_lebt_apg.py"),
                    "bicyc_apg_sha256": sha256(SRC / "approach" / "bicyc_apg.py"),
                    "bicyc_sha256": sha256(SRC / "approach" / "bicyc.py"),
                    "git_head": subprocess.run(
                        ["git", "rev-parse", "HEAD"], cwd=ROOT,
                        capture_output=True, text=True).stdout.strip(),
                    "git_status_porcelain": subprocess.run(
                        ["git", "status", "--porcelain"], cwd=ROOT,
                        capture_output=True, text=True).stdout.strip()},
                   indent=2), encoding="utf-8")

    logdir = outroot / "logs"
    out = open(logdir / f"{exp}.out", "w")
    err = open(logdir / f"{exp}.err", "w")
    t0 = time.time()
    worker_cmd = [sys.executable, __file__, "--worker",
                  "--arm", args.arm, "--seed", str(args.seed),
                  "--nepochs", str(args.nepochs), "--gpu", str(args.gpu),
                  "--data-root", str(data_root),
                  "--results-root", str(outroot),
                  "--num-tasks", str(args.num_tasks)]
    if args.env_override:
        worker_cmd += ["--env-override", args.env_override]
    proc = subprocess.run(worker_cmd, stdout=out, stderr=err,
                          env={**os.environ, **env})
    print(json.dumps({"event": "finish", "arm": args.arm, "seed": args.seed,
                      "returncode": proc.returncode,
                      "seconds": round(time.time() - t0, 1)}))
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())

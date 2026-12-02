#!/usr/bin/env python3
"""R1-FULL-E job scheduler: 5 arms x N seeds over a GPU pool.

Launches ``run_r1fullE.py`` for each queued job on the first free GPU slot.
Order is seed-major (all five arms at seed 0 first) so that every arm is
represented before any second seed starts, i.e. no arm waits for another to
finish before it is launched.

Usage:
  python launch_r1fullE.py --results-root /data/hxz/official_repro/r1fullE \
      --nepochs 10 --seeds 0,1,2 --gpus 1,2,3,4,6,0
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
RUNNER = HERE / "run_r1fullE.py"
PYTHON = "/home/hxz/miniconda3/envs/jittor_env/bin/python"
ARMS = ["official", "T0", "TD", "TA", "TDA"]


def gpu_free_mb(gpu: int) -> float:
    try:
        out = subprocess.run(
            ["nvidia-smi", "--id=%d" % gpu,
             "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=20).stdout.strip().splitlines()
        return float(out[0]) if out else -1.0
    except Exception:
        return -1.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", required=True)
    ap.add_argument("--nepochs", type=int, default=10)
    ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--gpus", default="1,2,3,4,6,0")
    ap.add_argument("--min-free-mb", type=float, default=6000.0)
    ap.add_argument("--data-root",
                    default="/data/hxz/official_repro/BiCyc_btapg_r1s/data/cifar100")
    args = ap.parse_args()

    outroot = pathlib.Path(args.results_root).expanduser().resolve()
    outroot.mkdir(parents=True, exist_ok=True)
    seeds = [int(x) for x in args.seeds.split(",") if x.strip()]
    gpus = [int(x) for x in args.gpus.split(",") if x.strip()]
    jobs = [(arm, s) for s in seeds for arm in ARMS]

    launch_log = outroot / "launch_log.jsonl"
    status_path = outroot / "scheduler_status.json"
    running = {}          # gpu -> (arm, seed, proc, log_path, t0)
    done = []
    pending = list(jobs)

    while pending or running:
        # Start as many jobs as there are free GPUs with enough memory.
        for gpu in list(gpus):
            if gpu in running or not pending:
                continue
            free = gpu_free_mb(gpu)
            if free < args.min_free_mb:
                continue
            arm, seed = pending[0]
            log = outroot / "logs" / f"launch_{arm}_s{seed}.out"
            log.parent.mkdir(parents=True, exist_ok=True)
            cmd = [PYTHON, str(RUNNER), "--arm", arm, "--seed", str(seed),
                   "--nepochs", str(args.nepochs), "--gpu", str(gpu),
                   "--results-root", str(outroot), "--data-root", args.data_root]
            fh = log.open("a", encoding="utf-8")
            proc = subprocess.Popen(cmd, cwd=str(HERE.parents[1]),
                                    stdout=fh, stderr=subprocess.STDOUT,
                                    env={**os.environ, "PYTHONUNBUFFERED": "1"})
            pending.pop(0)
            running[gpu] = (arm, seed, proc, log, time.time(), fh)
            rec = {"event": "launch", "arm": arm, "seed": seed, "gpu": gpu,
                   "ts": time.time(), "free_mb": free, "log": str(log)}
            with launch_log.open("a", encoding="utf-8") as lf:
                lf.write(json.dumps(rec) + "\n")
            print(json.dumps(rec), flush=True)

        time.sleep(30)

        # Reap finished jobs.
        for gpu in list(running):
            arm, seed, proc, log, t0, fh = running[gpu]
            rc = proc.poll()
            if rc is None:
                continue
            fh.close()
            dur = round(time.time() - t0, 1)
            running.pop(gpu)
            rec = {"event": "finish", "arm": arm, "seed": seed, "gpu": gpu,
                   "returncode": rc, "seconds": dur, "ts": time.time()}
            done.append(rec)
            with launch_log.open("a", encoding="utf-8") as lf:
                lf.write(json.dumps(rec) + "\n")
            print(json.dumps(rec), flush=True)

        status_path.write_text(json.dumps({
            "pending": [list(x) for x in pending],
            "running": {str(k): [v[0], v[1]] for k, v in running.items()},
            "done": done,
        }, indent=2), encoding="utf-8")

    status_path.write_text(json.dumps({
        "pending": [], "running": {}, "done": done}, indent=2), encoding="utf-8")
    print("ALL DONE", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

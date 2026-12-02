#!/usr/bin/env python3
"""R1-FULL-H scheduler: run a list of (arm, seed) jobs across a fixed GPU pool."""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
RUNNER = HERE / "run_r1fullH.py"
PY = "/home/hxz/miniconda3/envs/jittor_env/bin/python"
ENV = {"LD_LIBRARY_PATH": "/home/hxz/miniconda3/envs/jittor_env/lib"}


def log(path: pathlib.Path, rec: dict):
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
        fh.flush()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", default="T0,D25-Early,D25-Late,D5-Early,D5-Late")
    ap.add_argument("--seeds", default="0,1,2")
    ap.add_argument("--gpus", default="1,2,3,4,5,6")
    ap.add_argument("--nepochs", type=int, default=30)
    ap.add_argument("--results-root", required=True)
    ap.add_argument("--max-parallel", type=int, default=0)
    args = ap.parse_args()

    outroot = pathlib.Path(args.results_root).expanduser().resolve()
    (outroot / "logs").mkdir(parents=True, exist_ok=True)
    status_path = outroot / "scheduler_status.json"
    log_path = outroot / "launch_log.jsonl"
    arms = [a for a in args.arms.split(",") if a]
    seeds = [int(s) for s in args.seeds.split(",") if s != ""]
    gpus = [g for g in args.gpus.split(",") if g]
    if args.max_parallel:
        gpus = gpus[: args.max_parallel]

    queue = [(a, s) for a in arms for s in seeds]
    running: dict[subprocess.Popen, tuple[str, int, str]] = {}
    free = list(gpus)
    done, failed = [], []
    t_start = time.time()

    while queue or running:
        while queue and free:
            arm, seed = queue.pop(0)
            gpu = free.pop(0)
            cmd = [PY, str(RUNNER), "--arm", arm, "--seed", str(seed),
                   "--nepochs", str(args.nepochs), "--gpu", gpu,
                   "--results-root", str(outroot)]
            outf = (outroot / "logs" / f"R1H{args.nepochs}_{arm.upper()}_s{seed}.out").open("a")
            proc = subprocess.Popen(cmd, stdout=outf, stderr=subprocess.STDOUT,
                                    env={**os.environ, **ENV}, cwd=str(HERE))
            running[proc] = (arm, seed, gpu)
            log(log_path, {"event": "start", "arm": arm, "seed": seed, "gpu": gpu,
                           "t": round(time.time() - t_start, 1)})
            print(f"[sched] start {arm} s{seed} on gpu{gpu}", flush=True)
        time.sleep(10)
        for proc in list(running):
            rc = proc.poll()
            if rc is None:
                continue
            arm, seed, gpu = running.pop(proc)
            free.append(gpu)
            free.sort(key=lambda x: int(x) if x.isdigit() else 0)
            rec = {"event": "finish", "arm": arm, "seed": seed, "gpu": gpu,
                   "returncode": rc, "t": round(time.time() - t_start, 1)}
            log(log_path, rec)
            (done if rc == 0 else failed).append(f"{arm}_s{seed}")
            print(f"[sched] finish {arm} s{seed} rc={rc}", flush=True)
        status = {"elapsed_s": round(time.time() - t_start, 1),
                  "pending": [f"{a}_s{s}" for a, s in queue],
                  "running": [f"{a}_s{s}" for a, s, _ in running.values()],
                  "done": done, "failed": failed,
                  "free_gpus": free}
        status_path.write_text(json.dumps(status, indent=2), encoding="utf-8")

    status_path.write_text(json.dumps(
        {"elapsed_s": round(time.time() - t_start, 1), "pending": [],
         "running": [], "done": done, "failed": failed, "free_gpus": free},
        indent=2), encoding="utf-8")
    print(json.dumps({"done": done, "failed": failed}), flush=True)
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())

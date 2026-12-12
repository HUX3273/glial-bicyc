"""Long-chain experiment pipeline for a shared 8-GPU box.

`schedule_wave.py` launches at most one job per *currently free* GPU and then
exits, so a 16-job Stage-3 chain needs a persistent driver.  This one:

  * reads an ordered job list (no gpu field needed),
  * treats a GPU as free only if its used memory is below --free-mb AND this
    driver has no live child on it,
  * launches at most one job per GPU, waits, and continues until the list is
    exhausted,
  * writes one log per job plus a status file, and never touches a completed
    run directory (run_pi.py refuses to reuse one).

Usage:
  python h6pi/pipeline.py --jobs wave.json --run-root RUNS --log-dir LOGS \
      --gpus 3,4,5,6,7 --free-mb 1500
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess
import sys
import time

PY = "/home/hxz/miniconda3/envs/jittor_env/bin/python"
HERE = pathlib.Path(__file__).resolve().parent


def gpu_used_mb():
    out = subprocess.run(
        ["nvidia-smi", "--query-gpu=index,memory.used", "--format=csv,noheader,nounits"],
        capture_output=True, text=True).stdout
    used = {}
    for line in out.strip().splitlines():
        idx, mem = [x.strip() for x in line.split(",")]
        used[int(idx)] = int(mem)
    return used


def launch(job, run_root, log_dir):
    cmd = [PY, str(HERE / "run_pi.py"),
           "--protocol", job["protocol"],
           "--method", job["method"],
           "--approach", job.get("approach", "bicyc_pi_h6"),
           "--seed", str(job["seed"]),
           "--gpu", str(job["gpu"]),
           "--nepochs", str(job["nepochs"]),
           "--run-root", str(run_root),
           "--tag", job["tag"]]
    for p in job.get("profile") or []:
        cmd += ["--profile", p]
    if job.get("snap"):
        cmd += ["--snap"]
    log = pathlib.Path(log_dir) / f"{job['name']}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    fh = open(log, "w")
    fh.write("[pipeline] " + " ".join(cmd) + "\n")
    fh.flush()
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = "/home/hxz/miniconda3/envs/jittor_env/lib:" + env.get("LD_LIBRARY_PATH", "")
    proc = subprocess.Popen(cmd, stdout=fh, stderr=subprocess.STDOUT, env=env)
    return proc, log


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", required=True)
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--log-dir", required=True)
    ap.add_argument("--gpus", default="3,4,5,6,7")
    ap.add_argument("--free-mb", type=int, default=1500)
    args = ap.parse_args()

    allowed = [int(x) for x in args.gpus.split(",")]
    jobs = json.loads(pathlib.Path(args.jobs).read_text())
    pending = list(jobs)
    active = {}                     # gpu -> (proc, name)
    log_dir = pathlib.Path(args.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    status_path = log_dir / "pipeline_status.json"
    done = []
    print(f"[pipeline] {len(pending)} jobs, gpus {allowed}, free threshold {args.free_mb} MB", flush=True)

    while pending or active:
        used = gpu_used_mb()
        # reap finished children
        for gpu, (proc, name) in list(active.items()):
            if proc.poll() is not None:
                done.append(name)
                print(f"[pipeline] finished {name} rc={proc.returncode} gpu={gpu}", flush=True)
                del active[gpu]
        # launch while there is a free gpu and work left
        progressed = True
        while pending and progressed:
            progressed = False
            for gpu in allowed:
                if gpu in active:
                    continue
                if used.get(gpu, 10 ** 6) > args.free_mb:
                    continue
                job = pending.pop(0)
                job["gpu"] = gpu
                proc, log = launch(job, args.run_root, args.log_dir)
                active[gpu] = (proc, job["name"])
                print(f"[pipeline] start {job['name']} gpu={gpu} -> {log}", flush=True)
                progressed = True
                break
        status_path.write_text(json.dumps(
            {"pending": [j["name"] for j in pending],
             "active": {g: v[1] for g, v in active.items()},
             "done": done, "ts": time.time()}, indent=1))
        if pending or active:
            time.sleep(45)
    print("[pipeline] all jobs finished", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

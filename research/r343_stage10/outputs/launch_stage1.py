#!/usr/bin/env python3
"""R343 Stage 1 driver: 12 x 10ep runs (PGQ / QMC-GC x P0/P3 x seeds 0/1/2).

No baseline rerun, no 30ep/200ep. Preserves all logs and attempts.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

BASE = "/data/hxz/fsccl74_h6_autoresearch"
REPO = os.path.join(BASE, "repo_r343_stage10")
OUT = os.path.join(BASE, "r343_stage10_outputs")
LOGDIR = os.path.join(OUT, "logs")
os.makedirs(LOGDIR, exist_ok=True)
PY = "/home/hxz/miniconda3/envs/jittor_env/bin/python"
RUNNER = os.path.join(REPO, "fsccl74", "run_h6_reset.py")
GPUS = [1, 2, 3, 4, 5, 6, 7]

jobs = []
for variant in ("PGQ", "QMC-GC"):
    for proto in ("P0", "P3"):
        for seed in (0, 1, 2):
            jobs.append({"variant": variant, "protocol": proto, "seed": seed,
                         "label": f"{variant}_{proto}_s{seed}"})

env = dict(os.environ)
env["LD_LIBRARY_PATH"] = "/home/hxz/miniconda3/envs/jittor_env/lib:" + env.get("LD_LIBRARY_PATH", "")
env["OMP_NUM_THREADS"] = "4"
env["MKL_NUM_THREADS"] = "4"
env["PYTHONUNBUFFERED"] = "1"
env["PYTHONDONTWRITEBYTECODE"] = "1"

pending = list(jobs)
running = []
done = []
t0 = time.time()
status_path = os.path.join(OUT, "stage1_run_status.json")


def write_status():
    payload = {
        "started_utc": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "elapsed_sec": time.time() - t0,
        "n_jobs": len(jobs), "n_done": len(done), "n_pending": len(pending),
        "running": [{"label": x["label"], "pid": x["pid"], "gpu": x["gpu"]} for x in running],
        "done": done,
    }
    tmp = status_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1, sort_keys=True)
    os.replace(tmp, status_path)


while pending or running:
    while pending and len(running) < len(GPUS):
        job = pending.pop(0)
        gpu = GPUS[len(running) % len(GPUS)]
        logpath = os.path.join(LOGDIR, f"run_{job['label']}.log")
        run_root = os.path.join(BASE, "runs", f"{job['variant']}_STAGE10_R343")
        cmd = [PY, RUNNER, "--arm", "H6-RESET", "--lossnorm", "off",
               "--h6-variant", job["variant"], "--nepochs", "10",
               "--seed", str(job["seed"]), "--protocol", job["protocol"],
               "--tag", f"R343S10{job['variant']}{job['protocol']}",
               "--gpu", str(gpu), "--run-root", run_root]
        logf = open(logpath, "w")
        p = subprocess.Popen(cmd, stdout=logf, stderr=subprocess.STDOUT, env=env, cwd=REPO)
        rec = dict(job)
        rec.update({"proc": p, "pid": p.pid, "gpu": gpu, "log": logpath, "cmd": cmd,
                    "start": time.time(), "run_root": run_root})
        running.append(rec)
        print(f"[driver] START {job['label']} gpu={gpu} pid={p.pid}", flush=True)
    still = []
    for r in running:
        rc = r["proc"].poll()
        if rc is None:
            still.append(r)
            continue
        elapsed = time.time() - r["start"]
        rec = {k: r[k] for k in ("label", "variant", "protocol", "seed", "gpu", "log", "cmd", "run_root", "pid")}
        rec.update({"rc": rc, "elapsed_sec": elapsed, "end": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
        done.append(rec)
        print(f"[driver] END {r['label']} rc={rc} {elapsed:.1f}s", flush=True)
        if rc != 0:
            print(f"[driver] FAILED {r['label']} log={r['log']}", flush=True)
    running = still
    write_status()
    if pending or running:
        time.sleep(20)

write_status()
with open(os.path.join(OUT, "stage1_run_manifest.json"), "w", encoding="utf-8") as fh:
    json.dump({"n_jobs": len(jobs), "done": done, "elapsed_sec": time.time() - t0},
              fh, indent=1, sort_keys=True)
print(json.dumps({"n_jobs": len(jobs), "n_ok": sum(1 for d in done if d["rc"] == 0),
                  "n_failed": sum(1 for d in done if d["rc"] != 0),
                  "elapsed_sec": time.time() - t0}, indent=1), flush=True)

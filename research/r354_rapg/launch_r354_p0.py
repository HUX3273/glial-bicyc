#!/usr/bin/env python3
"""R354 re-open: P0 seed0 10ep RAPG ON (same math/config as R354 P3)."""
import json
import os
import subprocess
import time

BASE = "/data/hxz/fsccl74_h6_autoresearch"
REPO = os.path.join(BASE, "repo_r343_stage10")
OUT = os.path.join(BASE, "r354_p0_runs")
LOG = os.path.join(OUT, "logs")
os.makedirs(LOG, exist_ok=True)
PY = "/home/hxz/miniconda3/envs/jittor_env/bin/python"
RUNNER = os.path.join(REPO, "fsccl74", "run_h6_reset.py")

env = dict(os.environ)
env.update({"LD_LIBRARY_PATH": "/home/hxz/miniconda3/envs/jittor_env/lib:" + env.get("LD_LIBRARY_PATH", ""),
            "OMP_NUM_THREADS": "4", "MKL_NUM_THREADS": "4",
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1"})

log = os.path.join(LOG, "run_R354_RAPG_on_P0_s0.log")
cmd = [PY, RUNNER, "--arm", "H6-RESET", "--lossnorm", "off",
       "--h6-variant", "QMC-GC", "--margin-arm", "off",
       "--a-support-probes", "on", "--asp-geometry", "mahalanobis",
       "--nepochs", "10", "--seed", "0", "--protocol", "P0",
       "--tag", "R354_RAPG_on_P0_s0", "--gpu", "2",
       "--run-root", os.path.join(BASE, "runs", "R354_RAPG_on_s0")]
lf = open(log, "w")
t0 = time.time()
p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env, cwd=REPO)
print(f"[r354p0] START pid={p.pid}", flush=True)
rc = p.wait()
rec = {"protocol": "P0", "gpu": 2, "pid": p.pid, "rc": rc,
       "elapsed_sec": time.time() - t0, "log": log, "cmd": cmd}
json.dump(rec, open(os.path.join(OUT, "manifest_P0.json"), "w"), indent=1, sort_keys=True)
print(f"[r354p0] END rc={rc} {rec['elapsed_sec']:.1f}s", flush=True)

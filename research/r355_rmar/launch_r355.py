#!/usr/bin/env python3
"""R355 Stage A: P0 then P3 seed0 10ep with RMAR ON (sequential per taskbook)."""
import json
import os
import subprocess
import sys
import time

BASE = "/data/hxz/fsccl74_h6_autoresearch"
REPO = os.path.join(BASE, "repo_r343_stage10")
OUT = os.path.join(BASE, "r355_runs")
LOG = os.path.join(OUT, "logs")
os.makedirs(LOG, exist_ok=True)
PY = "/home/hxz/miniconda3/envs/jittor_env/bin/python"
RUNNER = os.path.join(REPO, "fsccl74", "run_h6_reset.py")

env = dict(os.environ)
env.update({"LD_LIBRARY_PATH": "/home/hxz/miniconda3/envs/jittor_env/lib:" + env.get("LD_LIBRARY_PATH", ""),
            "OMP_NUM_THREADS": "4", "MKL_NUM_THREADS": "4",
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1"})

protocols = sys.argv[1:] or ["P0", "P3"]
done = []
for proto in protocols:
    gpu = 1
    log = os.path.join(LOG, f"run_R355_RMAR_on_{proto}_s0.log")
    cmd = [PY, RUNNER, "--arm", "H6-RESET", "--lossnorm", "off",
           "--h6-variant", "QMC-GC", "--margin-arm", "off",
           "--a-rmar", "on", "--nepochs", "10", "--seed", "0",
           "--protocol", proto, "--tag", f"R355_RMAR_on_{proto}_s0",
           "--gpu", str(gpu), "--run-root", os.path.join(BASE, "runs", "R355_RMAR_on_s0")]
    lf = open(log, "w")
    t0 = time.time()
    p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env, cwd=REPO)
    print(f"[r355] START RMAR {proto} gpu={gpu} pid={p.pid}", flush=True)
    rc = p.wait()
    done.append({"protocol": proto, "gpu": gpu, "pid": p.pid, "rc": rc,
                 "elapsed_sec": time.time() - t0, "log": log, "cmd": cmd})
    print(f"[r355] END RMAR {proto} rc={rc} {done[-1]['elapsed_sec']:.1f}s", flush=True)
    json.dump({"done": done}, open(os.path.join(OUT, f"stageA_manifest_{proto}.json"), "w"),
              indent=1, sort_keys=True)
    if rc != 0:
        print(f"[r355] {proto} failed rc={rc}; stopping", flush=True)
        break
print(json.dumps({"n_ok": sum(1 for d in done if d["rc"] == 0),
                  "n_failed": sum(1 for d in done if d["rc"] != 0)}, indent=1), flush=True)

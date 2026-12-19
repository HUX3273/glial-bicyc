#!/usr/bin/env python3
"""R352 Track A: run R352-NORM (--lebt-scope train) P0/P3 seed0 10ep."""
import json
import os
import subprocess
import time

BASE = "/data/hxz/fsccl74_h6_autoresearch"
REPO = os.path.join(BASE, "repo_r343_stage10")
OUT = os.path.join(BASE, "r352_runs")
LOG = os.path.join(OUT, "logs")
os.makedirs(LOG, exist_ok=True)
PY = "/home/hxz/miniconda3/envs/jittor_env/bin/python"
RUNNER = os.path.join(REPO, "fsccl74", "run_h6_reset.py")

env = dict(os.environ)
env.update({"LD_LIBRARY_PATH": "/home/hxz/miniconda3/envs/jittor_env/lib:" + env.get("LD_LIBRARY_PATH", ""),
            "OMP_NUM_THREADS": "4", "MKL_NUM_THREADS": "4",
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1"})

jobs = [("P0", 1), ("P3", 2)]
procs = []
for proto, gpu in jobs:
    log = os.path.join(LOG, f"run_R352_NORM_{proto}_s0.log")
    cmd = [PY, RUNNER, "--arm", "H6-RESET", "--lossnorm", "off",
           "--h6-variant", "QMC-GC", "--margin-arm", "off",
           "--lebt-scope", "train", "--nepochs", "10", "--seed", "0",
           "--protocol", proto, "--tag", f"R352_NORM_{proto}_s0",
           "--gpu", str(gpu), "--run-root", os.path.join(BASE, "runs", "R352_NORM_s0")]
    lf = open(log, "w")
    p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env, cwd=REPO)
    procs.append({"protocol": proto, "gpu": gpu, "pid": p.pid, "proc": p,
                  "log": log, "cmd": cmd, "start": time.time()})
    print(f"[r352] START NORM {proto} gpu={gpu} pid={p.pid}", flush=True)

done = []
while any(x["proc"].poll() is None for x in procs):
    time.sleep(20)
for x in procs:
    rc = x["proc"].poll()
    done.append({"protocol": x["protocol"], "gpu": x["gpu"], "pid": x["pid"], "rc": rc,
                 "elapsed_sec": time.time() - x["start"], "log": x["log"], "cmd": x["cmd"]})
    print(f"[r352] END NORM {x['protocol']} rc={rc} {done[-1]['elapsed_sec']:.1f}s", flush=True)
json.dump({"n": len(done), "done": done},
          open(os.path.join(OUT, "run_manifest.json"), "w"), indent=1, sort_keys=True)
print(json.dumps({"n_ok": sum(1 for d in done if d["rc"] == 0),
                  "n_failed": sum(1 for d in done if d["rc"] != 0)}, indent=1), flush=True)

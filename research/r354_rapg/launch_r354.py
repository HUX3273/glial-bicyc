#!/usr/bin/env python3
"""R354 Stage A: P3 seed0 10ep RAPG ON (mahalanobis geometry) and same-source OFF."""
import json
import os
import subprocess
import time

BASE = "/data/hxz/fsccl74_h6_autoresearch"
REPO = os.path.join(BASE, "repo_r343_stage10")
OUT = os.path.join(BASE, "r354_runs")
LOG = os.path.join(OUT, "logs")
os.makedirs(LOG, exist_ok=True)
PY = "/home/hxz/miniconda3/envs/jittor_env/bin/python"
RUNNER = os.path.join(REPO, "fsccl74", "run_h6_reset.py")

env = dict(os.environ)
env.update({"LD_LIBRARY_PATH": "/home/hxz/miniconda3/envs/jittor_env/lib:" + env.get("LD_LIBRARY_PATH", ""),
            "OMP_NUM_THREADS": "4", "MKL_NUM_THREADS": "4",
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1"})

# (tag_flag, a_support_probes, asp_geometry, protocol, gpu)
jobs = [
    ("on", "on", "mahalanobis", "P3", 1),
    ("off", "off", "euclidean", "P3", 2),
]
procs = []
for flag, asp, geom, proto, gpu in jobs:
    log = os.path.join(LOG, f"run_R354_RAPG_{flag}_{proto}_s0.log")
    cmd = [PY, RUNNER, "--arm", "H6-RESET", "--lossnorm", "off",
           "--h6-variant", "QMC-GC", "--margin-arm", "off",
           "--a-support-probes", asp, "--asp-geometry", geom,
           "--nepochs", "10", "--seed", "0", "--protocol", proto,
           "--tag", f"R354_RAPG_{flag}_{proto}_s0",
           "--gpu", str(gpu), "--run-root", os.path.join(BASE, "runs", f"R354_RAPG_{flag}_s0")]
    lf = open(log, "w")
    p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env, cwd=REPO)
    procs.append({"flag": flag, "asp": asp, "geom": geom, "protocol": proto, "gpu": gpu,
                  "pid": p.pid, "proc": p, "log": log, "cmd": cmd, "start": time.time()})
    print(f"[r354] START RAPG={flag} geom={geom} {proto} gpu={gpu} pid={p.pid}", flush=True)

done = []
while any(x["proc"].poll() is None for x in procs):
    time.sleep(20)
for x in procs:
    rc = x["proc"].poll()
    done.append({"flag": x["flag"], "asp": x["asp"], "geom": x["geom"],
                 "protocol": x["protocol"], "gpu": x["gpu"], "pid": x["pid"], "rc": rc,
                 "elapsed_sec": time.time() - x["start"], "log": x["log"], "cmd": x["cmd"]})
    print(f"[r354] END RAPG={x['flag']} {x['protocol']} rc={rc} {done[-1]['elapsed_sec']:.1f}s", flush=True)
json.dump({"n": len(done), "done": done},
          open(os.path.join(OUT, "stageA_manifest.json"), "w"), indent=1, sort_keys=True)
print(json.dumps({"n_ok": sum(1 for d in done if d["rc"] == 0),
                  "n_failed": sum(1 for d in done if d["rc"] != 0)}, indent=1), flush=True)

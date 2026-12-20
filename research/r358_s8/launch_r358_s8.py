#!/usr/bin/env python3
"""R358 Section-8: four authorized 30ep seed0 RAPG x LEBT diagnostic runs.

Base algorithm identity: 8cdc0575 (R354 exact source). Telemetry overlay:
2e9e37d (default-off pure telemetry; no training math change). No tuning.
"""
import glob
import json
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

BASE = "/data/hxz/fsccl74_h6_autoresearch"
REPO = os.path.join(BASE, "repo_r358_s8")
OUT = os.path.join(BASE, "r358_s8_runs")
LOG = os.path.join(OUT, "logs")
os.makedirs(LOG, exist_ok=True)
PY = "/home/hxz/miniconda3/envs/jittor_env/bin/python"
RUNNER = os.path.join(REPO, "fsccl74", "run_h6_reset.py")

JOBS = [
    ("D-P0-ON", "P0", True, 0),
    ("D-P0-OFF", "P0", False, 1),
    ("D-P3-ON", "P3", True, 2),
    ("D-P3-OFF", "P3", False, 3),
]


def run_one(item):
    tag, proto, on, gpu = item
    diag = os.path.join(OUT, tag, "r358_diag")
    os.makedirs(diag, exist_ok=True)
    run_root = os.path.join(BASE, "runs", "R358S8_" + tag)
    log = os.path.join(LOG, "run_" + tag + ".log")
    cmd = [PY, RUNNER, "--arm", "H6-RESET", "--lossnorm", "off",
           "--h6-variant", "QMC-GC", "--margin-arm", "off",
           "--nepochs", "30", "--seed", "0", "--protocol", proto,
           "--tag", tag, "--gpu", str(gpu), "--run-root", run_root]
    if on:
        cmd += ["--a-support-probes", "on", "--asp-geometry", "mahalanobis"]
    else:
        cmd += ["--a-support-probes", "off"]
    env = dict(os.environ)
    env.update({
        "LD_LIBRARY_PATH": "/home/hxz/miniconda3/envs/jittor_env/lib:" + env.get("LD_LIBRARY_PATH", ""),
        "OMP_NUM_THREADS": "4", "MKL_NUM_THREADS": "4",
        "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1",
        "GLIA_R358_DIAG_PATH": diag,
        "GLIA_R358_PROTOCOL": proto,
    })
    t0 = time.time()
    with open(log, "w") as lf:
        p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env, cwd=REPO)
        print(f"[r358s8] START {tag} gpu={gpu} pid={p.pid}", flush=True)
        rc = p.wait()
    dirs = sorted(glob.glob(os.path.join(run_root, "H6-RESET_s0_*")))
    rec = {
        "tag": tag, "protocol": proto, "rapg": "ON" if on else "OFF",
        "budget_ep": 30, "seed": 0, "gpu": gpu, "pid": p.pid, "rc": rc,
        "elapsed_sec": round(time.time() - t0, 1), "cmd": cmd,
        "run_dir": dirs[0] if dirs else None, "diag_dir": diag, "log": log,
    }
    with open(os.path.join(OUT, "manifest_" + tag + ".json"), "w") as fh:
        json.dump(rec, fh, indent=1, sort_keys=True)
    print(f"[r358s8] END {tag} rc={rc} {rec['elapsed_sec']}s", flush=True)
    return rec


def main():
    with ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(run_one, JOBS))
    with open(os.path.join(OUT, "manifest_all.json"), "w") as fh:
        json.dump(results, fh, indent=1, sort_keys=True)
    print(json.dumps({"n_ok": sum(r["rc"] == 0 for r in results),
                      "n_failed": sum(r["rc"] != 0 for r in results)}, indent=1), flush=True)


if __name__ == "__main__":
    main()

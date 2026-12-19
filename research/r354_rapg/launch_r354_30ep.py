#!/usr/bin/env python3
"""R354 30ep: P0/P3 x seeds 0,1,2 RAPG ON (same math/config), 2 GPU slots."""
import concurrent.futures as cf
import json
import os
import subprocess
import time

BASE = "/data/hxz/fsccl74_h6_autoresearch"
REPO = os.path.join(BASE, "repo_r343_stage10")
OUT = os.path.join(BASE, "r354_30ep_runs")
LOG = os.path.join(OUT, "logs")
os.makedirs(LOG, exist_ok=True)
PY = "/home/hxz/miniconda3/envs/jittor_env/bin/python"
RUNNER = os.path.join(REPO, "fsccl74", "run_h6_reset.py")

env = dict(os.environ)
env.update({"LD_LIBRARY_PATH": "/home/hxz/miniconda3/envs/jittor_env/lib:" + env.get("LD_LIBRARY_PATH", ""),
            "OMP_NUM_THREADS": "4", "MKL_NUM_THREADS": "4",
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1"})

jobs = [(proto, seed) for proto in ("P0", "P3") for seed in (0, 1, 2)]
gpus = [1, 2]


def run_one(item):
    proto, seed, gpu = item
    tag = f"R354_RAPG_on_{proto}_s{seed}_30ep"
    log = os.path.join(LOG, f"run_{tag}.log")
    cmd = [PY, RUNNER, "--arm", "H6-RESET", "--lossnorm", "off",
           "--h6-variant", "QMC-GC", "--margin-arm", "off",
           "--a-support-probes", "on", "--asp-geometry", "mahalanobis",
           "--nepochs", "30", "--seed", str(seed), "--protocol", proto,
           "--tag", tag, "--gpu", str(gpu),
           "--run-root", os.path.join(BASE, "runs", f"R354_RAPG_on_{proto}_s{seed}_30ep")]
    lf = open(log, "w")
    t0 = time.time()
    p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env, cwd=REPO)
    print(f"[r354-30ep] START {proto} s{seed} gpu={gpu} pid={p.pid}", flush=True)
    rc = p.wait()
    rec = {"protocol": proto, "seed": seed, "gpu": gpu, "pid": p.pid, "rc": rc,
           "elapsed_sec": round(time.time() - t0, 1), "log": log, "cmd": cmd}
    print(f"[r354-30ep] END {proto} s{seed} rc={rc} {rec['elapsed_sec']}s", flush=True)
    return rec


def _worker(gpu, pending, results, lock):
    while True:
        with lock:
            if not pending:
                return
            proto, seed = pending.pop(0)
        rec = run_one((proto, seed, gpu))
        with lock:
            results.append(rec)
            json.dump({"done": sorted(results, key=lambda r: (r["protocol"], r["seed"]))},
                      open(os.path.join(OUT, "manifest_30ep.json"), "w"), indent=1, sort_keys=True)


def main():
    import threading
    pending = list(jobs)
    results = []
    lock = threading.Lock()
    ths = [threading.Thread(target=_worker, args=(g, pending, results, lock)) for g in gpus]
    for t in ths:
        t.start()
    for t in ths:
        t.join()
    print(json.dumps({"n_ok": sum(1 for r in results if r["rc"] == 0),
                      "n_failed": sum(1 for r in results if r["rc"] != 0)}, indent=1), flush=True)


if __name__ == "__main__":
    main()

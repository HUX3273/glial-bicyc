#!/usr/bin/env python3
"""R376 Stage 2: P0/P3 x seeds 0/1/2 at 30ep. Six runs, matched B0 reused.

Runs at most len(R376_GPUS) jobs concurrently and assigns a free GPU from the
pool as slots open.  Default pool avoids GPU0 (known unstable) and GPU6 if busy.
"""
import glob
import json
import os
import queue
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

BASE = "/data/hxz/fsccl74_h6_autoresearch"
REPO = os.path.join(BASE, "repo_r376")
OUT = os.path.join(BASE, "r376_runs")
LOG = os.path.join(OUT, "logs")
os.makedirs(LOG, exist_ok=True)
PY = "/home/hxz/miniconda3/envs/jittor_env/bin/python"
RUNNER = os.path.join(REPO, "fsccl74", "run_h6_reset.py")
VARIANT = "QMC-GC-C016-RMT-LBMT"
CANDIDATE_HEAD = "ad137371a1f37a85d02e3715cf90184cb2f39c4d"
BRAIN_BASE_HEAD = "a96bfcb7a1f7fde28a7800100fad6abb2df226dc"

GPUS = [int(x) for x in os.environ.get("R376_GPUS", "2,5,6,7").split(",")]
GPU_Q = queue.Queue()
for g in GPUS:
    GPU_Q.put(g)
JOBS = [(f"R376_30ep_{proto}_s{seed}", proto, seed)
        for proto in ("P0", "P3") for seed in (0, 1, 2)]


def run_one(item):
    tag, proto, seed = item
    gpu = GPU_Q.get()
    try:
        run_root = os.path.join(BASE, "runs", tag)
        log = os.path.join(LOG, "run_" + tag + ".log")
        cmd = [PY, RUNNER, "--arm", "H6-RESET", "--lossnorm", "off",
               "--h6-variant", VARIANT, "--margin-arm", "off",
               "--nepochs", "30", "--seed", str(seed), "--protocol", proto,
               "--tag", tag, "--gpu", str(gpu), "--run-root", run_root]
        env = dict(os.environ)
        env.update({
            "LD_LIBRARY_PATH": "/home/hxz/miniconda3/envs/jittor_env/lib:" + env.get("LD_LIBRARY_PATH", ""),
            "OMP_NUM_THREADS": "4", "MKL_NUM_THREADS": "4",
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1",
        })
        t0 = time.time()
        with open(log, "w") as lf:
            p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env, cwd=REPO)
            print(f"[R376-30] START {tag} gpu={gpu} pid={p.pid}", flush=True)
            rc = p.wait()
        dirs = sorted(glob.glob(os.path.join(run_root, f"H6-RESET_s{seed}_*")))
        rec = {"tag": tag, "variant": VARIANT, "protocol": proto, "seed": seed,
               "budget_ep": 30, "gpu": gpu, "pid": p.pid, "rc": rc,
               "elapsed_sec": round(time.time() - t0, 1), "cmd": cmd,
               "run_dir": dirs[0] if dirs else None, "log": log,
               "candidate_head": CANDIDATE_HEAD, "brain_base_head": BRAIN_BASE_HEAD}
        json.dump(rec, open(os.path.join(OUT, "manifest_stage2_" + tag + ".json"), "w"),
                  indent=1, sort_keys=True)
        print(f"[R376-30] END {tag} rc={rc} {rec['elapsed_sec']}s gpu={gpu}", flush=True)
        return rec
    finally:
        GPU_Q.put(gpu)


def main():
    with ThreadPoolExecutor(max_workers=len(GPUS)) as ex:
        res = list(ex.map(run_one, JOBS))
    json.dump(res, open(os.path.join(OUT, "manifest_stage2.json"), "w"),
              indent=1, sort_keys=True)
    print(json.dumps({"n_ok": sum(r["rc"] == 0 for r in res),
                      "n_failed": sum(r["rc"] != 0 for r in res)}, indent=1), flush=True)


if __name__ == "__main__":
    main()

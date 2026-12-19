#!/usr/bin/env python3
"""R351 Track A: 10 seed0/10ep jobs in one batch, same source tree/env/evaluator.

6 candidates (M0/M1/M2 x P0/P3) + 4 fresh controls (QMC-GC no-margin x P0/P3,
B0-H6WEIGHT x P0/P3). P3 prioritized; concurrency capped by resource probe.
"""
import json
import os
import subprocess
import time

BASE = "/data/hxz/fsccl74_h6_autoresearch"
REPO = os.path.join(BASE, "repo_r343_stage10")
OUT = os.path.join(BASE, "r351_runs")
LOG = os.path.join(OUT, "logs")
os.makedirs(LOG, exist_ok=True)
PY = "/home/hxz/miniconda3/envs/jittor_env/bin/python"
RUNNER = os.path.join(REPO, "fsccl74", "run_h6_reset.py")
B0RUNNER = os.path.join(REPO, "fsccl74", "run_b0_official.py")
GPUS = [1, 2, 3, 4, 5, 6, 7]

jobs = []
for arm in ("M2", "M1", "M0"):  # P3 first within each arm
    for proto in ("P3", "P0"):
        jobs.append({"role": "candidate", "arm": arm, "protocol": proto, "seed": 0,
                     "label": f"{arm}_{proto}_s0"})
for proto in ("P3", "P0"):
    jobs.append({"role": "control_qmc", "arm": "off", "protocol": proto, "seed": 0,
                 "label": f"QMC_OFF_{proto}_s0"})
for proto in ("P3", "P0"):
    jobs.append({"role": "control_b0", "arm": "b0", "protocol": proto, "seed": 0,
                 "label": f"B0_{proto}_s0"})

env = dict(os.environ)
env.update({"LD_LIBRARY_PATH": "/home/hxz/miniconda3/envs/jittor_env/lib:" + env.get("LD_LIBRARY_PATH", ""),
            "OMP_NUM_THREADS": "4", "MKL_NUM_THREADS": "4",
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUNBUFFERED": "1"})

pending = list(jobs)
running = []
done = []
t0 = time.time()


def status():
    d = {"elapsed_sec": time.time() - t0, "n_done": len(done), "n_pending": len(pending),
         "running": [{"label": x["label"], "pid": x["pid"], "gpu": x["gpu"]} for x in running],
         "done": done}
    p = os.path.join(OUT, "run_status.json.tmp")
    json.dump(d, open(p, "w"), indent=1, sort_keys=True)
    os.replace(p, os.path.join(OUT, "run_status.json"))


while pending or running:
    while pending and len(running) < len(GPUS):
        j = pending.pop(0)
        gpu = GPUS[len(running) % len(GPUS)]
        log = os.path.join(LOG, f"run_{j['label']}.log")
        if j["role"] == "candidate":
            cmd = [PY, RUNNER, "--arm", "H6-RESET", "--lossnorm", "off",
                   "--h6-variant", "QMC-GC", "--margin-arm", j["arm"],
                   "--nepochs", "10", "--seed", "0", "--protocol", j["protocol"],
                   "--tag", f"R351_{j['arm']}_{j['protocol']}_s0", "--gpu", str(gpu),
                   "--run-root", os.path.join(BASE, "runs", f"R351_{j['arm']}_s0")]
        elif j["role"] == "control_qmc":
            cmd = [PY, RUNNER, "--arm", "H6-RESET", "--lossnorm", "off",
                   "--h6-variant", "QMC-GC", "--margin-arm", "off",
                   "--nepochs", "10", "--seed", "0", "--protocol", j["protocol"],
                   "--tag", f"R351_QMC_OFF_{j['protocol']}_s0", "--gpu", str(gpu),
                   "--run-root", os.path.join(BASE, "runs", "R351_QMC_OFF_s0")]
        else:
            cmd = [PY, B0RUNNER, "--arm", "B0-H6WEIGHT", "--nepochs", "10",
                   "--seed", "0", "--protocol", j["protocol"],
                   "--tag", f"R351_B0_{j['protocol']}_s0", "--gpu", str(gpu),
                   "--run-root", os.path.join(BASE, "runs", "R351_B0_s0")]
        lf = open(log, "w")
        p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env, cwd=REPO)
        r = dict(j)
        r.update({"proc": p, "pid": p.pid, "gpu": gpu, "log": log, "cmd": cmd, "start": time.time()})
        running.append(r)
        print(f"[r351] START {j['label']} gpu={gpu} pid={p.pid}", flush=True)
    still = []
    for r in running:
        rc = r["proc"].poll()
        if rc is None:
            still.append(r)
            continue
        rec = {k: r[k] for k in ("role", "arm", "protocol", "seed", "label", "gpu", "pid", "log", "cmd")}
        rec.update({"rc": rc, "elapsed_sec": time.time() - r["start"]})
        done.append(rec)
        print(f"[r351] END {r['label']} rc={rc} {rec['elapsed_sec']:.1f}s", flush=True)
    running = still
    status()
    if pending or running:
        time.sleep(20)
status()
json.dump({"n_jobs": len(jobs), "done": done, "elapsed_sec": time.time() - t0},
          open(os.path.join(OUT, "run_manifest.json"), "w"), indent=1, sort_keys=True)
print(json.dumps({"n_jobs": len(jobs), "n_ok": sum(1 for d in done if d["rc"] == 0),
                  "n_failed": sum(1 for d in done if d["rc"] != 0)}, indent=1), flush=True)

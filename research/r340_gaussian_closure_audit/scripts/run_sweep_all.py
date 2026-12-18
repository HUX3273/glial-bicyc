#!/usr/bin/env python3
"""Driver: run closure_sweep.py for all 18 R330 runs with bounded concurrency, then merge."""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r340_lib as L  # noqa: E402


def merge_csv(prefix, out_path, labels):
    keys = None
    total = 0
    tmp = out_path + ".tmp"
    with open(tmp, "w", newline="") as out:
        w = None
        for lab in labels:
            p = os.path.join(L.OUTPUTS, "results", f"{prefix}__{lab}.csv")
            if not os.path.isfile(p):
                raise FileNotFoundError(p)
            with open(p, newline="") as fh:
                r = csv.DictReader(fh)
                if keys is None:
                    keys = r.fieldnames
                    w = csv.DictWriter(out, fieldnames=keys)
                    w.writeheader()
                elif r.fieldnames != keys:
                    raise RuntimeError(f"header mismatch {p}: {r.fieldnames} vs {keys}")
                for row in r:
                    w.writerow(row)
                    total += 1
    os.replace(tmp, out_path)
    return total


def main():
    man = L.load_json(os.path.join(L.EVIDENCE, "MANIFEST.json"))
    labels = [L.run_meta(r)["label"] for r in man["runs"]]
    max_par = int(os.environ.get("R340_PARALLEL", "6"))
    env = dict(os.environ)
    env["OMP_NUM_THREADS"] = "8"
    env["MKL_NUM_THREADS"] = "8"
    env["R340_THREADS"] = "8"
    env.setdefault("LD_LIBRARY_PATH", "/home/hxz/miniconda3/envs/jittor_env/lib")
    py = sys.executable
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "closure_sweep.py")
    os.makedirs(os.path.join(L.OUTPUTS, "results"), exist_ok=True)
    os.makedirs(os.path.join(L.R340_ROOT, "logs"), exist_ok=True)
    pending = list(labels)
    running = []
    t0 = time.time()
    while pending or running:
        while pending and len(running) < max_par:
            lab = pending.pop(0)
            logp = os.path.join(L.R340_ROOT, "logs", f"sweep_{lab}.log")
            logf = open(logp, "w")
            p = subprocess.Popen([py, script, "--run", lab], stdout=logf, stderr=subprocess.STDOUT,
                                 env=env, cwd=L.R340_ROOT)
            running.append((lab, p, logf, logp, time.time()))
            print(f"[driver] started {lab} pid={p.pid}", flush=True)
        time.sleep(5)
        still = []
        for lab, p, logf, logp, ts in running:
            rc = p.poll()
            if rc is None:
                still.append((lab, p, logf, logp, ts))
            else:
                logf.close()
                print(f"[driver] finished {lab} rc={rc} in {time.time()-ts:.1f}s", flush=True)
                if rc != 0:
                    tail = open(logp).read()[-2000:]
                    print(f"[driver] FAILED {lab}\n{tail}", flush=True)
                    raise SystemExit(1)
        running = still
    merged = {}
    for prefix in ("closure_moments_shape", "readout_class_metrics", "readout_boundary_summary"):
        outp = os.path.join(L.OUTPUTS, "results", f"{prefix}.csv")
        n = merge_csv(prefix, outp, labels)
        merged[prefix] = {"rows": n, "path": outp}
    sums = []
    for lab in labels:
        p = os.path.join(L.OUTPUTS, "results", f"run_summary__{lab}.json")
        sums.append(L.load_json(p))
    L.write_json(os.path.join(L.OUTPUTS, "results", "sweep_all_summary.json"),
                 {"labels": labels, "merged": merged, "runs": sums,
                  "elapsed_sec": time.time() - t0})
    print(json.dumps({"merged": merged, "elapsed_sec": time.time() - t0}, indent=1))


if __name__ == "__main__":
    main()

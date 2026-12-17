#!/usr/bin/env python3
"""R330 offline aggregation: run zero-update probes on all 18 instrumented runs
and summarize per-protocol/task diagnostic channels."""
import json
import os
import statistics as st
import subprocess
import sys

ROOT = "/data/hxz/fsccl74_h6_autoresearch"
PY = "/home/hxz/miniconda3/envs/jittor_env/bin/python"
OUTDIR = "/data/hxz/fsccl74_h6_autoresearch/runs/_r330_probes"
os.makedirs(OUTDIR, exist_ok=True)

CELLS = []
for pr in ("P0", "P3"):
    for arm in ("B0-H6WEIGHT", "C016", "C017"):
        for seed in (0, 1, 2):
            suffix = "s0b" if seed == 0 else f"s{seed}"
            if arm == "B0-H6WEIGHT":
                root = f"{ROOT}/runs/R330_B0H6WEIGHT_{pr}_{suffix}"
            else:
                root = f"{ROOT}/runs/R330_H6_{arm}_{pr}_{suffix}"
            CELLS.append((pr, arm, seed, root))

CHANNELS = [
    "cos_CE_D_mean", "lambda_D_over_CE", "grad_norm_CE_mean", "grad_norm_D_mean",
    "G_trace", "G_eff_rank", "grad_norm_AC", "cos_CE_AC_mean",
    "overlap_continuous_pulled", "overlap_continuous_posttransport",
    "chi_pulled_k8", "chi_post_k8", "a_pulled_k8",
    "transport_support_error_mean", "gaussian_mean_err_norm_mean",
    "gaussian_cov_err_fro_mean", "J_Ag_cond",
]

probes = {}
for pr, arm, seed, root in CELLS:
    outp = f"{OUTDIR}/{pr}_{arm}_s{seed}.json"
    if not os.path.isfile(outp):
        cmd = [PY, "/tmp/r330_probe_one.py", root, pr, arm, str(seed), outp]
        env = dict(os.environ)
        env["LD_LIBRARY_PATH"] = "/home/hxz/miniconda3/envs/jittor_env/lib:" + env.get("LD_LIBRARY_PATH", "")
        res = subprocess.run(cmd, capture_output=True, text=True, env=env)
        if res.returncode != 0:
            print("probe failed", pr, arm, seed, res.stderr[-300:])
            continue
    probes[(pr, arm, seed)] = json.load(open(outp))

print("probed cells:", len(probes), "of", len(CELLS))

summary = {}
for pr in ("P0", "P3"):
    K = 10 if pr == "P0" else 20
    for ch in CHANNELS:
        row = {}
        for arm in ("B0-H6WEIGHT", "C016", "C017"):
            vals_by_task = {}
            for t in range(5, K):
                xs = []
                for seed in (0, 1, 2):
                    p = probes.get((pr, arm, seed))
                    if not p:
                        continue
                    r = next((x for x in p["tasks"] if x["task"] == t and x.get("available")), None)
                    if r and r.get(ch) is not None:
                        xs.append(float(r[ch]))
                vals_by_task[t] = {"mean": st.mean(xs) if xs else None,
                                   "sd": st.stdev(xs) if len(xs) > 1 else 0.0,
                                   "n": len(xs), "vals": xs}
            row[arm] = vals_by_task
        summary[(pr, ch)] = row

    # paired C017-C016 per task/seed and pairwise directionality
    pair = {}
    for ch in ("cos_CE_D_mean", "chi_pulled_k8", "chi_post_k8", "transport_support_error_mean",
               "gaussian_mean_err_norm_mean", "gaussian_cov_err_fro_mean", "J_Ag_cond"):
        pair[ch] = {}
        for t in range(5, K):
            ds = []
            for seed in (0, 1, 2):
                a = probes.get((pr, "C016", seed)); b = probes.get((pr, "C017", seed))
                if not a or not b:
                    continue
                ra = next((x for x in a["tasks"] if x["task"] == t and x.get("available")), None)
                rb = next((x for x in b["tasks"] if x["task"] == t and x.get("available")), None)
                if ra and rb and ra.get(ch) is not None and rb.get(ch) is not None:
                    ds.append(float(rb[ch]) - float(ra[ch]))
            pair[ch][t] = {"mean": st.mean(ds) if ds else None,
                           "signs": [1 if v > 0 else (-1 if v < 0 else 0) for v in ds],
                           "vals": ds}
    summary[(pr, "C017_minus_C016")] = pair

json.dump({str(k): v for k, v in summary.items()},
          open("/tmp/r330_aggregate.json", "w"), indent=1)

print("channel trajectories (task-mean across seeds):")
for pr in ("P0", "P3"):
    print("==", pr)
    for ch in ("cos_CE_D_mean", "lambda_D_over_CE", "chi_pulled_k8", "chi_post_k8",
               "transport_support_error_mean", "gaussian_mean_err_norm_mean", "gaussian_cov_err_fro_mean"):
        parts = []
        for arm in ("B0-H6WEIGHT", "C016", "C017"):
            row = summary[(pr, ch)][arm]
            first = row[5]["mean"]; last = row[19 if pr == "P3" else 9]["mean"]
            if first is not None and last is not None:
                parts.append("%s %.3f→%.3f" % (arm[:5], first, last))
            else:
                parts.append("%s n/a" % arm[:5])
        print("  %-34s %s" % (ch, " | ".join(parts)))
print("wrote /tmp/r330_aggregate.json")

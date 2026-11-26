"""One-shot status probe for all ASTRO-MEM runs (server side).

Prints a compact, diff-friendly block: per-run task count, current A_inc/A_last,
glial diagnostics, and any error found in stderr or the main log.
"""
import glob
import json
import os
import re
import subprocess

ROOT = "/data/hxz/official_repro/BiCyc/results_astro"
LOGS = "/data/hxz/official_repro/astro_logs"


def read_tag(d):
    logs = sorted(glob.glob(d + "/raw_log-*.txt"))
    if not logs:
        return {}
    out = {}
    for line in open(logs[-1], errors="ignore"):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("group") == "test" and r.get("name") == "acc_tag":
            out[(int(r["task"]), int(r["iter"]))] = float(r["value"])
    return out


def metrics(d):
    if not d:
        return None
    T = max(t for t, _ in d) + 1
    rows = []
    for t in range(T):
        v = [d[(t, u)] for u in range(t + 1) if (t, u) in d]
        if len(v) != t + 1:
            return None
        rows.append(sum(v) / len(v))
    return T, sum(rows) / len(rows), rows[-1]


print("time:", subprocess.run(["date", "+%H:%M"], capture_output=True, text=True).stdout.strip())
print("gpu:", subprocess.run(
    ["nvidia-smi", "--query-gpu=index,memory.used,temperature.gpu",
     "--format=csv,noheader"], capture_output=True, text=True).stdout.strip().replace("\n", " | "))
print()

runs = sorted(os.path.basename(p) for p in glob.glob(ROOT + "/*") if os.path.isdir(p))
print("%-46s %3s %8s %8s %6s %s" % ("run", "T", "A_inc", "A_last", "done", "err"))
for r in runs:
    d = os.path.join(ROOT, r)
    m = metrics(read_tag(d))
    std = sorted(glob.glob(d + "/stdout-*.txt"))
    done = bool(std) and "Done!" in open(std[-1], errors="ignore").read()
    err = ""
    for f in glob.glob(d + "/stderr-*.txt"):
        txt = open(f, errors="ignore").read().strip()
        if txt:
            line = [l for l in txt.splitlines() if l.strip()][-1]
            err = line[:60]
    tag = r.replace("cifar100_icarl_bicyc_lebt_", "")
    if m:
        print("%-46s %3d %8.3f %8.3f %6s %s" % (tag, m[0], m[1], m[2], "Y" if done else "", err))
    else:
        print("%-46s %3s %8s %8s %6s %s" % (tag, "-", "-", "-", "Y" if done else "", err))

print("\n-- glial diag (latest per run) --")
for f in sorted(glob.glob(LOGS + "/*.diag.jsonl")):
    lines = open(f, errors="ignore").read().strip().splitlines()
    if not lines:
        continue
    d = json.loads(lines[-1])
    keys = ("task", "glial_mode", "dM_n_changed_mean", "dM_max", "C_n_match",
            "dC_nz_mean", "A_sum_c", "A_alloc_over_request")
    print(os.path.basename(f).replace(".diag.jsonl", ""), {k: d[k] for k in keys if k in d})

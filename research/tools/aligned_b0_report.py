"""Compare H6-RESET against the hyperparameter-aligned B0 control at 200ep.

The aligned control (B0-H6WEIGHT) is approach=bicyc with lambda_bi=2.95 and LEBT/APG off,
every other training parameter identical to H6. All three arms are read from their own raw
matrices and recomputed with the single evaluator, then paired by seed.

Usage: python aligned_b0_report.py
"""
import glob
import json
import math
import os
import statistics as st
import sys

R = "/data/hxz/fsccl74_h6_autoresearch"
G = os.path.join(R, "gate0_canonical_20261213")
sys.path.insert(0, G)
from official_metrics import compute_official_metrics  # noqa: E402

def metrics_from_matrix(m, n_i):
    r = compute_official_metrics(m, n_i)
    return {"A_last": r["A_last"], "A_inc": r["A_inc"], "F_last": r["F_last"],
            "P_w": r["A_last"] + r["F_last"]}

# ---- aligned control ----------------------------------------------------------
CTRL = {}
for p in glob.glob(os.path.join(R, "runs", "B0H6W_200ep_20261213", "*", "b0_summary.json")):
    if "_aborted" in p:
        continue
    s = json.load(open(p))
    m = s["matrix"]
    if max(max(r) for r in m) <= 1.5:
        m = [[v * 100 for v in r] for r in m]
    CTRL[int(s["seed"])] = metrics_from_matrix(m, s.get("task_class_counts") or [10] * len(m))

# ---- H6 and official, archived verified matrices ------------------------------
def from_txt(path):
    rows = [[float(x) * 100 for x in line.split()] for line in open(path) if line.strip()]
    return metrics_from_matrix(rows, [10] * len(rows))

base = os.path.join(R, "repo", "research", "gate0", "acc_tag")
H6 = {s: from_txt(os.path.join(base, "H6-RESET_s%d.txt" % s)) for s in (0, 1, 2)}
B0 = {s: from_txt(os.path.join(base, "B0_s%d.txt" % s)) for s in (0, 1, 2)}

print("P0 / 200ep / seeds 0-2, all three arms recomputed from raw matrices (Eq.27)\n")
hdr = "%-6s %-16s %8s %8s %8s %8s"
print(hdr % ("seed", "arm", "A_last", "A_inc", "F_last", "P_w"))
for s in (0, 1, 2):
    for name, d in (("Official-B0", B0[s]), ("B0-H6WEIGHT", CTRL[s]), ("H6-RESET", H6[s])):
        print(hdr % (s, name, "%.3f" % d["A_last"], "%.3f" % d["A_inc"],
                     "%.3f" % d["F_last"], "%.3f" % d["P_w"]))
    print()

print("%-12s %10s %10s %10s" % ("mean", "A_last", "A_inc", "F_last"))
for name, D in (("Official-B0", B0), ("B0-H6WEIGHT", CTRL), ("H6-RESET", H6)):
    print("%-12s %10.3f %10.3f %10.3f" % (
        name, st.mean(D[s]["A_last"] for s in (0, 1, 2)),
        st.mean(D[s]["A_inc"] for s in (0, 1, 2)),
        st.mean(D[s]["F_last"] for s in (0, 1, 2))))

print("\nPaired per-seed deltas H6 - aligned control (positive A / negative F is better):")
for key in ("A_last", "A_inc", "F_last"):
    d = [H6[s][key] - CTRL[s][key] for s in (0, 1, 2)]
    mean, sd = st.mean(d), st.stdev(d)
    mde = 4.303 * sd / math.sqrt(3)
    fav = sum(1 for x in d if (x < 0 if key == "F_last" else x > 0))
    print("  %-7s per-seed %s  mean %+.3f  sd %.3f  MDE %.3f  favourable %d/3  significant %s"
          % (key, ["%+.2f" % x for x in d], mean, sd, mde, fav, abs(mean) > mde))

print("\nPaired per-seed deltas H6 - official B0 (for scale):")
for key in ("A_last", "A_inc", "F_last"):
    d = [H6[s][key] - B0[s][key] for s in (0, 1, 2)]
    mean, sd = st.mean(d), st.stdev(d)
    mde = 4.303 * sd / math.sqrt(3)
    fav = sum(1 for x in d if (x < 0 if key == "F_last" else x > 0))
    print("  %-7s per-seed %s  mean %+.3f  sd %.3f  MDE %.3f  favourable %d/3  significant %s"
          % (key, ["%+.2f" % x for x in d], mean, sd, mde, fav, abs(mean) > mde))

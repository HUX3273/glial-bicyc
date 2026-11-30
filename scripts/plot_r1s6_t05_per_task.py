#!/usr/bin/env python
"""Per-task final accuracy for the R1-S6 T05 result.

Mimics the R1-S4 per-task figure: one line per arm, final task accuracy on
the 10 CIFAR-100 tasks at seed 1993.  All values are read from recorded
matrices; nothing is smoothed or re-fitted.
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from lebt_apg_metrics import _parse_matrix  # noqa: E402

ROOT = os.path.dirname(HERE)
RAWDIR = os.path.join(ROOT, "research", "LEBT_APG_SEARCH", "raw")
OUT = os.path.join(ROOT, "research", "LEBT_APG_SEARCH", "plots")
os.makedirs(OUT, exist_ok=True)


def final_from_raw(path):
    mat, _ = _parse_matrix(path)
    return [float(mat[(9, u)]) for u in range(10)]


def final_from_json(path, seed):
    with open(path, encoding="utf-8") as fh:
        rec = json.load(fh)[str(seed)]
    return [float(rec["matrix"]["9,%d" % u]) for u in range(10)]


c0 = final_from_raw(os.path.join(
    ROOT, "results", "BTAPG_R1S", "raw_logs",
    "cifar100_icarl_bicyc_B0_s1993", "raw_log-2026-11-29-20-11-06.txt"))
q03 = final_from_raw(os.path.join(ROOT, "results", "Q03_s1993_raw.txt"))
t01 = final_from_json(os.path.join(RAWDIR, "T01_metrics.json"), 1993)
t05 = final_from_json(os.path.join(RAWDIR, "T05_metrics.json"), 1993)

x = np.arange(10)
fig, ax = plt.subplots(figsize=(8.4, 4.9))
for y, lab, style in [
    (c0, "Official BiCyC C0", dict(color="#222222", lw=2.2, marker="o")),
    (q03, "Q03 (λbi 2.95, blend .25)", dict(color="#1f77b4", lw=1.8, marker="s", ls="--")),
    (t01, "T01 (early λ 1.0, late 2.95)", dict(color="#2ca02c", lw=1.9, marker="^", ls=":")),
    (t05, "T05 (early λ 1.0, late 3.05)", dict(color="#d62728", lw=2.6, marker="D")),
]:
    ax.plot(x, y, label=lab, markersize=5, **style)

ax.set_xticks(x)
ax.set_xlabel("Task index")
ax.set_ylabel("Final accuracy (%)")
ax.set_title("CIFAR-100 10×10, 30 epochs/task (seed 1993)")
ax.set_ylim(18, 54)
ax.grid(alpha=0.25)
ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.16),
          ncol=2, frameon=False)
fig.tight_layout()
out = os.path.join(OUT, "r1s6_t05_per_task_final.png")
fig.savefig(out, dpi=180)
print(out)

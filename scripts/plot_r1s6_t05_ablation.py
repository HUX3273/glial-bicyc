#!/usr/bin/env python
"""T05 causal ablation figure (seed 1993).

Left: final per-task accuracy for C0, T05, and the three ablations.
Right: 2x2 LEBT x APG decomposition for A_last and Forgetting.
All values come from recorded raw-log matrices; no smoothing.
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW = os.path.join(ROOT, "research", "LEBT_APG_SEARCH", "raw", "ABLATION_metrics.json")
OUT = os.path.join(ROOT, "research", "LEBT_APG_SEARCH", "plots")
os.makedirs(OUT, exist_ok=True)

with open(RAW, encoding="utf-8") as fh:
    M = json.load(fh)

x = np.arange(10)
fig = plt.figure(figsize=(12.2, 5.2))
gs = fig.add_gridspec(2, 2, width_ratios=[1.45, 1.0], height_ratios=[1, 1],
                      wspace=0.30, hspace=0.45)
ax = fig.add_subplot(gs[:, 0])
ax_a = fig.add_subplot(gs[0, 1])
ax_f = fig.add_subplot(gs[1, 1])

# ---------------------------------------------------------------- left panel
styles = [
    ("C0", "Official BiCyC C0", dict(color="#222222", lw=2.2, marker="o")),
    ("T05", "T05 (LEBT + APG)", dict(color="#d62728", lw=2.7, marker="D")),
    ("A05", "A05: LEBT only (no APG)", dict(color="#1f77b4", lw=1.9, marker="s", ls="--")),
    ("A06", "A06: APG only (no LEBT)", dict(color="#ff7f0e", lw=1.9, marker="^", ls=":")),
    ("A07", "A07: neither (schedule only)", dict(color="#7f7f7f", lw=1.8, marker="v", ls="-.")),
]
for key, lab, sty in styles:
    ax.plot(x, M[key]["final_per_task"], label=lab, markersize=5, **sty)

ax.axvline(4.5, color="#999999", lw=1.0, ls=(0, (2, 2)))
ax.text(4.55, 54.2, "late modules on", fontsize=8, color="#666666", va="top")
ax.set_xticks(x)
ax.set_xlabel("Task index")
ax.set_ylabel("Final accuracy (%)")
ax.set_title("T05 causal ablation: final per-task accuracy (seed 1993)", fontsize=11)
ax.set_ylim(20, 56)
ax.grid(alpha=0.25)
ax.legend(fontsize=7.6, loc="upper center", bbox_to_anchor=(0.5, -0.14),
          ncol=2, frameon=False)

# --------------------------------------------------------------- right panel
order = ["A07", "A06", "A05", "T05"]
labels = ["neither", "APG only", "LEBT only", "LEBT+APG"]
colors = ["#7f7f7f", "#ff7f0e", "#1f77b4", "#d62728"]
xs = np.arange(len(order))
a_last = [M[k]["A_last"] for k in order]
forget = [M[k]["Forget"] for k in order]

bars = ax_a.bar(xs, a_last, color=colors, width=0.62, alpha=0.92)
ax_a.axhline(M["C0"]["A_last"], color="#222222", lw=1.3, ls="--")
ax_a.text(3.42, M["C0"]["A_last"] + 0.05, "C0", fontsize=7.5, ha="right", color="#222222")
for b, v in zip(bars, a_last):
    ax_a.text(b.get_x() + b.get_width() / 2, v + 0.035, f"{v:.2f}",
              ha="center", va="bottom", fontsize=7.8)
ax_a.set_xticks(xs)
ax_a.set_xticklabels(labels, fontsize=7.8)
ax_a.set_ylim(38.6, 41.8)
ax_a.set_ylabel("A_last", fontsize=8.5)
ax_a.set_title("2x2 LEBT x APG: A_last (higher better)", fontsize=9.5)
ax_a.grid(axis="y", alpha=0.22)

bars = ax_f.bar(xs, forget, color=colors, width=0.62, alpha=0.92)
ax_f.axhline(M["C0"]["Forget"], color="#222222", lw=1.3, ls="--")
ax_f.text(3.42, M["C0"]["Forget"] + 0.05, "C0", fontsize=7.5, ha="right", color="#222222")
for b, v in zip(bars, forget):
    ax_f.text(b.get_x() + b.get_width() / 2, v + 0.035, f"{v:.2f}",
              ha="center", va="bottom", fontsize=7.8)
ax_f.set_xticks(xs)
ax_f.set_xticklabels(labels, fontsize=7.8)
ax_f.set_ylim(11.9, 16.4)
ax_f.set_ylabel("Forgetting", fontsize=8.5)
ax_f.set_title("2x2 LEBT x APG: Forgetting (lower better)", fontsize=9.5)
ax_f.grid(axis="y", alpha=0.22)

fig.text(0.755, 0.010,
         "Seed 1993 2x2.  Across 3 seeds: A05 (no APG) 53.67/40.84/15.12, 2/3 pass.\n"
         "APG fixes s1993: min3 -0.36 -> +0.24; mean effect -0.09/-0.15/-0.29.",
         ha="center", fontsize=7.2, color="#444444")

out = os.path.join(OUT, "r1s6_t05_ablation.png")
fig.savefig(out, dpi=190, bbox_inches="tight")
print(out)

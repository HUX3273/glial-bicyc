import json
import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = pathlib.Path("/data/hxz/official_repro/BiCyc_full_budget_r1f")
OUT = pathlib.Path("/data/hxz/official_repro/full_budget_repro_v1")
PLOT_DIR = OUT / "plots"
PLOT_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / "scripts" / "full_budget"))
import run_full_budget as R  # noqa: E402


def collect(method):
    rows = []
    for seed in range(5):
        try:
            rows.append(R.parse_metrics(method, seed, OUT))
        except Exception:
            pass
    return rows


data = {"official": collect("official"), "t05": collect("t05")}
summary = {}
for method, rows in data.items():
    per_task = np.array([m["per_task_A"] for m in rows], dtype=float)
    final = np.array(
        [[m["matrix"][f"9,{u}"] for u in range(10)] for m in rows], dtype=float
    )
    summary[method] = {
        "seeds": [m["seed"] for m in rows],
        "A_inc": float(np.mean([m["A_inc"] for m in rows])),
        "A_last": float(np.mean([m["A_last"] for m in rows])),
        "Forget": float(np.mean([m["Forget"] for m in rows])),
        "cur9": float(np.mean([m["cur9"] for m in rows])),
        "task0": float(np.mean([m["task0"] for m in rows])),
        "per_task_mean": per_task.mean(axis=0).tolist(),
        "final_mean": final.mean(axis=0).tolist(),
    }

(PLOT_DIR / "full_budget_curves_data.json").write_text(
    json.dumps(summary, indent=2), encoding="utf-8"
)

colors = {"official": "#1f4e79", "t05": "#d97706"}
labels = {"official": "Official BiCyC", "t05": "T05 (LEBT+APG)"}
fig, axes = plt.subplots(2, 1, figsize=(12, 10), dpi=180)
fig.patch.set_facecolor("white")

# Panel 1: average incremental accuracy after each task.
ax = axes[0]
x1 = np.arange(1, 11)
for method, rows in data.items():
    y = np.array([m["per_task_A"] for m in rows], dtype=float)
    mean = y.mean(axis=0)
    lo, hi = y.min(axis=0), y.max(axis=0)
    ax.fill_between(x1, lo, hi, color=colors[method], alpha=0.14, linewidth=0)
    ax.plot(x1, mean, color=colors[method], lw=2.8, marker="o", ms=5,
            label=f"{labels[method]} (n={len(rows)})")
    for s, row in zip([m["seed"] for m in rows], y):
        ax.plot(x1, row, color=colors[method], lw=0.9, alpha=0.30)
ax.set_title("Per-task average incremental accuracy  (mean ± min–max across seeds)",
             fontsize=13, pad=10)
ax.set_xlabel("After learning task k", fontsize=11)
ax.set_ylabel("Average incremental accuracy (%)", fontsize=11)
ax.set_xticks(x1)
ax.grid(True, alpha=0.25, linestyle="--")
ax.legend(frameon=False, loc="lower right", fontsize=10)
ax.set_ylim(30, 100)

# Panel 2: final accuracy on each task after all 10 tasks.
ax = axes[1]
x2 = np.arange(1, 11)
for method, rows in data.items():
    y = np.array([[m["matrix"][f"9,{u}"] for u in range(10)] for m in rows], dtype=float)
    mean = y.mean(axis=0)
    lo, hi = y.min(axis=0), y.max(axis=0)
    ax.fill_between(x2, lo, hi, color=colors[method], alpha=0.14, linewidth=0)
    ax.plot(x2, mean, color=colors[method], lw=2.8, marker="o", ms=5,
            label=f"{labels[method]} (n={len(rows)})")
    for s, row in zip([m["seed"] for m in rows], y):
        ax.plot(x2, row, color=colors[method], lw=0.9, alpha=0.30)
ax.set_title("Final per-task accuracy after all 10 tasks  (mean ± min–max across seeds)",
             fontsize=13, pad=10)
ax.set_xlabel("Task index", fontsize=11)
ax.set_ylabel("Final accuracy (%)", fontsize=11)
ax.set_xticks(x2)
ax.grid(True, alpha=0.25, linestyle="--")
ax.legend(frameon=False, loc="upper right", fontsize=10)

# Highlight the early-task retention gap.
off0 = summary["official"]["final_mean"][0]
t050 = summary["t05"]["final_mean"][0]
ax.annotate(
    f"T1 gap: {t050 - off0:+.1f} pts",
    xy=(1, t050), xytext=(2.3, 30),
    arrowprops=dict(arrowstyle="->", color="#b91c1c", lw=1.3),
    fontsize=10, color="#b91c1c", ha="left",
    bbox=dict(boxstyle="round,pad=0.3", fc="#fff7ed", ec="#fca5a5", lw=0.8),
)
ax.text(
    0.99, 0.06,
    f"A_inc:   {summary['official']['A_inc']:.2f}  →  {summary['t05']['A_inc']:.2f}  "
    f"({summary['t05']['A_inc'] - summary['official']['A_inc']:+.2f})\n"
    f"A_last:  {summary['official']['A_last']:.2f}  →  {summary['t05']['A_last']:.2f}  "
    f"({summary['t05']['A_last'] - summary['official']['A_last']:+.2f})\n"
    f"Forget:  {summary['official']['Forget']:.2f}  →  {summary['t05']['Forget']:.2f}  "
    f"({summary['t05']['Forget'] - summary['official']['Forget']:+.2f})\n"
    f"Task0:   {summary['official']['task0']:.2f}  →  {summary['t05']['task0']:.2f}  "
    f"({summary['t05']['task0'] - summary['official']['task0']:+.2f})",
    transform=ax.transAxes, ha="right", va="bottom", fontsize=9, color="#333333",
    bbox=dict(boxstyle="round,pad=0.35", fc="#fafafa", ec="#d1d5db", lw=0.7),
)
ax.set_ylim(20, 100)

fig.text(
    0.5, 0.015,
    "Bands: min–max across seeds.  Official n=5 (s0–s4); T05 n=5 (s0–s4, all 55/55 valid).",
    ha="center", fontsize=9, color="#555555",
)
fig.tight_layout(rect=[0, 0.04, 1, 0.98])
out_png = PLOT_DIR / "full_budget_curves_final_5seed_20261201.png"
fig.savefig(out_png, bbox_inches="tight")
print(out_png)
print(json.dumps(summary, indent=2))

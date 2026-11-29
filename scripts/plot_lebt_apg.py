#!/usr/bin/env python
"""Plot R1-S3 per-task behaviour and mechanism diagnostics.

Reads the metrics JSON produced by scripts/lebt_apg_metrics.py.  Every figure
uses only recorded values; no smoothing or re-fitting.
"""
import argparse
import json
import os
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


COLORS = {
    "C0": "#333333",
    "C1": "#1f77b4",
    "C2b1": "#ff7f0e",
    "C2b3": "#d62728",
    "C3b1": "#2ca02c",
    "C3b3": "#17becf",
    "C4b1": "#9467bd",
    "C4b3": "#8c564b",
    "C5b1": "#e377c2",
}


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def selected(runs, arms):
    return [r for r in runs if r.get("arm") in arms and r.get("status") == "complete"]


def mean_rows(rs):
    vals = defaultdict(list)
    for r in rs:
        rows = [float(x) for x in str(r.get("per_task_A_t", "")).split()]
        for i, x in enumerate(rows):
            vals[i].append(x)
    return [sum(v) / len(v) for _, v in sorted(vals.items())]


def matrix_cell(r, t, u):
    m = r.get("matrix") or {}
    v = m.get("%d,%d" % (t, u))
    return None if v is None else float(v)


def plot_curves(runs, arms, outdir, n):
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    for arm in arms:
        rs = [r for r in runs if r.get("arm") == arm and r.get("status") == "complete"]
        if not rs:
            continue
        rows = mean_rows(rs)
        ax.plot(range(1, len(rows) + 1), rows, marker="o", ms=3,
                color=COLORS.get(arm), label="%s (n=%d)" % (arm, len(rs)))
    ax.set_xlabel("task index")
    ax.set_ylabel("A_t (mean seen-task accuracy)")
    ax.set_title("Per-task average accuracy, 30 epochs")
    ax.set_xticks(range(1, n + 1))
    ax.grid(alpha=0.25)
    ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "per_task_A_t.png"), dpi=170)
    plt.close(fig)


def plot_task0(runs, arms, outdir, n):
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    for arm in arms:
        rs = [r for r in runs if r.get("arm") == arm and r.get("status") == "complete"]
        if not rs:
            continue
        ys = []
        for t in range(n):
            xs = [matrix_cell(r, t, 0) for r in rs]
            xs = [x for x in xs if x is not None]
            ys.append(sum(xs) / len(xs) if xs else None)
        ax.plot(range(1, n + 1), ys, marker="o", ms=3,
                color=COLORS.get(arm), label=arm)
    ax.set_xlabel("task index")
    ax.set_ylabel("accuracy on task 0")
    ax.set_title("Retention of the earliest task")
    ax.set_xticks(range(1, n + 1))
    ax.grid(alpha=0.25)
    ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "retention_task0.png"), dpi=170)
    plt.close(fig)


def plot_p(runs, arms, outdir):
    fig, ax = plt.subplots(figsize=(7.2, 4.0))
    for arm in arms:
        rs = [r for r in runs if r.get("arm") == arm and r.get("status") == "complete"]
        if not rs:
            continue
        by_task = defaultdict(list)
        for r in rs:
            for k, v in (r.get("P_fro_by_task") or {}).items():
                by_task[int(k)].append(float(v))
        ks = sorted(by_task)
        if not ks:
            continue
        ax.plot([k + 1 for k in ks], [sum(by_task[k]) / len(by_task[k]) for k in ks],
                marker="o", ms=3, color=COLORS.get(arm), label=arm)
    ax.set_xlabel("task index at measurement")
    ax.set_ylabel(r"$\|P\|_F$")
    ax.set_title("APG operator norm through training")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "apg_P_fro.png"), dpi=170)
    plt.close(fig)


def plot_groups(runs, arms, outdir):
    groups = ["backbone", "classifier", "distiller", "adapter"]
    fig, axes = plt.subplots(1, 4, figsize=(11.5, 3.4), sharey=False)
    for ax, g in zip(axes, groups):
        labels, vals, colors = [], [], []
        for arm in arms:
            rs = [r for r in runs if r.get("arm") == arm and r.get("status") == "complete"]
            xs = []
            for r in rs:
                d = (r.get("param_groups") or {}).get(g) or {}
                if d.get("update_mean") is not None:
                    xs.append(float(d["update_mean"]))
            if xs:
                labels.append(arm)
                vals.append(sum(xs) / len(xs))
                colors.append(COLORS.get(arm))
        ax.bar(range(len(vals)), vals, color=colors)
        ax.set_xticks(range(len(labels)))
        ax.set_xticklabels(labels, rotation=60, fontsize=6)
        ax.set_title(g, fontsize=8)
        ax.grid(axis="y", alpha=0.25)
    fig.suptitle("Mean per-update parameter update norm, by optimizer param group", fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "per_group_update_norm.png"), dpi=170)
    plt.close(fig)


def plot_grad_ratio(runs, arms, outdir):
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    labels, cls, kd, colors = [], [], [], []
    for arm in arms:
        rs = [r for r in runs if r.get("arm") == arm and r.get("status") == "complete"]
        if not rs:
            continue
        c = [float(r["grad_cls_ratio_mean"]) for r in rs if r.get("grad_cls_ratio_mean") is not None]
        d = [float(r["grad_distill_ratio_mean"]) for r in rs if r.get("grad_distill_ratio_mean") is not None]
        if c or d:
            labels.append(arm)
            cls.append(sum(c) / len(c) if c else 0.0)
            kd.append(sum(d) / len(d) if d else 0.0)
            colors.append(COLORS.get(arm))
    x = range(len(labels))
    ax.bar([i - 0.18 for i in x], cls, width=0.36, color=colors, label="CE/AC feature grad ratio")
    ax.bar([i + 0.18 for i in x], kd, width=0.36, color=colors, alpha=0.45,
           hatch="//", label="KD/transport grad ratio")
    ax.axhline(1.0, color="gray", lw=0.8, ls="--")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, rotation=45, ha="right")
    ax.set_ylabel("post / pre gradient norm")
    ax.set_title("APG routing dose by semantic path")
    ax.legend(fontsize=7)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "apg_grad_ratio.png"), dpi=170)
    plt.close(fig)


def plot_deltas(runs, outdir, n):
    """Per-task A_t difference of the fused arms from C1 and matched C4."""
    by_arm = {}
    for arm in ("C1", "C3b1", "C3b3", "C4b1", "C4b3"):
        rs = [r for r in runs if r.get("arm") == arm and r.get("status") == "complete"]
        if rs:
            by_arm[arm] = mean_rows(rs)
    if "C1" not in by_arm:
        return
    pairs = [("C3b1", "C1"), ("C3b3", "C1"), ("C3b1", "C4b1"), ("C3b3", "C4b3")]
    labels = ["C3b1-C1", "C3b3-C1", "C3b1-C4b1", "C3b3-C4b3"]
    width = 0.2
    fig, ax = plt.subplots(figsize=(8.0, 3.8))
    idx = list(range(n))
    for j, ((a, b), lab) in enumerate(zip(pairs, labels)):
        if a not in by_arm or b not in by_arm:
            continue
        vals = [by_arm[a][i] - by_arm[b][i] for i in range(min(n, len(by_arm[a]), len(by_arm[b])))]
        ax.bar([i + (j - 1.5) * width for i in idx[:len(vals)]], vals, width=width, label=lab)
    ax.axhline(0.0, color="black", lw=0.8)
    ax.set_xlabel("task index")
    ax.set_ylabel(r"$\Delta A_t$ (accuracy points)")
    ax.set_title("Per-task acquisition difference (mean over seeds)")
    ax.set_xticks(idx)
    ax.set_xticklabels([str(i + 1) for i in idx])
    ax.grid(axis="y", alpha=0.25)
    ax.legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, "acquisition_delta.png"), dpi=170)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--metrics", default="results/LEBT_APG_INTEGRATION/metrics/lebt_apg_r1s3_metrics.json")
    ap.add_argument("--outdir", default="results/LEBT_APG_INTEGRATION/plots")
    ap.add_argument("--c0", default="results/BTAPG_R1S/metrics/btapg_r1s_metrics.json")
    ap.add_argument("--num-tasks", type=int, default=10)
    ap.add_argument("--arms", nargs="+", default=["C0", "C1", "C2b1", "C2b3",
                                                  "C3b1", "C3b3", "C4b1", "C4b3", "C5b1"])
    args = ap.parse_args()
    data = load(args.metrics)
    runs = selected(data.get("runs", []), set(args.arms))
    if "C0" in args.arms and os.path.exists(args.c0):
        with open(args.c0, encoding="utf-8") as fh:
            r1s = json.load(fh)
        for r in r1s.get("runs", []):
            if r.get("arm") == "B0" and r.get("status") == "complete":
                r = dict(r)
                r["arm"] = "C0"
                runs.append(r)
    os.makedirs(args.outdir, exist_ok=True)
    plot_curves(runs, args.arms, args.outdir, args.num_tasks)
    plot_task0(runs, args.arms, args.outdir, args.num_tasks)
    plot_deltas(runs, args.outdir, args.num_tasks)
    plot_p(runs, args.arms, args.outdir)
    plot_groups(runs, args.arms, args.outdir)
    plot_grad_ratio(runs, args.arms, args.outdir)
    print("wrote figures to", args.outdir)


if __name__ == "__main__":
    main()

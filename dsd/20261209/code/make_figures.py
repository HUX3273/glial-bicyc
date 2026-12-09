#!/usr/bin/env python3
"""Descriptive figures for FSCCL-DSD Gate 0."""
from __future__ import annotations

import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = Path("/data/hxz/official_repro/BiCyc_official30_v1/fsccl_dsd_gate0_20261209")
FIG = OUT / "figures"
FIG.mkdir(exist_ok=True)


def rd(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def main():
    rows = [r for r in rd(OUT / "results/DSD_ALL.csv") if int(r["epoch"]) == 10]
    colors = {0: "#1f77b4", 1: "#ff7f0e", 2: "#2ca02c"}
    fig, ax = plt.subplots(figsize=(6.2, 4.2), dpi=180)
    for s in (0, 1, 2):
        rr = [r for r in rows if int(r["seed"]) == s]
        ax.scatter([float(r["normalized_dsd"]) for r in rr],
                   [float(r["old_margin_target"]) for r in rr],
                   s=18, alpha=0.72, color=colors[s], label="seed %d" % s)
    ax.set_xlabel("DSD at epoch 10 (unitless ratio)")
    ax.set_ylabel("Y = M0 - M200 (positive = damage)")
    ax.set_title("DSD vs independent old-task signed-margin damage")
    ax.legend(frameon=False, fontsize=9)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "fig_dsd_vs_damage.png")
    plt.close(fig)

    delta = rd(OUT / "results/HELDOUT_DELTA.csv")
    lon = [r for r in delta if r["split"] == "lonto"]
    fig, ax = plt.subplots(figsize=(6.2, 3.8), dpi=180)
    x = np.arange(len(lon))
    vals = [float(r["delta_rmse"]) for r in lon]
    ax.bar(x, vals, color="#d62728")
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels([r["fold"].replace("new", "j=") for r in lon], fontsize=8)
    ax.set_ylabel("ΔRMSE (DSD - controls)")
    ax.set_title("LONTO: ΔRMSE (DSD − controls)")
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "fig_lonto_delta.png")
    plt.close(fig)
    print("wrote figures")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Peak / forgetting decomposition for every arm at any budget.

R68 showed on P0/200ep that 57% of H6's A_last margin is better within-task
learning and 43% is reduced forgetting.  This tool applies the same exact
identity (d_final = d_peak - d_forg) at screening budgets, where the decisive
question is whether the peak part belongs to the lambda_bi change (B0-H6WEIGHT)
or to the LEBT/APG mechanism.

Usage: screen_peak_split.py RUN_ROOT [RUN_ROOT...]
"""
from __future__ import annotations

import glob
import json
import os
import sys


def variant(d):
    base = d.get("arm") or "?"
    if base != "H6-RESET":
        return base
    ln = d.get("lossnorm", "off")
    kn = int(d.get("apg_k_norm", 0) or 0)
    rm = d.get("apg_refresh_mode", "fixed")
    tag = "REF"
    if ln == "c13":
        tag = "C13"
    if kn == 1:
        tag = "KNORM" if ln == "off" else "KNORM+C13"
    if rm == "horizon":
        tag = "C14"
    return "H6-%s" % tag


def to_pct(m):
    if max(max(r) for r in m) <= 1.5:
        return [[v * 100.0 for v in row] for row in m]
    return [[float(v) for v in row] for row in m]


def stats(m):
    k = len(m)
    peak = [max(m[j][i] for j in range(i, k)) for i in range(k)]
    final = [m[k - 1][i] for i in range(k)]
    forg = [max(0.0, peak[i] - final[i]) for i in range(k)]
    return peak, final, forg


def mean(xs):
    return sum(xs) / len(xs) if xs else None


def main():
    rows = {}
    for root in sys.argv[1:]:
        for p in glob.glob(os.path.join(root, "*", "summary.json")) + \
                glob.glob(os.path.join(root, "*", "b0_summary.json")):
            if "_aborted" in p:
                continue
            try:
                d = json.load(open(p))
            except Exception:
                continue
            m = d.get("matrix")
            if not m or "seed" not in d:
                continue
            m = to_pct(m)
            peak, final, forg = stats(m)
            key = (d.get("protocol", "P0"), int(d["seed"]), variant(d))
            rows[key] = {"peak": mean(peak), "final": mean(final), "forg": mean(forg)}

    print("%-4s %-5s %-14s %8s %8s %8s" % ("proto", "seed", "variant", "peak", "final", "forg"))
    for (proto, seed, var) in sorted(rows):
        r = rows[(proto, seed, var)]
        print("%-4s %-5d %-14s %8.2f %8.2f %8.2f" % (proto, seed, var, r["peak"], r["final"], r["forg"]))

    print("\ndecomposition vs Official-B0, same protocol and seed")
    print("%-4s %-5s %-14s %9s %9s %9s %10s" % ("proto", "seed", "variant", "dPeak", "dForg", "dFinal", "peak_share"))
    for (proto, seed, var) in sorted(rows):
        if var == "Official-B0":
            continue
        b = rows.get((proto, seed, "Official-B0"))
        if not b:
            continue
        r = rows[(proto, seed, var)]
        dp = r["peak"] - b["peak"]; dg = r["forg"] - b["forg"]; df = r["final"] - b["final"]
        share = (100.0 * dp / (dp - dg)) if abs(dp - dg) > 1e-9 else float("nan")
        print("%-4s %-5d %-14s %+9.2f %+9.2f %+9.2f %9.1f%%"
              % (proto, seed, var, dp, dg, df, share))

    print("\ngroup means over available seeds (per protocol)")
    groups = {}
    for (proto, seed, var), r in rows.items():
        if var == "Official-B0":
            continue
        b = rows.get((proto, seed, "Official-B0"))
        if not b:
            continue
        g = groups.setdefault((proto, var), {"dp": [], "dg": [], "df": []})
        g["dp"].append(r["peak"] - b["peak"])
        g["dg"].append(r["forg"] - b["forg"])
        g["df"].append(r["final"] - b["final"])
    print("%-4s %-14s %5s %9s %9s %9s" % ("proto", "variant", "n", "dPeak", "dForg", "dFinal"))
    for (proto, var), g in sorted(groups.items()):
        print("%-4s %-14s %5d %+9.2f %+9.2f %+9.2f"
              % (proto, var, len(g["dp"]), mean(g["dp"]), mean(g["dg"]), mean(g["df"])))


if __name__ == "__main__":
    main()

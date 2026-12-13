#!/usr/bin/env python3
"""Decompose a stage x task accuracy matrix into plasticity vs retention.

Motivation (literature R46): Dohare et al., Nature 2024 show that continual
training degrades the ability to learn *new* tasks (loss of plasticity), which is
a different failure from catastrophic forgetting of *old* tasks.  The canonical
three metrics cannot separate them, because A_last, A_inc, F_last all mix both.

Every entry a[j, i] with i <= j is one of two things:
  * i == j : the accuracy on the task that was just learned -> plasticity
  * i <  j : accuracy on an earlier task after learning later ones -> retention

Definitions used here (diagnostic only, NOT the official metrics):
  P_end      = mean_i a[i, i]                      end-of-task plasticity
  P_first    = a[0, 0]
  P_last     = a[K-1, K-1]
  P_slope    = least-squares slope of a[i, i] vs i (pp per task)
  R_end      = mean_{i<K-1} a[K-1, i]              final-stage retention
  drop_i     = max_{j>=i} a[j, i] - a[K-1, i]      (unclipped, per task)

A large negative P_slope with flat retention means the deficit is plasticity,
not forgetting.  The opposite pattern means the deficit is transport/retention.

Usage:
  python decompose_matrix.py LABEL=path/to/acc_tag.txt [LABEL=path ...] [--json out]
"""
from __future__ import annotations

import json
import os
import sys


def load(path):
    rows = []
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rows.append([float(x) for x in line.split()])
    return rows


def decompose(m, scale=100.0):
    k = len(m)
    diag = [m[i][i] * scale for i in range(k)]
    final = [m[k - 1][i] * scale for i in range(k)]
    # slope of diagonal vs task index
    xs = list(range(k))
    mx = sum(xs) / k
    my = sum(diag) / k
    num = sum((xs[i] - mx) * (diag[i] - my) for i in range(k))
    den = sum((xs[i] - mx) ** 2 for i in range(k))
    slope = num / den if den else 0.0
    drop = [max(m[j][i] for j in range(i, k)) * scale - final[i] for i in range(k)]
    return {
        "K": k,
        "P_end": sum(diag) / k,
        "P_first": diag[0],
        "P_last": diag[-1],
        "P_slope_pp_per_task": slope,
        "R_end": sum(final[:-1]) / (k - 1) if k > 1 else 0.0,
        "diag": diag,
        "final_row": final,
        "drop": drop,
    }


def main():
    args = [a for a in sys.argv[1:]]
    out_json = None
    if "--json" in args:
        i = args.index("--json")
        out_json = args[i + 1]
        del args[i:i + 2]
    res = {}
    for spec in args:
        if "=" not in spec:
            print("skip (need LABEL=path):", spec, file=sys.stderr)
            continue
        label, path = spec.split("=", 1)
        if not os.path.exists(path):
            res[label] = {"error": "missing"}
            continue
        res[label] = decompose(load(path))

    hdr = ("label", "K", "P_end", "P_first", "P_last", "P_slope", "R_end")
    print("%-28s %3s %8s %8s %8s %9s %8s" % hdr)
    for label in sorted(res):
        r = res[label]
        if "error" in r:
            print("%-28s %s" % (label, r["error"]))
            continue
        print("%-28s %3d %8.2f %8.2f %8.2f %9.3f %8.2f"
              % (label, r["K"], r["P_end"], r["P_first"], r["P_last"],
                 r["P_slope_pp_per_task"], r["R_end"]))

    # paired deltas when the labels follow the ARM__PROTO__SEED convention
    groups = {}
    for label, r in res.items():
        if "error" in r or "__" not in label:
            continue
        arm, proto, seed = (label.split("__") + ["", ""])[:3]
        groups.setdefault((proto, seed), {})[arm] = r
    for (proto, seed), arms in sorted(groups.items()):
        names = sorted(arms)
        print("\n[%s seed=%s] arms=%s" % (proto, seed, ",".join(names)))
        for n in names:
            r = arms[n]
            print("  %-16s P_end=%6.2f P_slope=%7.3f R_end=%6.2f"
                  % (n, r["P_end"], r["P_slope_pp_per_task"], r["R_end"]))
        if len(names) == 2:
            a, b = arms[names[0]], arms[names[1]]
            print("  delta(%s - %s): P_end=%+6.2f P_slope=%+7.3f R_end=%+6.2f"
                  % (names[0], names[1], a["P_end"] - b["P_end"],
                     a["P_slope_pp_per_task"] - b["P_slope_pp_per_task"],
                     a["R_end"] - b["R_end"]))

    if out_json:
        with open(out_json, "w") as fh:
            json.dump(res, fh, indent=2, sort_keys=True)
        print("\nwrote", out_json)


if __name__ == "__main__":
    main()

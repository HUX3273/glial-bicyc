"""Reproduce the spectral-mask audit table (FINAL_REPORT §4) from shipped JSONL.

Each glial_diag/*.jsonl has one row per task t>=1 (task 0 never enters glial_step).
Per run we report:
    changed_dirs  = mean over tasks of dM_n_changed_mean   (out of 64 directions)
    dM_max        = max over tasks of dM_max
    alloc_ratio   = mean over tasks of A_alloc_over_request
    C_n_match     = sum over tasks of C_n_match
"""
from __future__ import annotations

import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DELIV = os.path.join(ROOT, "ASTRO_MEM_SPECTRAL_GLIAL_20261126")
if os.path.basename(ROOT) == "ASTRO_MEM_SPECTRAL_GLIAL_20261126":
    DELIV = ROOT
DIAG = os.path.join(DELIV, "evidence", "glial_diag")

RUNS = ["a1_30_s1993", "a1hi_30_s1993", "a2_30_s1993", "c1_30_s1993",
        "c1b_30_s1993", "null_200_s1993", "a1_200_s1993", "a1_200_s1994"]


def stat(rows, key, mode="mean"):
    vals = [r[key] for r in rows if isinstance(r.get(key), (int, float))]
    if not vals:
        return None
    if mode == "mean":
        return sum(vals) / len(vals)
    if mode == "max":
        return max(vals)
    return sum(vals)


def main() -> int:
    print(f"{'run':<18}{'tasks':>6}{'changed/64':>12}{'dM_max':>9}{'alloc/req':>11}{'C_n_match':>11}")
    for run in RUNS:
        hits = glob.glob(os.path.join(DIAG, run + ".diag.jsonl"))
        if not hits:
            print(f"{run:<18}  (no diag)")
            continue
        rows = [json.loads(l) for l in open(hits[0], encoding="utf-8") if l.strip()]
        g = [r for r in rows if r.get("dM_steps")]
        chg = stat(g, "dM_n_changed_mean")
        dmax = stat(g, "dM_max", "max")
        alloc = stat(g, "A_alloc_over_request")
        cm = sum(r.get("C_n_match", 0) for r in rows)
        fmt = lambda x, n=2: "-" if x is None else f"{x:.{n}f}"
        print(f"{run:<18}{len(g):>6}{fmt(chg):>12}{fmt(dmax,3):>9}{fmt(alloc,4):>11}{cm:>11}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

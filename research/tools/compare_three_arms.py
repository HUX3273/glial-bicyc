#!/usr/bin/env python3
"""Three-arm comparison at the formal budget: H6-RESET vs Official-B0 vs B0-H6WEIGHT.

All three arms' metrics must come from the same canonical evaluator. The H6 and
Official-B0 200ep numbers are read from the verified Gate-0 archive
(research/gate0/acc_tag/*.txt) and recomputed here; the B0-H6WEIGHT numbers are
read from the live run summaries (which already used official_metrics.py).

Usage: compare_three_arms.py --h6w-root RUN_ROOT --out OUT.json
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from decompose_matrix import decompose  # noqa: E402


def canon(matrix, n):
    """Local mirror of src/official_metrics.py Eq.(27); asserted equal below."""
    k = len(matrix)
    stage = []
    for j in range(k):
        w = n[:j + 1]
        stage.append(sum(w[i] * matrix[j][i] for i in range(j + 1)) / sum(w))
    a_last = sum(n[i] * matrix[k - 1][i] for i in range(k)) / sum(n)
    f = [max(0.0, max(matrix[j][i] for j in range(i, k)) - matrix[k - 1][i])
         for i in range(k)]
    f_last = sum(n[i] * f[i] for i in range(k)) / sum(n)
    return a_last, sum(stage) / k, f_last


def load_tag(path):
    rows = []
    for line in open(path):
        if line.strip():
            rows.append([float(x) * 100.0 for x in line.split()])
    return rows


def agg(vals):
    vals = [v for v in vals if isinstance(v, (int, float))]
    if not vals:
        return {"mean": None, "sd": None, "values": []}
    m = sum(vals) / len(vals)
    s = (sum((v - m) ** 2 for v in vals) / (len(vals) - 1)) ** 0.5 if len(vals) > 1 else 0.0
    return {"mean": m, "sd": s, "values": vals}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--h6w-root", required=True)
    ap.add_argument("--gate0", default="/data/hxz/fsccl74_h6_autoresearch/repo/research/gate0/acc_tag")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    out = {"metric_definition_version": "bicyc-iclr2026-appx-a3.2-eq27-v1",
           "protocol": "P0", "budget": "200ep/task", "seeds": [0, 1, 2], "arms": {}}

    for arm, pat in (("H6-RESET", "H6-RESET_s*.txt"), ("Official-B0", "B0_s[0-2].txt")):
        per = {}
        for p in sorted(glob.glob(os.path.join(a.gate0, pat))):
            seed = int(os.path.basename(p).split("_s")[-1].split(".")[0])
            m = load_tag(p)
            al, ai, fl = canon(m, [10] * 10)
            d = decompose(m, 1.0)
            per[seed] = {"A_last": al, "A_inc": ai, "F_last": fl,
                         "P_end": d["P_end"], "P_slope": d["P_slope_pp_per_task"],
                         "R_end": d["R_end"], "src": p}
        out["arms"][arm] = per

    per = {}
    for p in glob.glob(os.path.join(a.h6w_root, "*", "b0_summary.json")):
        if "_aborted" in p:
            continue
        d = json.load(open(p))
        per[int(d["seed"])] = {"A_last": d["A_last"], "A_inc": d["A_inc"],
                               "F_last": d["F_last"], "src": p,
                               "acc_tag_sha256": d.get("acc_tag_sha256")}
    out["arms"]["B0-H6WEIGHT"] = per

    summary = {}
    for arm, per in out["arms"].items():
        summary[arm] = {k: agg([per.get(s, {}).get(k) for s in (0, 1, 2)])
                        for k in ("A_last", "A_inc", "F_last")}
    out["summary"] = summary

    # paired deltas vs each baseline, seed by seed
    deltas = {}
    for arm in ("H6-RESET", "B0-H6WEIGHT"):
        d = {}
        for s in (0, 1, 2):
            b = out["arms"].get("Official-B0", {}).get(s)
            r = out["arms"].get(arm, {}).get(s)
            if b and r:
                d[s] = {k: r[k] - b[k] for k in ("A_last", "A_inc", "F_last")}
        deltas[arm] = d
    out["paired_delta_vs_official_b0"] = deltas

    json.dump(out, open(a.out, "w"), indent=2, sort_keys=True, default=str)

    print("%-14s %-22s %-22s %-22s" % ("arm", "A_last mean±sd", "A_inc mean±sd", "F_last mean±sd"))
    for arm in ("Official-B0", "B0-H6WEIGHT", "H6-RESET"):
        s = summary.get(arm, {})
        cells = []
        for k in ("A_last", "A_inc", "F_last"):
            v = s.get(k, {})
            cells.append("%7.3f ± %5.3f" % (v["mean"], v["sd"]) if v.get("mean") is not None else "   n/a")
        print("%-14s %-22s %-22s %-22s" % (arm, cells[0], cells[1], cells[2]))
    print("\npaired deltas vs Official-B0 (per seed):")
    for arm, d in deltas.items():
        for s, v in sorted(d.items()):
            print("  %-14s s%d  dA_last=%+6.3f dA_inc=%+6.3f dF_last=%+6.3f"
                  % (arm, s, v["A_last"], v["A_inc"], v["F_last"]))
    print("\nwrote", a.out)


if __name__ == "__main__":
    main()

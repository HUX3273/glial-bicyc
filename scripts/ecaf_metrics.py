"""Recompute the ECAF / reference metrics from shipped raw_log evidence.

Same formulas as scripts/make_tables.py and scripts/verify_all_runs.py (FACIL
task-agnostic), so the numbers here are directly comparable to TABLES.md:

    rows[t] = mean_{u<=t} acc(t,u)        A_inc = mean_t rows[t]     A_last = rows[9]
    Forget  = mean_{u<9} ( max_{t>=u} acc(t,u) - acc(9,u) )
    cur9    = acc(9,9)                    task0  = acc(9,0)

Usage:
    python scripts/ecaf_metrics.py            # table over every run it can find
    python scripts/ecaf_metrics.py --json out.json
"""
from __future__ import annotations

import argparse
import glob
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CANDS = [os.path.join(ROOT, "ASTRO_MEM_SPECTRAL_GLIAL_20261126"), ROOT]
DELIV = next((c for c in _CANDS if os.path.isdir(os.path.join(c, "evidence", "ecaf"))), _CANDS[0])

# run label -> evidence directory (relative to the delivery package)
RUNS = [
    # --- round-4 ECAF arms ---
    ("ecaf_full_s1993", "evidence/ecaf/ecaf_full_30_s1993"),
    ("ecaf_full_s1994", "evidence/ecaf/ecaf_full_30_s1994"),
    ("ecaf_f_s1993", "evidence/ecaf/ecaf_f_30_s1993"),
    ("ecaf_fc_s1993", "evidence/ecaf/ecaf_fc_30_s1993"),
    ("ecaf_fe_s1993", "evidence/ecaf/ecaf_fe_30_s1993"),
    ("ecaf_c_s1993", "evidence/ecaf/ecaf_c_30_s1993"),
    ("ecaf_sham_s1993", "evidence/ecaf/ecaf_sham_30_s1993"),
    ("ecaf_sham_s1994", "evidence/ecaf/ecaf_sham_30_s1994"),
    ("ecaf_f_s1994", "evidence/ecaf/ecaf_f_30_s1994"),
    ("ecaf_fullA_s1993", "evidence/ecaf/ecaf_fullA_30_s1993"),
    # --- round-5 ECAF-R arms ---
    ("ecafr_fix_s1993", "evidence/ecafr/ecafr_fix_30_s1993"),
    ("ecafr_d_s1993", "evidence/ecafr/ecafr_d_30_s1993"),
    ("ecafr_a_s1993", "evidence/ecafr/ecafr_a_30_s1993"),
    ("ecafr_full_s1993", "evidence/ecafr/ecafr_full_30_s1993"),
    ("ecafr_full_s1994", "evidence/ecafr/ecafr_full_30_s1994"),
    ("ecafr_fullF_s1993", "evidence/ecafr/ecafr_fullF_30_s1993"),
    ("ecafr_dadd_s1993", "evidence/ecafr/ecafr_dadd_30_s1993"),
    ("ecafr_loweng_s1993", "evidence/ecafr/ecafr_loweng_30_s1993"),
    # --- round-7 ECAF-R3 arms ---
    ("r3_base_s1993", "evidence/ecafr3/r3_base_30_s1993"),
    ("r3_base_s1994", "evidence/ecafr3/r3_base_30_s1994"),
    ("r3_pair_s1993", "evidence/ecafr3/r3_pair_30_s1993"),
    ("r3_pair_s1994", "evidence/ecafr3/r3_pair_30_s1994"),
    ("r3_cap_s1993", "evidence/ecafr3/r3_cap_30_s1993"),
    ("r3_cap_s1994", "evidence/ecafr3/r3_cap_30_s1994"),
    ("r3_full_s1993", "evidence/ecafr3/r3_full_30_s1993"),
    ("r3_full_s1994", "evidence/ecafr3/r3_full_30_s1994"),
    # --- round-6 ECAF-R2 arms ---
    ("ecafr2_d_s1993", "evidence/ecafr2/ecafr2_d_30_s1993"),
    ("ecafr2_a_s1993", "evidence/ecafr2/ecafr2_a_30_s1993"),
    ("ecafr2_full_s1993", "evidence/ecafr2/ecafr2_full_30_s1993"),
    ("ecafr2_full_s1994", "evidence/ecafr2/ecafr2_full_30_s1994"),
    ("probe_base_s1993", "evidence/ecafr2/probe_base_30_s1993"),
    ("probe_r2a_s1993", "evidence/ecafr2/probe_r2a_30_s1993"),
    ("probe_r2b_s1993", "evidence/ecafr2/probe_r2b_30_s1993"),
    # --- reference rows (round 3, same code except ECAF off) ---
    ("fd005_s1993", "evidence/runs/d1fd005_30_s1993"),
    ("fd005_s1994", "evidence/runs/d1fd005_30_s1994"),
    ("p0b3_s1993", "evidence/runs/p0_30_s1993"),
    ("p0b3_s1994", "evidence/runs/p0_30_s1994"),
    ("official_s1993", "evidence/runs/official_30ep_lbi1_s1993"),
    ("official_s1994", "evidence/runs/official_30ep_lbi1_s1994"),
]


def tag(d):
    g = sorted(glob.glob(os.path.join(d, "raw_log-*.txt")))
    if not g:
        return {}
    # prefer the complete run when a re-launch left a truncated raw_log behind
    g = [max(g, key=lambda f: sum(1 for l in open(f, errors="ignore") if '"acc_tag"' in l))]
    out = {}
    for line in open(g[-1], errors="ignore"):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("group") == "test" and r.get("name") == "acc_tag":
            out[(int(r["task"]), int(r["iter"]))] = float(r["value"])
    return out


def metrics(d):
    if len(d) != 55:
        return None
    rows = [sum(d[(t, u)] for u in range(t + 1)) / (t + 1) for t in range(10)]
    f = []
    for u in range(9):
        seq = [d[(t, u)] for t in range(u, 10)]
        f.append(max(seq) - d[(9, u)])
    return {"A_inc": round(sum(rows) / 10, 3), "A_last": round(rows[-1], 3),
            "Forget": round(sum(f) / len(f), 3), "cur9": round(d[(9, 9)], 2),
            "task0": round(d[(9, 0)], 2), "rows": [round(x, 2) for x in rows],
            "matrix": {f"{t},{u}": round(v, 2) for (t, u), v in sorted(d.items())}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=os.path.join(DELIV, "evidence/ecaf/metrics.json"))
    args = ap.parse_args()
    res = {}
    print("%-18s %7s %7s %7s %7s %7s  %s" %
          ("run", "A_inc", "A_last", "Forget", "cur9", "task0", "per-task A_t"))
    for name, rel in RUNS:
        d = tag(os.path.join(DELIV, rel))
        m = metrics(d)
        if m is None:
            print("%-18s  (missing/incomplete: %d pts)  %s" % (name, len(d), rel))
            continue
        res[name] = m
        print("%-18s %7.3f %7.3f %7.3f %7.2f %7.2f  %s" %
              (name, m["A_inc"], m["A_last"], m["Forget"], m["cur9"], m["task0"],
               " ".join("%.1f" % x for x in m["rows"])))
    if args.json:
        os.makedirs(os.path.dirname(args.json), exist_ok=True)
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1, sort_keys=True)
        print("\nwrote", args.json)


if __name__ == "__main__":
    main()

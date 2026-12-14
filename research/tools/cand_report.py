"""Summarise a candidate run root against a reference run root (same protocols/seeds).

Usage: python cand_report.py <cand_root> <ref_root> [<ref_root2> ...]
Prints per-run values and the paired delta versus the reference with the same protocol
and seed, so a candidate's effect is visible before any aggregation.
"""
import glob
import json
import os
import statistics as st
import sys


def load(root):
    out = {}
    for p in glob.glob(os.path.join(root, "**", "*.json"), recursive=True):
        b = os.path.basename(p)
        if b not in ("summary.json", "b0_summary.json"):
            continue
        if "_aborted" in p:
            continue
        try:
            s = json.load(open(p))
        except Exception:
            continue
        if s.get("matrix") is None or s.get("protocol") is None or s.get("seed") is None:
            continue
        # An H6 reference and the official baseline share (protocol, seed). Keying on
        # that pair alone silently mixes arms - the defect fixed here. The arm label is
        # part of the key.
        arm = s.get("arm") or ""
        if b == "b0_summary.json" or s.get("approach") == "bicyc":
            arm = "Official-B0"
        elif arm == "B0-H6WEIGHT":
            arm = "B0-H6WEIGHT"
        elif arm == "H6-RESET":
            arm = "H6-RESET"
        out[(s["protocol"], int(s["seed"]), arm)] = s
    return out


def pick(runmap, arm):
    """Return {(protocol, seed): summary} for one arm only."""
    return {(p, sd): s for (p, sd, a), s in runmap.items() if a == arm}


ARM = os.environ.get("ARM", "H6-RESET")
cand = pick(load(sys.argv[1]), ARM)
refs = []
for r in sys.argv[2:]:
    refs.append(pick(load(r), ARM))

print("== candidate %s (%d runs)" % (os.path.basename(sys.argv[1].rstrip("/")), len(cand)))
for (proto, seed), s in sorted(cand.items()):
    print("   %-3s s%d  A_last %7.2f  A_inc %7.2f  F_last %6.2f  P_w %7.2f" % (
        proto, seed, s["A_last"], s["A_inc"], s["F_last"], s["A_last"] + s["F_last"]))

print("\n== paired delta vs each reference (cand - ref); F/P_w negative is better only for F")
for path, ref in zip(sys.argv[2:], refs):
    print("  reference:", os.path.basename(path.rstrip("/")))
    keys = sorted(set(cand) & set(ref))
    if not keys:
        print("    no paired cells")
        continue
    agg = {k: [] for k in ("A_last", "A_inc", "F_last")}
    for proto, seed in keys:
        c, r = cand[(proto, seed)], ref[(proto, seed)]
        d = {k: c[k] - r[k] for k in agg}
        for k in agg:
            agg[k].append(d[k])
        print("    %-3s s%d  dA_last %+7.2f  dA_inc %+7.2f  dF_last %+7.2f" % (
            proto, seed, d["A_last"], d["A_inc"], d["F_last"]))
    for proto in sorted({k[0] for k in keys}):
        vals = [v for (p, s), v in
                (((proto, s), {k: cand[(proto, s)][k] - ref[(proto, s)][k] for k in agg})
                 for (p, s) in keys if p == proto)]
        if not vals:
            continue
        print("    %-3s mean   dA_last %+7.2f  dA_inc %+7.2f  dF_last %+7.2f" % (
            proto,
            st.mean(v["A_last"] for v in vals),
            st.mean(v["A_inc"] for v in vals),
            st.mean(v["F_last"] for v in vals)))

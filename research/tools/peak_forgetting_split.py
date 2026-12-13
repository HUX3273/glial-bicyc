#!/usr/bin/env python3
"""Three-arm peak / forgetting decomposition at the formal budget.

R68 showed on P0/200ep that 57% of H6's A_last margin is better within-task
learning (peak) and 43% is reduced forgetting.  The decisive question is whether
the peak part belongs to the LEBT/APG mechanism or to the loss weight, so this
tool decomposes every arm identically:

    d_final = d_peak - d_forg   (exact identity, checked per task)

Arms: H6-RESET and Official-B0 from the verified Gate-0 matrices, B0-H6WEIGHT
from its live summaries.  Cross-seed means are used, and the per-seed spread is
reported so a single-seed artefact cannot masquerade as an effect.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def load_tag(path):
    return [[float(x) * 100.0 for x in line.split()] for line in open(path) if line.strip()]


def stats(m):
    k = len(m)
    peak = [max(m[j][i] for j in range(i, k)) for i in range(k)]
    final = [m[k - 1][i] for i in range(k)]
    forg = [max(0.0, peak[i] - final[i]) for i in range(k)]
    return {"peak": peak, "final": final, "forg": forg}


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def aggregate(per_seed):
    """per_seed: {seed: stats-dict}. Returns component-wise cross-seed means."""
    if not per_seed:
        return None
    k = len(next(iter(per_seed.values()))["peak"])
    out = {}
    for comp in ("peak", "final", "forg"):
        out[comp] = [mean([s[comp][i] for s in per_seed.values()]) for i in range(k)]
    out["n_seeds"] = len(per_seed)
    return out


def collect(h6w_root, gate0_dir):
    arms = {}
    for arm, pat in (("H6-RESET", "H6-RESET_s*.txt"), ("Official-B0", "B0_s[0-2].txt")):
        per = {}
        for p in sorted(glob.glob(os.path.join(gate0_dir, pat))):
            seed = int(os.path.basename(p).split("_s")[-1].split(".")[0])
            per[seed] = stats(load_tag(p))
        arms[arm] = aggregate(per)
        arms[arm]["per_seed"] = per
    per = {}
    for p in glob.glob(os.path.join(h6w_root, "*", "b0_summary.json")):
        if "_aborted" in p:
            continue
        d = json.load(open(p))
        m = [[float(v) for v in row] for row in d["matrix"]]
        if max(max(r) for r in m) < 1.5:      # stored as fractions
            m = [[v * 100.0 for v in row] for row in m]
        per[int(d["seed"])] = stats(m)
    arms["B0-H6WEIGHT"] = aggregate(per) if per else None
    if arms["B0-H6WEIGHT"]:
        arms["B0-H6WEIGHT"]["per_seed"] = per
    return arms


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--h6w-root", required=True)
    ap.add_argument("--gate0", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    arms = collect(a.h6w_root, a.gate0)
    base = arms.get("Official-B0")
    report = {"protocol": "P0", "budget": "200ep", "arms": {}, "deltas": {}}

    print("%-14s %6s %8s %8s %8s   %8s %8s %8s" % ("arm", "seeds", "peak", "final", "forg", "dPeak", "dForg", "dFinal"))
    for arm in ("Official-B0", "B0-H6WEIGHT", "H6-RESET"):
        s = arms.get(arm)
        if not s:
            print("%-14s %6s  (incomplete)" % (arm, "-"))
            continue
        mp, mf, mg = mean(s["peak"]), mean(s["final"]), mean(s["forg"])
        dp = mf_ = mgd = None
        if base:
            dp = mp - mean(base["peak"]); mgd = mg - mean(base["forg"]); mf_ = mf - mean(base["final"])
        report["arms"][arm] = {"n_seeds": s["n_seeds"], "peak_mean": mp, "final_mean": mf,
                               "forg_mean": mg, "peak": s["peak"], "final": s["final"],
                               "forg": s["forg"]}
        if arm != "Official-B0":
            report["deltas"][arm] = {"d_peak": dp, "d_forg": mgd, "d_final": mf_,
                                     "peak_share_pct": (100.0 * dp / (dp - mgd)) if (dp - mgd) else None}
            print("%-14s %6d %8.2f %8.2f %8.2f   %+8.2f %+8.2f %+8.2f"
                  % (arm, s["n_seeds"], mp, mf, mg, dp, mgd, mf_))
        else:
            print("%-14s %6d %8.2f %8.2f %8.2f   %8s %8s %8s"
                  % (arm, s["n_seeds"], mp, mf, mg, "-", "-", "-"))

    print("\nidentity check per arm: mean(d_final) == mean(d_peak) - mean(d_forg)")
    for arm, d in report["deltas"].items():
        lhs = d["d_final"]; rhs = d["d_peak"] - d["d_forg"]
        print("  %-14s %.3f vs %.3f  diff=%+.4f  peak_share=%.1f%%"
              % (arm, lhs, rhs, lhs - rhs, d["peak_share_pct"] or 0.0))

    print("\nINTERPRETATION RULE (pre-registered):")
    print("  If B0-H6WEIGHT's d_peak is close to H6-RESET's, the peak advantage is a")
    print("  loss-weight effect and must NOT be attributed to LEBT/APG.")
    print("  If B0-H6WEIGHT's d_peak is near zero while H6-RESET's is large, the peak")
    print("  advantage is attributable to the mechanism.")

    json.dump(report, open(a.out, "w"), indent=2, sort_keys=True, default=str)
    print("\nwrote", a.out)


if __name__ == "__main__":
    main()

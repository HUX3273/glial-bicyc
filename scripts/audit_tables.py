"""Independent audit of every number that appears in the README result tables.

Checks (all must pass before the tables are trusted):

 A1 completeness   every listed run has exactly 55 evaluation points with a triangular
                   (t+1) shape, and 10 non-empty rows
 A2 identity       the seed / epoch budget encoded in the directory name matches the
                   `args-*.txt` of that run (catches mis-filed evidence)
 A3 duplicates     no two runs share an identical 55-point vector unless they are the
                   documented DPCR reruns / instrumentation reruns
 A4 two parsers    `ecaf_metrics.tag` and `all_results.points` agree cell by cell
 A5 DPCR parse     for every DPCR run, the mean of the printed per-block accuracies
                   reproduces the printed `total` to <= 0.01
 A6 published rows the five metrics of key arms are compared against the numbers that
                   were published in the round documents; any mismatch > 0.01 is a bug
 A7 seed policy    every arm that reaches the main tables has >= 2 distinct seeds

Usage: python scripts/audit_tables.py [--write]
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
_CANDS = [os.path.join(ROOT, "ASTRO_MEM_SPECTRAL_GLIAL_20261126"), ROOT]
DELIV = next((c for c in _CANDS if os.path.isdir(os.path.join(c, "evidence"))), _CANDS[0])

import all_results as AR          # noqa: E402  (single implementation of the formulas)
import ecaf_metrics as EM         # noqa: E402  (independent implementation)

FAIL = []


def check(name, ok, detail=""):
    print(("  PASS  " if ok else "  FAIL  ") + name + ("   " + detail if detail else ""))
    if not ok:
        FAIL.append(name)


# ---------------------------------------------------------------- A1 / A2 -----
def dirs():
    out = []
    for sub in ("runs", "ecaf", "ecafr", "ecafr2"):
        for d in sorted(glob.glob(os.path.join(AR.EVID, sub, "*"))):
            if os.path.isdir(d) and os.path.basename(d) not in AR.SKIP:
                out.append((sub, d))
    return out


def a1_a2():
    print("[A1] completeness / [A2] dir-name vs args")
    bad1, bad2 = [], []
    for sub, d in dirs():
        name = os.path.basename(d)
        p = AR.points(d)
        if name in AR.DROP:
            continue
        if len(p) != 55:
            bad1.append("%s(%d)" % (name, len(p)))
            continue
        shape_ok = all((t, u) in p for t in range(10) for u in range(t + 1))
        if not shape_ok:
            bad1.append(name + "(shape)")
        ep, seed = AR.budget_seed(d)
        m = re.search(r"_(\d{4})$", name)
        m2 = re.search(r"_(\d+)ep_|_(\d+)_s\d{4}$", name)
        want_seed = int(m.group(1)) if m else None
        want_ep = int(m2.group(1) or m2.group(2)) if m2 else None
        if want_seed is not None and seed != want_seed:
            bad2.append("%s: args seed %s != name %s" % (name, seed, want_seed))
        if want_ep is not None and ep != want_ep:
            bad2.append("%s: args ep %s != name %s" % (name, ep, want_ep))
    check("A1 all runs have 55 triangular points", not bad1, " ".join(bad1[:6]))
    check("A2 dir name matches args (seed, budget)", not bad2, "; ".join(bad2[:6]))


# -------------------------------------------------------------------- A3 -----
def a3():
    print("[A3] duplicate point vectors")
    seen, dups = {}, []
    for sub, d in dirs():
        name = os.path.basename(d)
        if name in AR.DROP:
            continue
        p = AR.points(d)
        if len(p) != 55:
            continue
        sig = tuple(round(p[(t, u)], 3) for t in range(10) for u in range(t + 1))
        if sig in seen:
            dups.append("%s == %s" % (seen[sig], name))
        else:
            seen[sig] = name
    # Documented equivalences, NOT defects:
    #  - probe_r2a / probe_r2b deliberately re-run the ECAF-R2 A recipe to show the
    #    audit/probe code is behaviour neutral
    #  - ecafr_dadd (round 5) == ecafr2_d (round 6): the drel/dadd precedence rewrite
    #    was verified to be behaviour preserving
    #  - null_30 == p0_30: lambda_ca=0 is a true no-op on the base path, and the two
    #    files were produced at different times into different result dirs
    KNOWN = ("probe_r", "ecafr_dadd", "null_30_s1993")
    allowed = [d for d in dups if any(k in d for k in KNOWN)]
    rest = [d for d in dups if d not in allowed]
    check("A3 no undocumented duplicate runs", not rest,
          "; ".join(rest[:4]) + ("   (documented equivalences: %d)" % len(allowed) if allowed else ""))


# -------------------------------------------------------------------- A4 -----
def a4():
    print("[A4] two independent parsers agree")
    bad = []
    for sub in ("ecaf", "ecafr", "ecafr2"):
        for d in sorted(glob.glob(os.path.join(AR.EVID, sub, "*"))):
            if not os.path.isdir(d) or os.path.basename(d) in AR.SKIP:
                continue
            pa, pb = AR.points(d), EM.tag(d)
            if set(pa) != set(pb):
                bad.append(os.path.basename(d) + "(keys)")
                continue
            diff = max(abs(pa[k] - pb[k]) for k in pa) if pa else 0
            if diff > 1e-9:
                bad.append("%s(d=%.3f)" % (os.path.basename(d), diff))
    check("A4 all_metrics.tag == all_results.points", not bad, " ".join(bad[:6]))


# -------------------------------------------------------------------- A5 -----
def a5():
    print("[A5] DPCR log parsing reproduces the printed total")
    rs = AR.dpcr_runs()
    worst = max((r["parse_err"] for r in rs), default=0.0)
    check("A5 max |row_mean - printed total| <= 0.01", worst <= 0.01, "max=%.4f" % worst)
    for r in rs:
        print("        %-18s seed=%d attempt=%d ep=%d  AIA=%.2f Last=%.2f"
              % (r["src"], r["seed"], r["attempt"], r["budget"], r["A_inc"], r["A_last"]))
    return rs


# -------------------------------------------------------------------- A6 -----
# numbers as published in the round documents (doc, arm, seed|mean, 5 metrics)
PUBLISHED = [
    ("FINAL_REPORT", "d1fd005_30_s1993", 1993, (55.025, 41.870, 19.122, 51.70, 41.20)),
    ("ECAF_RESULTS", "ecaf_full_30_s1993", 1993, (53.976, 40.220, 16.711, 45.00, 42.90)),
    ("ECAF_RESULTS", "ecaf_sham_30_s1993", 1993, (54.479, 41.420, 19.856, 55.10, 40.20)),
    ("ECAFR_RESULTS", "ecafr_fix_30_s1993", 1993, (54.820, 41.510, 19.033, 50.70, 42.50)),
    ("ECAFR_RESULTS", "ecafr_dadd_30_s1993", 1993, (54.662, 41.470, 18.700, 50.30, 43.00)),
    ("ECAFR2_RESULTS", "ecafr2_a_30_s1993", 1993, (51.742, 32.870, 33.022, 56.40, 10.60)),
    ("ECAFR2_RESULTS", "ecafr2_full_30_s1993", 1993, (51.736, 33.050, 32.411, 56.20, 12.30)),
]


def a6(runs):
    print("[A6] published rows reproduce from raw_log")
    idx = {}
    for r in runs:
        idx[(r["name"], r["seed"])] = r
    bad = []
    for doc, arm, seed, want in PUBLISHED:
        r = idx.get((arm, seed))
        if r is None:
            bad.append("%s/%s missing" % (doc, arm))
            continue
        got = (r["A_inc"], r["A_last"], r["Forget"], r["cur9"], r["task0"])
        d = max(abs(a - b) for a, b in zip(got, want))
        if d > 0.01:
            bad.append("%s %s d=%.3f (%s vs %s)" % (doc, arm, d, ["%.3f" % x for x in got],
                                                    list(want)))
    check("A6 all 7 published rows match", not bad, "; ".join(bad[:3]))


# -------------------------------------------------------------------- A7 -----
def a7(runs):
    print("[A7] seed policy of the main tables")
    kept, dropped = AR.split_by_seeds(runs)
    bad = [k for k, rs in kept.items() if len({r["seed"] for r in rs}) < AR.MIN_SEEDS]
    check("A7 every main-table arm has >= 2 seeds", not bad, str(bad[:4]))
    print("        kept arms: %d（30ep %d / 200ep %d）, demoted single-seed arms: %d"
          % (len(kept), sum(1 for k in kept if k[0] == 30),
             sum(1 for k in kept if k[0] == 200), len(dropped)))
    for k in sorted(dropped, key=lambda k: (-k[0], k[2])):
        print("        [archive] %3dep %-22s %s  (%d run)"
              % (k[0], k[2], k[3], len(dropped[k])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    runs, _ = AR.collect()
    a1_a2()
    a3()
    a4()
    a5()
    a6(runs)
    a7(runs)
    print()
    if FAIL:
        print("AUDIT FAILED: %s" % FAIL)
        return 1
    print("AUDIT PASSED: all table numbers reproduce from evidence")
    return 0


if __name__ == "__main__":
    sys.exit(main())

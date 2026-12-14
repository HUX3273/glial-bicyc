"""Ladder guard: no *candidate* may appear at a later budget without the earlier ones.

Constitution 4.1: a mechanism change is a new candidate and must restart at 10ep; 10 -> 30
-> 200 in that order, no skipping.  Screening budgets are allowed to be uninformative about
the science - they still certify identity, implementation, numerical health and that the
mechanism is actually invoked.

Scope rules learned the hard way (R121)
    * The ladder constrains *candidates* (runs that change the mechanism).  Baselines and
      controls are not candidates: they are re-measured at whichever budgets a comparison
      needs.  What matters for them is stage matching, which is checked separately below.
    * A withdrawn protocol (P4, withdrawn in R109) cannot produce a violation.  It is
      excluded unless --include-withdrawn is given.
    * Each group is reported once: the old tool emitted the same group twice because two
      overlapping conditions both fired.

Usage
    python3 check_ladder.py registry.csv            # audit
    python3 check_ladder.py registry.csv --strict   # exit 1 if any violation
"""
import argparse
import csv
import sys
from collections import defaultdict

LADDER = [10, 30, 200]
WITHDRAWN_PROTOCOLS = {"P4"}


def rows(path, include_archived, include_withdrawn):
    for r in csv.DictReader(open(path, encoding="utf-8")):
        if not include_archived and "ARCHIVED" in r["status"]:
            continue
        if r["status"] != "COMPLETED":
            continue
        if not include_withdrawn and r["protocol"] in WITHDRAWN_PROTOCOLS:
            continue
        try:
            int(r["budget_ep"])
        except (TypeError, ValueError):
            continue
        yield r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("registry")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--include-archived", action="store_true")
    ap.add_argument("--include-withdrawn", action="store_true")
    args = ap.parse_args()

    cand = defaultdict(lambda: defaultdict(set))
    base = defaultdict(lambda: defaultdict(set))
    for r in rows(args.registry, args.include_archived, args.include_withdrawn):
        b = int(r["budget_ep"])
        key = (r["protocol"], r["candidate_knobs"] or "<none>")
        if r["arm_class"] == "candidate":
            cand[key][b].add(str(r["seed"]))
        else:
            base[(r["protocol"], r["arm_class"], r["arm"])][b].add(str(r["seed"]))

    print("CANDIDATES (ladder applies: 10 -> 30 -> 200, no skipping)")
    print("%-4s %-46s %s" % ("proto", "knobs", "completed budgets (n seeds)"))
    bad = []
    for key in sorted(cand):
        budgets = sorted(cand[key])
        desc = " ".join("%d(%d)" % (b, len(cand[key][b])) for b in budgets)
        flag = ""
        missing = [s for s in LADDER if s < max(budgets) and s not in budgets]
        if missing:
            flag = "  <-- MISSING %s" % ",".join("%dep" % m for m in missing)
            bad.append((key, missing))
        print("%-4s %-46s %s%s" % (key[0], (key[1])[:46], desc, flag))

    print()
    print("BASELINES / CONTROLS (ladder does not apply; stage matching does)")
    print("%-4s %-16s %-22s %s" % ("proto", "class", "arm", "completed budgets (n seeds)"))
    for key in sorted(base):
        budgets = sorted(base[key])
        print("%-4s %-16s %-22s %s" % (key[0], key[1][:16], key[2][:22],
                                       " ".join("%d(%d)" % (b, len(base[key][b])) for b in budgets)))

    print()
    print("STAGE MATCHING (a candidate budget is only decidable if a baseline exists at the same protocol+budget)")
    gaps = []
    for proto, budget in sorted({(p, b) for (p, _), d in cand.items() for b in d}):
        have = [arm for (p, _c, arm), d in base.items() if p == proto and budget in d]
        if not have:
            gaps.append((proto, budget))
            print("  %-4s %3dep  NO BASELINE AT THIS STAGE" % (proto, budget))
        else:
            print("  %-4s %3dep  %s" % (proto, budget, ", ".join(sorted(have))))

    print()
    if bad:
        print("VIOLATIONS: %d candidate group(s) skipped a stage" % len(bad))
        for key, missing in bad:
            print("  %-4s %-46s missing %s" % (key[0], (key[1] or "<none>")[:46],
                                               ",".join("%dep" % m for m in missing)))
    else:
        print("no ladder violations among completed candidate runs")
    if gaps:
        print("UNDECIDABLE STAGES: %d" % len(gaps))
    if args.strict and bad:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

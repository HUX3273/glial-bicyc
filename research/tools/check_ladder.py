"""Ladder guard: no candidate may appear at a later budget without the earlier ones.

Constitution 4.1: a mechanism change is a new candidate and must restart at 10ep; 10 -> 30
-> 200 in that order, no skipping. Screening budgets are allowed to be uninformative about
the science - they still certify identity, implementation, numerical health and that the
mechanism is actually invoked.

This tool groups the registry by (arm_class, protocol, candidate_knobs) and reports the
budgets present, flagging any group that reaches a budget without the earlier ones.

Usage
    python3 check_ladder.py registry.csv            # audit
    python3 check_ladder.py registry.csv --strict   # exit 1 if any violation
"""
import argparse
import csv
import sys
from collections import defaultdict

LADDER = [10, 30, 200]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("registry")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--include-archived", action="store_true")
    args = ap.parse_args()

    groups = defaultdict(lambda: defaultdict(set))
    for r in csv.DictReader(open(args.registry, encoding="utf-8")):
        if not args.include_archived and "ARCHIVED" in r["status"]:
            continue
        if r["status"] != "COMPLETED":
            continue
        try:
            b = int(r["budget_ep"])
        except (TypeError, ValueError):
            continue
        key = (r["arm_class"], r["protocol"], r["candidate_knobs"] or "<none>")
        groups[key][b].add(str(r["seed"]))

    print("%-12s %-4s %-46s %s" % ("class", "proto", "knobs", "completed budgets (seeds)"))
    bad = []
    for key in sorted(groups):
        budgets = sorted(groups[key])
        desc = " ".join("%d(%d)" % (b, len(groups[key][b])) for b in budgets)
        print("%-12s %-4s %-46s %s" % (key[0], key[1], (key[2] or "<none>")[:46], desc))
        if any(b > LADDER[0] and LADDER[0] not in budgets for b in budgets):
            bad.append((key, "reached %s without 10" % budgets))
        if 200 in budgets and 30 not in budgets:
            bad.append((key, "reached 200 without 30"))
        if 30 in budgets and 10 not in budgets:
            bad.append((key, "reached 30 without 10"))

    print()
    if bad:
        print("VIOLATIONS: %d" % len(bad))
        for key, why in bad:
            print("  %-12s %-4s %-40s %s" % (key[0], key[1], (key[2] or "<none>")[:40], why))
    else:
        print("no ladder violations among completed runs")
    if args.strict and bad:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

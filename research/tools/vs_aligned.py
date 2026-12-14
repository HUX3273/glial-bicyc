"""Pair a candidate arm against the HYPERPARAMETER-ALIGNED control at any budget.

The aligned control is B0-H6WEIGHT: approach=bicyc, lambda_bi=2.95, LEBT/APG off,
every other field identical (verified 61/61 fields by audit_alignment.py).

Reads live run roots, pairs by seed, recomputes all three Eq.27 metrics from the raw
accuracy matrix, and reports the paired delta plus the detection threshold.
"""
import glob
import json
import math
import os
import statistics as st
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def load_official(root):
    for p in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "official_metrics.py"),):
        if os.path.exists(p):
            import importlib.util
            spec = importlib.util.spec_from_file_location("om", p)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            return m
    raise SystemExit("official_metrics.py not found next to this tool")


OM = load_official(None)


def summaries(root):
    out = {}
    for p in glob.glob(os.path.join(root, "*", "summary.json")) + \
             glob.glob(os.path.join(root, "*", "b0_summary.json")):
        if "_aborted" in p:
            continue
        try:
            s = json.load(open(p))
        except Exception:
            continue
        if not isinstance(s, dict) or "matrix" not in s or "protocol" not in s:
            continue
        arm = s.get("arm") or ("Official-B0" if p.endswith("b0_summary.json") else "?")
        # budget MUST be part of the key: the aligned control exists at 10ep for P3 and
        # at 30ep for P4, and pairing across budgets silently fabricates a delta
        # (+14.5 pp appeared once from a 30ep candidate against a 10ep control).
        bud = s.get("nepochs") or s.get("epoch_budget")
        if bud is None:
            stg = str(s.get("stage") or "")
            if stg.endswith("ep") and stg[:-2].isdigit():
                bud = int(stg[:-2])
        d = os.path.basename(os.path.dirname(p))
        if bud is None:
            for tok in (d.split("_") + os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(p)))).split("_")):
                if tok.endswith("ep") and tok[:-2].isdigit():
                    bud = int(tok[:-2])
                    break
        out[(s["protocol"], int(s["seed"]), arm, d)] = (s, bud)
    return out


def pick(runmap, arm, proto, match=None, want_budget=None):
    """Select one arm. `match` filters the run-directory name.

    The arm field alone is NOT a key: every H6 variant reports arm=H6-RESET, so
    SWEEP_ONSET (ON20/ON30/ON40) and the mechanism-off reference all collide and
    the last root read silently wins. That defect produced a wrong P4 pairing once;
    the variant is now selected by directory name.
    """
    out = {}
    for (p, sd, a, d), (s, bud) in runmap.items():
        if a != arm or p != proto:
            continue
        if match and match not in d:
            continue
        if want_budget is not None and bud != want_budget:
            continue
        out[sd] = (s, d, bud)
    return out


def metrics(s):
    m = np.array(s["matrix"], dtype=float)
    if m.max() <= 1.5:
        m = m * 100.0
    k = m.shape[0]
    r = OM.compute_official_metrics(m, s.get("task_class_counts") or [100 // k] * k)
    return r


def main():
    cand_arm, proto = sys.argv[1], sys.argv[2]
    roots = [a for a in sys.argv[3:] if not a.startswith("--")]
    cand_match = None
    for a in sys.argv[3:]:
        if a.startswith("--cand-match="):
            cand_match = a.split("=", 1)[1]
    runmap = {}
    for r in roots:
        runmap.update(summaries(r))

    budgets = sorted({b for (p, sd, a, d), (s, b) in runmap.items()
                      if a == cand_arm and p == proto and (not cand_match or cand_match in d)
                      and b is not None})
    budget = budgets[-1] if budgets else None
    print("   budget used for pairing: %s ep (available: %s)" % (budget, budgets))
    cand = pick(runmap, cand_arm, proto, cand_match, budget)
    align = pick(runmap, "B0-H6WEIGHT", proto, None, budget)
    offi = pick(runmap, "Official-B0", proto, None, budget)
    if cand:
        print("   candidate run dir(s): %s" % sorted({v[1] for v in cand.values()}))
    seeds = sorted(set(cand) & set(align))
    print("== %s candidate vs ALIGNED control (B0-H6WEIGHT)" % proto)
    print("   candidate seeds %s | aligned seeds %s | official seeds %s"
          % (sorted(cand), sorted(align), sorted(offi)))
    if not seeds:
        print("   NO PAIRED SEED YET")
        return

    print("\n%-6s %-8s %9s %9s %9s %9s" % ("seed", "arm", "A_last", "A_inc", "F_last", "P_w"))
    data = {}
    for sd in seeds:
        for label, coll in (("cand", cand), ("aligned", align), ("official", offi)):
            if sd not in coll:
                continue
            entry = coll[sd]
            r = metrics(entry[0] if isinstance(entry, tuple) else entry)
            pw = r["A_last"] + r["F_last"]
            data[(label, sd)] = (r["A_last"], r["A_inc"], r["F_last"], pw)
            print("%-6d %-8s %9.3f %9.3f %9.3f %9.3f"
                  % (sd, label, r["A_last"], r["A_inc"], r["F_last"], pw))

    for base in ("aligned", "official"):
        if not all((base, sd) in data for sd in seeds):
            continue
        print("\n-- candidate minus %s (paired, n=%d)" % (base, len(seeds)))
        for i, name in enumerate(("A_last", "A_inc", "F_last", "P_w")):
            d = [data[("cand", sd)][i] - data[(base, sd)][i] for sd in seeds]
            mean = st.mean(d)
            sd_ = st.stdev(d) if len(d) > 1 else 0.0
            mde = 4.303 * sd_ / math.sqrt(len(d)) if len(d) > 1 else float("nan")
            fav = sum(1 for x in d if (x < 0 if name == "F_last" else x > 0)) \
                if name in ("A_last", "A_inc", "F_last") else sum(1 for x in d if x < 0)
            verdict = "n/a"
            if len(d) > 1:
                verdict = "SIG" if abs(mean) > mde else "ns"
            print("   %-6s %s  mean %+8.3f  sd %5.3f  MDE %6.3f  fav %d/%d  %s"
                  % (name, ["%+.2f" % x for x in d], mean, sd_, mde, fav, len(d), verdict))

    if len(seeds) >= 2:
        print("\n-- three-metric test vs ALIGNED (means, strict)")
        d = {n: [data[("cand", sd)][i] - data[("aligned", sd)][i] for sd in seeds]
             for i, n in enumerate(("A_last", "A_inc", "F_last"))}
        ok = st.mean(d["A_last"]) > 0 and st.mean(d["A_inc"]) > 0 and st.mean(d["F_last"]) < 0
        print("   A_last %+0.3f  A_inc %+0.3f  F_last %+0.3f  -> %s"
              % (st.mean(d["A_last"]), st.mean(d["A_inc"]), st.mean(d["F_last"]),
                 "PASS" if ok else "FAIL"))


if __name__ == "__main__":
    main()

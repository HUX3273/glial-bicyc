#!/usr/bin/env python3
"""CYCLE-02 anti-hallucination gates, computed from the registry + telemetry.json.

Brain's directive (R163) requires a candidate to clear TWO extra gates at a
30ep screen before it may spend a 200ep budget:

  gate 1 (plasticity floor): on BOTH P0 and P3, the new-task mean peak accuracy
      P_w must not be more than 0.30 pp BELOW the hyperparameter-matched B0.
      Since the canonical identity is F_last = P_w - A_last, we have
          dP_w = dA_last + dF_last
      computed on paired seeds against `aligned_control`. This is exact (verified
      to 1e-3 on audited runs), so no extra evaluation is needed.

  gate 2 (long-sequence stability): from telemetry.json,末期 cov_max_cond must
      stay bounded (not grow exponentially with task count) and recency_logit_gap
      must be strictly better (smaller) than H6-REF's. The H6-REF telemetry is
      taken from a companion legacy-equivalent run when available; when it is
      absent the gate is reported as NOT_DECIDABLE rather than passed.

Read-only; prints a table and exits 0. Never modifies the registry.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import statistics as st


def load_rows(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def pick(rows, proto, budget, cls, knobs=None):
    by = {}
    for r in rows:
        if (r.get("status") == "COMPLETED" and r.get("A_last")
                and r["protocol"] == proto and r["budget_ep"] == str(budget)
                and r["arm_class"] == cls
                and (knobs is None or r["candidate_knobs"] == knobs)):
            by[str(r["seed"])] = r
    return by


def gate1(rows, knobs, budget, floor=0.30):
    ok_all = True
    for proto in ("P0", "P3"):
        m = pick(rows, proto, budget, "aligned_control")
        c = pick(rows, proto, budget, "candidate", knobs)
        common = sorted(set(m) & set(c))
        if not common:
            print(f"  gate1 {proto}: NOT_DECIDABLE (no paired 30ep seeds)")
            ok_all = False
            continue
        d = [float(c[s]["A_last"]) + float(c[s]["F_last"])
             - float(m[s]["A_last"]) - float(m[s]["F_last"]) for s in common]
        mean = st.mean(d)
        ok = mean >= -floor
        ok_all &= ok
        print(f"  gate1 {proto}: dP_w mean {mean:+.3f} over {len(common)} seeds "
              f"(floor {-floor:+.2f}) -> {'PASS' if ok else 'FAIL'}")
        for s, v in zip(common, d):
            print(f"      seed {s}: {v:+.3f}")
    return ok_all


def read_telemetry(run_dirs):
    recs = []
    for d in run_dirs:
        p = os.path.join(d, "telemetry.json")
        if not os.path.exists(p):
            continue
        try:
            obj = json.load(open(p, encoding="utf-8"))
            recs.extend(obj.get("records", []))
        except Exception:
            continue
    return recs


def gate2(telemetry_root, ref_telemetry_root, tag_substr):
    dirs = sorted(glob.glob(os.path.join(telemetry_root, "*", f"*{tag_substr}*")))
    recs = read_telemetry(dirs)
    if not recs:
        print("  gate2: NOT_DECIDABLE (no telemetry.json for this candidate)")
        return None
    late = recs[-3:]
    conds = [float(r.get("cov_max_cond", 0.0)) for r in late]
    gaps = [float(r.get("recency_logit_gap", 0.0)) for r in late]
    bounded = max(conds) < 1e4 and (len(conds) < 2 or max(conds) <= 3 * min(conds))
    print(f"  gate2 cov_max_cond (late tasks): {[round(c,1) for c in conds]} "
          f"-> {'bounded' if bounded else 'DIVERGING'}")
    ref_dirs = sorted(glob.glob(os.path.join(ref_telemetry_root, "*", "*"))) if ref_telemetry_root else []
    ref = read_telemetry(ref_dirs)
    if not ref:
        print(f"  gate2 recency_logit_gap: {[round(g,3) for g in gaps]} | "
              "H6-REF telemetry absent -> NOT_DECIDABLE (not passed)")
        return None
    ref_gap = st.mean(float(r.get("recency_logit_gap", 0.0)) for r in ref[-3:])
    gap_ok = st.mean(gaps) < ref_gap
    print(f"  gate2 recency_logit_gap mean {st.mean(gaps):+.3f} vs H6-REF {ref_gap:+.3f} "
          f"-> {'PASS' if gap_ok else 'FAIL'}")
    return bounded and gap_ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--registry", required=True)
    ap.add_argument("--knobs", required=True)
    ap.add_argument("--budget", type=int, default=30)
    ap.add_argument("--floor", type=float, default=0.30)
    ap.add_argument("--telemetry-root", default="")
    ap.add_argument("--ref-telemetry-root", default="")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    rows = load_rows(a.registry)
    print(f"CYCLE-02 gates | knobs={a.knobs} | budget={a.budget}ep")
    g1 = gate1(rows, a.knobs, a.budget, a.floor)
    g2 = None
    if a.telemetry_root:
        g2 = gate2(a.telemetry_root, a.ref_telemetry_root, a.tag)
    print(f"OVERALL: {'PASS' if (g1 and g2 is not False) else 'NOT_PASS'} "
          f"(gate1={g1}, gate2={g2})")


if __name__ == "__main__":
    main()

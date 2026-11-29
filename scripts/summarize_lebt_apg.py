#!/usr/bin/env python
"""Summarize R1-S3 formal results and evaluate the pre-registered Gate.

Reads the formal metrics JSON (runs with 10 tasks, two seeds) and prints:
  * per-arm mean/std for A_inc, A_last, Forget, cur9, task0;
  * paired deltas against C1 and against the dose-matched C4;
  * the Gate A/B/C flags with the exact thresholds used.

C0 is passed separately (R1-S B0 metrics) because it is reused rather than
rerun.  This script does not invent missing runs.
"""
import argparse
import csv
import json
import os
from collections import defaultdict


METRICS = ["A_inc", "A_last", "Forget", "cur9", "task0"]


def load_runs(path, arms):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    return [r for r in data.get("runs", [])
            if r.get("arm") in arms and r.get("status") == "complete"]


def mean_std(rs, key):
    xs = [float(r[key]) for r in rs if r.get(key) is not None]
    if not xs:
        return None, None, 0
    m = sum(xs) / len(xs)
    v = sum((x - m) ** 2 for x in xs) / len(xs)
    return round(m, 3), round(v ** 0.5, 3), len(xs)


def group(runs):
    out = {}
    for arm in sorted({r["arm"] for r in runs}):
        out[arm] = [r for r in runs if r["arm"] == arm]
    return out


def delta(a, b):
    if a is None or b is None:
        return None
    return round(a - b, 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--metrics", default="results/LEBT_APG_INTEGRATION/metrics/lebt_apg_r1s3_metrics.json")
    ap.add_argument("--c0", default="results/BTAPG_R1S/metrics/btapg_r1s_metrics.json")
    ap.add_argument("--csv-out", default="results/LEBT_APG_INTEGRATION/tables/formal_mean_std.csv")
    ap.add_argument("--json-out", default="results/LEBT_APG_INTEGRATION/tables/gate_summary.json")
    args = ap.parse_args()

    arms = ["C1", "C2b1", "C2b3", "C3b1", "C3b3", "C4b1", "C4b3", "C5b1"]
    runs = load_runs(args.metrics, set(arms) | {"C0"})
    g = group(runs)

    # C0 from R1-S B0, if not present in the formal metrics.
    c0_runs = []
    if os.path.exists(args.c0):
        with open(args.c0, encoding="utf-8") as fh:
            d = json.load(fh)
        c0_runs = [r for r in d.get("runs", [])
                   if r.get("arm") == "B0" and r.get("status") == "complete"]
        for r in c0_runs:
            r = dict(r)
            r["arm"] = "C0"
        c0_runs = [dict(r, arm="C0") for r in c0_runs]
    if "C0" not in g and c0_runs:
        g["C0"] = c0_runs

    rows = []
    for arm in ["C0"] + arms:
        rs = g.get(arm, [])
        if not rs:
            continue
        row = {"arm": arm, "n": len(rs)}
        for k in METRICS:
            m, s, n = mean_std(rs, k)
            row[k] = m
            row[k + "_std"] = s
        rows.append(row)
    os.makedirs(os.path.dirname(os.path.abspath(args.csv_out)), exist_ok=True)
    with open(args.csv_out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["arm", "n"] + sum([[k, k + "_std"] for k in METRICS], []))
        w.writeheader()
        w.writerows(rows)

    means = {r["arm"]: r for r in rows}
    deltas = {}
    for arm in ("C3b1", "C3b3"):
        if arm not in means:
            continue
        deltas[arm] = {}
        for ref in ("C1", "C4b1", "C4b3", "C0"):
            if ref not in means:
                continue
            deltas[arm][ref] = {k: delta(means[arm].get(k), means[ref].get(k)) for k in METRICS}

    gate = {"thresholds": {
        "plasticity_retained": "C3 A_inc >= C1 A_inc - 1.0",
        "old_knowledge_improved": "C3 Forget <= C1 Forget - 1.0",
        "final_performance": "C3 A_last >= C1 A_last",
        "late_new_task": "C3 cur9 >= C1 cur9 - 1.0",
        "beats_isotropic": "C3 better than matched C4 on Forget by >= 0.5 or A_inc by >= 0.5, without >0.5 loss on the other",
    }, "arms": {}}
    for arm in ("C3b1", "C3b3"):
        if arm not in means or "C1" not in means:
            continue
        c3, c1 = means[arm], means["C1"]
        ref = "C4b1" if arm == "C3b1" else "C4b3"
        c4 = means.get(ref)
        checks = {
            "plasticity_retained": c3["A_inc"] >= c1["A_inc"] - 1.0,
            "old_knowledge_improved": c3["Forget"] <= c1["Forget"] - 1.0,
            "final_performance": c3["A_last"] >= c1["A_last"],
            "late_new_task": c3["cur9"] >= c1["cur9"] - 1.0,
        }
        if c4 is not None:
            checks["beats_isotropic"] = (
                (c3["Forget"] <= c4["Forget"] - 0.5 and c3["A_inc"] >= c4["A_inc"] - 0.5) or
                (c3["A_inc"] >= c4["A_inc"] + 0.5 and c3["Forget"] <= c4["Forget"] + 0.5)
            )
            checks["isotropic_ref"] = ref
        gate["arms"][arm] = checks

    # Gate logic is deliberately conservative: Gate A requires every directional
    # check; Gate B is the documented partial regime; otherwise Gate C.
    for arm, ch in gate["arms"].items():
        if all(ch.get(k, False) for k in ("plasticity_retained", "old_knowledge_improved",
                                          "final_performance", "late_new_task", "beats_isotropic")):
            ch["gate"] = "A"
        elif ch.get("old_knowledge_improved") and (not ch.get("plasticity_retained") or
                                                   not ch.get("late_new_task") or
                                                   not ch.get("beats_isotropic", False)):
            ch["gate"] = "B"
        else:
            ch["gate"] = "C"

    out = {"means": means, "deltas": deltas, "gate": gate}
    with open(args.json_out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()

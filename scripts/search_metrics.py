#!/usr/bin/env python
"""Parse arbitrary LEBT x APG search runs and score them against C0.

Metrics use the same definitions as ``scripts/lebt_apg_metrics.py``:
rows[t] = mean_{u<=t} acc(t,u), A_inc = mean_t rows[t],
A_last = rows[-1], Forget = mean_{u<n-1}(max_t acc(t,u)-acc(n-1,u)).
"""
import argparse
import csv
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lebt_apg_metrics import _parse_matrix, _metrics  # noqa: E402


def find_raw(results_root, name, seed):
    run_dir = os.path.join(results_root, "raw_logs", f"{name}_s{seed}")
    pats = [
        os.path.join(run_dir, "**", "raw_log-*.txt"),
        os.path.join(results_root, "raw_logs", f"*{name}_s{seed}*", "**", "raw_log-*.txt"),
    ]
    cands = []
    for pat in pats:
        cands.extend(glob.glob(pat, recursive=True))
    if not cands:
        return None
    def count(path):
        n = 0
        with open(path, errors="ignore") as fh:
            for line in fh:
                if '"acc_tag"' in line:
                    n += 1
        return n
    return max(cands, key=count)


def score(metrics, baseline):
    """Search score: second-largest standardized improvement.

    Components are in percentage points; Forgetting is negated because lower
    is better.  A positive score means at least two of the three metrics beat
    the baseline in the same direction, with the second-best margin setting
    the score.  This is a continuous selection signal for the controller.
    """
    if not metrics or baseline is None:
        return None
    ds = [
        float(metrics["A_inc"]) - float(baseline["A_inc"]),
        float(metrics["A_last"]) - float(baseline["A_last"]),
        -(float(metrics["Forget"]) - float(baseline["Forget"])),
    ]
    ds_sorted = sorted(ds, reverse=True)
    return round(ds_sorted[1], 6)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", required=True)
    ap.add_argument("--configs", required=True)
    ap.add_argument("--seeds", default="1993")
    ap.add_argument("--num-tasks", type=int, default=10)
    ap.add_argument("--baseline", default="",
                    help="JSON with A_inc/A_last/Forget; default C0 seed-mean.")
    ap.add_argument("--json-out", default="")
    ap.add_argument("--csv-out", default="")
    args = ap.parse_args()

    with open(args.configs, "r", encoding="utf-8") as fh:
        configs = json.load(fh)
    seeds = [int(x) for x in args.seeds.split()]

    if args.baseline:
        with open(args.baseline, "r", encoding="utf-8") as fh:
            baseline = json.load(fh)
    else:
        baseline = {"A_inc": 52.760, "A_last": 39.570, "Forget": 15.255}

    rows = []
    for cfg in configs:
        for seed in seeds:
            path = find_raw(args.results_root, cfg["name"], seed)
            rec = {
                "name": cfg["name"], "seed": seed,
                "approach": cfg.get("approach", ""),
                "apg_mode": cfg.get("apg_mode", ""),
                "beta": cfg.get("beta"),
                "env": cfg.get("env", {}),
                "raw_log": path,
            }
            if path is None:
                rec["status"] = "missing"
                rows.append(rec)
                continue
            matrix, used = _parse_matrix(path)
            m = _metrics(matrix, args.num_tasks)
            if m is None:
                rec["status"] = "incomplete"
                rec["points"] = len(matrix)
                rows.append(rec)
                continue
            rec.update(m)
            rec["status"] = "ok"
            rec["acc_tag"] = used
            rec["score"] = score(m, baseline)
            rec["delta_A_inc"] = round(m["A_inc"] - baseline["A_inc"], 3)
            rec["delta_A_last"] = round(m["A_last"] - baseline["A_last"], 3)
            rec["delta_Forget"] = round(m["Forget"] - baseline["Forget"], 3)
            rows.append(rec)

    out = {"baseline": baseline, "num_tasks": args.num_tasks, "runs": rows}
    json_out = args.json_out or os.path.join(args.results_root, "metrics", "search_metrics.json")
    os.makedirs(os.path.dirname(json_out), exist_ok=True)
    with open(json_out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, ensure_ascii=False)

    csv_out = args.csv_out or os.path.join(args.results_root, "tables", "search_metrics.csv")
    os.makedirs(os.path.dirname(csv_out), exist_ok=True)
    fields = ["name", "seed", "status", "A_inc", "A_last", "Forget", "cur9", "task0",
              "delta_A_inc", "delta_A_last", "delta_Forget", "score", "points",
              "approach", "apg_mode", "beta", "raw_log"]
    with open(csv_out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)
    print(f"metrics={json_out}")
    print(f"table={csv_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Join H6-TC2 class support residuals with task-level LEBT/APG activation."""
import argparse
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path


def read_csv(path):
    with path.open("r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--analysis-dir", required=True, type=Path)
    a = p.parse_args()
    root = a.analysis_dir.resolve()
    support = read_csv(root / "support_class.csv")
    ops = read_csv(root / "operator_dynamics.csv")
    opmap = {(x["run"], x["task"]): x for x in ops}
    groups = defaultdict(list)
    for row in support:
        op = opmap.get((row["run"], row["task"]), {})
        apg_applied = op.get("apg_applied_first_batch", "")
        apg_available = op.get("apg_available", "")
        key = (row["run"], row["split"], row["task_age"], row["lebt_active"],
               apg_available, apg_applied)
        groups[key].append(row)
    strata = []
    for key, rows in sorted(groups.items()):
        run, split, age, lebt, apg_avail, apg_applied = key
        mapped = [float(x["mapped_mse"]) for x in rows if x["mapped_mse"] not in ("", "None")]
        normalized = [float(x["normalized_mapped_mse"]) for x in rows if x["normalized_mapped_mse"] not in ("", "None")]
        raw = [float(x["raw_backbone_drift_mse"]) for x in rows if x["raw_backbone_drift_mse"] not in ("", "None")]
        strata.append({
            "run": run, "split": split, "task_age": age, "lebt_active": lebt,
            "apg_available": apg_avail, "apg_applied_first_batch": apg_applied,
            "n_classes": len(rows),
            "mapped_mse_macro": statistics.mean(mapped) if mapped else None,
            "normalized_mapped_mse_macro": statistics.mean(normalized) if normalized else None,
            "raw_backbone_drift_mse_macro": statistics.mean(raw) if raw else None,
        })
    fields = ("run","split","task_age","lebt_active","apg_available",
              "apg_applied_first_batch","n_classes","mapped_mse_macro",
              "normalized_mapped_mse_macro","raw_backbone_drift_mse_macro")
    with (root / "support_age_activation_strata.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader(); w.writerows(strata)

    gaps = read_csv(root / "support_task_comparison.csv")
    summary = {}
    for run in sorted({x["run"] for x in gaps}):
        vals = [float(x["historical_minus_current_mapped_mse"]) for x in gaps
                if x["run"] == run and x["historical_minus_current_mapped_mse"] not in ("", "None")]
        nvals = [float(x["historical_minus_current_normalized_mapped_mse"]) for x in gaps
                 if x["run"] == run and x["historical_minus_current_normalized_mapped_mse"] not in ("", "None")]
        summary[run] = {
            "n_task_boundaries_with_current_and_historical_classes": len(vals),
            "median_historical_minus_current_mapped_mse": statistics.median(vals) if vals else None,
            "min_historical_minus_current_mapped_mse": min(vals) if vals else None,
            "max_historical_minus_current_mapped_mse": max(vals) if vals else None,
            "median_historical_minus_current_normalized_mapped_mse": statistics.median(nvals) if nvals else None,
        }
    (root / "support_age_activation_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("PASS: wrote support age/activation strata under %s" % root)


if __name__ == "__main__":
    main()

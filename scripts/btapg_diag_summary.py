#!/usr/bin/env python3
"""Summarize BT-APG batch diagnostics into task-level state trajectories.

The official R1-S diagnostics are JSONL streams written by
``src/approach/apg_geometry.py``.  This script intentionally does not
recompute APG; it only aggregates the recorded quantities so the report can
show how K, P, q and the routed gradient norms evolve across tasks.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

ROOT = Path(__file__).resolve().parents[1]


def _mean(values: Iterable[float]) -> Optional[float]:
    vals = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    return sum(vals) / len(vals) if vals else None


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def summarize_file(path: Path) -> List[Dict[str, Any]]:
    rows = _read_jsonl(path)
    init = next((r for r in rows if r.get("event") == "init"), {})
    batches_by_task: Dict[int, List[Dict[str, Any]]] = {}
    ends: Dict[int, Dict[str, Any]] = {}
    for row in rows:
        event = row.get("event")
        task = row.get("task")
        if not isinstance(task, int):
            continue
        if event == "batch":
            batches_by_task.setdefault(task, []).append(row)
        elif event == "task_end":
            ends[task] = row
    out: List[Dict[str, Any]] = []
    for task in sorted(set(batches_by_task) | set(ends)):
        batches = batches_by_task.get(task, [])
        end = ends.get(task, {})
        out.append({
            "task": task,
            "batches": len(batches),
            "q_last_mean": end.get("q_last_mean"),
            "K_trace_end": end.get("K_trace"),
            "P_fro_norm_end": end.get("P_fro_norm"),
            "applied_end": end.get("applied"),
            "q_mean_batch": _mean(b.get("q", {}).get("q_mean") for b in batches),
            "q_saturated_fraction_batch": _mean(
                b.get("q", {}).get("q_saturated_fraction") for b in batches
            ),
            "K_trace_batch": _mean(b.get("K", {}).get("K_trace") for b in batches),
            "P_min_eig_batch": _mean(b.get("P", {}).get("P_min_eig") for b in batches),
            "P_max_eig_batch": _mean(b.get("P", {}).get("P_max_eig") for b in batches),
            "P_delta_fro_batch": _mean(b.get("P_delta_fro") for b in batches),
            "g_cls_before_batch": _mean(b.get("grad_cls_norm_before") for b in batches),
            "g_cls_after_batch": _mean(b.get("grad_cls_norm_after") for b in batches),
            "g_distill_before_batch": _mean(b.get("grad_distill_norm_before") for b in batches),
            "g_distill_after_batch": _mean(b.get("grad_distill_norm_after") for b in batches),
            "apg_refreshed_count": sum(1 for b in batches if b.get("apg_refreshed")),
            "mode": init.get("mode"),
            "stage": init.get("stage"),
            "nepochs": init.get("nepochs"),
            "rho": init.get("rho"),
            "alpha": init.get("alpha"),
        })
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--diag-dir", default=str(ROOT / "results/BTAPG_R1S/apg_diag"))
    parser.add_argument("--output-csv", default=str(ROOT / "results/BTAPG_R1S/tables/btapg_r1s_apg_state.csv"))
    parser.add_argument("--output-json", default=str(ROOT / "results/BTAPG_R1S/metrics/btapg_r1s_apg_state.json"))
    parser.add_argument("--arms", nargs="+", default=["B1", "B2", "B3", "B4"])
    parser.add_argument("--seeds", nargs="+", type=int, default=[1993, 1994])
    args = parser.parse_args()

    diag_dir = Path(args.diag_dir)
    all_rows: List[Dict[str, Any]] = []
    for arm in args.arms:
        for seed in args.seeds:
            path = diag_dir / f"{arm}_s{seed}.jsonl"
            if not path.exists():
                continue
            for row in summarize_file(path):
                row.update({"run": f"{arm}_s{seed}", "arm": arm, "seed": seed})
                all_rows.append(row)

    if not all_rows:
        raise SystemExit(f"no diagnostics found under {diag_dir}")

    fields = [
        "run", "arm", "seed", "task", "batches", "mode", "stage", "nepochs",
        "rho", "alpha", "q_last_mean", "K_trace_end", "P_fro_norm_end",
        "applied_end", "q_mean_batch", "q_saturated_fraction_batch",
        "K_trace_batch", "P_min_eig_batch", "P_max_eig_batch",
        "P_delta_fro_batch", "g_cls_before_batch", "g_cls_after_batch",
        "g_distill_before_batch", "g_distill_after_batch",
        "apg_refreshed_count",
    ]
    output_csv = Path(args.output_csv)
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(all_rows)

    output_json = Path(args.output_json)
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(all_rows, indent=2), encoding="utf-8")
    print(f"wrote {output_csv} ({len(all_rows)} rows)")
    print(f"wrote {output_json}")
    for row in all_rows:
        if row["task"] in (0, 9):
            print(
                f"{row['run']:10s} t={row['task']:2d} "
                f"q_end={row['q_last_mean']} K_end={row['K_trace_end']} "
                f"P_fro={row['P_fro_norm_end']}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

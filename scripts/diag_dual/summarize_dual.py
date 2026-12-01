#!/usr/bin/env python3
"""Summarize R1-FULL Stage-A dual-readout diagnostic into 55-point matrices."""
from __future__ import annotations

import argparse
import json
import pathlib
from collections import defaultdict


def _json_lines(path):
    with path.open("r", errors="replace") as fh:
        for line in fh:
            try:
                yield json.loads(line)
            except Exception:
                continue


def read_raw_matrix(run_dir: pathlib.Path):
    logs = sorted(run_dir.rglob("raw_log-*.txt"),
                  key=lambda p: p.stat().st_size, reverse=True)
    if not logs:
        raise RuntimeError(f"missing raw_log under {run_dir}")
    matrix = {}
    for rec in _json_lines(logs[0]):
        if rec.get("group") == "test" and rec.get("name") == "acc_tag":
            key = (int(rec["task"]), int(rec["iter"]))
            if key in matrix:
                raise RuntimeError(f"duplicate {key} in {logs[0]}")
            matrix[key] = float(rec["value"])
    expected = {(t, u) for t in range(10) for u in range(t + 1)}
    if set(matrix) != expected:
        raise RuntimeError(f"incomplete raw matrix {len(matrix)}/55: {logs[0]}")
    return matrix


def read_dual_records(path: pathlib.Path):
    latest = {}
    for rec in _json_lines(path):
        k = (int(rec["train_task"]), int(rec["eval_task"]))
        if k not in latest or int(rec.get("seq", -1)) >= int(latest[k].get("seq", -1)):
            latest[k] = rec
    return latest


def matrix_from_records(records, key, expected):
    matrix = {}
    for k in expected:
        rec = records.get(k)
        if rec is None or rec.get(key) is None:
            raise RuntimeError(f"missing {key} at {k}: dual readout")
        matrix[k] = float(rec[key]) * 100.0
    return matrix


def read_dual_matrix(path: pathlib.Path, key: str):
    latest = read_dual_records(path)
    expected = {(t, u) for t in range(10) for u in range(t + 1)}
    if set(latest) != expected:
        raise RuntimeError(f"incomplete dual matrix {len(latest)}/55: {path}")
    return matrix_from_records(latest, key, expected)


def merge_dual_with_raw(raw_matrix, records):
    """Fill pre-LEBT tasks (where LEBT is inactive) from the raw log.

    In tasks 0-4 the method returns the official readout, so the two readouts
    are identical by definition.  Later tasks must have an explicit dual record
    produced by the same model state and loader.
    """
    expected = {(t, u) for t in range(10) for u in range(t + 1)}
    late = {(t, u) for t in range(5, 10) for u in range(t + 1)}
    missing = late - set(records)
    if missing:
        raise RuntimeError(f"missing late dual records: {sorted(missing)[:5]}")
    raw = dict(raw_matrix)
    off = {}
    for k in expected:
        if k in records:
            rec = records[k]
            raw[k] = float(rec["acc_raw"]) * 100.0
            if rec.get("acc_official") is None:
                raise RuntimeError(f"missing acc_official at {k}")
            off[k] = float(rec["acc_official"]) * 100.0
        else:
            # Pre-LEBT: same code path, therefore identity by construction.
            off[k] = float(raw_matrix[k])
    return raw, off



def metrics(matrix):
    rows = [sum(matrix[t, u] for u in range(t + 1)) / (t + 1)
            for t in range(10)]
    forget = [max(matrix[t, u] for t in range(u, 10)) - matrix[9, u]
              for u in range(9)]
    return {
        "A_inc": round(sum(rows) / 10, 6),
        "A_last": round(rows[-1], 6),
        "Forget": round(sum(forget) / 9, 6),
        "cur9": round(matrix[9, 9], 6),
        "task0": round(matrix[9, 0], 6),
        "task0_curve": [round(matrix[t, 0], 6) for t in range(10)],
        "task1_curve": [round(matrix[t, 1], 6) for t in range(1, 10)],
        "per_task_A": [round(x, 6) for x in rows],
        "matrix": {f"{t},{u}": round(matrix[t, u], 6)
                   for t, u in sorted(matrix)},
        "points": len(matrix),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", required=True)
    ap.add_argument("--official-seed", type=int, default=0)
    ap.add_argument("--t05-seed", type=int, default=0)
    args = ap.parse_args()
    root = pathlib.Path(args.results_root).expanduser().resolve()
    out = {"official": {}, "t05": {}}

    off_name = f"DIAG30_OFFICIAL_s{args.official_seed}"
    off_dirs = [p for p in (root / "raw_logs").rglob(f"*{off_name}") if p.is_dir()]
    if len(off_dirs) != 1:
        raise RuntimeError(f"official run dirs: {off_dirs}")
    off_mat = read_raw_matrix(off_dirs[0])
    out["official"]["official"] = metrics(off_mat)
    out["official"]["run_dir"] = str(off_dirs[0])

    t05_name = f"DIAG30_T05_s{args.t05_seed}"
    t05_dirs = [p for p in (root / "raw_logs").rglob(f"*{t05_name}") if p.is_dir()]
    if len(t05_dirs) != 1:
        raise RuntimeError(f"t05 run dirs: {t05_dirs}")
    t05_raw_mat = read_raw_matrix(t05_dirs[0])
    dual_path = root / "dual_readout" / f"{t05_name}.jsonl"
    if not dual_path.is_file():
        raise RuntimeError(f"missing dual readout: {dual_path}")
    records = read_dual_records(dual_path)
    raw_mat, off_mat_t05 = merge_dual_with_raw(t05_raw_mat, records)
    out["t05"]["raw_gate"] = metrics(raw_mat)
    out["t05"]["official_readout"] = metrics(off_mat_t05)
    out["t05"]["dual_readout_path"] = str(dual_path)
    out["t05"]["run_dir"] = str(t05_dirs[0])
    out["t05"]["raw_log_path"] = str(next(t05_dirs[0].rglob("raw_log-*.txt")))

    # Paired comparison under the same Official readout.
    off = out["official"]["official"]
    t05_off = out["t05"]["official_readout"]
    out["paired_official_readout"] = {
        k: round(t05_off[k] - off[k], 6)
        for k in ("A_inc", "A_last", "Forget", "cur9", "task0")
    }
    out["paired_raw_gate"] = {
        k: round(out["t05"]["raw_gate"][k] - off[k], 6)
        for k in ("A_inc", "A_last", "Forget", "cur9", "task0")
    }
    out["readout_gap_within_t05"] = {
        k: round(out["t05"]["official_readout"][k] - out["t05"]["raw_gate"][k], 6)
        for k in ("A_inc", "A_last", "Forget", "cur9", "task0")
    }
    path = root / "metrics" / "dual_readout_metrics.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({"path": str(path),
                      "official": {k: off[k] for k in ("A_inc", "A_last", "Forget", "task0")},
                      "t05_official_readout": {k: t05_off[k] for k in ("A_inc", "A_last", "Forget", "task0")},
                      "t05_raw_gate": {k: out["t05"]["raw_gate"][k] for k in ("A_inc", "A_last", "Forget", "task0")},
                      "paired_official_readout": out["paired_official_readout"],
                      "readout_gap_within_t05": out["readout_gap_within_t05"]},
                     indent=2), flush=True)


if __name__ == "__main__":
    raise SystemExit(main())



#!/usr/bin/env python3
"""Score a Stage-B T05 trial against the fixed Stage-A Official baseline.

The candidate run must have been produced by ``run_dual_readout.py --method t05``
in its own results root.  The metric is the task0 gap under the *same Official
readout*, i.e. higher (less negative) is better.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from summarize_dual import read_raw_matrix, read_dual_records, merge_dual_with_raw, metrics


def _json_lines(path: pathlib.Path):
    with path.open("r", errors="replace") as fh:
        for line in fh:
            try:
                yield json.loads(line)
            except Exception:
                continue


def _legacy_read_dual_matrix(path: pathlib.Path, key: str):
    latest = {}
    for rec in _json_lines(path):
        k = (int(rec["train_task"]), int(rec["eval_task"]))
        if k not in latest or int(rec.get("seq", -1)) >= int(latest[k].get("seq", -1)):
            latest[k] = rec
    expected = {(t, u) for t in range(10) for u in range(t + 1)}
    if set(latest) != expected:
        raise RuntimeError(f"incomplete dual matrix {len(latest)}/55: {path}")
    return {k: float(latest[k][key]) for k in expected}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results-root", required=True)
    ap.add_argument("--official-metrics", required=True)
    ap.add_argument("--t05-seed", type=int, default=0)
    ap.add_argument("--mode", choices=["score", "guard"], default="score")
    ap.add_argument("--min-inc-gain", type=float, default=0.0)
    ap.add_argument("--min-last-gain", type=float, default=-0.5)
    ap.add_argument("--max-forget-worsen", type=float, default=1.5)
    args = ap.parse_args()

    root = pathlib.Path(args.results_root).expanduser().resolve()
    dual = root / "dual_readout" / f"DIAG30_T05_s{args.t05_seed}.jsonl"
    if not dual.is_file():
        raise RuntimeError(f"missing dual readout: {dual}")
    off = json.loads(pathlib.Path(args.official_metrics).read_text(encoding="utf-8"))
    if "official" in off and isinstance(off["official"], dict):
        off = off["official"]
    if "official" in off and isinstance(off["official"], dict):
        off = off["official"]
    t05_dirs = [p for p in (root / "raw_logs").rglob(f"*DIAG30_T05_s{args.t05_seed}")
                if p.is_dir()]
    if len(t05_dirs) != 1:
        raise RuntimeError(f"t05 run dirs: {t05_dirs}")
    records = read_dual_records(dual)
    raw_mat, off_mat = merge_dual_with_raw(read_raw_matrix(t05_dirs[0]), records)
    t05 = metrics(off_mat)
    raw = metrics(raw_mat)
    out = {
        "metric_name": "task0_gap_official",
        "task0_gap": round(t05["task0"] - float(off["task0"]), 6),
        "A_inc_gap": round(t05["A_inc"] - float(off["A_inc"]), 6),
        "A_last_gap": round(t05["A_last"] - float(off["A_last"]), 6),
        "forget_delta": round(t05["Forget"] - float(off["Forget"]), 6),
        "cur9_gap": round(t05["cur9"] - float(off["cur9"]), 6),
        "task0_raw_gap": round(raw["task0"] - float(off["task0"]), 6),
        "task0_curve_official": [round(x, 4) for x in t05["task0_curve"]],
        "task1_curve_official": [round(x, 4) for x in t05["task1_curve"]],
        "official_readout": {k: round(t05[k], 4) for k in
                             ("A_inc", "A_last", "Forget", "cur9", "task0")},
        "raw_gate": {k: round(raw[k], 4) for k in
                     ("A_inc", "A_last", "Forget", "cur9", "task0")},
        "points": t05["points"],
    }
    # Persist a compact score file next to the trial.
    (root / "metrics").mkdir(parents=True, exist_ok=True)
    (root / "metrics" / "trial_score.json").write_text(
        json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False), flush=True)
    if args.mode == "guard":
        ok = (out["A_inc_gap"] >= args.min_inc_gain
              and out["A_last_gap"] >= args.min_last_gain
              and out["forget_delta"] <= args.max_forget_worsen)
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


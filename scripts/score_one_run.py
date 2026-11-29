#!/usr/bin/env python
"""Score one completed 30ep/task run against the C0 BiCyC reference."""
import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lebt_apg_metrics import _parse_matrix, _metrics  # noqa: E402


def find_raw(run_root, run_name, seed):
    pat = os.path.join(run_root, "raw_logs", f"*{run_name}_s{seed}*", "**", "raw_log-*.txt")
    cands = glob.glob(pat, recursive=True)
    if not cands:
        pat = os.path.join(run_root, "raw_logs", f"{run_name}_s{seed}", "**", "raw_log-*.txt")
        cands = glob.glob(pat, recursive=True)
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--run-name", default="")
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--seed", type=int, default=1993)
    ap.add_argument("--num-tasks", type=int, default=10)
    ap.add_argument("--baseline", default="")
    args = ap.parse_args()
    baseline = {"A_inc": 52.760, "A_last": 39.570, "Forget": 15.255}
    if args.baseline:
        with open(args.baseline, "r", encoding="utf-8") as fh:
            baseline = json.load(fh)
    run_name = args.run_name or args.name
    path = find_raw(args.run_root, run_name, args.seed)
    out = {"name": args.name, "run_name": run_name, "seed": args.seed,
           "run_root": args.run_root, "raw_log": path}
    if path is None:
        out["status"] = "missing"
        print(json.dumps(out, ensure_ascii=False))
        return 2
    matrix, used = _parse_matrix(path)
    m = _metrics(matrix, args.num_tasks)
    if m is None:
        out["status"] = "incomplete"
        out["points"] = len(matrix)
        print(json.dumps(out, ensure_ascii=False))
        return 3
    ds = [
        float(m["A_inc"]) - float(baseline["A_inc"]),
        float(m["A_last"]) - float(baseline["A_last"]),
        -(float(m["Forget"]) - float(baseline["Forget"])),
    ]
    out.update({
        "status": "ok",
        "metrics": m,
        "delta_A_inc": round(ds[0], 6),
        "delta_A_last": round(ds[1], 6),
        "delta_Forget_improvement": round(ds[2], 6),
        "score": round(sorted(ds, reverse=True)[1], 6),
        "acc_tag": used,
    })
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

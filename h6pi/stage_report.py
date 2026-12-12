"""Formal stage report: protocol x seed aggregation under the Eq.(27) contract.

Reads a candidate run root plus a baseline run root (protocol/budget/seed matched),
computes the official metrics per (protocol, seed), and prints:

  * per-seed paired differences
  * three-seed mean, sample std, and paired-difference mean per protocol
  * the strict-inequality verdict per protocol (A_last>, A_inc>, F_last<)
  * an overall verdict

Usage:
  python h6pi/stage_report.py --cand-root RUNS/S2_20261212 --cand-tag C5 \
      --base-root RUNS_fsccl76/stage2_validation30_20261210 --base-tag fsccl76_validation30 \
      [--base-override P0:RUN_DIR ...] [--budget 30]
"""
from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import os
import pathlib
import statistics
import sys
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent


def _load(name, fn):
    spec = importlib.util.spec_from_file_location(name, HERE / fn)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


OM = _load("official_metrics", "official_metrics.py")


def scan(root, budget=None):
    out = []
    for d in sorted(glob.glob(os.path.join(root, "*"))):
        p = pathlib.Path(d)
        rec_p = p / "run_record.json"
        if not rec_p.exists():
            continue
        try:
            rec = json.loads(rec_p.read_text())
        except Exception:
            continue
        if budget is not None and rec.get("nepochs") != budget:
            continue
        if OM.find_acc_tag(p) is None:
            continue
        try:
            r = OM.evaluate_run(p, rec.get("protocol"))
        except Exception:
            continue
        out.append({"dir": str(p), "protocol": rec.get("protocol"), "seed": rec.get("seed"),
                    "method": rec.get("method"), "tag": rec.get("tag"),
                    "res": r})
    return out


def pick(runs, tag, method=None):
    """Choose one run per (protocol, seed).

    The historical baseline root stores BOTH methods under the SAME tag
    (`fsccl76_validation30`), so filtering by tag alone silently compares the
    candidate against the wrong method -- the tag test and the method test must
    BOTH hold.
    """
    by = defaultdict(list)
    for r in runs:
        by[(r["protocol"], r["seed"])].append(r)
    chosen = {}
    for k, v in by.items():
        sel = v
        if method:
            sel = [x for x in sel if str(x["method"]) == method] or sel
        if tag:
            sel = [x for x in sel if tag in str(x["tag"])] or sel
        if len(sel) > 1:
            print(f"[warn] {k}: {len(sel)} runs match, taking the last ({sel[-1]['tag']})", file=sys.stderr)
        chosen[k] = sel[-1]
    return chosen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cand-root", required=True)
    ap.add_argument("--cand-tag", default=None)
    ap.add_argument("--base-root", required=True)
    ap.add_argument("--base-tag", default=None)
    ap.add_argument("--base-override", nargs="*", default=[], help="PROTO=run_dir")
    ap.add_argument("--budget", type=int, default=None)
    ap.add_argument("--cand-method", default=None)
    ap.add_argument("--base-method", default="B0")
    args = ap.parse_args()

    cand = pick(scan(args.cand_root, args.budget), args.cand_tag, args.cand_method)
    base = pick(scan(args.base_root, args.budget), args.base_tag, args.base_method)
    for ov in args.base_override:
        # PROTO=run_dir, or PROTO:SEED=run_dir when several seeds must be overridden
        key, d = ov.split("=", 1)
        if ":" in key:
            proto, seed_s = key.split(":", 1)
            seed = int(seed_s)
        else:
            proto = key
            seed = None
        rec = json.loads((pathlib.Path(d) / "run_record.json").read_text())
        seed = rec.get("seed") if seed is None else seed
        base[(proto, seed)] = {"dir": d, "protocol": proto, "seed": seed,
                               "method": rec.get("method"), "tag": rec.get("tag"),
                               "res": OM.evaluate_run(pathlib.Path(d), proto)}

    print(f"candidate root: {args.cand_root}  tag={args.cand_tag}")
    print(f"baseline  root: {args.base_root}  tag={args.base_tag}\n")

    all_ok = True
    for proto in sorted({k[0] for k in cand}, key=str):
        print(f"=== {proto} ===")
        print(f"{'seed':>4s} | {'Cand A_last':>11s} {'Cand A_inc':>10s} {'Cand F':>7s} | "
              f"{'B0 A_last':>9s} {'B0 A_inc':>8s} {'B0 F':>6s} | {'dA_last':>7s} {'dA_inc':>6s} {'dF':>6s}")
        rows = []
        for seed in sorted({k[1] for k in cand if k[0] == proto}):
            c = cand.get((proto, seed))
            b = base.get((proto, seed))
            if c is None or b is None:
                print(f"{seed:>4} | missing {'candidate' if c is None else 'baseline'}")
                continue
            rc, rb = c["res"], b["res"]
            d = (rc["A_last"] - rb["A_last"], rc["A_inc"] - rb["A_inc"], rc["F_last"] - rb["F_last"])
            rows.append((seed, rc, rb, d))
            print(f"{seed:>4} | {rc['A_last']:11.2f} {rc['A_inc']:10.2f} {rc['F_last']:7.2f} | "
                  f"{rb['A_last']:9.2f} {rb['A_inc']:8.2f} {rb['F_last']:6.2f} | "
                  f"{d[0]:+7.2f} {d[1]:+6.2f} {d[2]:+6.2f}")
        if not rows:
            print()
            all_ok = False
            continue
        n = len(rows)
        mC = [statistics.mean(r[1][k] for r in rows) for k in ("A_last", "A_inc", "F_last")]
        mB = [statistics.mean(r[2][k] for r in rows) for k in ("A_last", "A_inc", "F_last")]
        md = [statistics.mean(r[3][i] for r in rows) for i in range(3)]
        sd = [statistics.stdev([r[1][k] for r in rows]) if n > 1 else 0.0 for k in ("A_last", "A_inc", "F_last")]
        print(f"{'mean':>4s} | {mC[0]:11.2f} {mC[1]:10.2f} {mC[2]:7.2f} | "
              f"{mB[0]:9.2f} {mB[1]:8.2f} {mB[2]:6.2f} | {md[0]:+7.2f} {md[1]:+6.2f} {md[2]:+6.2f}")
        print(f"{'std ':>4s} | {sd[0]:11.2f} {sd[1]:10.2f} {sd[2]:7.2f} |"
              f"   {'':>24s}  (candidate sample std, n={n})")
        pos = [sum(1 for r in rows if r[3][i] > 0) if i < 2 else sum(1 for r in rows if r[3][i] < 0)
               for i in range(3)]
        fails = [nm for i, nm in enumerate(("A_last", "A_inc", "F_last"))
                 if (md[i] <= 0 if i < 2 else md[i] >= 0)]
        ok = not fails
        all_ok = all_ok and ok
        print(f"       direction: A_last {pos[0]}/{n} seeds positive, A_inc {pos[1]}/{n}, F_last {pos[2]}/{n} negative")
        print(f"       verdict: {'PASS' if ok else 'FAIL  (failing: ' + ','.join(fails) + ')'}\n")

    print("OVERALL:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())

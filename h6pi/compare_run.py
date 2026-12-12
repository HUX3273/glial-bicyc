"""One-command paired comparison under the official Eq.(27) metric contract.

Usage (on the lab server):
  python h6pi/compare_run.py \
      --cand P3=$RUNS/L2_20261212/P3_H6_T20_s0_..._C4 \
      --base P3=$RUNS/L3_20261212/P3_H6_T20_s0_..._BASE \
      --h6   P3=$RUNS/L3_20261212/P3_H6_T20_s0_..._H6

Everything is recomputed from the raw task-level accuracy matrix with
`official_metrics.evaluate_run` (version `official-eq27-v1`) -- no logger field
is trusted, and the candidate/baseline go through byte-identical code.

Exit code 0 iff every protocol satisfies all three strict inequalities.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent


def _load(name, filename):
    spec = importlib.util.spec_from_file_location(name, HERE / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


OM = _load("official_metrics", "official_metrics.py")


def load_run(run_dir: str, protocol: str):
    d = pathlib.Path(run_dir)
    if not d.exists():
        raise FileNotFoundError(f"run dir does not exist: {d}")
    r = OM.evaluate_run(d, protocol)
    rec = {}
    rec_path = d / "run_record.json"
    if rec_path.exists():
        import json
        rec = json.loads(rec_path.read_text())
    return {"res": r, "rec": rec, "dir": str(d)}


def compare(proto, cand, base, h6):
    rc, rb = cand["res"], base["res"]
    rh = h6["res"] if h6 else None
    rows = [("Official BiCyc (ACCEPTANCE)", rb)]
    if rh is not None:
        rows.append(("Original H6 (diagnostic)", rh))
    rows.append(("Candidate", rc))

    print(f"\n=== {proto} ===")
    print(f"{'method':32s} {'A_last':>8s} {'A_inc':>8s} {'F_last':>8s}")
    for name, r in rows:
        print(f"{name:32s} {r['A_last']:8.2f} {r['A_inc']:8.2f} {r['F_last']:8.2f}")

    d_al = rc["A_last"] - rb["A_last"]
    d_ai = rc["A_inc"] - rb["A_inc"]
    d_f = rc["F_last"] - rb["F_last"]
    print(f"{'paired delta vs BiCyc':32s} {d_al:+8.2f} {d_ai:+8.2f} {d_f:+8.2f}")
    fails = []
    if d_al <= 0:
        fails.append("A_last")
    if d_ai <= 0:
        fails.append("A_inc")
    if d_f >= 0:
        fails.append("F_last")
    ok = not fails
    print(f"{'verdict':32s} " + ("PASS (all three)" if ok else f"FAIL  failing: {','.join(fails)}"))

    if rh is not None:
        print(f"{'delta vs original H6':32s} "
              f"{rc['A_last']-rh['A_last']:+8.2f} {rc['A_inc']-rh['A_inc']:+8.2f} "
              f"{rc['F_last']-rh['F_last']:+8.2f}   (diagnostic only)")

    acc_c = np.array(rc["per_task_final_accuracy"], dtype=float)
    acc_b = np.array(rb["per_task_final_accuracy"], dtype=float)
    f_c = np.array(rc["per_task_forgetting"], dtype=float)
    f_b = np.array(rb["per_task_forgetting"], dtype=float)
    K = len(acc_c)
    print("\n task | final acc cand / bcyc (delta) | forget cand / bcyc (delta)")
    for i in range(K):
        print(f" {i:4d} | {acc_c[i]:7.2f} / {acc_b[i]:6.2f} ({acc_c[i]-acc_b[i]:+6.2f}) "
              f"| {f_c[i]:6.2f} / {f_b[i]:6.2f} ({f_c[i]-f_b[i]:+6.2f})")
    half = max(1, K // 2)
    print(f"\n early tasks [0,{half}) : dAcc {acc_c[:half].mean()-acc_b[:half].mean():+6.2f}   "
          f"dForget {f_c[:half].mean()-f_b[:half].mean():+6.2f}")
    print(f" late  tasks [{half},{K}) : dAcc {acc_c[half:].mean()-acc_b[half:].mean():+6.2f}   "
          f"dForget {f_c[half:].mean()-f_b[half:].mean():+6.2f}")
    print(f"[metric] {rc['metric_definition_version']} evaluator={rc['evaluator_source_hash'][:16]} K={K}")
    return ok


def parse_kv(items):
    out = {}
    for it in items or []:
        if "=" not in it:
            raise SystemExit(f"expected PROTO=path, got {it!r}")
        k, v = it.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cand", nargs="+", required=True, help="PROTO=run_dir")
    ap.add_argument("--base", nargs="+", required=True, help="PROTO=run_dir")
    ap.add_argument("--h6", nargs="*", default=[], help="PROTO=run_dir (diagnostic)")
    args = ap.parse_args()

    cand, base, h6 = parse_kv(args.cand), parse_kv(args.base), parse_kv(args.h6)
    all_ok = True
    for proto in sorted(cand):
        if proto not in base:
            print(f"[skip] no baseline for {proto}")
            all_ok = False
            continue
        c = load_run(cand[proto], proto)
        b = load_run(base[proto], proto)
        h = load_run(h6[proto], proto) if proto in h6 else None
        print(f"\n[cand] {c['dir']}")
        print(f"[base] {b['dir']}")
        if h is not None:
            print(f"[h6  ] {h['dir']}")
        ok = compare(proto, c, b, h)
        all_ok = all_ok and ok
    print("\nOVERALL:", "PASS" if all_ok else "FAIL")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())

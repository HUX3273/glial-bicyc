#!/usr/bin/env python3
"""One-command round report in the requested delivery format.

Given a candidate run directory and the paired H6 baseline (same protocol, same
seed, same commit family) it prints:

  * A. question / B. hypothesis  -- taken from the round spec, if given
  * D. the protocol x method table with per-seed rows
  * the paired deltas and the screening verdict (program.md thresholds)
  * the F_last decomposition (peak / final / retention) which is the diagnostic
    that separates "forgot more" from "learned more"
  * per-task deltas, so the report says *which* tasks moved

Usage:
    python h6pi/round_report.py --round R05 --title "floor_D valve" \
        --cand P3=/path/run_cand --base P3=/path/run_base [--b0 P3=/path/run_b0] \
        [--hypothesis "..."]

Run directories are the ones written by ``h6pi/run_pi.py`` and must contain
``run_record.json`` with status COMPLETED.
"""
from __future__ import annotations

import argparse
import json
import pathlib

import numpy as np

HIGHER = {"A_last": True, "A_inc": True, "F_last": False}


def load(run_dir):
    p = pathlib.Path(run_dir)
    rec = json.loads((p / "run_record.json").read_text())
    if rec.get("status") != "COMPLETED":
        raise SystemExit(f"{run_dir}: status {rec.get('status')} (not COMPLETED)")
    tag = rec.get("acc_tag_file") or ""
    A = np.loadtxt(tag) if tag and pathlib.Path(tag).exists() else None
    if A is not None and A.max() <= 1.0:
        A = A * 100.0
    return rec, A


def matrix_stats(A):
    T = A.shape[0]
    # the last row/column may contain zeros for tasks that never ran
    keep = int(np.max(np.nonzero(np.abs(A).sum(1))[0]) + 1)
    A = A[:keep, :keep]
    n = A.shape[0]
    diag = np.diag(A)
    final = A[n - 1, :]
    peaks = np.array([A[: i + 1, i].max() for i in range(n)])
    forg = peaks - final
    ret = np.divide(final, peaks, out=np.zeros_like(final), where=peaks > 1e-9)
    return {"T": n, "A_last": float(final.mean()), "A_inc": float(diag.mean()),
            "F_last": float(forg.mean()), "peaks": peaks, "final": final,
            "forget": forg, "retention": ret,
            "retention_old": float(ret[:-1].mean()), "peak_old": float(peaks[:-1].mean()),
            "final_old": float(final[:-1].mean())}


def fmt_row(proto, name, s):
    return (f"| {proto} | {name} | {s['T']} | {s['A_last']:.2f} | {s['A_inc']:.2f} | {s['F_last']:.2f} | "
            f"{s['peak_old']:.2f} | {s['final_old']:.2f} | {s['retention_old']:.3f} |")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", required=True)
    ap.add_argument("--title", default="")
    ap.add_argument("--question", default="")
    ap.add_argument("--hypothesis", default="")
    ap.add_argument("--cand", action="append", required=True, help="PROTO=run_dir")
    ap.add_argument("--base", action="append", default=[], help="PROTO=run_dir")
    ap.add_argument("--b0", action="append", default=[], help="PROTO=run_dir")
    ap.add_argument("--threshold", type=float, default=0.2)
    args = ap.parse_args()

    def kv(items):
        return dict(x.split("=", 1) for x in items)

    cand, base, b0 = kv(args.cand), kv(args.base), kv(args.b0)
    print(f"# {args.round} · {args.title}")
    if args.question:
        print(f"\n## A. 研究问题\n\n{args.question}")
    if args.hypothesis:
        print(f"\n## B. 机制假设\n\n{args.hypothesis}")
    print("\n## D. 实验结果\n")
    print("| protocol | method | T | A_last | A_inc | F_last | peak(old) | final(old) | retention(old) |")
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|")

    allstats = {}
    for proto in sorted(cand):
        rs, A = load(cand[proto])
        s = matrix_stats(A)
        allstats[(proto, "cand")] = (rs, s)
        print(fmt_row(proto, f"CANDIDATE s{rs['seed']}", s))
        if proto in base:
            rb, AB = load(base[proto])
            sb = matrix_stats(AB)
            allstats[(proto, "base")] = (rb, sb)
            print(fmt_row(proto, f"H6 baseline s{rb['seed']}", sb))
        if proto in b0:
            r0, A0 = load(b0[proto])
            s0 = matrix_stats(A0)
            allstats[(proto, "b0")] = (r0, s0)
            print(fmt_row(proto, f"official B0 s{r0['seed']}", s0))

    print("\n### 配对差（candidate − baseline）\n")
    print("| protocol | ΔA_last | ΔA_inc | ΔF_last | Δretention(old) | 判定 |")
    print("|---|---:|---:|---:|---:|---|")
    verdicts = []
    for proto in sorted(cand):
        if (proto, "base") not in allstats:
            continue
        sc = allstats[(proto, "cand")][1]
        sb = allstats[(proto, "base")][1]
        d = {m: sc[m] - sb[m] for m in HIGHER}
        dret = sc["retention_old"] - sb["retention_old"]
        bad = [m for m in HIGHER if (d[m] if HIGHER[m] else -d[m]) < -args.threshold]
        good = [m for m in HIGHER if (d[m] if HIGHER[m] else -d[m]) > args.threshold]
        v = "DISCARD" if bad else ("PROMISING" if good else "DISCARD(no signal)")
        verdicts.append((proto, v, bad, good))
        print(f"| {proto} | {d['A_last']:+.2f} | {d['A_inc']:+.2f} | {d['F_last']:+.2f} | "
              f"{dret:+.3f} | {v} |")

    print("\n### 逐任务（candidate 终值 − baseline 终值）\n")
    for proto in sorted(cand):
        if (proto, "base") not in allstats:
            continue
        sc = allstats[(proto, "cand")][1]
        sb = allstats[(proto, "base")][1]
        n = min(sc["T"], sb["T"])
        cells = " ".join(f"{sc['final'][i] - sb['final'][i]:+.1f}" for i in range(n))
        print(f"- {proto}: {cells}")

    print("\n## 判定汇总\n")
    for proto, v, bad, good in verdicts:
        extra = f"（退化: {','.join(bad)}；改善: {','.join(good)}）" if (bad or good) else ""
        print(f"- {proto}: **{v}** {extra}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

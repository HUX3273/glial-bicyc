#!/usr/bin/env python3
"""Guard for Stage-B trials: keep T05's late gains while improving task0."""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--score", default="autoresearch-results/last_score.json")
    ap.add_argument("--min-inc-gain", type=float, default=0.0)
    ap.add_argument("--min-last-gain", type=float, default=-0.5)
    ap.add_argument("--max-forget-worsen", type=float, default=1.5)
    args = ap.parse_args()
    p = ROOT / args.score
    if not p.is_file():
        print(f"guard: missing {p}", flush=True)
        return 2
    s = json.loads(p.read_text(encoding="utf-8"))
    ok = (float(s["A_inc_gap"]) >= args.min_inc_gain
          and float(s["A_last_gap"]) >= args.min_last_gain
          and float(s["forget_delta"]) <= args.max_forget_worsen)
    print(json.dumps({"guard": "pass" if ok else "fail",
                      "A_inc_gap": s.get("A_inc_gap"),
                      "A_last_gap": s.get("A_last_gap"),
                      "forget_delta": s.get("forget_delta")},
                     ensure_ascii=False), flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

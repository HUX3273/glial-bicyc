#!/usr/bin/env python3
"""Protocol-invariance refactor, exactness proof (CPU only, no GPU, no training).

H6's frozen configuration activates LEBT routing and APG routing at *task indices*
(``GLIA_LEBT_START_TASK=5``, ``GLIA_APG_START_TASK=6``) and the T20 profile rewrites
them to 10/12.  Since T10 has 10 classes/task and T20 has 5, these pairs are the same
*class counts*: 5*10 = 10*5 = 50 and 6*10 = 12*5 = 60.

This script proves the equivalence exhaustively over every task index of every
pre-registered protocol: the predicate "seen ≥ C classes" reproduces the frozen
task-index rule for all t, so switching the trigger representation is behaviour
preserving and removes the only protocol-specific hyperparameters H6 has.

It also reports, for each protocol, which tasks each threshold activates — the input
to the R04 threshold sweep.
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROTOCOL_DIR = ROOT / "FSCCL76" / "protocol"
FROZEN = {"P0": (5, 6), "P1": (5, 6), "P2": (5, 6), "P3": (10, 12)}
CLASS_THRESHOLDS = {"P0": (50, 60), "P1": (50, 60), "P2": (50, 60), "P3": (50, 60)}
FILES = {"P0": "P0_CANONICAL_T10.json", "P1": "P1_PERMUTATION_A_T10.json",
         "P2": "P2_PERMUTATION_B_T10.json", "P3": "P3_CANONICAL_T20.json"}


def first_task_at_or_above(offset, threshold):
    """Smallest t with offset[t] >= threshold, or None."""
    for t, n in enumerate(offset):
        if n >= threshold:
            return t
    return None


def main() -> int:
    ok = True
    print("| protocol | T | cpt | frozen LEBT/APG task | class offset at those tasks | rule(≥50/≥60) | equal |")
    print("|---|---|---|---|---|---|---|")
    for proto, fname in FILES.items():
        path = PROTOCOL_DIR / fname
        if not path.exists():
            print(f"| {proto} | MISSING {path} |", file=sys.stderr)
            ok = False
            continue
        meta = json.loads(path.read_text(encoding="utf-8"))
        T, cpt = int(meta["num_tasks"]), int(meta["classes_per_task"])
        offset = [t * cpt for t in range(T)]          # task_offset[t] = classes seen before t
        leb_t, apg_t = FROZEN[proto]
        leb_c, apg_c = CLASS_THRESHOLDS[proto]
        # exhaustive equality over every task index
        leb_rule = [t for t in range(T) if int(t) >= leb_t]
        apg_rule = [t for t in range(T) if int(t) >= apg_t]
        leb_class = [t for t in range(T) if offset[t] >= leb_c]
        apg_class = [t for t in range(T) if offset[t] >= apg_c]
        eq = (leb_rule == leb_class) and (apg_rule == apg_class)
        ok = ok and eq
        print(f"| {proto} | {T} | {cpt} | {leb_t}/{apg_t} | "
              f"{offset[leb_t] if leb_t < T else '-'}/{offset[apg_t] if apg_t < T else '-'} | "
              f"≥{leb_c}/≥{apg_c} | {'YES' if eq else 'NO'} |")

    print()
    print("threshold sweep preview (which tasks a class-count threshold activates)")
    for proto, fname in FILES.items():
        meta = json.loads((PROTOCOL_DIR / fname).read_text(encoding="utf-8"))
        T, cpt = int(meta["num_tasks"]), int(meta["classes_per_task"])
        offset = [t * cpt for t in range(T)]
        row = []
        for thr in (30, 40, 50, 60, 70):
            t0 = first_task_at_or_above(offset, thr)
            row.append(f"{thr}->t{t0}")
        print(f"  {proto} (T={T}, cpt={cpt}): " + "  ".join(row))

    print()
    print("EQUIVALENCE", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())

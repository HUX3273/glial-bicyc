#!/usr/bin/env python
"""Compare paired R1-S3 test-only arms from the two-task smoke.

C1 vs C1off  : APG-off equivalence of the fusion wrapper.
C2b1 vs C2base: LEBT-off equivalence of the fusion wrapper (GLIA_VAR=base).

The official logger rounds every value to 1 decimal before writing `acc_tag`,
so the achievable tolerance is 0.05 in accuracy units.  A tighter check is to
compare the parsed matrices exactly; any nonzero difference is printed.
"""
import argparse
import json
import os


def load(path, arm, seed):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    for r in data.get("runs", []):
        if r.get("arm") == arm and int(r.get("seed")) == int(seed):
            return r
    return None


def compare(a, b):
    ma = a.get("matrix") or {}
    mb = b.get("matrix") or {}
    keys = sorted(set(ma) & set(mb), key=lambda s: tuple(int(x) for x in s.split(",")))
    diffs = {k: round(float(ma[k]) - float(mb[k]), 6) for k in keys}
    return {
        "shared_cells": len(keys),
        "max_abs_diff": round(max([abs(v) for v in diffs.values()] or [0.0]), 6),
        "n_nonzero": sum(1 for v in diffs.values() if v != 0.0),
        "diffs": diffs,
        "A_inc": [a.get("A_inc"), b.get("A_inc")],
        "A_last": [a.get("A_last"), b.get("A_last")],
        "Forget": [a.get("Forget"), b.get("Forget")],
        "cur9": [a.get("cur9"), b.get("cur9")],
        "task0": [a.get("task0"), b.get("task0")],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--metrics", default="results/LEBT_APG_INTEGRATION/metrics/lebt_apg_r1s3_smoke_metrics.json")
    ap.add_argument("--json-out", default="results/LEBT_APG_INTEGRATION/metrics/smoke_equivalence.json")
    args = ap.parse_args()
    out = {}
    for name, left, right in (("apg_off", "C1", "C1off"), ("lebt_off", "C2b1", "C2base")):
        a = load(args.metrics, left, 1993)
        b = load(args.metrics, right, 1993)
        if a is None or b is None:
            out[name] = {"present": False, "left": left, "right": right}
            continue
        c = compare(a, b)
        c["present"] = True
        c["left"] = left
        c["right"] = right
        out[name] = c
    print(json.dumps(out, indent=2, sort_keys=True))
    os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
    with open(args.json_out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, sort_keys=True)
        fh.write("\n")


if __name__ == "__main__":
    main()

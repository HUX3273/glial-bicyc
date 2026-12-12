#!/usr/bin/env python3
"""Cross-protocol retention analysis: is the T10/T20 gap explained by chain length?

For each protocol dump (produced by ``readout_dump.py``) report, per class birth
boundary, the accuracy at birth, at birth+1/2/4 boundaries, and at the final
boundary, plus the retention ratio final/birth.  Then align T10 and T20 by
*class age* (number of boundaries survived) rather than by task index: if the two
protocols lie on the same age-retention curve, the protocol effect is chain length
and not a protocol-specific mismatch.

Usage:
    python h6pi/cross_protocol_retention.py --dump T10=... --dump T20=...
"""
from __future__ import annotations

import argparse
import json
import pathlib

import numpy as np


def load(dump_dir):
    d = pathlib.Path(dump_dir)
    meta = json.loads((d / "meta.json").read_text())
    blocks = {}
    for t in meta["boundaries"]:
        z = np.load(d / f"b{t:02d}.npz")
        blocks[t] = z
    return meta, blocks


def per_birth(blocks):
    bs = sorted(blocks)
    last = bs[-1]
    out = {}
    for b in bs:
        z = blocks[b]
        y, ctask = z["y"].astype(int), z["class_task"].astype(int)
        # raw-metric accuracy from the stored distance matrix
        pred = z["d2_raw"].argmin(1)
        cls = [c for c in range(len(ctask)) if ctask[c] == b]
        acc = {}
        for t in bs:
            if t < b:
                continue
            zz = blocks[t]
            yy, pp = zz["y"].astype(int), zz["d2_raw"].argmin(1)
            vals = [(pp[yy == c] == c).mean() for c in cls if (yy == c).any()]
            acc[t] = float(np.mean(vals)) if vals else float("nan")
        out[b] = acc
    return out, last


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", action="append", required=True, help="NAME=path")
    args = ap.parse_args()
    dumps = dict(x.split("=", 1) for x in args.dump)

    curves = {}
    for name, path in dumps.items():
        meta, blocks = load(path)
        pb, last = per_birth(blocks)
        curves[name] = (pb, last)
        print(f"=== {name} ({meta['protocol']}, last boundary {last}) ===")
        print(" birth  acc@birth  acc@+2  acc@+4  acc@last  retention")
        for b in sorted(pb):
            acc = pb[b]
            a0 = acc.get(b, float("nan"))
            a2 = acc.get(b + 2, float("nan"))
            a4 = acc.get(b + 4, float("nan"))
            al = acc.get(last, float("nan"))
            r = al / a0 if a0 == a0 and a0 > 1e-9 else float("nan")
            print(f" {b:5d} {a0:10.3f} {a2:7.3f} {a4:7.3f} {al:8.3f} {r:10.3f}")
        print()

    if len(curves) >= 2:
        names = list(curves)
        print("=== age-aligned retention (age = last_boundary - birth) ===")
        print("age " + " ".join(f"{n:>10s}" for n in names) + "   delta")
        ages = {}
        for n in names:
            pb, last = curves[n]
            for b, acc in pb.items():
                a0 = acc.get(b, float("nan"))
                al = acc.get(last, float("nan"))
                if a0 == a0 and a0 > 1e-9 and al == al:
                    ages.setdefault(last - b, {})[n] = al / a0
        for age in sorted(ages, reverse=True):
            row = ages[age]
            vals = [row.get(n, float("nan")) for n in names]
            d = (vals[0] - vals[1]) if len(vals) > 1 and vals[0] == vals[0] and vals[1] == vals[1] else float("nan")
            print(f"{age:3d} " + " ".join(f"{v:10.3f}" for v in vals) + f"   {d:+6.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

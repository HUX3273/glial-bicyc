#!/usr/bin/env python3
"""Collect and score every finished run under a run root.

Reads summary.json (H6) and b0_summary.json (Official-B0 / B0-H6WEIGHT),
prints an Eq.27 table plus the plasticity/retention split, and writes a JSON.

Usage: score_screen.py RUN_ROOT [--json OUT]
"""
from __future__ import annotations

import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from decompose_matrix import decompose  # noqa: E402


def arm_of(d):
    """Distinct label per mechanism variant.

    Every H6 run reports arm == 'H6-RESET', so keying on arm alone makes the
    reference, C13 and k_norm runs overwrite each other. Derive the variant
    from the summary's own mechanism fields instead.
    """
    base = d.get("arm") or "?"
    if base != "H6-RESET":
        return base
    ln = d.get("lossnorm", "off")
    kn = int(d.get("apg_k_norm", 0) or 0)
    tag = "REF"
    if ln == "c13":
        tag = "C13"
    if kn == 1:
        tag = "KNORM" if ln == "off" else "KNORM+C13"
    return "H6-%s" % tag


def collect(root):
    rows = {}
    for path in glob.glob(os.path.join(root, "*", "summary.json")) + \
            glob.glob(os.path.join(root, "*", "b0_summary.json")):
        if "_aborted" in path:
            continue
        try:
            d = json.load(open(path))
        except Exception:
            continue
        arm = arm_of(d)
        proto = d.get("protocol", "P0")
        seed = d.get("seed")
        if seed is None:
            continue
        key = (proto, int(seed), arm)
        m = d.get("matrix")
        rec = {
            "A_last": d.get("A_last"), "A_inc": d.get("A_inc"),
            "F_last": d.get("F_last"), "stage": d.get("stage"),
            "path": os.path.dirname(path), "acc_tag_sha256": d.get("acc_tag_sha256"),
            "lossnorm": d.get("lossnorm", "off"),
        }
        if m:
            dec = decompose(m, scale=1.0 if max(m[0]) <= 1.0 else 1.0)
            rec.update({k: dec[k] for k in
                        ("P_end", "P_last", "P_slope_pp_per_task", "R_end")})
        rows[key] = rec
    return rows


def main():
    root = sys.argv[1]
    out = None
    if "--json" in sys.argv:
        out = sys.argv[sys.argv.index("--json") + 1]
    rows = collect(root)
    print("%-4s %-4s %-14s %8s %8s %8s %8s %8s %8s"
          % ("proto", "seed", "arm", "A_last", "A_inc", "F_last", "P_end", "P_slope", "R_end"))
    for (proto, seed, arm) in sorted(rows):
        r = rows[(proto, seed, arm)]
        def f(x, w=8):
            return ("%*.2f" % (w, x)) if isinstance(x, (int, float)) else "%*s" % (w, "-")
        print("%-4s %-4d %-14s %s %s %s %s %s %s"
              % (proto, seed, arm, f(r.get("A_last")), f(r.get("A_inc")),
                 f(r.get("F_last")), f(r.get("P_end")), f(r.get("P_slope_pp_per_task"), 8),
                 f(r.get("R_end"))))

    # paired deltas vs Official-B0, same protocol and seed
    print("\npaired delta vs Official-B0 (same protocol + seed):")
    for (proto, seed, arm) in sorted(rows):
        if arm in ("Official-B0", "B0"):
            continue
        b = rows.get((proto, seed, "Official-B0")) or rows.get((proto, seed, "B0"))
        if not b:
            print("  %s s%d %-14s baseline missing" % (proto, seed, arm))
            continue
        r = rows[(proto, seed, arm)]
        def d(k):
            a, c = r.get(k), b.get(k)
            return ("%+7.2f" % (a - c)) if isinstance(a, (int, float)) and isinstance(c, (int, float)) else "      -"
        print("  %s s%d %-14s dA_last=%s dA_inc=%s dF_last=%s dP_slope=%s dR_end=%s"
              % (proto, seed, arm, d("A_last"), d("A_inc"), d("F_last"),
                 d("P_slope_pp_per_task"), d("R_end")))

    if out:
        json.dump({"/".join(map(str, k)): v for k, v in rows.items()},
                  open(out, "w"), indent=2, sort_keys=True)
        print("\nwrote", out)


if __name__ == "__main__":
    main()

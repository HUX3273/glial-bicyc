"""Zero-GPU readout counterfactuals scored with the OFFICIAL Eq.(27) metrics.

The dump produced by `readout_dump.py` stores, for every boundary t, the raw
Mahalanobis distances `d2_raw`, the official-flavour distances `d2_official`,
the class traces and the accumulated squared displacement.  Any per-class
readout rule can therefore be replayed exactly, and its full task-level
accuracy matrix scored with the same canonical evaluator used for the official
BiCyc baseline.

Usage:
  python h6pi/sweep_official.py --dump DIR --base-A 19.09 --base-I 34.29 --base-F 11.40 \
      [--protocol P3] [--json out.json]

Reported per variant: A_last / A_inc / F_last (Eq.27), the three paired margins
against the baseline, and the worst margin -- the single number the new policy
optimises.
"""
from __future__ import annotations

import argparse
import glob
import importlib.util
import json
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent


def _load(name, fn):
    spec = importlib.util.spec_from_file_location(name, HERE / fn)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


OM = _load("official_metrics", "official_metrics.py")


def load_dump(dump_dir: str):
    d = pathlib.Path(dump_dir)
    meta = json.loads((d / "meta.json").read_text())
    bs = sorted(meta["boundaries"])
    T = max(bs) + 1
    items = {}
    for t in bs:
        z = np.load(d / f"b{t:02d}.npz")
        items[t] = {
            "y": z["y"].astype(int),
            "d2_raw": z["d2_raw"].astype(np.float64),
            "d2_off": z["d2_off"].astype(np.float64),
            "traces": z["traces"].astype(np.float64),
            "sq_disp": z["sq_disp"].astype(np.float64),
            "offset": z["task_offset"].astype(int),
            "class_counts": z["class_counts"].astype(int) if "class_counts" in z.files else None,
        }
    return meta, T, items


def build_matrix(items, T, score_fn):
    """score_fn(item, t) -> (N,) score vector, lower is better."""
    A = np.zeros((T, T))
    counts = np.zeros(T, dtype=int)
    for t, it in items.items():
        s = score_fn(it, t)
        pred = np.argmin(s, axis=1)
        off = it["offset"]
        y = it["y"]
        for u in range(t + 1):
            sel = (y >= off[u]) & (y < off[u + 1])
            if not sel.any():
                continue
            A[t, u] = (pred[sel] == y[sel]).mean() * 100.0
        counts[t] = off[1] - off[0] if len(off) > 1 else 0
    return A


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", required=True)
    ap.add_argument("--protocol", default="P3")
    ap.add_argument("--base-A", type=float, required=True)
    ap.add_argument("--base-I", type=float, required=True)
    ap.add_argument("--base-F", type=float, required=True)
    ap.add_argument("--json")
    args = ap.parse_args()

    meta, T, items = load_dump(args.dump)
    print(f"dump={args.dump} T={T} boundaries={len(items)} protocol={args.protocol}")
    print(f"baseline (official BiCyc, same protocol+budget): "
          f"A_last={args.base_A:.2f} A_inc={args.base_I:.2f} F_last={args.base_F:.2f}\n")

    def gate_fn(a):
        def f(it, t):
            ratio = it["sq_disp"] / np.clip(it["traces"], 1e-12, None)
            g = np.clip(1.0 - a * ratio, 0.5, 1.0)
            return it["d2_raw"] * g[None, :]
        return f

    def hybrid_fn(a, switch):
        """official flavour before `switch`, gated raw from `switch` on (the H6 structure)."""
        g = gate_fn(a)
        def f(it, t):
            return g(it, t) if t >= switch else it["d2_off"]
        return f

    def onesided_fn(a, mode):
        """Boost-only correction: g <= 1 always, so the newest classes are never
        suppressed; only classes whose drift exceeds the reference are lifted."""
        def f(it, t):
            r = it["sq_disp"] / np.clip(it["traces"], 1e-12, None)
            if mode == "curtask":
                off = it["offset"]
                cur = np.zeros_like(r, dtype=bool)
                cur[off[t]:off[t + 1]] = True
                ref = r[cur].mean() if cur.any() else r.mean()
            else:
                ref = r.mean()
            g = np.clip(1.0 - a * (r - ref), 0.5, 1.0)
            return it["d2_raw"] * g[None, :]
        return f

    def relgate_fn(a, mode):
        """Mean-preserving corrections: no global boost toward old *or* new classes."""
        def f(it, t):
            r = it["sq_disp"] / np.clip(it["traces"], 1e-12, None)
            if mode == "demean":
                ref = r.mean()
            elif mode == "curtask":
                off = it["offset"]
                cur = np.zeros_like(r, dtype=bool)
                cur[off[t]:off[t + 1]] = True
                ref = r[cur].mean() if cur.any() else r.mean()
            elif mode == "median":
                ref = np.median(r)
            else:
                ref = 0.0
            g = np.clip(1.0 - a * (r - ref), 0.5, 2.0)
            return it["d2_raw"] * g[None, :]
        return f

    variants = {
        "raw (H6 late readout)": lambda it, t: it["d2_raw"],
        "rel demean a0.09": relgate_fn(0.09, "demean"),
        "rel demean a0.18": relgate_fn(0.18, "demean"),
        "rel curtask a0.09": relgate_fn(0.09, "curtask"),
        "rel curtask a0.18": relgate_fn(0.18, "curtask"),
        "rel median a0.09": relgate_fn(0.09, "median"),
        "one-sided curtask 0.09": onesided_fn(0.09, "curtask"),
        "one-sided curtask 0.20": onesided_fn(0.20, "curtask"),
        "one-sided demean 0.09": onesided_fn(0.09, "demean"),
        "one-sided demean 0.20": onesided_fn(0.20, "demean"),
        "official flavour": lambda it, t: it["d2_off"],
        "raw+gate0.05": gate_fn(0.05),
        "raw+gate0.09": gate_fn(0.09),
        "raw+gate0.15": gate_fn(0.15),
        "raw+gate0.30": gate_fn(0.30),
        # the structure that keeps H6's own switch, with the gate wired in (C4 family)
        "hybrid sw10 gate0.09": hybrid_fn(0.09, 10),
        "hybrid sw10 gate0.15": hybrid_fn(0.15, 10),
        "hybrid sw10 gate0.30": hybrid_fn(0.30, 10),
        "hybrid sw10 gate0.60": hybrid_fn(0.60, 10),
        "hybrid sw5  gate0.15": hybrid_fn(0.15, 5),
        # C6: the structure H6 actually uses, with the MEAN-PRESERVING gate
        "hybrid sw10 rel0.09": (lambda a, sw: (lambda it, t: relgate_fn(a, "demean")(it, t)
                                                if t >= sw else it["d2_off"]))(0.09, 10),
        "hybrid sw10 rel0.18": (lambda a, sw: (lambda it, t: relgate_fn(a, "demean")(it, t)
                                                if t >= sw else it["d2_off"]))(0.18, 10),
        "mean(d2_raw,d2_off)": lambda it, t: 0.5 * (it["d2_raw"] + it["d2_off"]),
    }

    counts = None
    for t in items:
        if items[t]["class_counts"] is not None and len(items[t]["class_counts"]) == t + 1:
            counts = [int(x) for x in items[t]["class_counts"]]
    if counts is None:
        per = 100 // T
        counts = [per] * T

    rows = []
    for name, fn in variants.items():
        A = build_matrix(items, T, fn)
        r = OM.evaluate(A, counts)
        mA = r["A_last"] - args.base_A
        mI = r["A_inc"] - args.base_I
        mF = args.base_F - r["F_last"]
        rows.append((min(mA, mI, mF), name, r, (mA, mI, mF)))
    rows.sort(reverse=True)

    print(f"{'variant':26s} {'A_last':>7s} {'A_inc':>7s} {'F_last':>7s} | "
          f"{'mA':>6s} {'mI':>6s} {'mF':>6s} | {'worst':>6s}")
    for worst, name, r, (mA, mI, mF) in rows:
        flag = "  <== all three" if worst > 0 else ""
        print(f"{name:26s} {r['A_last']:7.2f} {r['A_inc']:7.2f} {r['F_last']:7.2f} | "
              f"{mA:+6.2f} {mI:+6.2f} {mF:+6.2f} | {worst:+6.2f}{flag}")
    print(f"\n[{rows[0][1]}] has the largest worst-case margin: {rows[0][0]:+.2f} pp")

    if args.json:
        out = [{"variant": n, "worst_margin": w, **{k: r[k] for k in ("A_last", "A_inc", "F_last")}}
               for w, n, r, _ in rows]
        pathlib.Path(args.json).write_text(json.dumps(out, indent=1))
        print(f"[json] {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

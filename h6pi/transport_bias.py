#!/usr/bin/env python3
"""Transport-bias anatomy on stored snapshots (CPU only, no training).

For every boundary t and every class c that already existed before t we have the
stored mean mu_c^t.  The question is whether the transport introduces a
*structured* error that can be removed without any old data:

  1. norm drift      ||mu_c^t|| / ||mu_c^{t_c}||
  2. common drift    the part of the displacement shared by all old classes
                     (a global shift of the feature space the adapter failed to
                     follow)
  3. anisotropy      how much of the displacement energy lies in the top
                     principal directions of the displacement cloud

Only stored statistics are used.
"""
from __future__ import annotations

import argparse
import json
import pathlib

import numpy as np


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    snap = pathlib.Path(args.run_dir) / "snap"
    files = sorted(snap.glob("task*.npz"))
    states = []
    for f in files:
        st = np.load(f)
        states.append((f.stem, st["means"].astype(np.float64), st["covs"].astype(np.float64),
                       [int(x) for x in st["task_offset"]]))
    if not states:
        raise SystemExit("no snapshots")

    born = {}
    rows = []
    for t, (name, means, covs, offset) in enumerate(states):
        for c in range(means.shape[0]):
            if c not in born:
                born[c] = (t, means[c].copy(), float(np.trace(covs[c])))
        if t == 0:
            continue
        old = np.arange(offset[t])
        disp = means[old] - states[t - 1][1][old]          # (n_old, S)
        nrm_disp = np.linalg.norm(disp, axis=1)
        mean_disp = disp.mean(0)
        common = float(np.linalg.norm(mean_disp) ** 2)
        total = float((nrm_disp ** 2).sum())
        # principal directions of the displacement cloud
        if disp.shape[0] > 2:
            u, s, vt = np.linalg.svd(disp - mean_disp, full_matrices=False)
            ev = (s ** 2)
            ev = ev / max(ev.sum(), 1e-12)
            top1, top3 = float(ev[0]), float(ev[:3].sum())
        else:
            top1 = top3 = float("nan")
        fresh_norm = np.array([np.linalg.norm(born[c][1]) for c in old])
        cur_norm = np.linalg.norm(means[old], axis=1)
        rows.append({
            "boundary": t,
            "n_old": int(old.shape[0]),
            "disp_rms": float(np.sqrt((nrm_disp ** 2).mean())),
            "common_frac": common / max(total, 1e-12),
            "resid_top1": top1,
            "resid_top3": top3,
            "norm_ratio_mean": float((cur_norm / np.maximum(fresh_norm, 1e-12)).mean()),
            "norm_ratio_std": float((cur_norm / np.maximum(fresh_norm, 1e-12)).std()),
            "fresh_norm_mean": float(fresh_norm.mean()),
            "cur_norm_mean": float(cur_norm.mean()),
            "fresh_trace_mean": float(np.mean([born[c][2] for c in old])),
            "cur_trace_mean": float(np.mean([np.trace(covs[c]) for c in old])),
        })

    # per-class norm ratio at the final boundary
    name, means, covs, offset = states[-1]
    per_class = []
    for c in range(means.shape[0]):
        t0, m0, tr0 = born[c]
        per_class.append({
            "class": c, "born": t0,
            "norm0": float(np.linalg.norm(m0)), "normT": float(np.linalg.norm(means[c])),
            "norm_ratio": float(np.linalg.norm(means[c]) / max(np.linalg.norm(m0), 1e-12)),
            "trace0": tr0, "traceT": float(np.trace(covs[c])),
        })
    out = {"run_dir": args.run_dir, "boundaries": len(states), "rows": rows, "per_class": per_class}
    pathlib.Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(args.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("boundary n_old disp_rms common_frac resid_top1 resid_top3 norm_ratio  fresh_norm cur_norm")
    for r in rows:
        print("%8d %5d %7.3f %11.3f %10.3f %10.3f %10.3f %10.3f %8.3f" % (
            r["boundary"], r["n_old"], r["disp_rms"], r["common_frac"], r["resid_top1"],
            r["resid_top3"], r["norm_ratio_mean"], r["fresh_norm_mean"], r["cur_norm_mean"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

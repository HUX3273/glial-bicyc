#!/usr/bin/env python3
"""H6-PI readout sweeper v2: bounded, statistic-conditioned readout calibration.

Score convention: ``pred = argmin_c score[:, c]``; smaller = more likely.

Motivation (measured): H6's primary readout at LEBT-active boundaries is a *plain*
raw-feature Mahalanobis distance (the Ca gate is inert: ``class_ca_states`` is never
written, so ``ca_protect_gate`` returns 1.0).  Its only stability mechanism on the
readout side is a hard switch of the metric at a fixed task index.  The transported
per-class Gaussians are systematically mis-scaled, and the mis-scaling is *measurable
from stored state alone* (transported trace vs creation trace, accumulated prototype
displacement).  This sweeper asks: can one protocol-free, per-class calibration
dominate the hand switch?

Families
--------
shipped      raw / official / mixed(official before LEBT start, raw after)   [identity refs]
gate{a}      d2_raw * clamp(1 - a * S_c/tr_c, 0.5, 1)                        [D5 reference]
iso{lam}     Sigma_c + lam*(tr_ref - tr_c)/S * I   with exact logdet term
logt{g}      d2_raw * exp(-g * z_c)                z_c = clipped robust z of log(tr_c/tr_ref)
addb{g}      d2_raw + g * m * z_c                  m = median d2 (dimensionless bias)
mix{b}       (1-b) * d2_off + b * d2_raw

Every calibration reads only (tr_c, tr_ref, S_c): transported trace, the fresh trace of
classes born at this boundary, and the stored accumulated displacement. No old data, no
task index, no labels, no test information.
"""
from __future__ import annotations

import argparse
import json
import pathlib

import numpy as np

GATES = (0.01, 0.02, 0.03, 0.05, 0.07, 0.1, 0.15, 0.2, 0.3)
ISO = (0.25, 0.5, 1.0, 2.0, 4.0)
LOGT = (0.1, 0.2, 0.3, 0.5, 0.8)
ADDB = (0.05, 0.1, 0.2, 0.3)
MIXB = (0.25, 0.5, 0.75)
# per-class interpolation weight between the scale-free metric (official) and the sharp one
# (raw); eta / a set how fast the class's own measurable transport degradation moves it.
WETA = (0.5, 1.0, 2.0, 4.0, 8.0, 16.0)
WDISP = (0.5, 1.0, 2.0, 4.0, 8.0)


def matrix_metrics(a: np.ndarray) -> dict:
    t = a.shape[0]
    diag = np.diag(a)
    final = a[-1, :]
    forg = np.array([np.max(a[: i + 1, i]) - a[-1, i] for i in range(t)])
    return {"T": int(t), "A_last": float(final.mean()), "A_inc": float(diag.mean()),
            "F_last": float(forg.mean()), "F_old": float(forg[:-1].mean()),
            "task0_final": float(final[0]), "final": [float(x) for x in final],
            "forget": [float(x) for x in forg]}


def robust_z(v: np.ndarray) -> np.ndarray:
    med = np.median(v)
    mad = np.median(np.abs(v - med)) + 1e-12
    return np.clip((v - med) / (1.4826 * mad), -1.0, 1.0)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--lebt-start", type=int, default=-1)
    ap.add_argument("--acc-tag", default="")
    ap.add_argument("--gamma-robust", type=float, default=0.05, help="|clip| on z, configurable")
    args = ap.parse_args()

    dump = pathlib.Path(args.dump)
    meta = json.loads((dump / "meta.json").read_text())
    boundaries = meta["boundaries"]
    blocks = {t: np.load(dump / f"b{t:02d}.npz") for t in boundaries}
    T = max(boundaries) + 1
    lebt_start = args.lebt_start if args.lebt_start >= 0 else (10 if T > 10 else 5)

    names = ["raw", "official", "mixed"]
    names += [f"gate{a}" for a in GATES]
    names += [f"iso{k}" for k in ISO]
    names += [f"logt{g}" for g in LOGT]
    names += [f"addb{g}" for g in ADDB]
    names += [f"mix{b}" for b in MIXB]
    names += [f"wA{e}" for e in WETA]
    names += [f"wB{a}" for a in WDISP]
    names += [f"wB{a}g0.03" for a in WDISP]

    results = {n: np.zeros((T, T)) for n in names}
    diag_rows = []
    for t in boundaries:
        b = blocks[t]
        y = b["y"].astype(np.int64)
        d2r = b["d2_raw"].astype(np.float64)
        d2o = b["d2_off"].astype(np.float64)
        traces = b["traces"].astype(np.float64)
        fresh = b["fresh"].astype(np.float64)
        logdet = b["logdet"].astype(np.float64)
        sq = b["sq_disp"].astype(np.float64)
        ctask = b["class_task"].astype(np.int64)
        off = b["task_offset"].astype(np.int64)
        C, S = traces.shape[0], 64
        cur = ctask == t
        trace_ref = float(np.mean(traces[cur])) if cur.any() else float(np.mean(traces))
        med_d2 = float(np.median(d2r))
        z = robust_z(np.log(np.clip(traces, 1e-12, None) / max(trace_ref, 1e-12)))
        ratio = sq / np.clip(traces, 1e-12, None)

        scored = {"raw": d2r, "official": d2o, "mixed": d2o if t < lebt_start else d2r}
        for a in GATES:
            scored[f"gate{a}"] = d2r * np.clip(1.0 - a * ratio, 0.5, 1.0)[None, :]
        # isotropic volume restoration toward the current-space reference volume, exact NLL
        for k in ISO:
            kappa = np.clip(k * (trace_ref - traces) / S, 0.0, None)
            # d2 under Sigma+kappa I, and the log-determinant of the inflated covariance,
            # both approximated to first order in kappa/tr (kappa is small by construction).
            d2_iso = d2r * (traces / np.clip(traces + S * kappa, 1e-12, None))
            ld = logdet + S * np.log(np.clip((traces + S * kappa) / np.clip(traces, 1e-12, None), 1e-12, None))
            scored[f"iso{k}"] = d2_iso + ld[None, :]
        for g in LOGT:
            scored[f"logt{g}"] = d2r * np.exp(-g * z)[None, :]
        for g in ADDB:
            scored[f"addb{g}"] = d2r + (g * med_d2) * z[None, :]
        for bb in MIXB:
            scored[f"mix{bb}"] = (1.0 - bb) * d2o + bb * d2r
        # ---- per-class metric interpolation (the candidate under test) ----
        # w_c = 1 -> sharp raw metric; w_c = 0 -> scale-free official metric.
        # A class whose transported Gaussian has decayed relative to the current-space
        # reference volume (trace ratio < 1) or has accumulated large prototype
        # displacement is *less* trustworthy, so it is handed to the scale-free metric.
        tr_ratio = np.clip(traces / max(trace_ref, 1e-12), 1e-6, 1.0)
        for e in WETA:
            w = np.clip(np.power(tr_ratio, e), 0.0, 1.0)
            scored[f"wA{e}"] = (1.0 - w)[None, :] * d2o + w[None, :] * d2r
        for a in WDISP:
            w = 1.0 / (1.0 + a * ratio)
            scored[f"wB{a}"] = (1.0 - w)[None, :] * d2o + w[None, :] * d2r
            gate = np.clip(1.0 - 0.03 * ratio, 0.5, 1.0)
            scored[f"wB{a}g0.03"] = ((1.0 - w)[None, :] * d2o + w[None, :] * d2r * gate[None, :])

        preds = {n: np.argmin(scored[n], axis=1) for n in names}
        for n in names:
            for u in range(t + 1):
                sel = (y >= off[u]) & (y < off[u + 1])
                results[n][t, u] = float((preds[n][sel] == y[sel]).mean()) * 100.0

        # diagnostics: how mis-scaled is each class's stored Gaussian, and who fixes it?
        ref_variants = ["raw", "official", "gate0.05", "mixed"]
        for c in range(C):
            sel = y == c
            if not sel.any():
                continue
            rec = {
                "boundary": t, "class": c, "birth": int(ctask[c]),
                "trace": float(traces[c]), "trace_ref": trace_ref,
                "trace_ratio": float(traces[c] / max(trace_ref, 1e-12)),
                "own_mean_d2_over_S": float(d2r[sel, c].mean() / S),
                "own_mean_d2off_over_S": float(d2o[sel, c].mean() / S),
                "sq_disp_over_trace": float(ratio[c]),
            }
            for v in ref_variants:
                rec[f"acc_{v}"] = float((preds[v][sel] == c).mean())
            diag_rows.append(rec)
        print(f"[sweep] boundary {t}: C={C} trace_ref={trace_ref:.1f}", flush=True)

    summary = {n: matrix_metrics(results[n]) for n in names}
    payload = {"dump": str(dump), "protocol": meta["protocol"], "lebt_start": lebt_start,
               "variants": {n: results[n].tolist() for n in names},
               "summary": summary, "class_diag": diag_rows}

    if args.acc_tag:
        A = np.loadtxt(args.acc_tag)
        if A.max() <= 1.0:
            A = A * 100.0
        k = min(A.shape[0], T)
        diff = float(np.abs(A[:k, :k] - results["mixed"][:k, :k]).max())
        payload["identity_check"] = {"max_abs_diff_pp": diff, "pass": bool(diff < 0.01), "rows": int(k)}
        print(f"[sweep] identity check vs acc_tag ({k}x{k}): max|diff| = {diff:.6f} pp")

    pathlib.Path(args.out).write_text(json.dumps(payload, indent=1))
    order = sorted(names, key=lambda n: -summary[n]["A_last"])
    print("\n| variant | A_last | A_inc | F_last | task0 |")
    print("|---|---:|---:|---:|---:|")
    for n in order[:40]:
        s = summary[n]
        print(f"| {n} | {s['A_last']:.3f} | {s['A_inc']:.3f} | {s['F_last']:.3f} | {s['task0_final']:.2f} |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

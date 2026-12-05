#!/usr/bin/env python3
"""Analyze clean Stage A-2 offline R_old and candidate online states."""
from __future__ import annotations

import argparse
import json
import pathlib
from collections import defaultdict

import numpy as np


def rank(x):
    order = np.argsort(np.argsort(x))
    return order.astype(float)


def corr(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    if len(x) < 3 or np.std(x) < 1e-12 or np.std(y) < 1e-12:
        return {"r": None, "rho": None, "n": int(len(x))}
    return {
        "r": float(np.corrcoef(x, y)[0, 1]),
        "rho": float(np.corrcoef(rank(x), rank(y))[0, 1]),
        "n": int(len(x)),
    }


def boot_ci(x, y, n_boot=2000, seed=0):
    rng = np.random.RandomState(seed)
    vals = []
    n = len(x)
    for _ in range(n_boot):
        idx = rng.randint(0, n, n)
        xx, yy = np.asarray(x)[idx], np.asarray(y)[idx]
        if np.std(xx) < 1e-12 or np.std(yy) < 1e-12:
            continue
        vals.append(np.corrcoef(xx, yy)[0, 1])
    if not vals:
        return [None, None]
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def load_matrix(d, metric, k):
    out = {}
    key = str(k)
    for j, di in d["delta"][metric].items():
        for i, dk in di.items():
            if key in dk:
                out[(int(j), int(i))] = float(dk[key])
    return out


def apg_task_stats(path, early_epochs=5):
    per = defaultdict(lambda: defaultdict(list))
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("event") != "batch":
                continue
            j = int(r["task"]); e = int(r["epoch"])
            if j == 0:
                continue
            pg = r.get("param_groups", {}).get("backbone", {})
            p = r.get("P", {}); q = r.get("q", {})
            vals = {
                "grad_preclip": pg.get("grad_norm_preclip"),
                "update_norm": pg.get("update_norm"),
                "P_fro": p.get("P_fro_norm"),
                "P_min_eig": p.get("P_min_eig"),
                "q_mean": q.get("q_mean"),
            }
            for name, v in vals.items():
                if v is None:
                    continue
                per[j][name].append(float(v))
                if e < early_epochs:
                    per[j]["early_" + name].append(float(v))
    out = {}
    for j, dd in per.items():
        out[j] = {k: float(np.mean(v)) for k, v in dd.items() if v}
    return out


def prototype_features(ckpt_dir, num_tasks, normalize=True):
    """h_i features at task j start from checkpoint task{j}_epoch000.pt."""
    out = {}
    for j in range(1, num_tasks):
        path = pathlib.Path(ckpt_dir) / f"task{j:02d}_epoch000.pt"
        if not path.exists():
            continue
        import torch
        ckpt = torch.load(path, map_location="cpu")
        means = ckpt["means"].float()
        covs = ckpt.get("covs")
        if means.numel() == 0:
            continue
        if normalize:
            means = torch.nn.functional.normalize(means, p=2, dim=-1)
        m = means.numpy()
        off = ckpt["task_offset"]
        for i in range(j):
            lo, hi = int(off[i]), int(off[i + 1])
            mi = m[lo:hi]
            if len(mi) < 2:
                continue
            intra = []
            for a in range(len(mi)):
                for b in range(a + 1, len(mi)):
                    intra.append(float(np.linalg.norm(mi[a] - mi[b])))
            other = np.concatenate([m[:lo], m[hi:]], axis=0) if (lo > 0 or hi < len(m)) else mi
            cross = np.linalg.norm(mi[:, None, :] - other[None, :, :], axis=-1)
            out[(j, i)] = {
                "mean_norm": float(np.linalg.norm(mi, axis=1).mean()),
                "within_spread": float(np.mean(intra)) if intra else 0.0,
                "nearest_other": float(cross.min()) if cross.size else 0.0,
                "cov_trace": (float(np.trace(covs[lo:hi], axis1=1, axis2=2).mean())
                              if covs is not None and covs.numel() else 0.0),
            }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--readout", required=True)
    ap.add_argument("--apg", required=True)
    ap.add_argument("--ckpt-dir", required=True)
    ap.add_argument("--final-epoch", type=int, default=200)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    d = json.loads(pathlib.Path(args.readout).read_text())
    num_tasks = 10
    final = load_matrix(d, "margin_global", args.final_epoch)
    early = {k: load_matrix(d, "margin_global", k) for k in (1, 2, 5, 10, 20)}
    if not final:
        raise SystemExit("no final-epoch records")

    keys = sorted(final)
    D = np.array([final[k] for k in keys])
    result = {"n_pairs": len(keys), "final_epoch": args.final_epoch,
              "final_mean": float(D.mean()), "final_negative_fraction": float((D < 0).mean()),
              "final_matrix": {f"{j},{i}": v for (j, i), v in sorted(final.items())}}

    # H1: does early damage predict final damage?
    h1 = {}
    for k, m in early.items():
        vals = [m[k] for k in keys if k in m]
        kk = [k for k in keys if k in m]
        if len(vals) >= 3:
            c = corr(vals, [final[q] for q in kk])
            c["ci95"] = boot_ci(vals, [final[q] for q in kk])
            c["mean_early"] = float(np.mean(vals))
            h1[str(k)] = c
    result["H1_early_vs_final"] = h1

    # H2: signed structure
    by_new = {}
    for j in range(1, num_tasks):
        vals = [final[(j, i)] for i in range(j) if (j, i) in final]
        if vals:
            by_new[str(j)] = {
                "mean": float(np.mean(vals)), "sum": float(np.sum(vals)),
                "n_neg": int(sum(v < 0 for v in vals)), "n": len(vals),
            }
    result["H2_by_new_task"] = by_new
    result["H2_positive_pairs"] = [
        {"new": j, "old": i, "D": v} for (j, i), v in sorted(final.items()) if v > 0
    ]

    # H3: candidate states
    stats = apg_task_stats(args.apg)
    proto = prototype_features(args.ckpt_dir, num_tasks,
                               normalize=bool(d.get("is_normalization", True)))
    # Some checkpoints do not store is_normalization; default True for this protocol.
    result["prototype_feature_n"] = len(proto)
    result["apg_task_n"] = len(stats)

    def add_corr(name, xs, ys):
        if len(xs) >= 3:
            c = corr(xs, ys); c["ci95"] = boot_ci(xs, ys)
            result.setdefault("H3_correlations", {})[name] = c

    # u_j alone (task-level) and h_i alone
    u_keys = ["early_grad_preclip", "early_update_norm", "early_P_fro",
              "grad_preclip", "update_norm", "P_fro"]
    for uk in u_keys:
        xs, ys = [], []
        for (j, i), v in final.items():
            if j in stats and uk in stats[j]:
                xs.append(stats[j][uk]); ys.append(v)
        add_corr("u_" + uk, xs, ys)
    h_keys = ["mean_norm", "within_spread", "nearest_other", "cov_trace"]
    for hk in h_keys:
        xs, ys = [], []
        for (j, i), v in final.items():
            if (j, i) in proto:
                xs.append(proto[(j, i)][hk]); ys.append(v)
        add_corr("h_" + hk, xs, ys)

    # Offline early feature drift (candidate functional readout, uses old images).
    for metric in ("feature_drift_rel", "feature_drift_cos"):
        for k in (1, 2, 5):
            m = load_matrix(d, metric, k)
            xs, ys = [], []
            for key, v in final.items():
                if key in m:
                    xs.append(m[key]); ys.append(v)
            add_corr(f"{metric}_k{k}", xs, ys)

    # Combined standardized linear model, leave-one-new-task-out CV.
    rows, y = [], []
    feat_names = []
    for (j, i), v in sorted(final.items()):
        if (j, i) not in proto or j not in stats:
            continue
        f = [proto[(j, i)][k] for k in h_keys]
        f += [stats[j].get(k, 0.0) for k in ("early_grad_preclip", "early_update_norm", "early_P_fro")]
        rows.append(f); y.append(v)
    if len(rows) >= 8:
        X = np.asarray(rows, float); y = np.asarray(y, float)
        X = (X - X.mean(0)) / (X.std(0) + 1e-12)
        model_keys = [k for k in sorted(final) if (k in proto and k[0] in stats)]
        Xraw = np.asarray(rows, float)
        pred = np.zeros(len(y))
        for j in range(1, num_tasks):
            test = np.array([k[0] == j for k in model_keys])
            if test.sum() == 0 or (~test).sum() < 5:
                pred[test] = np.nan
                continue
            Xtr, ytr = Xraw[~test], y[~test]
            mu, sd = Xtr.mean(0), Xtr.std(0) + 1e-12
            Xtr = (Xtr - mu) / sd
            Xte = (Xraw[test] - mu) / sd
            beta, *_ = np.linalg.lstsq(np.c_[np.ones(len(Xtr)), Xtr], ytr, rcond=None)
            pred[test] = np.c_[np.ones(test.sum()), Xte] @ beta
        ok = np.isfinite(pred)
        result["H3_combined_lono"] = {
            "n": int(ok.sum()),
            "r": float(np.corrcoef(pred[ok], y[ok])[0, 1]) if ok.sum() >= 3 else None,
            "sign_acc": float(np.mean(np.sign(pred[ok]) == np.sign(y[ok]))) if ok.sum() else None,
            "mae": float(np.mean(np.abs(pred[ok] - y[ok]))) if ok.sum() else None,
        }

    pathlib.Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(args.out).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

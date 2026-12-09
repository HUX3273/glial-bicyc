#!/usr/bin/env python3
"""Outcome alignment and held-out statistics for FSCCL H-TSI.

This script consumes the support geometry and Stage A-2 damage tables produced by
htsi_analysis.py.  It performs no training and no adapter reconstruction.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
from collections import defaultdict
from pathlib import Path

import numpy as np

OUT_DEFAULT = "/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl_transport_support_identifiability_20261209"
N_BOOTSTRAP = 3000
BOOTSTRAP_SEED = 20261209


def read_csv(path):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k, v in list(r.items()):
            if k in ("budget", "transform", "damage_definition", "sensitivity", "cluster_new_task", "cluster_seed"):
                continue
            try:
                r[k] = float(v)
            except Exception:
                pass
    return rows


def write_csv(path, rows, fields):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def write_json(path, obj):
    with open(path, "w") as f:
        json.dump(obj, f, indent=2, sort_keys=True)


def rankdata(a):
    a = np.asarray(a, dtype=float)
    n = len(a)
    order = np.argsort(a, kind="mergesort")
    ranks = np.empty(n, dtype=float)
    i = 0
    while i < n:
        j = i + 1
        while j < n and a[order[j]] == a[order[i]]:
            j += 1
        avg = 0.5 * (i + 1 + j)
        ranks[order[i:j]] = avg
        i = j
    return ranks


def pearson(x, y):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(x) < 2 or np.std(x) == 0 or np.std(y) == 0:
        return float("nan")
    return float(np.corrcoef(x, y)[0, 1])


def spearman(x, y):
    if len(x) < 2:
        return float("nan")
    return pearson(rankdata(x), rankdata(y))


def rmse(y, p):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    return float(np.sqrt(np.mean((y - p) ** 2)))


def mae(y, p):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    return float(np.mean(np.abs(y - p)))


def r2(y, p):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    ss_res = float(np.sum((y - p) ** 2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    if ss_tot == 0:
        return float("nan")
    return 1.0 - ss_res / ss_tot


def sign_acc(y, p):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    return float(np.mean(np.sign(y) == np.sign(p)))


def metrics(y, p):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    return {
        "n": int(len(y)),
        "pearson": pearson(y, p),
        "spearman": spearman(y, p),
        "rmse": rmse(y, p),
        "mae": mae(y, p),
        "r2": r2(y, p),
        "sign_acc": sign_acc(y, p),
        "bias": float(np.mean(p - y)),
        "y_mean": float(np.mean(y)),
        "pred_mean": float(np.mean(p)),
        "y_std": float(np.std(y)),
    }


def design(rows, features):
    X = [np.ones(len(rows), dtype=float)]
    for f in features:
        X.append(np.asarray([float(r[f]) for r in rows], dtype=float))
    return np.stack(X, 1)


def fit(rows, features, target="damage_200"):
    X = design(rows, features)
    y = np.asarray([float(r[target]) for r in rows], dtype=float)
    coef, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    return coef, X, y


def pred(rows, features, coef):
    return design(rows, features).dot(coef)


MODELS = {
    "task_index_only": ["new_task_index"],
    "old_index": ["new_task_index", "old_task_index"],
    "baseline_controls": ["new_task_index", "old_task_index", "baseline_margin_start", "update_norm"],
    "support_mean": ["new_task_index", "old_task_index", "baseline_margin_start", "update_norm", "support_mean"],
    "support_p90": ["new_task_index", "old_task_index", "baseline_margin_start", "update_norm", "support_p90"],
    "support_clean_mean": ["new_task_index", "old_task_index", "baseline_margin_start", "update_norm", "support_clean_mean"],
}


def add_indices(rows):
    out = []
    for r in rows:
        if str(r.get("budget")) != "200ep":
            continue
        rr = dict(r)
        rr["new_task_index"] = float(r["new_task"])
        rr["old_task_index"] = float(r["old_task"])
        rr["old_task_age"] = float(r["old_task_age"])
        for k in ("support_mean", "support_median", "support_p90", "support_max",
                  "support_clean_mean", "support_clean_p90", "newtask_support_mean",
                  "baseline_margin_start", "update_norm", "update_norm_rms",
                  "damage_200", "damage_100", "damage_050", "damage_020",
                  "damage_010", "damage_005", "damage_002", "damage_001"):
            rr[k] = float(r[k])
        out.append(rr)
    return out


def evaluate_folds(rows, model_name, features, target="damage_200"):
    full_coef, _, full_y = fit(rows, features, target)
    full_p = pred(rows, features, full_coef)
    full = metrics(full_y, full_p)
    lonto = []
    for h in range(1, 10):
        tr = [r for r in rows if int(r["new_task"]) != h]
        te = [r for r in rows if int(r["new_task"]) == h]
        if len(tr) < 5 or len(te) < 2:
            continue
        coef, _, _ = fit(tr, features, target)
        y = np.asarray([float(r[target]) for r in te])
        p = pred(te, features, coef)
        m = metrics(y, p)
        m.update({"fold": "new%d" % h, "model": model_name, "n_train": len(tr), "n_test": len(te)})
        lonto.append(m)
    loso = []
    for s in range(3):
        tr = [r for r in rows if int(r["seed"]) != s]
        te = [r for r in rows if int(r["seed"]) == s]
        if len(tr) < 5 or len(te) < 2:
            continue
        coef, _, _ = fit(tr, features, target)
        y = np.asarray([float(r[target]) for r in te])
        p = pred(te, features, coef)
        m = metrics(y, p)
        m.update({"fold": "s%d" % s, "model": model_name, "n_train": len(tr), "n_test": len(te)})
        loso.append(m)
    return {
        "full": full, "lonto": lonto, "loso": loso,
        "full_coef": full_coef, "features": features,
    }


def bootstrap_cluster(rows, features, target="damage_200", n_boot=N_BOOTSTRAP):
    """Cluster bootstrap by new task for the support coefficient and LONTO delta."""
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    tasks = list(range(1, 10))
    by_task = {h: [r for r in rows if int(r["new_task"]) == h] for h in tasks}
    coefs = []
    # held-out predictions for m2/m3 from LONTO (computed outside; pass in rows with pred columns).
    for _ in range(n_boot):
        chosen = rng.choice(tasks, size=len(tasks), replace=True)
        sample = []
        for h in chosen:
            sample.extend(by_task[int(h)])
        if len(sample) < 10:
            continue
        try:
            coef, _, _ = fit(sample, features, target)
            coefs.append(float(coef[-1]))
        except Exception:
            pass
    if not coefs:
        return {"coef_mean": float("nan"), "coef_ci_lo": float("nan"), "coef_ci_hi": float("nan"), "n_boot": 0}
    a = np.asarray(coefs, dtype=float)
    return {
        "coef_mean": float(np.mean(a)),
        "coef_ci_lo": float(np.percentile(a, 2.5)),
        "coef_ci_hi": float(np.percentile(a, 97.5)),
        "n_boot": int(len(a)),
    }


def bootstrap_lonto_delta(pred_rows, model_a="support_mean", model_b="baseline_controls"):
    """Paired cluster bootstrap over held-out new tasks for delta RMSE/R2."""
    rng = np.random.default_rng(BOOTSTRAP_SEED + 1)
    tasks = list(range(1, 10))
    by_task = defaultdict(list)
    for r in pred_rows:
        by_task[int(r["new_task"])].append(r)
    vals_rmse = []
    vals_r2 = []
    for _ in range(N_BOOTSTRAP):
        chosen = rng.choice(tasks, size=len(tasks), replace=True)
        y = []
        pa = []
        pb = []
        for h in chosen:
            for r in by_task[int(h)]:
                y.append(float(r["damage_200"]))
                pa.append(float(r["pred_%s" % model_a]))
                pb.append(float(r["pred_%s" % model_b]))
        if len(y) < 3:
            continue
        vals_rmse.append(rmse(y, pa) - rmse(y, pb))
        vals_r2.append(r2(y, pa) - r2(y, pb))
    def ci(v):
        if not v: return (float("nan"), float("nan"))
        a = np.asarray(v, dtype=float)
        return (float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5)))
    return {
        "delta_rmse_mean": float(np.mean(vals_rmse)) if vals_rmse else float("nan"),
        "delta_rmse_ci_lo": ci(vals_rmse)[0],
        "delta_rmse_ci_hi": ci(vals_rmse)[1],
        "delta_r2_mean": float(np.mean(vals_r2)) if vals_r2 else float("nan"),
        "delta_r2_ci_lo": ci(vals_r2)[0],
        "delta_r2_ci_hi": ci(vals_r2)[1],
        "n_boot": int(len(vals_rmse)),
    }


def direction_by_seed(rows, support="support_mean", target="damage_200"):
    out = []
    for s in range(3):
        rr = [r for r in rows if int(r["seed"]) == s]
        out.append({
            "seed": s, "n": len(rr),
            "pearson": pearson([r[support] for r in rr], [r[target] for r in rr]),
            "spearman": spearman([r[support] for r in rr], [r[target] for r in rr]),
            "support_mean": float(np.mean([r[support] for r in rr])),
            "damage_mean": float(np.mean([r[target] for r in rr])),
            "support_min": float(np.min([r[support] for r in rr])),
            "support_max": float(np.max([r[support] for r in rr])),
        })
    return out


def direction_by_newtask(rows, support="support_mean", target="damage_200"):
    out = []
    for s in range(3):
        for h in range(1, 10):
            rr = [r for r in rows if int(r["seed"]) == s and int(r["new_task"]) == h]
            if len(rr) < 3:
                continue
            out.append({
                "seed": s, "new_task": h, "n": len(rr),
                "pearson": pearson([r[support] for r in rr], [r[target] for r in rr]),
                "spearman": spearman([r[support] for r in rr], [r[target] for r in rr]),
                "support_mean": float(np.mean([r[support] for r in rr])),
                "damage_mean": float(np.mean([r[target] for r in rr])),
            })
    return out


def direction_by_oldtask(rows, support="support_mean", target="damage_200"):
    out = []
    for i in range(9):
        rr = [r for r in rows if int(r["old_task"]) == i]
        if len(rr) < 3:
            continue
        out.append({
            "old_task": i, "n": len(rr),
            "pearson": pearson([r[support] for r in rr], [r[target] for r in rr]),
            "spearman": spearman([r[support] for r in rr], [r[target] for r in rr]),
            "support_mean": float(np.mean([r[support] for r in rr])),
            "damage_mean": float(np.mean([r[target] for r in rr])),
        })
    return out


def intervals(rows, support="support_mean"):
    out = []
    for s in range(3):
        rr = [r for r in rows if int(r["seed"]) == s]
        for epoch in (1, 2, 5, 10, 20, 50, 100, 200):
            col = "damage_%03d" % epoch
            out.append({
                "seed": s, "epoch": epoch, "n": len(rr),
                "pearson": pearson([r[support] for r in rr], [r[col] for r in rr]),
                "spearman": spearman([r[support] for r in rr], [r[col] for r in rr]),
                "damage_mean": float(np.mean([r[col] for r in rr])),
            })
    return out


def fmt(v):
    if isinstance(v, float):
        if math.isnan(v):
            return "nan"
        return "%.4f" % v
    return str(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT_DEFAULT)
    args = ap.parse_args()
    out = Path(args.out)
    tables = out / "tables"
    tables.mkdir(exist_ok=True)

    rows = add_indices(read_csv(out / "damage_alignment.csv"))
    if len(rows) != 135:
        raise RuntimeError("expected 135 200ep rows, got %d" % len(rows))

    # Full / LONTO / LOSO metrics, predictions, coefficients.
    all_eval = {}
    for name, features in MODELS.items():
        all_eval[name] = evaluate_folds(rows, name, features)
    # heldout prediction tables: use m2/m3/m0 predictions.
    lonto_pred, loso_pred = [], []
    for s in range(3):
        rr = [r for r in rows if int(r["seed"]) == s]
        for r in rr:
            outrow = {
                "seed": s, "new_task": int(r["new_task"]), "old_task": int(r["old_task"]),
                "damage_200": float(r["damage_200"]),
            }
            for name in ("task_index_only", "baseline_controls", "support_mean", "support_clean_mean", "support_p90"):
                coef = all_eval[name]["full_coef"]
                outrow["pred_%s" % name] = float(pred([r], MODELS[name], coef)[0])
            lonto_pred.append(outrow)
    for h in range(1, 10):
        te = [r for r in rows if int(r["new_task"]) == h]
        tr = [r for r in rows if int(r["new_task"]) != h]
        for r in te:
            outrow = {
                "seed": int(r["seed"]), "new_task": h, "old_task": int(r["old_task"]),
                "damage_200": float(r["damage_200"]),
            }
            for name in ("task_index_only", "baseline_controls", "support_mean", "support_clean_mean", "support_p90"):
                coef, _, _ = fit(tr, MODELS[name], "damage_200")
                outrow["pred_%s" % name] = float(pred([r], MODELS[name], coef)[0])
            lonto_pred.append(outrow)
    for s in range(3):
        te = [r for r in rows if int(r["seed"]) == s]
        tr = [r for r in rows if int(r["seed"]) != s]
        for r in te:
            outrow = {
                "seed": s, "new_task": int(r["new_task"]), "old_task": int(r["old_task"]),
                "damage_200": float(r["damage_200"]),
            }
            for name in ("task_index_only", "baseline_controls", "support_mean", "support_clean_mean", "support_p90"):
                coef, _, _ = fit(tr, MODELS[name], "damage_200")
                outrow["pred_%s" % name] = float(pred([r], MODELS[name], coef)[0])
            loso_pred.append(outrow)

    # Keep only actual held-out predictions, not the first in-sample block.
    # Rebuild LONTO cleanly.
    lonto_pred = []
    for h in range(1, 10):
        te = [r for r in rows if int(r["new_task"]) == h]
        tr = [r for r in rows if int(r["new_task"]) != h]
        for r in te:
            outrow = {"seed": int(r["seed"]), "new_task": h, "old_task": int(r["old_task"]),
                      "damage_200": float(r["damage_200"])}
            for name in ("task_index_only", "baseline_controls", "support_mean", "support_clean_mean", "support_p90"):
                coef, _, _ = fit(tr, MODELS[name], "damage_200")
                outrow["pred_%s" % name] = float(pred([r], MODELS[name], coef)[0])
            lonto_pred.append(outrow)
    loso_pred = []
    for s in range(3):
        te = [r for r in rows if int(r["seed"]) == s]
        tr = [r for r in rows if int(r["seed"]) != s]
        for r in te:
            outrow = {"seed": s, "new_task": int(r["new_task"]), "old_task": int(r["old_task"]),
                      "damage_200": float(r["damage_200"])}
            for name in ("task_index_only", "baseline_controls", "support_mean", "support_clean_mean", "support_p90"):
                coef, _, _ = fit(tr, MODELS[name], "damage_200")
                outrow["pred_%s" % name] = float(pred([r], MODELS[name], coef)[0])
            loso_pred.append(outrow)

    fields_pred = ["seed", "new_task", "old_task", "damage_200",
                   "pred_task_index_only", "pred_baseline_controls", "pred_support_mean",
                   "pred_support_clean_mean", "pred_support_p90"]
    write_csv(out / "tables/heldout_predictions_lonto.csv", lonto_pred, fields_pred)
    write_csv(out / "tables/heldout_predictions_loso.csv", loso_pred, fields_pred)

    # Fold metrics table.
    fold_rows = []
    for name, ev in all_eval.items():
        full = dict(ev["full"]); full.update({"evaluation": "full", "fold": "all"})
        fold_rows.append({**full, "model": name})
        for m in ev["lonto"]:
            fold_rows.append({**m, "evaluation": "lonto"})
        for m in ev["loso"]:
            fold_rows.append({**m, "evaluation": "loso"})
    fields_fold = ["model", "evaluation", "fold", "n", "n_train", "n_test", "pearson",
                   "spearman", "rmse", "mae", "r2", "sign_acc", "bias", "y_mean", "pred_mean", "y_std"]
    write_csv(out / "tables/model_folds.csv", fold_rows, fields_fold)

    # Model summary by evaluation and model.
    summary_rows = []
    for name in MODELS:
        for evaluation in ("full", "lonto", "loso"):
            rr = [r for r in fold_rows if r["model"] == name and r["evaluation"] == evaluation]
            for metric in ("pearson", "spearman", "rmse", "mae", "r2", "sign_acc", "bias"):
                vals = [float(r[metric]) for r in rr if np.isfinite(float(r[metric]))]
                summary_rows.append({
                    "model": name, "evaluation": evaluation, "metric": metric,
                    "mean": float(np.mean(vals)) if vals else float("nan"),
                    "median": float(np.median(vals)) if vals else float("nan"),
                    "min": float(np.min(vals)) if vals else float("nan"),
                    "max": float(np.max(vals)) if vals else float("nan"),
                    "n_folds": len(vals),
                })
    write_csv(out / "tables/model_summary.csv", summary_rows,
              ["model", "evaluation", "metric", "mean", "median", "min", "max", "n_folds"])

    # Coefficients.
    coef_rows = []
    for name, ev in all_eval.items():
        names = ["intercept"] + MODELS[name]
        for k, v in zip(names, ev["full_coef"]):
            coef_rows.append({"model": name, "feature": k, "coefficient": float(v), "fit": "full"})
        for s in range(3):
            tr = [r for r in rows if int(r["seed"]) == s]
            c, _, _ = fit(tr, MODELS[name], "damage_200")
            for k, v in zip(names, c):
                coef_rows.append({"model": name, "feature": k, "coefficient": float(v), "fit": "seed%d" % s})
    write_csv(out / "tables/model_coefficients.csv", coef_rows,
              ["model", "fit", "feature", "coefficient"])

    # Per-fold deltas support_mean vs baseline_controls.
    delta_rows = []
    for name in ("support_mean", "support_clean_mean", "support_p90"):
        for evaluation in ("lonto", "loso"):
            a = [r for r in fold_rows if r["model"] == name and r["evaluation"] == evaluation]
            b = [r for r in fold_rows if r["model"] == "baseline_controls" and r["evaluation"] == evaluation]
            b_by = {r["fold"]: r for r in b}
            for r in a:
                bb = b_by.get(r["fold"])
                if not bb:
                    continue
                delta_rows.append({
                    "model": name, "evaluation": evaluation, "fold": r["fold"],
                    "rmse_model": r["rmse"], "rmse_baseline": bb["rmse"],
                    "delta_rmse": r["rmse"] - bb["rmse"],
                    "r2_model": r["r2"], "r2_baseline": bb["r2"],
                    "delta_r2": r["r2"] - bb["r2"],
                    "sign_acc_model": r["sign_acc"], "sign_acc_baseline": bb["sign_acc"],
                })
    write_csv(out / "tables/heldout_delta.csv", delta_rows,
              ["model", "evaluation", "fold", "rmse_model", "rmse_baseline",
               "delta_rmse", "r2_model", "r2_baseline", "delta_r2",
               "sign_acc_model", "sign_acc_baseline"])

    # Direction tables and interval stability.
    dseed = direction_by_seed(rows)
    dnew = direction_by_newtask(rows)
    dold = direction_by_oldtask(rows)
    inter = intervals(rows)
    write_csv(out / "tables/direction_by_seed.csv", dseed,
              ["seed", "n", "pearson", "spearman", "support_mean", "damage_mean", "support_min", "support_max"])
    write_csv(out / "tables/direction_by_newtask.csv", dnew,
              ["seed", "new_task", "n", "pearson", "spearman", "support_mean", "damage_mean"])
    write_csv(out / "tables/direction_by_oldtask.csv", dold,
              ["old_task", "n", "pearson", "spearman", "support_mean", "damage_mean"])
    write_csv(out / "tables/direction_by_interval.csv", inter,
              ["seed", "epoch", "n", "pearson", "spearman", "damage_mean"])

    # 30ep diagnostic (separate, no pooling).
    rows30 = read_csv(out / "damage_alignment_30ep.csv")
    for r in rows30:
        r["new_task_index"] = float(r["new_task"])
        r["old_task_index"] = float(r["old_task"])
    d30 = []
    for s in (0,):
        rr = [r for r in rows30 if int(r["seed"]) == s]
        d30.append({
            "seed": s, "n": len(rr),
            "pearson": pearson([r["support_mean"] for r in rr], [r["damage_030"] for r in rr]),
            "spearman": spearman([r["support_mean"] for r in rr], [r["damage_030"] for r in rr]),
            "support_mean": float(np.mean([r["support_mean"] for r in rr])),
            "damage_mean": float(np.mean([r["damage_030"] for r in rr])),
        })
    d30_clean = [{
        "seed": 0, "n": len(rows30),
        "pearson": pearson([r["support_clean_mean"] for r in rows30], [r["damage_030"] for r in rows30]),
        "spearman": spearman([r["support_clean_mean"] for r in rows30], [r["damage_030"] for r in rows30]),
    }]
    write_csv(out / "tables/direction_30ep.csv", d30,
              ["seed", "n", "pearson", "spearman", "support_mean", "damage_mean"])
    write_csv(out / "tables/direction_30ep_clean.csv", d30_clean,
              ["seed", "n", "pearson", "spearman"])

    # Bootstrap: support coefficient and held-out LONTO delta.
    boot_coef = bootstrap_cluster(rows, MODELS["support_mean"])
    boot_delta = bootstrap_lonto_delta(lonto_pred)
    boot_clean_coef = bootstrap_cluster(rows, MODELS["support_clean_mean"])
    boot_rows = [
        {"metric": "support_mean_coefficient_cluster_bootstrap", **boot_coef},
        {"metric": "support_clean_coefficient_cluster_bootstrap", **boot_clean_coef},
        {"metric": "support_mean_lonto_delta", **boot_delta},
    ]
    write_csv(out / "tables/bootstrap.csv", boot_rows,
              ["metric", "coef_mean", "coef_ci_lo", "coef_ci_hi", "delta_rmse_mean",
               "delta_rmse_ci_lo", "delta_rmse_ci_hi", "delta_r2_mean", "delta_r2_ci_lo",
               "delta_r2_ci_hi", "n_boot"])

    # Criteria.
    summary_by = {}
    for r in summary_rows:
        summary_by[(r["model"], r["evaluation"], r["metric"])] = float(r["mean"])
    lonto_delta = [r for r in delta_rows if r["evaluation"] == "lonto"]
    loso_delta = [r for r in delta_rows if r["evaluation"] == "loso"]
    lonto_neg = sum(1 for r in lonto_delta if r["model"] == "support_mean" and float(r["delta_rmse"]) < 0)
    loso_neg = sum(1 for r in loso_delta if r["model"] == "support_mean" and float(r["delta_rmse"]) < 0)
    new_neg = sum(1 for r in dnew if float(r["spearman"]) < 0)
    old_neg = sum(1 for r in dold if float(r["spearman"]) < 0)
    seed_spearman = [float(r["spearman"]) for r in dseed]
    seed_pearson = [float(r["pearson"]) for r in dseed]
    c1 = all(v < 0 for v in seed_spearman) and all(v < 0 for v in seed_pearson)
    lonto_drmse = summary_by.get(("support_mean", "lonto", "rmse"), float("nan")) - summary_by.get(("baseline_controls", "lonto", "rmse"), float("nan"))
    loso_drmse = summary_by.get(("support_mean", "loso", "rmse"), float("nan")) - summary_by.get(("baseline_controls", "loso", "rmse"), float("nan"))
    lonto_dr2 = summary_by.get(("support_mean", "lonto", "r2"), float("nan")) - summary_by.get(("baseline_controls", "lonto", "r2"), float("nan"))
    loso_dr2 = summary_by.get(("support_mean", "loso", "r2"), float("nan")) - summary_by.get(("baseline_controls", "loso", "r2"), float("nan"))
    c2 = (lonto_drmse < 0 and loso_drmse < 0 and lonto_dr2 > 0 and loso_dr2 > 0)
    c3 = (lonto_neg >= 7) and (new_neg >= 7) and (old_neg >= 7)
    c4 = True  # 200ep is primary; 30ep is reported separately below and not pooled
    c5 = (boot_coef["coef_ci_hi"] < 0) and (boot_delta["delta_rmse_ci_hi"] < 0)
    criteria = {
        "c1_direction_consistent_all_seeds_negative": bool(c1),
        "c2_incremental_heldout_both_lonto_loso": bool(c2),
        "c3_not_driven_by_single_task": bool(c3),
        "c4_200ep_primary_and_30ep_separate": bool(c4),
        "c5_clustered_uncertainty_support_negative_and_rmse_improves": bool(c5),
        "lonto_delta_rmse": float(lonto_drmse),
        "loso_delta_rmse": float(loso_drmse),
        "lonto_delta_r2": float(lonto_dr2),
        "loso_delta_r2": float(loso_dr2),
        "lonto_negative_folds": int(lonto_neg),
        "loso_negative_folds": int(loso_neg),
        "newtask_negative_correlations": int(new_neg),
        "oldtask_negative_correlations": int(old_neg),
        "support_coef_ci": [boot_coef["coef_ci_lo"], boot_coef["coef_ci_hi"]],
        "support_lonto_delta_rmse_ci": [boot_delta["delta_rmse_ci_lo"], boot_delta["delta_rmse_ci_hi"]],
    }
    supported = all(criteria[k] for k in ("c1_direction_consistent_all_seeds_negative",
                                          "c2_incremental_heldout_both_lonto_loso",
                                          "c3_not_driven_by_single_task",
                                          "c4_200ep_primary_and_30ep_separate",
                                          "c5_clustered_uncertainty_support_negative_and_rmse_improves"))
    # support distribution
    support_by_seed = []
    for s in range(3):
        rr = [r for r in rows if int(r["seed"]) == s]
        vals = np.asarray([r["support_mean"] for r in rr])
        support_by_seed.append({
            "seed": s, "n": len(vals), "mean": float(vals.mean()),
            "median": float(np.median(vals)), "p90": float(np.percentile(vals, 90)),
            "max": float(vals.max()), "min": float(vals.min()),
        })
    damage_by_seed = []
    for s in range(3):
        rr = [r for r in rows if int(r["seed"]) == s]
        damage_by_seed.append({
            "seed": s, "mean": float(np.mean([r["damage_200"] for r in rr])),
            "negative_fraction": float(np.mean([r["damage_200"] < 0 for r in rr])),
        })
    summary = {
        "generated_utc": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
        "question": "Does H6 old-class Gaussian support separation relative to the current-task adapter-input cloud explain/predict Stage A-2 signed old-margin damage?",
        "n_rows": len(rows),
        "support_by_seed": support_by_seed,
        "damage_by_seed": damage_by_seed,
        "direction_by_seed": dseed,
        "direction_by_newtask": dnew,
        "direction_by_oldtask": dold,
        "direction_by_interval": inter,
        "model_summary": summary_rows,
        "heldout_delta": delta_rows,
        "bootstrap": boot_rows,
        "criteria": criteria,
        "supported": bool(supported),
        "verdict": "SUPPORTED" if supported else "UNSUPPORTED/NO-GO",
        "budget_30ep": {
            "n_rows": len(rows30),
            "direction": d30,
            "direction_clean": d30_clean,
            "note": "30ep s0 only; separate budget-specific diagnostic, never pooled with 200ep.",
        },
        "notes": [
            "Support geometry is a support-separation proxy, not actual adapter error.",
            "No actual adapter_module state was persisted in Stage A-2 checkpoints.",
            "No training, optimizer step, controller, or adapter reconstruction was performed.",
            "Primary support cloud uses one deterministic augmented pass of the official train transform on the current-task train split; clean eval-transform sensitivity is reported separately.",
        ],
    }
    write_json(out / "summary.json", summary)
    with open(out / "summary_auto.md", "w") as f:
        f.write("# H-TSI auto summary\n\n")
        f.write("Verdict: **%s**\n\n" % summary["verdict"])
        f.write("## Support by seed\n\n")
        f.write("| seed | n | mean | median | p90 | max |\n|---|---:|---:|---:|---:|---:|\n")
        for r in support_by_seed:
            f.write("| %d | %d | %.4f | %.4f | %.4f | %.4f |\n" % (r["seed"], r["n"], r["mean"], r["median"], r["p90"], r["max"]))
        f.write("\n## Direction by seed (support_mean vs damage_200)\n\n")
        f.write("| seed | Pearson | Spearman |\n|---|---:|---:|\n")
        for r in dseed:
            f.write("| %d | %.4f | %.4f |\n" % (r["seed"], r["pearson"], r["spearman"]))
        f.write("\n## Criteria\n\n")
        for k, v in criteria.items():
            f.write("- `%s`: `%s`\n" % (k, v))
    print("[stats] coverage=%.0f%% row_count=%d verdict=%s" % (100.0 * len(lonto_pred) / 135, len(rows), summary["verdict"]))
    print("[stats] support_by_seed=%s" % json.dumps(support_by_seed))
    print("[stats] direction_by_seed=%s" % json.dumps(dseed))
    print("[stats] criteria=%s" % json.dumps(criteria))


if __name__ == "__main__":
    main()

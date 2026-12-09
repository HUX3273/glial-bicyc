#!/usr/bin/env python3
"""FSCCL-DSD Gate 0 aggregation and pre-registered held-out statistics.

Consumes DSD_ALL.csv / CONTROL_FEATURES.csv / OLD_MARGIN_TARGETS.csv only.
No model, checkpoint, image, or training access.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
from pathlib import Path

import numpy as np

OUT_DEFAULT = "/data/hxz/official_repro/BiCyc_official30_v1/fsccl_dsd_gate0_20261209"
N_BOOTSTRAP = 3000
BOOTSTRAP_SEED = 20261209


def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, fields):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def write_json(path, obj):
    with open(path, "w") as f:
        json.dump(obj, f, indent=2, sort_keys=True)


def fnum(v):
    try:
        x = float(v)
        return x
    except Exception:
        return float("nan")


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
        ranks[order[i:j]] = 0.5 * (i + 1 + j)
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
    return float(np.mean(np.abs(np.asarray(y, dtype=float) - np.asarray(p, dtype=float))))


def r2(y, p):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    ss_res = float(np.sum((y - p) ** 2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    return float("nan") if ss_tot == 0 else float(1.0 - ss_res / ss_tot)


def sign_acc(y, p):
    return float(np.mean(np.sign(y) == np.sign(p)))


def metrics(y, p):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    return {
        "n": int(len(y)), "pearson": pearson(y, p), "spearman": spearman(y, p),
        "rmse": rmse(y, p), "mae": mae(y, p), "r2": r2(y, p), "sign_acc": sign_acc(y, p),
        "bias": float(np.mean(p - y)), "y_mean": float(np.mean(y)),
        "pred_mean": float(np.mean(p)), "y_std": float(np.std(y)),
    }


MODELS = {
    "task_index_only": ["new_task_index"],
    "old_index": ["new_task_index", "old_task_index"],
    "controls": ["new_task_index", "old_task_index", "old_margin_start", "update_norm_10", "raw_feature_drift_10"],
    "dsd": ["new_task_index", "old_task_index", "old_margin_start", "update_norm_10", "raw_feature_drift_10", "dsd_10"],
    "dsd_no_raw": ["new_task_index", "old_task_index", "old_margin_start", "update_norm_10", "dsd_10"],
}


def design(rows, features):
    X = [np.ones(len(rows), dtype=float)]
    for f in features:
        X.append(np.asarray([float(r[f]) for r in rows], dtype=float))
    return np.stack(X, 1)


def fit(rows, features):
    X = design(rows, features)
    y = np.asarray([float(r["target_y"]) for r in rows], dtype=float)
    coef, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    return coef


def pred(rows, features, coef):
    return design(rows, features).dot(coef)


def add_indices(rows):
    out = []
    for r in rows:
        rr = dict(r)
        rr["new_task_index"] = float(r["new_task"])
        rr["old_task_index"] = float(r["old_task"])
        for k in ("old_margin_start", "update_norm_10", "raw_feature_drift_10",
                  "normalized_dsd", "target_y"):
            rr[k] = float(r[k])
        rr["dsd_10"] = float(r["normalized_dsd"]) if int(r["epoch"]) == 10 else float("nan")
        out.append(rr)
    # Only epoch 10 is the primary row; one row per seed/task/old-task cell.
    return [r for r in out if int(r["epoch"]) == 10]


def evaluate_folds(rows, name, features):
    full_coef = fit(rows, features)
    full_p = pred(rows, features, full_coef)
    full = metrics([r["target_y"] for r in rows], full_p)
    lonto = []
    for h in range(1, 10):
        tr = [r for r in rows if int(r["new_task"]) != h]
        te = [r for r in rows if int(r["new_task"]) == h]
        coef = fit(tr, features)
        y = np.asarray([float(r["target_y"]) for r in te])
        p = pred(te, features, coef)
        m = metrics(y, p)
        m.update({"fold": "new%d" % h, "model": name, "n_train": len(tr), "n_test": len(te)})
        lonto.append(m)
    loso = []
    for s in range(3):
        tr = [r for r in rows if int(r["seed"]) != s]
        te = [r for r in rows if int(r["seed"]) == s]
        coef = fit(tr, features)
        y = np.asarray([float(r["target_y"]) for r in te])
        p = pred(te, features, coef)
        m = metrics(y, p)
        m.update({"fold": "s%d" % s, "model": name, "n_train": len(tr), "n_test": len(te)})
        loso.append(m)
    return {"full": full, "lonto": lonto, "loso": loso, "coef": full_coef}


def heldout_predictions(rows, name, features, split):
    preds = []
    if split == "lonto":
        folds = [(h, [r for r in rows if int(r["new_task"]) != h], [r for r in rows if int(r["new_task"]) == h])
                 for h in range(1, 10)]
        for h, tr, te in folds:
            coef = fit(tr, features)
            for r in te:
                preds.append({"split": "lonto", "fold": "new%d" % h, "seed": int(r["seed"]),
                              "new_task": int(r["new_task"]), "old_task": int(r["old_task"]),
                              "target_y": float(r["target_y"]), "model": name,
                              "prediction": float(pred([r], features, coef)[0])})
    else:
        folds = [(s, [r for r in rows if int(r["seed"]) != s], [r for r in rows if int(r["seed"]) == s])
                 for s in range(3)]
        for s, tr, te in folds:
            coef = fit(tr, features)
            for r in te:
                preds.append({"split": "loso", "fold": "s%d" % s, "seed": int(r["seed"]),
                              "new_task": int(r["new_task"]), "old_task": int(r["old_task"]),
                              "target_y": float(r["target_y"]), "model": name,
                              "prediction": float(pred([r], features, coef)[0])})
    return preds


def delta_by_fold(pred_a, pred_b):
    """Pair two heldout prediction tables from the same split."""
    by_key = {(r["fold"], r["seed"], r["new_task"], r["old_task"]): r for r in pred_b}
    out = []
    for r in pred_a:
        k = (r["fold"], r["seed"], r["new_task"], r["old_task"])
        b = by_key.get(k)
        if not b:
            continue
        out.append({
            "split": r["split"], "fold": r["fold"], "seed": r["seed"],
            "new_task": r["new_task"], "old_task": r["old_task"],
            "target_y": r["target_y"], "pred_a": r["prediction"], "pred_b": b["prediction"],
            "delta": r["prediction"] - b["prediction"],
        })
    return out


def pooled_delta(pred_a, pred_b, seed=None):
    d = delta_by_fold(pred_a, pred_b)
    if seed is not None:
        d = [r for r in d if r["seed"] == seed]
    y = np.asarray([r["target_y"] for r in d], dtype=float)
    pa = np.asarray([r["pred_a"] for r in d], dtype=float)
    pb = np.asarray([r["pred_b"] for r in d], dtype=float)
    return {
        "n": len(d),
        "rmse_a": rmse(y, pa), "rmse_b": rmse(y, pb),
        "delta_rmse": rmse(y, pa) - rmse(y, pb),
        "r2_a": r2(y, pa), "r2_b": r2(y, pb),
        "delta_r2": r2(y, pa) - r2(y, pb),
        "mae_a": mae(y, pa), "mae_b": mae(y, pb),
    }


def bootstrap_coef(rows, features):
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    tasks = list(range(1, 10))
    by_task = {h: [r for r in rows if int(r["new_task"]) == h] for h in tasks}
    vals = []
    for _ in range(N_BOOTSTRAP):
        chosen = rng.choice(tasks, size=len(tasks), replace=True)
        sample = []
        for h in chosen:
            sample.extend(by_task[int(h)])
        if len(sample) < 10:
            continue
        try:
            coef = fit(sample, features)
            vals.append(float(coef[-1]))
        except Exception:
            pass
    a = np.asarray(vals, dtype=float)
    return {
        "coef_mean": float(np.mean(a)) if len(a) else float("nan"),
        "coef_ci_lo": float(np.percentile(a, 2.5)) if len(a) else float("nan"),
        "coef_ci_hi": float(np.percentile(a, 97.5)) if len(a) else float("nan"),
        "n_boot": int(len(a)),
    }


def bootstrap_lonto_delta(pred_a, pred_b):
    rng = np.random.default_rng(BOOTSTRAP_SEED + 1)
    d = delta_by_fold(pred_a, pred_b)
    tasks = list(range(1, 10))
    by_task = {h: [r for r in d if int(r["new_task"]) == h] for h in tasks}
    vals_rmse, vals_r2 = [], []
    for _ in range(N_BOOTSTRAP):
        chosen = rng.choice(tasks, size=len(tasks), replace=True)
        sample = []
        for h in chosen:
            sample.extend(by_task[int(h)])
        if len(sample) < 3:
            continue
        y = np.asarray([r["target_y"] for r in sample], dtype=float)
        pa = np.asarray([r["pred_a"] for r in sample], dtype=float)
        pb = np.asarray([r["pred_b"] for r in sample], dtype=float)
        vals_rmse.append(rmse(y, pa) - rmse(y, pb))
        vals_r2.append(r2(y, pa) - r2(y, pb))
    def ci(v):
        if not v:
            return (float("nan"), float("nan"))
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


def direction_by_seed(rows, value_col="dsd_10", target="target_y"):
    out = []
    for s in range(3):
        rr = [r for r in rows if int(r["seed"]) == s]
        if not rr:
            continue
        out.append({
            "seed": s, "n": len(rr),
            "pearson": pearson([r[value_col] for r in rr], [r[target] for r in rr]),
            "spearman": spearman([r[value_col] for r in rr], [r[target] for r in rr]),
            "dsd_mean": float(np.mean([r[value_col] for r in rr])),
            "damage_mean": float(np.mean([r[target] for r in rr])),
            "dsd_min": float(np.min([r[value_col] for r in rr])),
            "dsd_max": float(np.max([r[value_col] for r in rr])),
        })
    return out


def direction_by_newtask(rows, value_col="dsd_10", target="target_y"):
    out = []
    for s in range(3):
        for h in range(1, 10):
            rr = [r for r in rows if int(r["seed"]) == s and int(r["new_task"]) == h]
            if len(rr) < 3:
                continue
            out.append({
                "seed": s, "new_task": h, "n": len(rr),
                "pearson": pearson([r[value_col] for r in rr], [r[target] for r in rr]),
                "spearman": spearman([r[value_col] for r in rr], [r[target] for r in rr]),
                "dsd_mean": float(np.mean([r[value_col] for r in rr])),
                "damage_mean": float(np.mean([r[target] for r in rr])),
            })
    return out


def direction_by_oldtask(rows, value_col="dsd_10", target="target_y"):
    out = []
    for i in range(9):
        rr = [r for r in rows if int(r["old_task"]) == i]
        if len(rr) < 3:
            continue
        out.append({
            "old_task": i, "n": len(rr),
            "pearson": pearson([r[value_col] for r in rr], [r[target] for r in rr]),
            "spearman": spearman([r[value_col] for r in rr], [r[target] for r in rr]),
            "dsd_mean": float(np.mean([r[value_col] for r in rr])),
            "damage_mean": float(np.mean([r[target] for r in rr])),
        })
    return out


def drop_task_direction(rows, value_col="dsd_10", target="target_y"):
    out = []
    for h in range(1, 10):
        rr = [r for r in rows if int(r["new_task"]) != h]
        out.append({
            "drop_new_task": h, "n": len(rr),
            "pearson": pearson([r[value_col] for r in rr], [r[target] for r in rr]),
            "spearman": spearman([r[value_col] for r in rr], [r[target] for r in rr]),
        })
    return out


def fmt(v):
    if isinstance(v, float):
        if math.isnan(v):
            return "nan"
        return "%.6g" % v
    return str(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT_DEFAULT)
    args = ap.parse_args()
    out = Path(args.out)
    res = out / "results"
    res.mkdir(exist_ok=True)
    tables = out / "tables"
    tables.mkdir(exist_ok=True)

    all_rows = read_csv(res / "DSD_ALL.csv")
    ctrl_rows = read_csv(res / "CONTROL_FEATURES.csv")
    tgt_rows = read_csv(res / "OLD_MARGIN_TARGETS.csv")

    # Join primary epoch-10 rows to controls and target labels.
    target_by_cell = {(int(r["seed"]), int(r["new_task"]), int(r["old_task"])): r for r in tgt_rows}
    ctrl_by_cell = {(int(r["seed"]), int(r["new_task"]), int(r["old_task"])): r for r in ctrl_rows}
    rows = []
    for r in all_rows:
        key = (int(r["seed"]), int(r["new_task"]), int(r["old_task"]))
        if key not in target_by_cell or key not in ctrl_by_cell:
            raise RuntimeError("missing target/control for %s" % (key,))
        rr = dict(r)
        rr["new_task_index"] = float(r["new_task"])
        rr["old_task_index"] = float(r["old_task"])
        rr["old_margin_start"] = float(target_by_cell[key]["old_margin_000"])
        rr["target_y"] = float(target_by_cell[key]["target_y"])
        rr["update_norm_10"] = float(ctrl_by_cell[key]["update_norm_10"])
        rr["raw_feature_drift_10"] = float(ctrl_by_cell[key]["raw_feature_drift_10"])
        rr["normalized_dsd"] = float(r["normalized_dsd"])
        rr["dsd_10"] = float(r["normalized_dsd"]) if int(r["epoch"]) == 10 else float("nan")
        rr["epoch"] = int(r["epoch"])
        rows.append(rr)

    if len(rows) != 405:
        raise RuntimeError("expected 405 DSD rows (135 cells x 3 epochs), got %d" % len(rows))
    primary = [r for r in rows if r["epoch"] == 10]
    if len(primary) != 135:
        raise RuntimeError("expected 135 primary cells, got %d" % len(primary))
    # Each seed must contribute exactly 45 primary cells; no fold may be empty.
    for s in range(3):
        n = len([r for r in primary if int(r["seed"]) == s])
        if n != 45:
            raise RuntimeError("seed %d has %d primary cells, expected 45" % (s, n))
    # Required controls must be finite; otherwise STOP rather than substitute.
    for r in primary:
        for k in ("target_y", "old_margin_start", "update_norm_10", "raw_feature_drift_10", "dsd_10"):
            if not np.isfinite(float(r[k])):
                raise RuntimeError("non-finite required field %s in %s" % (k, (r["seed"], r["new_task"], r["old_task"])))

    # Full/LONTO/LOSO models.
    evals = {name: evaluate_folds(primary, name, feats) for name, feats in MODELS.items()}
    fold_rows = []
    for name, ev in evals.items():
        full = dict(ev["full"]); full.update({"evaluation": "full", "fold": "all", "model": name})
        fold_rows.append(full)
        for m in ev["lonto"]:
            fold_rows.append({**m, "evaluation": "lonto"})
        for m in ev["loso"]:
            fold_rows.append({**m, "evaluation": "loso"})
    write_csv(res / "MODEL_FOLDS.csv", fold_rows,
              ["model", "evaluation", "fold", "n", "n_train", "n_test", "pearson", "spearman",
               "rmse", "mae", "r2", "sign_acc", "bias", "y_mean", "pred_mean", "y_std"])

    # Coefficients.
    coef_rows = []
    for name, ev in evals.items():
        for k, v in zip(["intercept"] + MODELS[name], ev["coef"]):
            coef_rows.append({"model": name, "fit": "full", "feature": k, "coefficient": float(v)})
        for s in range(3):
            coef = fit([r for r in primary if int(r["seed"]) == s], MODELS[name])
            for k, v in zip(["intercept"] + MODELS[name], coef):
                coef_rows.append({"model": name, "fit": "s%d" % s, "feature": k, "coefficient": float(v)})
    write_csv(res / "MODEL_COEFFICIENTS.csv", coef_rows, ["model", "fit", "feature", "coefficient"])

    # Held-out predictions for dsd vs controls.
    lon_dsd = heldout_predictions(primary, "dsd", MODELS["dsd"], "lonto")
    lon_ctl = heldout_predictions(primary, "controls", MODELS["controls"], "lonto")
    los_dsd = heldout_predictions(primary, "dsd", MODELS["dsd"], "loso")
    los_ctl = heldout_predictions(primary, "controls", MODELS["controls"], "loso")
    write_csv(res / "HELDOUT_PREDICTIONS_LONTO.csv", lon_dsd + lon_ctl,
              ["split", "fold", "seed", "new_task", "old_task", "target_y", "model", "prediction"])
    write_csv(res / "HELDOUT_PREDICTIONS_LOSO.csv", los_dsd + los_ctl,
              ["split", "fold", "seed", "new_task", "old_task", "target_y", "model", "prediction"])

    # LONTO / LOSO metrics.
    lonto_rows = []
    for name in MODELS:
        for m in evals[name]["lonto"]:
            lonto_rows.append({**m, "model": name})
    loso_rows = []
    for name in MODELS:
        for m in evals[name]["loso"]:
            loso_rows.append({**m, "model": name})
    # Pooled held-out metrics for controls vs dsd.
    for split, a, b in [("lonto", lon_dsd, lon_ctl), ("loso", los_dsd, los_ctl)]:
        for model, pp in [("dsd", a), ("controls", b)]:
            y = np.asarray([r["target_y"] for r in pp], dtype=float)
            p = np.asarray([r["prediction"] for r in pp], dtype=float)
            m = metrics(y, p)
            m.update({"model": model, "evaluation": split, "fold": "pooled", "n_train": "", "n_test": len(pp)})
            (lonto_rows if split == "lonto" else loso_rows).append(m)
    write_csv(res / "LONTO_METRICS.csv", lonto_rows,
              ["model", "evaluation", "fold", "n", "n_train", "n_test", "pearson", "spearman",
               "rmse", "mae", "r2", "sign_acc", "bias", "y_mean", "pred_mean", "y_std"])
    write_csv(res / "LOSO_METRICS.csv", loso_rows,
              ["model", "evaluation", "fold", "n", "n_train", "n_test", "pearson", "spearman",
               "rmse", "mae", "r2", "sign_acc", "bias", "y_mean", "pred_mean", "y_std"])

    # Delta RMSE per fold (paired) and seed-level LONTO fold counts.
    delta_rows = []
    for split, a, b in [("lonto", lon_dsd, lon_ctl), ("loso", los_dsd, los_ctl)]:
        d = delta_by_fold(a, b)
        for fold in sorted({r["fold"] for r in d}):
            rr = [r for r in d if r["fold"] == fold]
            y = np.asarray([r["target_y"] for r in rr], dtype=float)
            pa = np.asarray([r["pred_a"] for r in rr], dtype=float)
            pb = np.asarray([r["pred_b"] for r in rr], dtype=float)
            delta_rows.append({
                "split": split, "fold": fold, "n": len(rr),
                "rmse_dsd": rmse(y, pa), "rmse_controls": rmse(y, pb),
                "delta_rmse": rmse(y, pa) - rmse(y, pb),
                "r2_dsd": r2(y, pa), "r2_controls": r2(y, pb),
                "delta_r2": r2(y, pa) - r2(y, pb),
            })
    write_csv(res / "HELDOUT_DELTA.csv", delta_rows,
              ["split", "fold", "n", "rmse_dsd", "rmse_controls", "delta_rmse", "r2_dsd", "r2_controls", "delta_r2"])

    # Direction tables.
    dseed = direction_by_seed(primary)
    dseed20 = direction_by_seed([r for r in rows if r["epoch"] == 20], value_col="normalized_dsd")
    dseed50 = direction_by_seed([r for r in rows if r["epoch"] == 50], value_col="normalized_dsd")
    for r in dseed20:
        r["epoch"] = 20
    for r in dseed50:
        r["epoch"] = 50
    dnew = direction_by_newtask(primary)
    dold = direction_by_oldtask(primary)
    drop = drop_task_direction(primary)
    write_csv(res / "DIRECTION_BY_SEED.csv", dseed,
              ["seed", "n", "pearson", "spearman", "dsd_mean", "damage_mean", "dsd_min", "dsd_max"])
    write_csv(res / "DIRECTION_BY_SEED_EPOCH20_50.csv", dseed20 + dseed50,
              ["epoch", "seed", "n", "pearson", "spearman", "dsd_mean", "damage_mean", "dsd_min", "dsd_max"])
    write_csv(res / "DIRECTION_BY_NEWTASK.csv", dnew,
              ["seed", "new_task", "n", "pearson", "spearman", "dsd_mean", "damage_mean"])
    write_csv(res / "DIRECTION_BY_OLDTASK.csv", dold,
              ["old_task", "n", "pearson", "spearman", "dsd_mean", "damage_mean"])
    write_csv(res / "DIRECTION_DROP_NEWTASK.csv", drop,
              ["drop_new_task", "n", "pearson", "spearman"])

    # Gate A: per-seed overall Pearson/Spearman positive.
    gate_a = all((r["pearson"] > 0 and r["spearman"] > 0) for r in dseed)
    gate_a_table = [{"seed": r["seed"], "pearson": r["pearson"], "spearman": r["spearman"],
                     "pearson_positive": r["pearson"] > 0, "spearman_positive": r["spearman"] > 0} for r in dseed]

    # Gate B: pooled LONTO/LOSO delta RMSE < 0, coefficient > 0.
    pooled_lonto = pooled_delta(lon_dsd, lon_ctl)
    pooled_loso = pooled_delta(los_dsd, los_ctl)
    coef_dsd = float(evals["dsd"]["coef"][-1])
    gate_b = (pooled_lonto["delta_rmse"] < 0 and pooled_loso["delta_rmse"] < 0 and coef_dsd > 0)
    gate_b_table = [{
        "criterion": "lonto_delta_rmse", "value": pooled_lonto["delta_rmse"], "pass": pooled_lonto["delta_rmse"] < 0,
    }, {
        "criterion": "loso_delta_rmse", "value": pooled_loso["delta_rmse"], "pass": pooled_loso["delta_rmse"] < 0,
    }, {
        "criterion": "dsd_full_coef", "value": coef_dsd, "pass": coef_dsd > 0,
    }]

    # Gate C: drop-one direction all positive; per seed >=6/9 LONTO folds improve;
    # coefficient CI lower > 0; LONTO delta RMSE CI upper < 0.
    gate_c1 = all(r["pearson"] > 0 and r["spearman"] > 0 for r in drop)
    seed_fold_counts = []
    for s in range(3):
        n_good = 0
        for h in range(1, 10):
            d = [r for r in delta_by_fold(lon_dsd, lon_ctl) if r["seed"] == s and int(r["new_task"]) == h]
            if not d:
                continue
            y = np.asarray([r["target_y"] for r in d], dtype=float)
            pa = np.asarray([r["pred_a"] for r in d], dtype=float)
            pb = np.asarray([r["pred_b"] for r in d], dtype=float)
            n_good += int((rmse(y, pa) - rmse(y, pb)) < 0)
        seed_fold_counts.append({"seed": s, "n_folds_improved": int(n_good), "pass": n_good >= 6})
    boot = bootstrap_coef(primary, MODELS["dsd"])
    boot_delta = bootstrap_lonto_delta(lon_dsd, lon_ctl)
    gate_c = (gate_c1 and all(r["pass"] for r in seed_fold_counts)
              and np.isfinite(boot["coef_ci_lo"]) and boot["coef_ci_lo"] > 0
              and np.isfinite(boot_delta["delta_rmse_ci_hi"]) and boot_delta["delta_rmse_ci_hi"] < 0)

    # 30ep s0 diagnostic, separate.
    rows30 = add_30ep(out)
    if rows30:
        d30 = direction_by_seed(rows30)
        # add only seed0 row summary
        write_csv(res / "DIRECTION_30EP_S0.csv", d30,
                  ["seed", "n", "pearson", "spearman", "dsd_mean", "damage_mean", "dsd_min", "dsd_max"])
        gate_d = True
        gate_d_note = "30ep s0 computed and reported separately"
    else:
        d30 = []
        gate_d = False
        gate_d_note = "30ep s0 diagnostic missing"

    gate_c_table = [{
        "criterion": "drop_newtask_direction_all_positive", "pass": gate_c1,
    }] + [{"criterion": "seed%d_lonto_folds_ge_6" % r["seed"], "value": r["n_folds_improved"], "pass": r["pass"]}
          for r in seed_fold_counts] + [{
        "criterion": "dsd_coef_ci_lo_gt_0", "value": boot["coef_ci_lo"], "pass": boot["coef_ci_lo"] > 0,
    }, {
        "criterion": "lonto_delta_rmse_ci_hi_lt_0", "value": boot_delta["delta_rmse_ci_hi"],
        "pass": boot_delta["delta_rmse_ci_hi"] < 0,
    }]

    boot_rows = [{
        "item": "dsd_coef_cluster_bootstrap", "estimate": coef_dsd,
        "mean": boot["coef_mean"], "ci_lo": boot["coef_ci_lo"], "ci_hi": boot["coef_ci_hi"], "n_boot": boot["n_boot"],
    }, {
        "item": "lonto_delta_rmse_cluster_bootstrap", "estimate": pooled_lonto["delta_rmse"],
        "mean": boot_delta["delta_rmse_mean"], "ci_lo": boot_delta["delta_rmse_ci_lo"],
        "ci_hi": boot_delta["delta_rmse_ci_hi"], "n_boot": boot_delta["n_boot"],
    }, {
        "item": "lonto_delta_r2_cluster_bootstrap", "estimate": pooled_lonto["delta_r2"],
        "mean": boot_delta["delta_r2_mean"], "ci_lo": boot_delta["delta_r2_ci_lo"],
        "ci_hi": boot_delta["delta_r2_ci_hi"], "n_boot": boot_delta["n_boot"],
    }]
    write_csv(res / "CLUSTER_BOOTSTRAP.csv", boot_rows, ["item", "estimate", "mean", "ci_lo", "ci_hi", "n_boot"])

    verdict = "PASS" if (gate_a and gate_b and gate_c and gate_d) else "NO-GO"
    gate = {
        "verdict": verdict,
        "gate_a_direction": {"pass": bool(gate_a), "by_seed": gate_a_table},
        "gate_b_incremental": {"pass": bool(gate_b), "criteria": gate_b_table,
                               "lonto_pooled": pooled_lonto, "loso_pooled": pooled_loso,
                               "dsd_full_coef": coef_dsd},
        "gate_c_stability": {"pass": bool(gate_c), "criteria": gate_c_table,
                             "drop_newtask": drop, "seed_lonto_fold_counts": seed_fold_counts,
                             "dsd_coef_bootstrap": boot, "lonto_delta_bootstrap": boot_delta},
        "gate_d_budget_separation": {"pass": bool(gate_d), "note": gate_d_note,
                                     "classification_30ep_s0": d30},
        "pre_registered": {
            "primary_epoch": 10, "secondary_epochs": [20, 50], "n_bootstrap": N_BOOTSTRAP,
            "bootstrap_seed": BOOTSTRAP_SEED, "cluster": "new_task",
            "target": "Y = M0 - M200 (positive = old-function damage)",
            "model_controls": MODELS["controls"], "model_dsd": MODELS["dsd"],
        },
        "files": {
            "dsd_all": "results/DSD_ALL.csv",
            "controls": "results/CONTROL_FEATURES.csv",
            "targets": "results/OLD_MARGIN_TARGETS.csv",
        },
    }
    write_json(res / "GATE_SUMMARY.json", gate)
    write_json(tables / "gate_summary.json", gate)

    # Compact summary table for the human report.
    summary_rows = [
        {"section": "gate_a", "item": "seed%d_pearson" % r["seed"], "value": fmt(r["pearson"]), "pass": r["pearson"] > 0}
        for r in dseed
    ] + [
        {"section": "gate_a", "item": "seed%d_spearman" % r["seed"], "value": fmt(r["spearman"]), "pass": r["spearman"] > 0}
        for r in dseed
    ] + [
        {"section": "gate_b", "item": "lonto_delta_rmse", "value": fmt(pooled_lonto["delta_rmse"]), "pass": pooled_lonto["delta_rmse"] < 0},
        {"section": "gate_b", "item": "loso_delta_rmse", "value": fmt(pooled_loso["delta_rmse"]), "pass": pooled_loso["delta_rmse"] < 0},
        {"section": "gate_b", "item": "dsd_full_coef", "value": fmt(coef_dsd), "pass": coef_dsd > 0},
    ] + [
        {"section": "gate_c", "item": "seed%d_lonto_folds_improved" % r["seed"], "value": str(r["n_folds_improved"]), "pass": r["pass"]}
        for r in seed_fold_counts
    ] + [
        {"section": "gate_c", "item": "dsd_coef_ci", "value": "[%s,%s]" % (fmt(boot["coef_ci_lo"]), fmt(boot["coef_ci_hi"])),
         "pass": boot["coef_ci_lo"] > 0},
        {"section": "gate_c", "item": "lonto_delta_ci", "value": "[%s,%s]" % (fmt(boot_delta["delta_rmse_ci_lo"]), fmt(boot_delta["delta_rmse_ci_hi"])),
         "pass": boot_delta["delta_rmse_ci_hi"] < 0},
        {"section": "verdict", "item": "final", "value": verdict, "pass": verdict == "PASS"},
    ]
    write_csv(res / "GATE_SUMMARY.csv", summary_rows, ["section", "item", "value", "pass"])

    print(json.dumps({
        "verdict": verdict,
        "gate_a": gate_a, "gate_b": gate_b, "gate_c": gate_c, "gate_d": gate_d,
        "lonto_delta_rmse": pooled_lonto["delta_rmse"],
        "loso_delta_rmse": pooled_loso["delta_rmse"],
        "dsd_coef": coef_dsd,
        "dsd_coef_ci": [boot["coef_ci_lo"], boot["coef_ci_hi"]],
        "lonto_delta_ci": [boot_delta["delta_rmse_ci_lo"], boot_delta["delta_rmse_ci_hi"]],
    }, indent=2))


def add_30ep(out):
    path = out / "results" / "DSD_ALL_30EP.csv"
    tpath = out / "results" / "OLD_MARGIN_TARGETS_30EP.csv"
    cpath = out / "results" / "CONTROL_FEATURES_30EP.csv"
    if not (path.exists() and tpath.exists() and cpath.exists()):
        return []
    tar = {(int(r["new_task"]), int(r["old_task"])): r for r in read_csv(tpath)}
    ctl = {(int(r["new_task"]), int(r["old_task"])): r for r in read_csv(cpath)}
    rows = []
    for r in read_csv(path):
        if int(r["epoch"]) != 10:
            continue
        key = (int(r["new_task"]), int(r["old_task"]))
        if key not in tar or key not in ctl:
            raise RuntimeError("30ep missing target/control %s" % (key,))
        rr = dict(r)
        rr["target_y"] = float(tar[key]["target_y"])
        rr["dsd_10"] = float(r["normalized_dsd"])
        rr["old_margin_start"] = float(tar[key]["old_margin_000"])
        rr["update_norm_10"] = float(ctl[key]["update_norm_10"])
        rr["raw_feature_drift_10"] = float(ctl[key]["raw_feature_drift_10"])
        rows.append(rr)
    return rows


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""R340 Phase 4: joins, statistics, decision-tree inputs, figures and report numbers.

Reads only outputs produced by the R340 scripts and the immutable R330 inputs.
Writes outputs/analysis/*, outputs/figures/* and outputs/report_numbers.json.
"""
from __future__ import annotations

import json
import os
import sys
import zlib

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r340_lib as L  # noqa: E402

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUT = L.OUTPUTS
RES = os.path.join(OUT, "results")
AN = os.path.join(OUT, "analysis")
FIG = os.path.join(OUT, "figures")
os.makedirs(AN, exist_ok=True)
os.makedirs(FIG, exist_ok=True)

ARMS = ["B0-H6WEIGHT", "C016", "C017"]
PROTOS = ["P0", "P3"]
COLORS = {"B0-H6WEIGHT": "#555555", "C016": "#1f77b4", "C017": "#d62728"}
STYLES = {"P0": "-", "P3": "--"}


def spearman(x, y):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    m = np.isfinite(x) & np.isfinite(y)
    if m.sum() < 4 or np.std(x[m]) == 0 or np.std(y[m]) == 0:
        return float("nan"), float("nan")
    r = stats.spearmanr(x[m], y[m])
    return float(r.statistic), float(r.pvalue)


def pearson(x, y):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    m = np.isfinite(x) & np.isfinite(y)
    if m.sum() < 4 or np.std(x[m]) == 0 or np.std(y[m]) == 0:
        return float("nan"), float("nan")
    r = stats.pearsonr(x[m], y[m])
    return float(r.statistic), float(r.pvalue)


def bootstrap_spearman(x, y, B=500, seed=0):
    rng = np.random.default_rng(seed)
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    m = np.isfinite(x) & np.isfinite(y)
    x, y = x[m], y[m]
    n = len(x)
    if n < 4:
        return {"rho": float("nan"), "ci_lo": float("nan"), "ci_hi": float("nan"), "n": n}
    rho, _ = spearman(x, y)
    vals = []
    for _ in range(B):
        idx = rng.integers(0, n, n)
        if np.std(x[idx]) == 0 or np.std(y[idx]) == 0:
            continue
        vals.append(stats.spearmanr(x[idx], y[idx]).statistic)
    if not vals:
        return {"rho": rho, "ci_lo": float("nan"), "ci_hi": float("nan"), "n": n}
    return {"rho": rho, "ci_lo": float(np.percentile(vals, 2.5)),
            "ci_hi": float(np.percentile(vals, 97.5)), "n": n}


def partial_spearman(x, y, controls):
    """Partial Spearman: Pearson correlation of rank residuals after OLS on control ranks."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    C = np.asarray(controls, dtype=float)
    if C.ndim == 1:
        C = C[:, None]
    m = np.isfinite(x) & np.isfinite(y) & np.all(np.isfinite(C), axis=1)
    if m.sum() < 6:
        return float("nan")
    rx = stats.rankdata(x[m])
    ry = stats.rankdata(y[m])
    Z = np.column_stack([np.ones(m.sum())] + [stats.rankdata(C[m, j]) for j in range(C.shape[1])])
    bx, *_ = np.linalg.lstsq(Z, rx, rcond=None)
    by, *_ = np.linalg.lstsq(Z, ry, rcond=None)
    ex = rx - Z @ bx
    ey = ry - Z @ by
    if np.std(ex) == 0 or np.std(ey) == 0:
        return float("nan")
    return float(np.corrcoef(ex, ey)[0, 1])


def ols_cluster(y, X, cluster, names, subset_idx=None):
    """OLS with cluster-robust VCV; returns beta, r2, adj_r2, wald F/p for subset."""
    y = np.asarray(y, dtype=float)
    X = np.asarray(X, dtype=float)
    cluster = np.asarray(cluster)
    n, k = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)
    beta = XtX_inv @ (X.T @ y)
    resid = y - X @ beta
    r2 = 1.0 - float(np.sum(resid ** 2) / max(np.sum((y - y.mean()) ** 2), 1e-12))
    adj_r2 = 1.0 - (1.0 - r2) * (n - 1) / max(n - k, 1)
    groups = np.unique(cluster)
    G = len(groups)
    meat = np.zeros((k, k))
    for g in groups:
        idx = cluster == g
        Xg = X[idx]
        ug = resid[idx]
        s = Xg.T @ ug
        meat += np.outer(s, s)
    corr = (G / max(G - 1, 1)) * ((n - 1) / max(n - k, 1))
    V = corr * (XtX_inv @ meat @ XtX_inv)
    out = {"beta": dict(zip(names, beta.tolist())), "r2": r2, "adj_r2": adj_r2, "n": n,
           "n_clusters": G, "k": k}
    if subset_idx is not None and len(subset_idx) > 0:
        b = beta[subset_idx]
        Vs = V[np.ix_(subset_idx, subset_idx)]
        try:
            W = float(b @ np.linalg.pinv(Vs) @ b)
            q = len(subset_idx)
            F = W / q
            p = float(1.0 - stats.f.cdf(F, q, max(G - 1, 1)))
            out["wald_F"] = F
            out["wald_p"] = p
            out["wald_q"] = q
        except Exception:
            out["wald_F"] = float("nan")
            out["wald_p"] = float("nan")
    out["se"] = dict(zip(names, np.sqrt(np.clip(np.diag(V), 0, None)).tolist()))
    return out


# ============================================================================
# Load inputs
# ============================================================================
man = L.load_json(os.path.join(L.EVIDENCE, "MANIFEST.json"))
metas = [L.run_meta(r) for r in man["runs"]]
run_basename_to_meta = {os.path.basename(m["run_root"]): m for m in metas}

mom = pd.read_csv(os.path.join(RES, "closure_moments_shape.csv"))
ro = pd.read_csv(os.path.join(RES, "readout_class_metrics.csv"))
bs = pd.read_csv(os.path.join(RES, "readout_boundary_summary.csv"))
mp = pd.read_csv(os.path.join(OUT, "parity", "map_parity.csv"))
cal = pd.read_csv(os.path.join(OUT, "calibration", "qmc_calibration.csv"))
dnull = pd.read_csv(os.path.join(OUT, "calibration", "design_null_birth.csv"))
ifloor = pd.read_csv(os.path.join(OUT, "calibration", "design_floor_identity.csv"))

# canonical matrices / metrics
canon_rows = []
canon_task_rows = []
for meta in metas:
    canon = L.load_canonical(meta)
    mat = np.array(canon["matrix"])
    met = canon["metrics"]
    rn = os.path.basename(meta["run_root"])
    canon_rows.append({
        "run": rn, "label": meta["label"], "protocol": meta["protocol"], "arm": meta["arm"],
        "seed": meta["seed"], "A_last": met["A_last"], "A_inc": met["A_inc"],
        "F_last": met["F_last"], "P_w": met["A_last"] + met["F_last"],
        "acc_tag_sha256": canon["acc_tag_sha256"],
        "metric_definition_version": met["metric_definition_version"],
    })
    T = meta["T"]
    nc = meta["nc"]
    for k in range(T):
        for b in range(T):
            if b <= k:
                canon_task_rows.append({
                    "run": rn, "protocol": meta["protocol"], "arm": meta["arm"],
                    "seed": meta["seed"], "boundary": k, "task": b,
                    "accuracy": float(mat[k, b]),
                    "terminal_accuracy": float(mat[T - 1, b]),
                    "hops_remaining": T - 1 - b, "age": k - b,
                    "nc": nc, "n_classes_task": nc,
                })
canon_df = pd.DataFrame(canon_rows)
canon_task = pd.DataFrame(canon_task_rows)
canon_df.to_csv(os.path.join(AN, "canonical_metrics.csv"), index=False)
canon_task.to_csv(os.path.join(AN, "canonical_task_accuracy.csv"), index=False)

# R330 diagnostics per (run, boundary): recomputed exact R330 probe definition
# (identical to archived probe JSON for H6 tasks>=5; archived omitted the block otherwise)
r330 = mp[["run", "protocol", "arm", "seed", "task", "support_error",
           "gaussian_mean_err_norm_mean", "gaussian_cov_err_fro_mean",
           "archived_has_transport", "routed"]].rename(columns={
    "task": "boundary", "support_error": "r330_support_error",
    "gaussian_mean_err_norm_mean": "r330_mean_err",
    "gaussian_cov_err_fro_mean": "r330_cov_err"})
r330["r330_source"] = np.where(r330["archived_has_transport"],
                               "archived_probe_json_verified",
                               "recomputed_r330_probe_definition")
r330.to_csv(os.path.join(AN, "r330_diagnostics_join.csv"), index=False)
r330_slim = r330[["run", "boundary", "r330_support_error", "r330_mean_err", "r330_cov_err",
                  "archived_has_transport", "routed", "r330_source"]].copy()

# ============================================================================
# Master class-level join
# ============================================================================
# readout pivot (old + new classes) for query/readout
ro_small = ro[["run", "boundary", "class", "query", "readout", "hit_all", "margin_all_mean",
               "margin_all_q50", "margin_all_fracpos"]].copy()
piv_hit = ro_small.pivot_table(index=["run", "boundary", "class"], columns=["query", "readout"],
                               values="hit_all", aggfunc="first")
piv_mar = ro_small.pivot_table(index=["run", "boundary", "class"], columns=["query", "readout"],
                               values="margin_all_mean", aggfunc="first")
piv_hit.columns = [f"hit_{q}_{r}" for q, r in piv_hit.columns]
piv_mar.columns = [f"margin_{q}_{r}" for q, r in piv_mar.columns]
ro_wide = pd.concat([piv_hit, piv_mar], axis=1).reset_index()

cls = mom.merge(ro_wide, on=["run", "boundary", "class"], how="left")
acc_map = canon_task[["run", "boundary", "task", "accuracy", "terminal_accuracy", "hops_remaining"]].rename(
    columns={"task": "birth", "accuracy": "accuracy_at_boundary"})
cls = cls.merge(acc_map, on=["run", "boundary", "birth"], how="left")
cls = cls.merge(r330_slim, on=["run", "boundary"], how="left")
# derived readout diffs
cls["dmargin_cont_minus_proj"] = cls["margin_cont_actual"] - cls["margin_proj_actual"]
cls["dhit_cont_minus_proj"] = cls["hit_cont_actual"] - cls["hit_proj_actual"]
cls["dmargin_cf_minus_actual_cont"] = cls["margin_cont_counterfactual_cont"] - cls["margin_cont_actual"]
cls["dmargin_cf_minus_actual_proj"] = cls["margin_proj_counterfactual_cont"] - cls["margin_proj_actual"]
cls.to_csv(os.path.join(AN, "class_level_analysis.csv"), index=False)

# task-level aggregation
agg_cols = ["d_mu", "d_mu_white", "cov_fro", "bures_norm", "trace_rel", "sw1_norm",
            "skew_dim_absmean", "kurt_dim_absmean", "skew_proj_absmean", "kurt_proj_absmean",
            "da_cycle_rel_proj", "da_cycle_rel_cont"]
task = cls.groupby(["run", "protocol", "arm", "seed", "boundary", "birth"], as_index=False)[agg_cols].mean()
ro_task = cls.groupby(["run", "protocol", "arm", "seed", "boundary", "birth"], as_index=False)[
    ["hit_cont_actual", "hit_proj_actual", "margin_cont_actual", "margin_proj_actual",
     "hit_cont_counterfactual_cont", "hit_proj_counterfactual_cont",
     "margin_cont_counterfactual_cont", "margin_proj_counterfactual_cont",
     "dmargin_cont_minus_proj", "dhit_cont_minus_proj",
     "dmargin_cf_minus_actual_cont"]].mean()
task = task.merge(ro_task, on=["run", "protocol", "arm", "seed", "boundary", "birth"], how="left")
task = task.merge(acc_map.rename(columns={"accuracy": "accuracy_at_boundary"})[["run", "boundary", "birth", "accuracy_at_boundary", "terminal_accuracy"]],
                  on=["run", "boundary", "birth"], how="left")
task = task.merge(r330_slim, on=["run", "boundary"], how="left")
task["hops"] = task["boundary"] - task["birth"]
task.to_csv(os.path.join(AN, "task_level_analysis.csv"), index=False)

print("class rows", len(cls), "task rows", len(task))

# ============================================================================
# LEVEL A: non-Gaussianity
# ============================================================================
sw_null = dnull["sw1_norm"].to_numpy()
null_p95, null_p99 = float(np.percentile(sw_null, 95)), float(np.percentile(sw_null, 99))
null_skew_p99 = float(np.percentile(dnull["skew_dim_absmean"], 99))
null_kurt_p99 = float(np.percentile(dnull["kurt_dim_absmean"], 99))
mom["sw_gt_null99"] = mom["sw1_norm"] > null_p99
lvlA_run = []
for (run, proto, arm, seed), g in mom.groupby(["run", "protocol", "arm", "seed"]):
    h1 = g[g["hops"] == 1]
    hmax = g["hops"].max()
    hl = g[g["hops"] == hmax]
    lvlA_run.append({
        "run": run, "protocol": proto, "arm": arm, "seed": seed,
        "n_hop1": len(h1),
        "hop1_sw1_median": float(h1["sw1_norm"].median()),
        "hop1_sw1_mean": float(h1["sw1_norm"].mean()),
        "hop1_frac_gt_null99": float(h1["sw_gt_null99"].mean()),
        "all_frac_gt_null99": float(g["sw_gt_null99"].mean()),
        "hop1_skew_dim_absmean": float(h1["skew_dim_absmean"].mean()),
        "hop1_kurt_dim_absmean": float(h1["kurt_dim_absmean"].mean()),
        "hop1_skew_proj_absmean": float(h1["skew_proj_absmean"].mean()),
        "hop1_kurt_proj_absmean": float(h1["kurt_proj_absmean"].mean()),
        "maxhop_sw1_median": float(hl["sw1_norm"].median()),
        "maxhop_frac_gt_null99": float(hl["sw_gt_null99"].mean()),
        "maxhop_skew_dim_absmean": float(hl["skew_dim_absmean"].mean()),
        "maxhop_kurt_dim_absmean": float(hl["kurt_dim_absmean"].mean()),
    })
lvlA_run = pd.DataFrame(lvlA_run)
lvlA_run.to_csv(os.path.join(AN, "level_a_by_run.csv"), index=False)
lvlA_cell = lvlA_run.groupby(["protocol", "arm"]).agg(
    hop1_sw1_median_mean=("hop1_sw1_median", "mean"),
    hop1_sw1_median_sd=("hop1_sw1_median", "std"),
    hop1_frac_gt_null99_mean=("hop1_frac_gt_null99", "mean"),
    hop1_frac_gt_null99_sd=("hop1_frac_gt_null99", "std"),
    all_frac_gt_null99_mean=("all_frac_gt_null99", "mean"),
    hop1_skew_mean=("hop1_skew_dim_absmean", "mean"),
    hop1_kurt_mean=("hop1_kurt_dim_absmean", "mean"),
    maxhop_sw1_median_mean=("maxhop_sw1_median", "mean"),
    maxhop_frac_gt_null99_mean=("maxhop_frac_gt_null99", "mean"),
).reset_index()
lvlA_cell.to_csv(os.path.join(AN, "level_a_by_cell.csv"), index=False)
lvlA_hop = mom.groupby(["protocol", "arm", "hops"]).agg(
    n=("sw1_norm", "size"), sw1_median=("sw1_norm", "median"),
    sw1_mean=("sw1_norm", "mean"), sw1_p95=("sw1_norm", lambda s: np.percentile(s, 95)),
    frac_gt_null99=("sw_gt_null99", "mean"),
    skew_mean=("skew_dim_absmean", "mean"), kurt_mean=("kurt_dim_absmean", "mean"),
    skew_proj_mean=("skew_proj_absmean", "mean"), kurt_proj_mean=("kurt_proj_absmean", "mean"),
).reset_index()
lvlA_hop.to_csv(os.path.join(AN, "level_a_by_hop.csv"), index=False)

lvlA_frac_ge_010 = bool(all(row["hop1_frac_gt_null99_mean"] >= 0.10 for _, row in lvlA_cell.iterrows()))
lvlA_skew_gt_null99 = bool(all(row["hop1_skew_mean"] > null_skew_p99 for _, row in lvlA_cell.iterrows()))
lvlA_frac_ge_025 = bool(all(row["hop1_frac_gt_null99_mean"] >= 0.25 for _, row in lvlA_cell.iterrows()))
lvlA_supported = bool(lvlA_frac_ge_010 and lvlA_skew_gt_null99 and len(lvlA_cell) == 6)

# ============================================================================
# LEVEL B: cumulative closure moment divergence
# ============================================================================
floor_by_hop = {}
for h in sorted(ifloor["hop"].unique()):
    sub = ifloor[ifloor["hop"] == h]
    floor_by_hop[int(h)] = {
        "n": int(len(sub)),
        "d_mu_p95": float(np.percentile(sub["d_mu"], 95)),
        "cov_fro_p95": float(np.percentile(sub["cov_fro"], 95)),
        "bures_norm_p95": float(np.percentile(sub["bures_norm"], 95)),
        "sw1_norm_p95": float(np.percentile(sub["sw1_norm"], 95)),
        "d_mu_p50": float(np.percentile(sub["d_mu"], 50)),
        "cov_fro_p50": float(np.percentile(sub["cov_fro"], 50)),
        "bures_norm_p50": float(np.percentile(sub["bures_norm"], 50)),
    }
floor_thr = {
    "d_mu": max(floor_by_hop[h]["d_mu_p95"] for h in floor_by_hop if h >= 2),
    "cov_fro": max(floor_by_hop[h]["cov_fro_p95"] for h in floor_by_hop if h >= 2),
    "bures_norm": max(floor_by_hop[h]["bures_norm_p95"] for h in floor_by_hop if h >= 2),
    "sw1_norm": max(floor_by_hop[h]["sw1_norm_p95"] for h in floor_by_hop if h >= 2),
}
for mname in ("d_mu", "cov_fro", "bures_norm", "sw1_norm"):
    mom[f"{mname}_gt_floor"] = mom[mname] > floor_thr[mname]
lvlB_hop = mom.groupby(["protocol", "arm", "hops"]).agg(
    n=("d_mu", "size"),
    d_mu_median=("d_mu", "median"), d_mu_mean=("d_mu", "mean"),
    d_mu_p95=("d_mu", lambda s: np.percentile(s, 95)),
    d_mu_white_median=("d_mu_white", "median"),
    cov_fro_median=("cov_fro", "median"), cov_fro_mean=("cov_fro", "mean"),
    cov_fro_p95=("cov_fro", lambda s: np.percentile(s, 95)),
    bures_norm_median=("bures_norm", "median"),
    bures_norm_p95=("bures_norm", lambda s: np.percentile(s, 95)),
    trace_rel_median=("trace_rel", "median"),
    frac_cov_gt_floor=("cov_fro_gt_floor", "mean"),
    frac_bures_gt_floor=("bures_norm_gt_floor", "mean"),
    frac_dmu_gt_floor=("d_mu_gt_floor", "mean"),
).reset_index()
lvlB_hop.to_csv(os.path.join(AN, "level_b_by_hop.csv"), index=False)
lvlB_cell = mom[mom["hops"] >= 2].groupby(["protocol", "arm"]).agg(
    n=("cov_fro", "size"),
    cov_fro_median=("cov_fro", "median"),
    frac_cov_gt_floor=("cov_fro_gt_floor", "mean"),
    bures_norm_median=("bures_norm", "median"),
    frac_bures_gt_floor=("bures_norm_gt_floor", "mean"),
    d_mu_median=("d_mu", "median"),
    frac_dmu_gt_floor=("d_mu_gt_floor", "mean"),
).reset_index()
lvlB_cell.to_csv(os.path.join(AN, "level_b_by_cell.csv"), index=False)
# per-run trajectory: hop2 vs max hop
lvlB_run = []
for (run, proto, arm, seed), g in mom.groupby(["run", "protocol", "arm", "seed"]):
    hmax = g["hops"].max()
    g2 = g[g["hops"] == 2]
    gmax = g[g["hops"] == hmax]
    lvlB_run.append({
        "run": run, "protocol": proto, "arm": arm, "seed": seed,
        "hop2_cov_fro_median": float(g2["cov_fro"].median()),
        "hop2_bures_median": float(g2["bures_norm"].median()),
        "hop2_dmu_median": float(g2["d_mu"].median()),
        "maxhop_cov_fro_median": float(gmax["cov_fro"].median()),
        "maxhop_bures_median": float(gmax["bures_norm"].median()),
        "maxhop_dmu_median": float(gmax["d_mu"].median()),
        "frac_hop2plus_cov_gt_floor": float(g[g["hops"] >= 2]["cov_fro_gt_floor"].mean()),
        "frac_hop2plus_bures_gt_floor": float(g[g["hops"] >= 2]["bures_norm_gt_floor"].mean()),
        "frac_hop2plus_dmu_gt_floor": float(g[g["hops"] >= 2]["d_mu_gt_floor"].mean()),
        "rho_cov_vs_hops": spearman(g["hops"], g["cov_fro"])[0],
        "rho_bures_vs_hops": spearman(g["hops"], g["bures_norm"])[0],
        "rho_dmu_vs_hops": spearman(g["hops"], g["d_mu"])[0],
    })
lvlB_run = pd.DataFrame(lvlB_run)
lvlB_run.to_csv(os.path.join(AN, "level_b_by_run.csv"), index=False)
# final boundary (hops>=1) per cell
fin = mom[mom["boundary"] == mom.groupby("run")["boundary"].transform("max")]
lvlB_fin = fin.groupby(["protocol", "arm"]).agg(
    n=("cov_fro", "size"), cov_fro_median=("cov_fro", "median"),
    frac_cov_gt_floor=("cov_fro_gt_floor", "mean"),
    bures_median=("bures_norm", "median"), frac_bures_gt_floor=("bures_norm_gt_floor", "mean"),
    dmu_median=("d_mu", "median"), frac_dmu_gt_floor=("d_mu_gt_floor", "mean"),
).reset_index()
lvlB_fin.to_csv(os.path.join(AN, "level_b_final_by_cell.csv"), index=False)
fin2 = fin[fin["hops"] >= 2]
lvlB_fin2 = fin2.groupby(["protocol", "arm"]).agg(
    n=("cov_fro", "size"), cov_fro_median=("cov_fro", "median"),
    frac_cov_gt_floor=("cov_fro_gt_floor", "mean"),
    bures_median=("bures_norm", "median"), frac_bures_gt_floor=("bures_norm_gt_floor", "mean"),
    dmu_median=("d_mu", "median"), frac_dmu_gt_floor=("d_mu_gt_floor", "mean"),
).reset_index()
lvlB_fin2.to_csv(os.path.join(AN, "level_b_final_hop2plus_by_cell.csv"), index=False)

lvlB_supported = bool(
    ((lvlB_cell["frac_cov_gt_floor"] >= 0.5).all() or (lvlB_cell["frac_bures_gt_floor"] >= 0.5).all())
    and bool((lvlB_fin["frac_cov_gt_floor"] >= 0.5).all())
    and all(((grp["maxhop_cov_fro_median"] > grp["hop2_cov_fro_median"]).mean() >= 0.75)
            for _, grp in lvlB_run.groupby(["protocol", "arm"]))
)

# ============================================================================
# LEVEL C: readout diagnostics
# ============================================================================
# boundary summary pivot: query x readout
bs_p = bs.pivot_table(index=["run", "protocol", "arm", "seed", "boundary"],
                      columns=["query", "readout"], values=["bal_hit_all", "bal_hit_old_only",
                      "bal_hit_old_vs_all", "margin_all_mean", "margin_old_only_mean",
                      "margin_old_vs_all_mean"], aggfunc="first")
bs_p.columns = [f"{a}__{q}__{r}" for a, q, r in bs_p.columns]
bs_p = bs_p.reset_index()
bs_p.to_csv(os.path.join(AN, "readout_boundary_wide.csv"), index=False)

# final-boundary readout cell summary (old classes; actual readout cont vs proj)
fin_ro = cls[cls["boundary"] == cls.groupby("run")["boundary"].transform("max")]
lvlC_cell = []
for (proto, arm), g in fin_ro.groupby(["protocol", "arm"]):
    lvlC_cell.append({
        "protocol": proto, "arm": arm, "n_old_class_rows": len(g),
        "mean_hit_cont_actual": float(g["hit_cont_actual"].mean()),
        "mean_hit_proj_actual": float(g["hit_proj_actual"].mean()),
        "mean_hit_diff_cont_minus_proj": float(g["dhit_cont_minus_proj"].mean()),
        "mean_margin_cont_actual": float(g["margin_cont_actual"].mean()),
        "mean_margin_proj_actual": float(g["margin_proj_actual"].mean()),
        "mean_margin_diff_cont_minus_proj": float(g["dmargin_cont_minus_proj"].mean()),
        "median_margin_diff_cont_minus_proj": float(g["dmargin_cont_minus_proj"].median()),
        "frac_old_class_margin_cont_lt_proj": float((g["dmargin_cont_minus_proj"] < 0).mean()),
        "mean_hit_cont_cf": float(g["hit_cont_counterfactual_cont"].mean()),
        "mean_hit_proj_cf": float(g["hit_proj_counterfactual_cont"].mean()),
        "mean_margin_cont_cf": float(g["margin_cont_counterfactual_cont"].mean()),
        "mean_margin_cf_minus_actual_cont": float(g["dmargin_cf_minus_actual_cont"].mean()),
        "mean_margin_proj_cf": float(g["margin_proj_counterfactual_cont"].mean()),
    })
lvlC_cell = pd.DataFrame(lvlC_cell)
lvlC_cell.to_csv(os.path.join(AN, "level_c_final_by_cell.csv"), index=False)
# per run final readout summary
lvlC_run = fin_ro.groupby(["run", "protocol", "arm", "seed"]).agg(
    n=("class", "size"),
    mean_hit_diff=("dhit_cont_minus_proj", "mean"),
    mean_margin_diff=("dmargin_cont_minus_proj", "mean"),
    median_margin_diff=("dmargin_cont_minus_proj", "median"),
    frac_cont_lt_proj=("dmargin_cont_minus_proj", lambda s: float((s < 0).mean())),
    mean_cf_effect_cont=("dmargin_cf_minus_actual_cont", "mean"),
    hit_cont=("hit_cont_actual", "mean"), hit_proj=("hit_proj_actual", "mean"),
    margin_cont=("margin_cont_actual", "mean"), margin_proj=("margin_proj_actual", "mean"),
).reset_index()
lvlC_run.to_csv(os.path.join(AN, "level_c_by_run.csv"), index=False)
# readout difference by hop (design-level floor at hop1 vs accumulated at hop>=2)
lvlC_hop = cls.groupby(["protocol", "arm", "hops"]).agg(
    n=("class", "size"),
    mean_margin_diff=("dmargin_cont_minus_proj", "mean"),
    median_margin_diff=("dmargin_cont_minus_proj", "median"),
    frac_cont_lt_proj=("dmargin_cont_minus_proj", lambda s: float((s < 0).mean())),
    mean_hit_diff=("dhit_cont_minus_proj", "mean"),
    mean_cf_effect_cont=("dmargin_cf_minus_actual_cont", "mean"),
).reset_index()
lvlC_hop.to_csv(os.path.join(AN, "level_c_by_hop.csv"), index=False)
# per-boundary trajectory per cell (mean over seeds)
lvlC_bound = cls.groupby(["protocol", "arm", "boundary"]).agg(
    mean_margin_diff=("dmargin_cont_minus_proj", "mean"),
    mean_hit_diff=("dhit_cont_minus_proj", "mean"),
    mean_cf_effect=("dmargin_cf_minus_actual_cont", "mean"),
    hit_cont=("hit_cont_actual", "mean"), hit_proj=("hit_proj_actual", "mean"),
    margin_cont=("margin_cont_actual", "mean"), margin_proj=("margin_proj_actual", "mean"),
).reset_index()
lvlC_bound.to_csv(os.path.join(AN, "level_c_by_boundary.csv"), index=False)

# ============================================================================
# Performance relevance: closure vs observed accuracy
# ============================================================================
# (1) within-run relationship between remaining hops and terminal accuracy (task-level)
hop_acc_rows = []
for (run, proto, arm, seed), g in canon_task[canon_task["boundary"] == canon_task.groupby("run")["boundary"].transform("max")].groupby(
        ["run", "protocol", "arm", "seed"]):
    rho, p = spearman(g["hops_remaining"], g["terminal_accuracy"])
    pr, pp = pearson(g["hops_remaining"], g["terminal_accuracy"])
    hop_acc_rows.append({"run": run, "protocol": proto, "arm": arm, "seed": seed,
                         "spearman_rho": rho, "spearman_p": p, "pearson_r": pr, "pearson_p": pp,
                         "n_tasks": len(g)})
hop_acc = pd.DataFrame(hop_acc_rows)
hop_acc.to_csv(os.path.join(AN, "terminal_accuracy_vs_remaining_hops.csv"), index=False)

# (2) closure discrepancy vs terminal accuracy (class-level at final boundary, old classes hops>=1)
corr_rows = []
for (run, proto, arm, seed), g in fin_ro.groupby(["run", "protocol", "arm", "seed"]):
    for metric in ["d_mu", "d_mu_white", "cov_fro", "bures_norm", "sw1_norm",
                   "da_cycle_rel_proj", "dmargin_cont_minus_proj", "dhit_cont_minus_proj",
                   "dmargin_cf_minus_actual_cont"]:
        rho, p = spearman(g[metric], g["terminal_accuracy"])
        bs_res = bootstrap_spearman(g[metric], g["terminal_accuracy"], B=300,
                                    seed=zlib.crc32(f"{run}|{metric}".encode()) % 100000)
        rho_partial = partial_spearman(g[metric], g["terminal_accuracy"],
                                       np.column_stack([g["hops"], g["birth"]]))
        corr_rows.append({
            "run": run, "protocol": proto, "arm": arm, "seed": seed, "metric": metric,
            "scope": "class_level_final_old_classes", "n": len(g),
            "spearman_rho": rho, "spearman_p": p,
            "boot_ci_lo": bs_res["ci_lo"], "boot_ci_hi": bs_res["ci_hi"],
            "partial_rho_ctrl_hops_birth": rho_partial,
            "pearson_r": pearson(g[metric], g["terminal_accuracy"])[0],
        })
corr_df = pd.DataFrame(corr_rows)
corr_df.to_csv(os.path.join(AN, "closure_vs_terminal_accuracy_class_level.csv"), index=False)
corr_cell = corr_df.groupby(["protocol", "arm", "metric"]).agg(
    rho_mean=("spearman_rho", "mean"), rho_sd=("spearman_rho", "std"),
    n_seeds=("spearman_rho", "size"),
    n_neg_seeds=("spearman_rho", lambda s: int((s < 0).sum())),
    rho_min=("spearman_rho", "min"), rho_max=("spearman_rho", "max"),
    partial_rho_mean=("partial_rho_ctrl_hops_birth", "mean"),
    partial_rho_sd=("partial_rho_ctrl_hops_birth", "std"),
).reset_index()
corr_cell.to_csv(os.path.join(AN, "closure_vs_terminal_accuracy_by_cell.csv"), index=False)

# task-level final-boundary correlations (old tasks b<=T-2; task-mean closure vs terminal accuracy)
fin_task = task[task["boundary"] == task.groupby("run")["boundary"].transform("max")]
fin_task_old = fin_task[fin_task["hops"] >= 1]
corr_task_rows = []
for (run, proto, arm, seed), g in fin_task_old.groupby(["run", "protocol", "arm", "seed"]):
    for metric in ["d_mu", "cov_fro", "bures_norm", "sw1_norm", "da_cycle_rel_proj",
                   "dmargin_cont_minus_proj", "dmargin_cf_minus_actual_cont"]:
        rho, p = spearman(g[metric], g["terminal_accuracy"])
        corr_task_rows.append({"run": run, "protocol": proto, "arm": arm, "seed": seed,
                               "metric": metric, "n_tasks": len(g), "spearman_rho": rho,
                               "spearman_p": p,
                               "partial_rho_ctrl_hops": partial_spearman(
                                   g[metric], g["terminal_accuracy"], g["hops"])})
corr_task_df = pd.DataFrame(corr_task_rows)
corr_task_df.to_csv(os.path.join(AN, "closure_vs_terminal_accuracy_task_level.csv"), index=False)
corr_task_cell = corr_task_df.groupby(["protocol", "arm", "metric"]).agg(
    rho_mean=("spearman_rho", "mean"), rho_sd=("spearman_rho", "std"),
    n_seeds=("spearman_rho", "size"),
    n_neg_seeds=("spearman_rho", lambda s: int((s < 0).sum())),
    partial_rho_mean=("partial_rho_ctrl_hops", "mean"),
).reset_index()
corr_task_cell.to_csv(os.path.join(AN, "closure_vs_terminal_accuracy_task_by_cell.csv"), index=False)

# (3) contemporaneous accuracy at every boundary (class-level): closure metric vs accuracy_at_boundary
contemp_rows = []
for (run, proto, arm, seed, k), g in cls.groupby(["run", "protocol", "arm", "seed", "boundary"]):
    for metric in ["d_mu", "cov_fro", "bures_norm", "sw1_norm", "dmargin_cont_minus_proj"]:
        rho, p = spearman(g[metric], g["accuracy_at_boundary"])
        rho_p = partial_spearman(g[metric], g["accuracy_at_boundary"], g["hops"])
        contemp_rows.append({"run": run, "protocol": proto, "arm": arm, "seed": seed,
                             "boundary": k, "metric": metric, "n": len(g),
                             "spearman_rho": rho, "partial_rho_ctrl_hops": rho_p})
contemp_df = pd.DataFrame(contemp_rows)
contemp_df.to_csv(os.path.join(AN, "closure_vs_contemporaneous_accuracy.csv"), index=False)
contemp_cell = contemp_df.groupby(["protocol", "arm", "metric"]).agg(
    rho_mean=("spearman_rho", "mean"), rho_sd=("spearman_rho", "std"),
    n_boundary_runs=("spearman_rho", "size"),
    n_neg=("spearman_rho", lambda s: int((s < 0).sum())),
    partial_rho_mean=("partial_rho_ctrl_hops", "mean"),
    partial_rho_sd=("partial_rho_ctrl_hops", "std"),
).reset_index()
contemp_cell.to_csv(os.path.join(AN, "closure_vs_contemporaneous_accuracy_by_cell.csv"), index=False)

# ============================================================================
# Paired C016-B0 and C017-B0 effects per protocol/seed/task
# ============================================================================
paired_rows = []
for proto in PROTOS:
    for seed in (0, 1, 2):
        base_t = fin_task_old[(fin_task_old["protocol"] == proto) & (fin_task_old["seed"] == seed)
                              & (fin_task_old["arm"] == "B0-H6WEIGHT")].set_index("birth")
        base_c = canon_task[(canon_task["protocol"] == proto) & (canon_task["seed"] == seed)
                            & (canon_task["arm"] == "B0-H6WEIGHT")
                            & (canon_task["boundary"] == (9 if proto == "P0" else 19))].set_index("task")
        for cand in ("C016", "C017"):
            cand_t = fin_task_old[(fin_task_old["protocol"] == proto) & (fin_task_old["seed"] == seed)
                                  & (fin_task_old["arm"] == cand)].set_index("birth")
            cand_c = canon_task[(canon_task["protocol"] == proto) & (canon_task["seed"] == seed)
                                & (canon_task["arm"] == cand)
                                & (canon_task["boundary"] == (9 if proto == "P0" else 19))].set_index("task")
            for b in sorted(set(base_c.index) | set(cand_c.index)):
                rec = {"protocol": proto, "seed": seed, "comparison": f"{cand}-B0",
                       "task": int(b), "hops_remaining": int((9 if proto == "P0" else 19) - b),
                       "acc_B0": float(base_c.loc[b, "terminal_accuracy"]) if b in base_c.index else float("nan"),
                       "acc_cand": float(cand_c.loc[b, "terminal_accuracy"]) if b in cand_c.index else float("nan"),
                       "delta_terminal_acc": float(cand_c.loc[b, "terminal_accuracy"] - base_c.loc[b, "terminal_accuracy"])
                       if (b in base_c.index and b in cand_c.index) else float("nan")}
                for metric in ["d_mu", "cov_fro", "bures_norm", "sw1_norm",
                               "da_cycle_rel_proj", "dmargin_cont_minus_proj",
                               "dmargin_cf_minus_actual_cont"]:
                    if b in base_t.index and b in cand_t.index:
                        rec[f"B0_{metric}"] = float(base_t.loc[b, metric])
                        rec[f"cand_{metric}"] = float(cand_t.loc[b, metric])
                        rec[f"delta_{metric}"] = float(cand_t.loc[b, metric] - base_t.loc[b, metric])
                    else:
                        rec[f"B0_{metric}"] = float("nan")
                        rec[f"cand_{metric}"] = float("nan")
                        rec[f"delta_{metric}"] = float("nan")
                paired_rows.append(rec)
paired = pd.DataFrame(paired_rows)
paired.to_csv(os.path.join(AN, "paired_cand_vs_b0.csv"), index=False)
paired_summary = []
for (proto, comp), g in paired.groupby(["protocol", "comparison"]):
    rec = {"protocol": proto, "comparison": comp, "n_rows": len(g)}
    for col in ["delta_terminal_acc", "delta_d_mu", "delta_cov_fro", "delta_bures_norm",
                "delta_sw1_norm", "delta_dmargin_cont_minus_proj",
                "delta_dmargin_cf_minus_actual_cont", "delta_da_cycle_rel_proj"]:
        v = g[col].dropna()
        rec[f"{col}_n"] = int(len(v))
        rec[f"{col}_mean"] = float(v.mean()) if len(v) else float("nan")
        rec[f"{col}_sd"] = float(v.std()) if len(v) else float("nan")
        rec[f"{col}_frac_pos"] = float((v > 0).mean()) if len(v) else float("nan")
    for metric in ["delta_d_mu", "delta_cov_fro", "delta_bures_norm", "delta_sw1_norm",
                   "delta_dmargin_cont_minus_proj", "delta_dmargin_cf_minus_actual_cont"]:
        per_seed = [spearman(gg[metric], gg["delta_terminal_acc"])[0] for _, gg in g.groupby("seed")]
        rec[f"corr_delta_acc_vs_{metric}_per_seed"] = per_seed
        rec[f"corr_delta_acc_vs_{metric}_mean"] = float(np.nanmean(per_seed))
    paired_summary.append(rec)
paired_summary = pd.DataFrame(paired_summary)
paired_summary.to_csv(os.path.join(AN, "paired_cand_vs_b0_summary.csv"), index=False)

# canonical metric diffs cand-B0
metric_pairs = []
for proto in PROTOS:
    for seed in (0, 1, 2):
        b = canon_df[(canon_df["protocol"] == proto) & (canon_df["seed"] == seed) & (canon_df["arm"] == "B0-H6WEIGHT")].iloc[0]
        for cand in ("C016", "C017"):
            c = canon_df[(canon_df["protocol"] == proto) & (canon_df["seed"] == seed) & (canon_df["arm"] == cand)].iloc[0]
            for m in ["A_last", "A_inc", "F_last", "P_w"]:
                metric_pairs.append({"protocol": proto, "seed": seed, "comparison": f"{cand}-B0",
                                     "metric": m, "B0": float(b[m]), "cand": float(c[m]),
                                     "delta": float(c[m] - b[m])})
metric_pairs = pd.DataFrame(metric_pairs)
metric_pairs.to_csv(os.path.join(AN, "canonical_metric_pairs.csv"), index=False)
metric_pair_summary = metric_pairs.groupby(["protocol", "comparison", "metric"]).agg(
    cand_mean=("cand", "mean"), B0_mean=("B0", "mean"),
    delta_mean=("delta", "mean"), delta_sd=("delta", "std"),
    n_pos=("delta", lambda s: int((s > 0).sum())),
).reset_index()
metric_pair_summary.to_csv(os.path.join(AN, "canonical_metric_pairs_summary.csv"), index=False)

# ============================================================================
# Incremental information beyond R330 diagnostics
# ============================================================================
# task-boundary dataset for H6 runs k>=5 (archived R330 probe values verified)
h6 = task[(task["arm"].isin(["C016", "C017"])) & (task["boundary"] >= 5)
          & (task["r330_source"] == "archived_probe_json_verified")].copy()
# standardize features for interpretable comparison
feat_r330 = ["r330_support_error", "r330_mean_err", "r330_cov_err"]
feat_closure = ["d_mu", "cov_fro", "bures_norm", "sw1_norm"]
h6 = h6.dropna(subset=["accuracy_at_boundary"] + feat_r330 + feat_closure)
h6["run_code"] = pd.Categorical(h6["run"]).codes
# design matrices: intercept + run FE + controls + features
run_dummies = pd.get_dummies(h6["run"], drop_first=True).astype(float).to_numpy()
proto_dummy = (h6["protocol"] == "P3").astype(float).to_numpy()[:, None]
arm_dummy = (h6["arm"] == "C017").astype(float).to_numpy()[:, None]
ctrl = np.column_stack([h6["boundary"].to_numpy(float), h6["hops"].to_numpy(float)])
Z0 = np.column_stack([np.ones(len(h6)), run_dummies, proto_dummy, arm_dummy, ctrl,
                      h6[feat_r330].to_numpy(float)])
Z1 = np.column_stack([Z0, h6[feat_closure].to_numpy(float)])
names0 = (["intercept"] + [f"runFE_{i}" for i in range(run_dummies.shape[1])]
          + ["proto_P3", "arm_C017", "boundary", "hops"] + feat_r330)
names1 = names0 + feat_closure
m0 = ols_cluster(h6["accuracy_at_boundary"], Z0, h6["run"], names0)
m1 = ols_cluster(h6["accuracy_at_boundary"], Z1, h6["run"], names1,
                 subset_idx=list(range(len(names0), len(names1))))
# residual partial correlations controlling the base model (for a feature already
# in model0, the base excludes that feature's own column)
resid_y = h6["accuracy_at_boundary"].to_numpy(float) - Z0 @ np.linalg.lstsq(Z0, h6["accuracy_at_boundary"].to_numpy(float), rcond=None)[0]
partial_corr = {}
all_feats = feat_closure + feat_r330
for f in all_feats:
    drop_idx = [i for i, nm in enumerate(names0) if nm == f]
    keep_idx = [i for i in range(Z0.shape[1]) if i not in drop_idx]
    Zbase = Z0[:, keep_idx]
    b = np.linalg.lstsq(Zbase, h6[f].to_numpy(float), rcond=None)[0]
    rf = h6[f].to_numpy(float) - Zbase @ b
    ry = h6["accuracy_at_boundary"].to_numpy(float) - Zbase @ np.linalg.lstsq(
        Zbase, h6["accuracy_at_boundary"].to_numpy(float), rcond=None)[0]
    partial_corr[f] = float(np.corrcoef(rf, ry)[0, 1]) if (np.std(rf) > 0 and np.std(ry) > 0) else float("nan")
inc_h6 = {"dataset": "H6 task-boundary rows k>=5 (C016,C017)", "n_rows": int(len(h6)),
          "n_clusters": int(h6["run"].nunique()),
          "model0_r2": m0["r2"], "model0_adj_r2": m0["adj_r2"],
          "model1_r2": m1["r2"], "model1_adj_r2": m1["adj_r2"],
          "delta_r2": m1["r2"] - m0["r2"],
          "wald_F_closure_block": m1.get("wald_F"), "wald_p_closure_block": m1.get("wald_p"),
          "model0": m0, "model1": m1, "residual_corr_with_outcome": partial_corr}

# boundary-level secondary analysis (old-task mean accuracy at boundary k)
brows = []
for (run, proto, arm, seed, k), g in task[task["boundary"] >= 1].groupby(["run", "protocol", "arm", "seed", "boundary"]):
    acc_old = canon_task[(canon_task["run"] == run) & (canon_task["boundary"] == k) & (canon_task["task"] < k)]["accuracy"]
    brows.append({
        "run": run, "protocol": proto, "arm": arm, "seed": seed, "boundary": k,
        "old_mean_acc": float(acc_old.mean()),
        "d_mu": g["d_mu"].mean(), "cov_fro": g["cov_fro"].mean(),
        "bures_norm": g["bures_norm"].mean(), "sw1_norm": g["sw1_norm"].mean(),
        "da_cycle_rel_proj": g["da_cycle_rel_proj"].mean(),
        "r330_support_error": g["r330_support_error"].iloc[0],
        "r330_mean_err": g["r330_mean_err"].iloc[0],
        "r330_cov_err": g["r330_cov_err"].iloc[0],
        "r330_source": g["r330_source"].iloc[0],
    })
bdf = pd.DataFrame(brows)
bdf.to_csv(os.path.join(AN, "boundary_level_analysis.csv"), index=False)
h6b = bdf[(bdf["arm"].isin(["C016", "C017"])) & (bdf["boundary"] >= 5)
          & (bdf["r330_source"] == "archived_probe_json_verified")].dropna()
run_d = pd.get_dummies(h6b["run"], drop_first=True).astype(float).to_numpy()
ctrl_b = np.column_stack([h6b["boundary"].to_numpy(float),
                          (h6b["protocol"] == "P3").astype(float).to_numpy()[:, None],
                          (h6b["arm"] == "C017").astype(float).to_numpy()[:, None]])
Zb0 = np.column_stack([np.ones(len(h6b)), run_d, ctrl_b, h6b[feat_r330].to_numpy(float)])
Zb1 = np.column_stack([Zb0, h6b[feat_closure].to_numpy(float)])
mb0 = ols_cluster(h6b["old_mean_acc"], Zb0, h6b["run"],
                  ["intercept"] + [f"runFE_{i}" for i in range(run_d.shape[1])] + ["boundary", "proto_P3", "arm_C017"] + feat_r330)
mb1 = ols_cluster(h6b["old_mean_acc"], Zb1, h6b["run"], ["x"] * Zb1.shape[1],
                  subset_idx=list(range(Zb0.shape[1], Zb1.shape[1])))
inc_h6_boundary = {"dataset": "H6 boundary-level k>=5", "n_rows": int(len(h6b)),
                   "n_clusters": int(h6b["run"].nunique()),
                   "model0_r2": mb0["r2"], "model1_r2": mb1["r2"],
                   "delta_r2": mb1["r2"] - mb0["r2"],
                   "wald_F_closure_block": mb1.get("wald_F"), "wald_p_closure_block": mb1.get("wald_p")}

# supplementary with B0 included (recomputed R330-definition diagnostics)
allb = bdf[bdf["boundary"] >= 5].dropna(subset=["old_mean_acc"] + feat_r330 + feat_closure)
run_d2 = pd.get_dummies(allb["run"], drop_first=True).astype(float).to_numpy()
ctrl_b2 = np.column_stack([allb["boundary"].to_numpy(float),
                           (allb["protocol"] == "P3").astype(float).to_numpy()[:, None],
                           (allb["arm"] == "C016").astype(float).to_numpy()[:, None],
                           (allb["arm"] == "C017").astype(float).to_numpy()[:, None]])
Za0 = np.column_stack([np.ones(len(allb)), run_d2, ctrl_b2, allb[feat_r330].to_numpy(float)])
Za1 = np.column_stack([Za0, allb[feat_closure].to_numpy(float)])
ma0 = ols_cluster(allb["old_mean_acc"], Za0, allb["run"], ["x"] * Za0.shape[1])
ma1 = ols_cluster(allb["old_mean_acc"], Za1, allb["run"], ["x"] * Za1.shape[1],
                  subset_idx=list(range(Za0.shape[1], Za1.shape[1])))
inc_all_boundary = {"dataset": "all arms boundary-level k>=5 (B0 R330 diag recomputed)",
                    "n_rows": int(len(allb)), "n_clusters": int(allb["run"].nunique()),
                    "model0_r2": ma0["r2"], "model1_r2": ma1["r2"],
                    "delta_r2": ma1["r2"] - ma0["r2"],
                    "wald_F_closure_block": ma1.get("wald_F"),
                    "wald_p_closure_block": ma1.get("wald_p")}

# D o A cycle incremental check (task-level final boundary, H6 runs)
dfin = fin_task_old.dropna(subset=["da_cycle_rel_proj", "terminal_accuracy"] + feat_closure).copy()
run_d3 = pd.get_dummies(dfin["run"], drop_first=True).astype(float).to_numpy()
ctrl_d = np.column_stack([dfin["hops"].to_numpy(float),
                          (dfin["protocol"] == "P3").astype(float).to_numpy()[:, None],
                          (dfin["arm"] == "C017").astype(float).to_numpy()[:, None]])
Zd0 = np.column_stack([np.ones(len(dfin)), run_d3, ctrl_d, dfin[feat_closure].to_numpy(float)])
Zd1 = np.column_stack([Zd0, dfin[["da_cycle_rel_proj"]].to_numpy(float)])
md0 = ols_cluster(dfin["terminal_accuracy"], Zd0, dfin["run"], ["x"] * Zd0.shape[1])
md1 = ols_cluster(dfin["terminal_accuracy"], Zd1, dfin["run"], ["x"] * Zd1.shape[1],
                  subset_idx=list(range(Zd0.shape[1], Zd1.shape[1])))
cycle_corr = []
for (run, proto, arm, seed), g in dfin.groupby(["run", "protocol", "arm", "seed"]):
    rho_cov, _ = spearman(g["da_cycle_rel_proj"], g["cov_fro"])
    rho_bur, _ = spearman(g["da_cycle_rel_proj"], g["bures_norm"])
    rho_acc, _ = spearman(g["da_cycle_rel_proj"], g["terminal_accuracy"])
    rho_acc_part = partial_spearman(g["da_cycle_rel_proj"], g["terminal_accuracy"],
                                    np.column_stack([g["d_mu"], g["cov_fro"], g["bures_norm"], g["sw1_norm"]]))
    cycle_corr.append({"run": run, "protocol": proto, "arm": arm, "seed": seed,
                       "rho_cycle_vs_cov_fro": rho_cov, "rho_cycle_vs_bures": rho_bur,
                       "rho_cycle_vs_terminal_acc": rho_acc,
                       "partial_rho_cycle_vs_acc_ctrl_closure": rho_acc_part})
cycle_corr = pd.DataFrame(cycle_corr)
cycle_corr.to_csv(os.path.join(AN, "cycle_vs_closure_accuracy.csv"), index=False)
cycle_summary = {"task_final_ols_base_r2": md0["r2"], "task_final_ols_plus_cycle_r2": md1["r2"],
                 "delta_r2_cycle": md1["r2"] - md0["r2"],
                 "wald_F_cycle": md1.get("wald_F"), "wald_p_cycle": md1.get("wald_p"),
                 "corr_summary": cycle_corr.groupby(["protocol", "arm"]).agg(
                     rho_cycle_cov_mean=("rho_cycle_vs_cov_fro", "mean"),
                     rho_cycle_bures_mean=("rho_cycle_vs_bures", "mean"),
                     rho_cycle_acc_mean=("rho_cycle_vs_terminal_acc", "mean"),
                     partial_rho_acc_mean=("partial_rho_cycle_vs_acc_ctrl_closure", "mean"),
                     n_seeds=("rho_cycle_vs_terminal_acc", "size")).reset_index().to_dict(orient="records")}

# ============================================================================
# Calibration summary (for report)
# ============================================================================
cal_sum = L.load_json(os.path.join(OUT, "calibration", "qmc_calibration_summary.json"))
dnull_sum = L.load_json(os.path.join(OUT, "calibration", "design_null_summary.json"))
design_meta = L.load_json(os.path.join(OUT, "calibration", "qmc_design.json"))
parity_sum = L.load_json(os.path.join(OUT, "parity", "map_parity_summary.json"))
inp_ver = L.load_json(os.path.join(OUT, "manifest", "input_verification.json"))
c022_inv = L.load_json(os.path.join(OUT, "manifest", "c022_inventory.json"))

# ----------------------------------------------------------------------------
# Terminal-accuracy incremental regression (final boundary, task level)
# ----------------------------------------------------------------------------
tf = fin_task_old[fin_task_old["arm"].isin(["C016", "C017"])].dropna(
    subset=["terminal_accuracy"] + feat_r330 + feat_closure).copy()
tf_ctrl = np.column_stack([tf["hops"].to_numpy(float),
                           (tf["protocol"] == "P3").astype(float).to_numpy()[:, None],
                           (tf["arm"] == "C017").astype(float).to_numpy()[:, None]])
Zt0 = np.column_stack([np.ones(len(tf)), tf_ctrl, tf[feat_r330].to_numpy(float)])
Zt1 = np.column_stack([Zt0, tf[feat_closure].to_numpy(float)])
mt0 = ols_cluster(tf["terminal_accuracy"], Zt0, tf["run"],
                  ["intercept", "hops", "proto_P3", "arm_C017"] + feat_r330)
mt1 = ols_cluster(tf["terminal_accuracy"], Zt1, tf["run"],
                  ["intercept", "hops", "proto_P3", "arm_C017"] + feat_r330 + feat_closure,
                  subset_idx=list(range(Zt0.shape[1], Zt1.shape[1])))
raw_pooled = {m: spearman(tf[m], tf["terminal_accuracy"])[0] for m in feat_closure + feat_r330}
inc_terminal_h6 = {
    "dataset": "H6 task-level final boundary (old tasks, hops>=1)", "n_rows": int(len(tf)),
    "n_clusters": int(tf["run"].nunique()),
    "model0_r2": mt0["r2"], "model1_r2": mt1["r2"], "delta_r2": mt1["r2"] - mt0["r2"],
    "wald_F_closure_block": mt1.get("wald_F"), "wald_p_closure_block": mt1.get("wald_p"),
    "model0": mt0, "model1": mt1, "raw_pooled_spearman": raw_pooled,
}
# supplementary all arms (B0 R330 diagnostics recomputed)
tfa = fin_task_old.dropna(subset=["terminal_accuracy"] + feat_r330 + feat_closure).copy()
tfa_ctrl = np.column_stack([tfa["hops"].to_numpy(float),
                            (tfa["protocol"] == "P3").astype(float).to_numpy()[:, None],
                            (tfa["arm"] == "C016").astype(float).to_numpy()[:, None],
                            (tfa["arm"] == "C017").astype(float).to_numpy()[:, None]])
Zta0 = np.column_stack([np.ones(len(tfa)), tfa_ctrl, tfa[feat_r330].to_numpy(float)])
Zta1 = np.column_stack([Zta0, tfa[feat_closure].to_numpy(float)])
mta0 = ols_cluster(tfa["terminal_accuracy"], Zta0, tfa["run"], ["x"] * Zta0.shape[1])
mta1 = ols_cluster(tfa["terminal_accuracy"], Zta1, tfa["run"], ["x"] * Zta1.shape[1],
                   subset_idx=list(range(Zta0.shape[1], Zta1.shape[1])))
inc_terminal_all = {"dataset": "all arms task-level final boundary (B0 R330 recomputed)",
                    "n_rows": int(len(tfa)), "n_clusters": int(tfa["run"].nunique()),
                    "model0_r2": mta0["r2"], "model1_r2": mta1["r2"],
                    "delta_r2": mta1["r2"] - mta0["r2"],
                    "wald_F_closure_block": mta1.get("wald_F"),
                    "wald_p_closure_block": mta1.get("wald_p")}

# ----------------------------------------------------------------------------
# Confusion aggregation at final boundary
# ----------------------------------------------------------------------------
conf_dir = os.path.join(RES)
conf_agg = {}
conf_top_rows = []
for proto in PROTOS:
    for arm in ARMS:
        runs = [m for m in metas if m["protocol"] == proto and m["arm"] == arm]
        T = 10 if proto == "P0" else 20
        nc = 10 if proto == "P0" else 5
        n_seen = T * nc
        n_old = (T - 1) * nc
        for query in ("cont", "proj"):
            for readout in ("actual", "counterfactual_cont"):
                for scope, n in (("all", n_seen), ("old", n_old)):
                    mat = np.zeros((n, n), dtype=np.float64)
                    for m in runs:
                        p = os.path.join(conf_dir, f"confusion__{m['label']}.npz")
                        if not os.path.isfile(p):
                            continue
                        d = np.load(p)
                        key = f"k{T-1:02d}__{query}__{readout}__{scope}"
                        if key in d:
                            mat += d[key].astype(np.float64)
                    conf_agg[f"{proto}__{arm}__{query}__{readout}__{scope}"] = mat
                    if query in ("cont", "proj") and readout == "actual" and scope == "all":
                        for c in range(n):
                            row = mat[c]
                            tot = row.sum()
                            if tot <= 0:
                                continue
                            probs = row / tot
                            order = np.argsort(-probs)
                            for rank, j in enumerate(order[:4]):
                                if int(j) == c:
                                    continue
                                conf_top_rows.append({
                                    "protocol": proto, "arm": arm, "query": query,
                                    "true_class": c, "confused_class": int(j),
                                    "rate": float(probs[j]), "rank": int(rank),
                                })
                                if rank >= 3:
                                    break
np.savez_compressed(os.path.join(AN, "confusion_final_aggregated.npz"), **conf_agg)
pd.DataFrame(conf_top_rows).to_csv(os.path.join(AN, "confusion_final_top_confusions.csv"), index=False)

# ============================================================================
# Decision tree inputs (pre-registered rules)
# ============================================================================
# Level C readout divergence rule
c_hop1 = lvlC_hop[lvlC_hop["hops"] == 1].groupby(["protocol", "arm"])["median_margin_diff"].median()
readout_divergence = bool(
    (lvlC_cell["median_margin_diff_cont_minus_proj"] < 0).all()
    and all(abs(lvlC_cell.set_index(["protocol", "arm"]).loc[(p, a), "mean_margin_diff_cont_minus_proj"])
            > abs(c_hop1.get((p, a), 0.0)) for p in PROTOS for a in ARMS)
)
# Level 3 robust terminal link rule (task-level correlations + incremental R2)
task_cell = corr_task_cell.set_index(["protocol", "arm", "metric"])
def cell_rho(proto, arm, metric="cov_fro"):
    try:
        return float(task_cell.loc[(proto, arm, metric), "rho_mean"])
    except KeyError:
        return float("nan")
def cell_neg_seeds(proto, arm, metric="cov_fro"):
    try:
        return int(task_cell.loc[(proto, arm, metric), "n_neg_seeds"])
    except KeyError:
        return 0
sign_consistent = all(
    (cell_rho(p, a) < 0 and cell_neg_seeds(p, a) >= 2)
    for p in PROTOS for a in ("C016", "C017")
) and all(cell_rho(p, "B0-H6WEIGHT") < 0 for p in PROTOS)
mag_ok = any(abs(cell_rho(p, a)) >= 0.3 for p in PROTOS for a in ("C016", "C017"))
inc_ok = bool((inc_h6.get("delta_r2") or 0) > 0 and (inc_h6.get("wald_p_closure_block") or 1) < 0.05)
level3_supported = bool(sign_consistent and mag_ok and inc_ok)
if lvlA_supported and lvlB_supported and readout_divergence and level3_supported:
    branch = "all_three_levels_supported"
elif lvlA_supported and lvlB_supported and readout_divergence and not level3_supported:
    branch = "readout_divergence_without_robust_terminal_link"
elif lvlA_supported and lvlB_supported and not readout_divergence:
    branch = "moment_divergence_without_readout_divergence"
elif lvlA_supported and not lvlB_supported:
    branch = "nongaussianity_only_no_later_moment_divergence"
else:
    branch = "inconclusive_weak_or_noisy"

# detailed Level-3 components (transparency; the strict support rule requires robust direction)
raw_dir_h6 = bool(all(cell_rho(p, a) < 0 and cell_neg_seeds(p, a) >= 2 for p in PROTOS for a in ("C016", "C017")))
raw_dir_b0 = bool(all(cell_rho(p, "B0-H6WEIGHT") < 0 for p in PROTOS))
mag_ok_h6 = bool(any(abs(cell_rho(p, a)) >= 0.3 for p in PROTOS for a in ("C016", "C017")))
term_inc_ok = bool((inc_terminal_h6["delta_r2"] or 0) > 0 and (inc_terminal_h6.get("wald_p_closure_block") or 1) < 0.05)
term_coefs = inc_terminal_h6["model1"]["beta"]
cond_cov_bures_neg = bool(term_coefs.get("cov_fro", 0) < 0 and term_coefs.get("bures_norm", 0) < 0)
cond_dmu_sw1_neg = bool(term_coefs.get("d_mu", 0) < 0 and term_coefs.get("sw1_norm", 0) < 0)
paired_p3_cov = {}
for comp in ("C016-B0", "C017-B0"):
    row = paired_summary[(paired_summary["protocol"] == "P3") & (paired_summary["comparison"] == comp)]
    paired_p3_cov[comp] = float(row["corr_delta_acc_vs_delta_cov_fro_mean"].iloc[0]) if len(row) else float("nan")
paired_dir_expected = bool(all(v < 0 for v in paired_p3_cov.values()))
level3_supported = bool(raw_dir_h6 and mag_ok_h6 and term_inc_ok and cond_cov_bures_neg
                        and cond_dmu_sw1_neg and paired_dir_expected and raw_dir_b0)

verdict_inputs = {
    "null_sw1_norm_p95": null_p95, "null_sw1_norm_p99": null_p99,
    "null_skew_p99": null_skew_p99, "null_kurt_p99": null_kurt_p99,
    "floor_by_hop": floor_by_hop, "floor_thresholds_hop2plus": floor_thr,
    "level_a_supported": lvlA_supported,
    "level_a_rule": "all 6 protocol x arm cells: hop-1 fraction with sw1_norm > birth-Gaussian design-null p99 >= 0.10 (10x the 0.01 null rate) AND hop-1 mean skew_dim_absmean > null skew p99",
    "level_b_supported": lvlB_supported,
    "level_b_rule": "hop>=2 frac cov_fro or bures > identity-floor p95 >= 0.5 in all cells; final-boundary frac>=0.5 all cells; maxhop cov_fro median > hop2 in >=75% runs per cell",
    "readout_divergence": readout_divergence,
    "readout_rule": "final-boundary old-class median margin diff (cont-proj) < 0 in all 6 cells and |mean diff| > hop1 design-level |median diff|",
    "level3_supported": level3_supported,
    "level3_rule": ("all of: raw task-level rho(cov_fro, terminal acc) negative in all H6 cells (>=2/3 seeds) and in B0; "
                    "|rho|>=0.3 in some H6 cell; closure block adds terminal-accuracy R2 with cluster p<0.05 beyond R330 diagnostics; "
                    "conditional coefficients of cov_fro & bures_norm negative (compatible) and d_mu & sw1_norm negative; "
                    "paired P3 corr(delta_acc, delta_cov_fro) negative (reducing closure associated with accuracy gain)"),
    "incremental_beyond_r330": {"h6_task_boundary": inc_h6, "h6_boundary": inc_h6_boundary,
                                "all_boundary_supplementary": inc_all_boundary,
                                "h6_terminal_accuracy": inc_terminal_h6,
                                "all_terminal_accuracy_supplementary": inc_terminal_all},
    "cycle_incremental": cycle_summary,
    "level_b_final_hop2plus": lvlB_fin2.to_dict(orient="records"),
    "level_a_components": {"frac_ge_0.10_all_cells": lvlA_frac_ge_010,
                           "skew_gt_null_p99_all_cells": lvlA_skew_gt_null99,
                           "frac_ge_0.25_all_cells": lvlA_frac_ge_025},
    "level3_components": {
        "raw_task_level_direction_negative_h6_all_cells": raw_dir_h6,
        "raw_task_level_direction_negative_b0_both_protocols": raw_dir_b0,
        "raw_task_level_magnitude_ge_0.3_some_h6_cell": mag_ok_h6,
        "terminal_incremental_delta_r2": inc_terminal_h6["delta_r2"],
        "terminal_incremental_wald_p": inc_terminal_h6.get("wald_p_closure_block"),
        "terminal_incremental_ok": term_inc_ok,
        "conditional_cov_bures_negative": cond_cov_bures_neg,
        "conditional_dmu_sw1_negative": cond_dmu_sw1_neg,
        "paired_p3_corr_delta_acc_vs_delta_cov_fro": paired_p3_cov,
        "paired_p3_direction_expected_negative": paired_dir_expected,
    },
    "interpretation_branch": branch,
}

# ============================================================================
# Figures
# ============================================================================
plt.rcParams.update({"figure.dpi": 110, "font.size": 9, "axes.grid": True, "grid.alpha": 0.3})

# Fig 1: Level A SW1 vs hops
fig, ax = plt.subplots(figsize=(7, 4.2))
for proto in PROTOS:
    for arm in ARMS:
        sub = lvlA_hop[(lvlA_hop["protocol"] == proto) & (lvlA_hop["arm"] == arm)]
        ax.plot(sub["hops"], sub["sw1_median"], STYLES[proto], color=COLORS[arm], marker="o",
                ms=3, label=f"{proto} {arm}")
ax.axhline(null_p99, color="black", ls=":", lw=1.2, label="birth-Gaussian null p99")
ax.axhline(null_p95, color="gray", ls=":", lw=1.0, label="null p95")
ax.set_xlabel("transport hops (k - birth)")
ax.set_ylabel("normalized sliced-Wasserstein (median)")
ax.set_title("Level A: single-pushforward non-Gaussianity vs hops")
ax.legend(ncol=2, fontsize=7)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig1_level_a_sw1_by_hop.png"))
plt.close(fig)

# Fig 2: Level B closure metrics vs hops
fig, axes = plt.subplots(1, 3, figsize=(12, 3.8))
for ax, (metric, ylabel) in zip(axes, [("d_mu_median", "d_mu median"),
                                        ("cov_fro_median", "cov_fro median"),
                                        ("bures_norm_median", "bures_norm median")]):
    for proto in PROTOS:
        for arm in ARMS:
            sub = lvlB_hop[(lvlB_hop["protocol"] == proto) & (lvlB_hop["arm"] == arm)]
            ax.plot(sub["hops"], sub[metric], STYLES[proto], color=COLORS[arm], marker="o", ms=2.5,
                    label=f"{proto} {arm}")
    key = {"d_mu_median": "d_mu", "cov_fro_median": "cov_fro", "bures_norm_median": "bures_norm"}[metric]
    ax.axhline(floor_thr[key], color="black", ls=":", lw=1.1, label="identity-floor p95")
    ax.set_xlabel("hops")
    ax.set_ylabel(ylabel)
    ax.set_yscale("log")
    ax.set_title(ylabel)
axes[0].legend(fontsize=6, ncol=2)
fig.suptitle("Level B: continuous-vs-projected moment discrepancy vs hops (median)")
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig2_level_b_closure_by_hop.png"))
plt.close(fig)

# Fig 3: readout cont-proj differences vs hops
fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
for ax, (metric, title) in zip(axes, [("mean_margin_diff", "margin(cont) - margin(proj) under actual readout"),
                                       ("mean_hit_diff", "hit(cont) - hit(proj) under actual readout")]):
    for proto in PROTOS:
        for arm in ARMS:
            sub = lvlC_hop[(lvlC_hop["protocol"] == proto) & (lvlC_hop["arm"] == arm)]
            ax.plot(sub["hops"], sub[metric], STYLES[proto], color=COLORS[arm], marker="o", ms=2.5,
                    label=f"{proto} {arm}")
    ax.axhline(0.0, color="black", lw=0.8)
    ax.set_xlabel("hops")
    ax.set_title(title)
    ax.set_ylabel(metric)
axes[0].legend(fontsize=7, ncol=2)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig3_level_c_readout_cont_vs_proj_by_hop.png"))
plt.close(fig)

# Fig 4: final-boundary task-level closure vs terminal accuracy, small multiples
fig, axes = plt.subplots(2, 3, figsize=(12, 6.5), sharex=False)
for i, proto in enumerate(PROTOS):
    for j, arm in enumerate(ARMS):
        ax = axes[i, j]
        sub = fin_task_old[(fin_task_old["protocol"] == proto) & (fin_task_old["arm"] == arm)]
        for seed, g in sub.groupby("seed"):
            ax.scatter(g["cov_fro"], g["terminal_accuracy"], s=14, alpha=0.7, label=f"s{seed}")
        ax.set_title(f"{proto} {arm}: cov_fro vs terminal acc (tasks)")
        ax.set_xlabel("task-mean cov_fro (final boundary)")
        ax.set_ylabel("terminal accuracy (%)")
        ax.legend(fontsize=6)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig4_final_closure_vs_terminal_accuracy.png"))
plt.close(fig)

# Fig 5: paired candidate-B0 differences per task
fig, axes = plt.subplots(2, 2, figsize=(12, 6.5))
for i, proto in enumerate(PROTOS):
    for j, comp in enumerate(["C016-B0", "C017-B0"]):
        ax = axes[i, j]
        sub = paired[(paired["protocol"] == proto) & (paired["comparison"] == comp)]
        for seed, g in sub.groupby("seed"):
            ax.plot(g["task"], g["delta_terminal_acc"], marker="o", ms=3, alpha=0.75, label=f"s{seed}")
        ax.axhline(0, color="black", lw=0.8)
        ax.set_title(f"{proto} {comp}: terminal accuracy delta by task")
        ax.set_xlabel("task index")
        ax.set_ylabel("cand - B0 (pp)")
        ax.legend(fontsize=7)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig5_paired_cand_vs_b0_terminal_acc.png"))
plt.close(fig)

# Fig 6: calibration parity
fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
sizes = [512, 1024, 2048]
for n in sizes:
    vals_mu = cal[f"qmc{n}_z_mu_vs_saved"].dropna()
    vals_cov = cal[f"qmc{n}_z_cov_vs_saved"].dropna()
    axes[0].hist(vals_mu, bins=25, alpha=0.45, label=f"n={n} mean z={vals_mu.mean():.2f}")
    axes[1].hist(vals_cov, bins=25, alpha=0.45, label=f"n={n} mean z={vals_cov.mean():.2f}")
axes[0].axvline(3.0, color="black", ls=":")
axes[1].axvline(3.0, color="black", ls=":")
axes[0].set_title("QMC one-hop mean parity z (vs N=10000 MC variability)")
axes[1].set_title("QMC one-hop cov parity z (vs N=10000 MC variability)")
for ax in axes:
    ax.legend(fontsize=7)
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig6_calibration_parity_z.png"))
plt.close(fig)

# Fig 7: readout margin change vs terminal accuracy at final boundary
fig, axes = plt.subplots(2, 3, figsize=(12, 6.5))
for i, proto in enumerate(PROTOS):
    for j, arm in enumerate(ARMS):
        ax = axes[i, j]
        sub = fin_ro[(fin_ro["protocol"] == proto) & (fin_ro["arm"] == arm)]
        ax.scatter(sub["dmargin_cont_minus_proj"], sub["terminal_accuracy"], s=6, alpha=0.35)
        ax.axvline(0, color="black", lw=0.8)
        ax.set_title(f"{proto} {arm}: margin diff (cont-proj) vs terminal acc")
        ax.set_xlabel("margin(cont) - margin(proj)")
        ax.set_ylabel("terminal accuracy (%)")
fig.tight_layout()
fig.savefig(os.path.join(FIG, "fig7_margin_diff_vs_terminal_accuracy.png"))
plt.close(fig)

# ============================================================================
# Report numbers JSON
# ============================================================================
report_numbers = {
    "inputs": {
        "evidence_manifest_sha256": inp_ver["evidence_manifest"]["manifest_sha256"],
        "evidence_all_ok": inp_ver["evidence_manifest"]["all_ok"],
        "bundle_verification": inp_ver["bundle_verification"],
        "identity_all_ok": inp_ver["identity_verification"]["all_ok"],
        "c022_inventory": c022_inv,
        "map_parity": parity_sum,
        "design": design_meta,
    },
    "calibration": {
        "summary": cal_sum,
        "design_null": dnull_sum,
        "identity_floor_by_hop": floor_by_hop,
    },
    "level_a": {
        "cell": lvlA_cell.to_dict(orient="records"),
        "run": lvlA_run.to_dict(orient="records"),
        "supported": lvlA_supported,
    },
    "level_b": {
        "cell": lvlB_cell.to_dict(orient="records"),
        "final_cell": lvlB_fin.to_dict(orient="records"),
        "run": lvlB_run.to_dict(orient="records"),
        "supported": lvlB_supported,
    },
    "level_c": {
        "final_cell": lvlC_cell.to_dict(orient="records"),
        "run": lvlC_run.to_dict(orient="records"),
        "by_hop": lvlC_hop.to_dict(orient="records"),
        "readout_divergence": readout_divergence,
    },
    "performance": {
        "hop_vs_terminal_acc": hop_acc.to_dict(orient="records"),
        "class_level_corr_cell": corr_cell.to_dict(orient="records"),
        "task_level_corr_cell": corr_task_cell.to_dict(orient="records"),
        "contemporaneous_corr_cell": contemp_cell.to_dict(orient="records"),
        "paired_summary": paired_summary.to_dict(orient="records"),
        "canonical_metric_pairs_summary": metric_pair_summary.to_dict(orient="records"),
        "incremental_beyond_r330": verdict_inputs["incremental_beyond_r330"],
        "cycle_incremental": cycle_summary,
    },
    "verdict_inputs": verdict_inputs,
    "canonical_metrics": canon_df.to_dict(orient="records"),
    "run_summaries": [L.load_json(os.path.join(RES, f"run_summary__{m['label']}.json")) for m in metas],
}
L.write_json(os.path.join(OUT, "report_numbers.json"), report_numbers)
L.write_json(os.path.join(AN, "verdict_inputs.json"), verdict_inputs)
print(json.dumps({"branch": branch, "level_a": lvlA_supported, "level_b": lvlB_supported,
                  "readout_divergence": readout_divergence, "level3": level3_supported,
                  "delta_r2_closure_h6": inc_h6.get("delta_r2"),
                  "wald_p_closure_h6": inc_h6.get("wald_p_closure_block")}, indent=1))

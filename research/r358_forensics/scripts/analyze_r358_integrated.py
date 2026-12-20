#!/usr/bin/env python3
"""R358 Stage D: integrated boundary-dynamics summary, matched-class comparisons,
APG exposure verification, and exploratory accuracy-metric linkage."""
import csv, json, os
from collections import defaultdict
import numpy as np
from scipy.stats import spearmanr

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
R = os.path.join(ROOT, "research")
OUT = os.path.join(R, "r358_forensics", "outputs")


def mean(xs):
    xs = [x for x in xs if x is not None and np.isfinite(x)]
    return float(np.mean(xs)) if xs else None


def write_csv(path, rows):
    keys = list(dict.fromkeys(k for row in rows for k in row))
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


res = {}

# ---------- Stage A: stagewise 3-seed mean around onset ----------
stage = list(csv.DictReader(open(os.path.join(OUT, "stagewise_h6_minus_b0.csv"))))
by = defaultdict(list)
for r in stage:
    by[(r["protocol"], int(r["budget_ep"]), int(r["task_1based"]))].append(r)
stage_mean = []
for (proto, budget, task), rows in sorted(by.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])):
    def m(k):
        return float(np.mean([float(x[k]) for x in rows if x[k] not in ("", None)])) if any(x[k] not in ("", None) for x in rows) else None
    rec = {"protocol": proto, "budget_ep": budget, "task_1based": task, "n_seeds": len(rows),
           "old_classes_before": int(rows[0]["old_classes_before"]),
           "new_base_delta_pp": m("new_base_delta_pp"), "old_base_delta_pp": m("old_base_delta_pp"),
           "row_base_delta_pp": m("row_base_delta_pp"), "old_boundary_did_pp": m("old_boundary_did_pp"),
           "lebt_active_at_task": (task - 1) >= 5, "apg_active_at_task": (task - 1) >= 6}
    stage_mean.append(rec)
write_csv(os.path.join(OUT, "stagewise_mean_by_budget.csv"), stage_mean)
res["stagewise_mean"] = stage_mean

# ---------- APG exposure verification ----------
stb = json.load(open(os.path.join(OUT, "stageb_summary.json")))
exp_rows = []
for run, s in sorted(stb.items()):
    exp_rows.append({"run": run, "protocol": s["protocol"], "stage_ep": s["stage_ep"], "seed": s["seed"],
                     "apg_start_task_0based": s["apg_start_task_0based"],
                     "apg_first_active_task_0based": s["apg_first_active_task_0based"],
                     "apg_last_active_task_0based": s["apg_last_active_task_0based"],
                     "apg_active_task_count": s["apg_active_task_count"],
                     "derived_potential_routed_batches": s["derived_potential_routed_batches"],
                     "actual_routed_batches_total": s["routed_batches_total"],
                     "match": s["derived_potential_routed_batches"] == s["routed_batches_total"],
                     "op_refresh_count_total": s["op_refresh_count_total"],
                     "op_step_total": s["op_step_total"],
                     "lebt_start_task": s["lebt_start_task"], "lebt_onset": s["lebt_onset"],
                     "apg_onset": s["apg_onset"]})
write_csv(os.path.join(OUT, "apg_exposure_verification.csv"), exp_rows)
res["apg_exposure"] = exp_rows

# ---------- R346 matched old-class comparison ----------
r346 = json.load(open(os.path.join(OUT, "r346_boundary_metrics.json")))
b346 = {p: {int(x["task"]): x for x in r346["protocols"][p]["boundaries"]} for p in ("P0", "P3")}
matched346 = []
for k in range(1, 10):
    a = b346["P0"].get(k); b = b346["P3"].get(2 * k)
    if a is None or b is None:
        continue
    row = {"old_classes": 10 * k, "P0_boundary_task": k, "P3_boundary_task": 2 * k}
    for f in ("feature_shift_rel", "fit_rmse_cur_rel", "fit_mse_cur", "identity_disp_cur_rel",
              "gauss_mean_disp_rel", "gauss_cov_rel_fro", "map_disp_old_rel", "map_vs_post_mu_rel",
              "adapter_weight_rel_change", "P_A_fro", "P_A_change_fro"):
        row[f"P0_{f}"] = a.get(f); row[f"P3_{f}"] = b.get(f)
    matched346.append(row)
write_csv(os.path.join(OUT, "matched_amap_r346_10ep.csv"), matched346)
res["matched_r346"] = matched346

# R346 routed-only summary (t>=5)
r346_summary = {}
for p in ("P0", "P3"):
    rows = [x for x in r346["protocols"][p]["boundaries"] if x["routed"]]
    r346_summary[p] = {f: mean([x.get(f) for x in rows]) for f in
                       ("feature_shift_rel", "fit_rmse_cur_rel", "identity_disp_cur_rel", "gauss_mean_disp_rel",
                        "gauss_cov_rel_fro", "map_disp_old_rel", "map_vs_post_mu_rel", "adapter_weight_rel_change",
                        "P_A_fro", "P_A_change_fro", "P_A_eff_rank")}
res["r346_routed_summary"] = r346_summary

# ---------- R330 matched comparison and 3-seed tensor summaries ----------
r330 = json.load(open(os.path.join(OUT, "r330_boundary_metrics.json")))
runs = r330["runs"]
matched330 = []
for arm in ("C016", "C017"):
    s0p0 = {int(x["task"]): x for x in runs[f"P0_{arm}_s0"]["boundaries"]}
    s0p3 = {int(x["task"]): x for x in runs[f"P3_{arm}_s0"]["boundaries"]}
    for k in range(1, 10):
        a = s0p0.get(k); b = s0p3.get(2 * k)
        if a is None or b is None:
            continue
        row = {"arm": arm, "old_classes": 10 * k, "P0_boundary_task": k, "P3_boundary_task": 2 * k}
        for f in ("feature_shift_rel", "fit_rmse_cur_rel", "fit_mse_cur", "identity_disp_cur_rel",
                  "fit_rmse_old_rel", "identity_disp_old_rel",
                  "gauss_mean_disp_rel", "gauss_cov_rel_fro", "map_disp_old_rel", "map_vs_post_mu_rel",
                  "adapter_weight_rel_change", "P_A_fro", "P_A_change_fro"):
            row[f"P0_{f}"] = a.get(f); row[f"P3_{f}"] = b.get(f)
        matched330.append(row)
write_csv(os.path.join(OUT, "matched_amap_r330_30ep.csv"), matched330)
res["matched_r330"] = matched330

# 3-seed tensor summaries by protocol/arm, routed boundaries only
r330_summary = {}
for arm in ("C016", "C017"):
    for proto in ("P0", "P3"):
        rows = []
        for s in (0, 1, 2):
            rows += [x for x in runs[f"{proto}_{arm}_s{s}"]["boundaries"] if x["routed"]]
        r330_summary[f"{proto}_{arm}_routed"] = {
            "n_boundaries": len(rows),
            **{f: mean([x.get(f) for x in rows]) for f in
               ("gauss_mean_disp_rel", "gauss_cov_rel_fro", "map_disp_old_rel", "map_vs_post_mu_rel",
                "adapter_weight_rel_change", "P_A_fro", "P_A_change_fro")},
            "feature_shift_rel_seed0": mean([x.get("feature_shift_rel") for x in runs[f"{proto}_{arm}_s0"]["boundaries"] if x["routed"]]),
            "fit_rmse_cur_rel_seed0": mean([x.get("fit_rmse_cur_rel") for x in runs[f"{proto}_{arm}_s0"]["boundaries"] if x["routed"]]),
            "fit_rmse_old_rel_seed0": mean([x.get("fit_rmse_old_rel") for x in runs[f"{proto}_{arm}_s0"]["boundaries"] if x["routed"]]),
        }
res["r330_routed_summary"] = r330_summary

# ---------- class-age trend from R330 C016 seed0 (3-seed for gauss metrics) ----------
age_rows = []
for arm in ("C016", "C017"):
    for proto in ("P0", "P3"):
        # average age curves over seeds for gauss_mean_disp_rel and cov_rel
        byage = defaultdict(list); byage_cov = defaultdict(list)
        for s in (0, 1, 2):
            for b in runs[f"{proto}_{arm}_s{s}"]["boundaries"]:
                if not b["routed"]:
                    continue
                for a, v in b["age_mean_rel_disp"].items():
                    byage[int(a)].append(float(v))
                for a, v in b["age_cov_rel"].items():
                    byage_cov[int(a)].append(float(v))
        for a in sorted(byage):
            age_rows.append({"arm": arm, "protocol": proto, "age": a,
                             "gauss_mean_disp_rel_mean": float(np.mean(byage[a])),
                             "gauss_cov_rel_mean": float(np.mean(byage_cov[a])) if a in byage_cov else None})
write_csv(os.path.join(OUT, "r330_age_trend.csv"), age_rows)
res["r330_age_trend"] = age_rows

# ---------- Exploratory linkage to R330 stagewise accuracy (R340 canonical_task_accuracy) ----------
acc_path = os.path.join(R, "r340_gaussian_closure_audit", "analysis", "canonical_task_accuracy.csv")
link_rows = []
if os.path.isfile(acc_path):
    acc = list(csv.DictReader(open(acc_path)))
    # per run/boundary: mean accuracy over seen tasks at boundary k (k = stage row)
    acc_map = {}
    for r in acc:
        key = (r["run"], int(r["boundary"]))
        acc_map.setdefault(key, []).append(float(r["accuracy"]))
    # run names in R330 manifest map to bundle run keys
    man = json.load(open(os.path.join(R, "r330_evidence", "MANIFEST.json")))
    runkey = {(r["protocol"], r["arm"], int(r["seed"])): os.path.basename(r["run_root"]) for r in man["runs"]}
    for arm in ("C016", "C017"):
        for proto in ("P0", "P3"):
            K = 10 if proto == "P0" else 20
            for s in (0, 1, 2):
                rk = runkey.get((proto, arm, s)); bk = runkey.get((proto, "B0-H6WEIGHT", s))
                if rk is None or bk is None:
                    continue
                bmap = {int(x["task"]): x for x in runs[f"{proto}_{arm}_s{s}"]["boundaries"]}
                for k in range(1, K):
                    a_old = np.mean(acc_map.get((rk, k), [np.nan]))
                    b_old = np.mean(acc_map.get((bk, k), [np.nan]))
                    if not np.isfinite(a_old) or not np.isfinite(b_old):
                        continue
                    m = bmap.get(k, {})
                    link_rows.append({"arm": arm, "protocol": proto, "seed": s, "boundary_task": k,
                                      "old_mean_acc_h6": float(a_old), "old_mean_acc_b0": float(b_old),
                                      "delta_old_acc_pp": float(a_old - b_old),
                                      "feature_shift_rel": m.get("feature_shift_rel"),
                                      "fit_rmse_cur_rel": m.get("fit_rmse_cur_rel"),
                                      "gauss_mean_disp_rel": m.get("gauss_mean_disp_rel"),
                                      "gauss_cov_rel_fro": m.get("gauss_cov_rel_fro"),
                                      "map_disp_old_rel": m.get("map_disp_old_rel"),
                                      "map_vs_post_mu_rel": m.get("map_vs_post_mu_rel")})
    write_csv(os.path.join(OUT, "r330_boundary_accuracy_link.csv"), link_rows)
    # Spearman correlations pooled per arm/protocol (descriptive, small n)
    corr = {}
    for arm in ("C016", "C017"):
        for proto in ("P0", "P3"):
            rows = [x for x in link_rows if x["arm"] == arm and x["protocol"] == proto and x.get("gauss_mean_disp_rel") is not None]
            y = np.array([x["delta_old_acc_pp"] for x in rows])
            corr[f"{proto}_{arm}"] = {"n": len(rows)}
            for f in ("feature_shift_rel", "fit_rmse_cur_rel", "gauss_mean_disp_rel", "gauss_cov_rel_fro",
                      "map_disp_old_rel", "map_vs_post_mu_rel"):
                xs = [x.get(f) for x in rows]
                ok = [(a, b) for a, b in zip(xs, y) if a is not None and np.isfinite(a)]
                if len(ok) >= 5 and np.std([a for a, _ in ok]) > 0 and np.std([b for _, b in ok]) > 0:
                    corr[f"{proto}_{arm}"][f] = float(spearmanr([a for a, _ in ok], [b for _, b in ok])[0])
                else:
                    corr[f"{proto}_{arm}"][f] = None
    res["r330_accuracy_corr"] = corr

json.dump(res, open(os.path.join(OUT, "r358_integrated.json"), "w"), indent=1, sort_keys=True)

print("=== APG exposure verification ===")
for r in exp_rows:
    print(f" {r['run']}: active_tasks={r['apg_active_task_count']} derived={r['derived_potential_routed_batches']} actual={r['actual_routed_batches_total']} match={r['match']} refreshes={r['op_refresh_count_total']}")
print("=== R346 routed summary (10ep) ===")
for p, v in r346_summary.items():
    print(" ", p, {k: round(x, 4) if x is not None else None for k, x in v.items()})
print("=== R330 routed summary (30ep, 3-seed tensor / seed0 model) ===")
for k, v in r330_summary.items():
    print(" ", k, {kk: round(x, 4) if isinstance(x, float) else x for kk, x in v.items()})
print("=== matched R330 C016 seed0 (P0 vs P3 at same old classes) ===")
for r in matched330:
    if r["arm"] == "C016":
        print(f" C={r['old_classes']:2d} shift {r['P0_feature_shift_rel']:.3f}/{r['P3_feature_shift_rel']:.3f} fit {r['P0_fit_rmse_cur_rel']:.3f}/{r['P3_fit_rmse_cur_rel']:.3f} map_old {r['P0_map_disp_old_rel']:.3f}/{r['P3_map_disp_old_rel']:.3f} g_disp {r['P0_gauss_mean_disp_rel']:.3f}/{r['P3_gauss_mean_disp_rel']:.3f} cov {r['P0_gauss_cov_rel_fro']:.3f}/{r['P3_gauss_cov_rel_fro']:.3f}")
print("=== matched R346 (10ep) P0 vs P3 ===")
for r in matched346:
    def f(x): return "n/a" if x is None else f"{x:.3f}"
    print(f" C={r['old_classes']:2d} shift {f(r['P0_feature_shift_rel'])}/{f(r['P3_feature_shift_rel'])} fit {f(r['P0_fit_rmse_cur_rel'])}/{f(r['P3_fit_rmse_cur_rel'])} map_old {f(r['P0_map_disp_old_rel'])}/{f(r['P3_map_disp_old_rel'])} g_disp {f(r['P0_gauss_mean_disp_rel'])}/{f(r['P3_gauss_mean_disp_rel'])} cov {f(r['P0_gauss_cov_rel_fro'])}/{f(r['P3_gauss_cov_rel_fro'])}")
print("=== R330 accuracy correlations (descriptive) ===")
for k, v in res.get("r330_accuracy_corr", {}).items():
    print(" ", k, {kk: (round(x, 3) if isinstance(x, float) else x) for kk, x in v.items()})
print("=== stagewise 30ep mean around onset ===")
for r in stage_mean:
    if r["budget_ep"] == 30:
        print(f" {r['protocol']} t={r['task_1based']:2d} LEBT={int(r['lebt_active_at_task'])} APG={int(r['apg_active_at_task'])} row={r['row_base_delta_pp']:+.2f} new={r['new_base_delta_pp']:+.2f} old={r['old_base_delta_pp'] if r['old_base_delta_pp'] is None else round(r['old_base_delta_pp'],2)} did={r['old_boundary_did_pp'] if r['old_boundary_did_pp'] is None else round(r['old_boundary_did_pp'],2)}")

#!/usr/bin/env python3
"""R343 Stage 1 analysis: canonical metrics, paired contrasts, deployed-readout
telemetry, transport/hop diagnostics, resources. No training; append-only outputs.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

BASE = "/data/hxz/fsccl74_h6_autoresearch"
OUT = os.path.join(BASE, "r343_stage10_outputs")
ANA = os.path.join(OUT, "analysis")
os.makedirs(ANA, exist_ok=True)
REPO = os.path.join(BASE, "repo_r343_stage10")
sys.path.insert(0, os.path.join(REPO, "src"))
from official_metrics import compute_official_metrics  # noqa: E402


def load_json(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(c)
    return h.hexdigest()


def find_acc_tag(root):
    hs = glob.glob(os.path.join(root, "**", "acc_tag-*.txt"), recursive=True)
    if not hs:
        raise FileNotFoundError(root)
    hs.sort(key=os.path.getmtime)
    return hs[-1]


def read_cell(run_root, variant, proto, seed, is_b0=False):
    if is_b0:
        cands = glob.glob(os.path.join(BASE, "runs", "SCREEN10_20261213",
                                       f"B0-H6WEIGHT-{proto}_s{seed}_*_H6W10{proto}"))
    else:
        cands = glob.glob(os.path.join(run_root, f"H6-RESET_s{seed}_*_R343S10{variant}{proto}"))
    if not cands:
        raise FileNotFoundError(f"run dir {variant} {proto} s{seed}")
    d = sorted(cands)[-1]
    acc = find_acc_tag(d)
    mat = np.loadtxt(acc) * 100.0
    K = 10 if proto == "P0" else 20
    nc = 10 if proto == "P0" else 5
    if mat.shape != (K, K):
        raise ValueError(f"matrix shape {mat.shape}")
    met = compute_official_metrics(mat, [nc] * K)
    summ_p = os.path.join(d, "b0_summary.json" if is_b0 else "summary.json")
    summ = load_json(summ_p) if os.path.isfile(summ_p) else {}
    rec = {"variant": variant, "protocol": proto, "seed": int(seed), "run_dir": d,
           "acc_tag": acc, "acc_tag_sha256": sha(acc),
           "A_last": met["A_last"], "A_inc": met["A_inc"], "F_last": met["F_last"],
           "P_w": met["A_last"] + met["F_last"],
           "terminal": met["per_task_final_accuracy"],
           "matrix": mat.tolist(), "evaluator_version": met["metric_definition_version"],
           "summary_matches": all(abs(met[k] - float(summ[k])) < 1e-6
                                  for k in ("A_last", "A_inc", "F_last")) if summ else None}
    if not is_b0:
        rr = load_json(os.path.join(d, "run_record.json"))
        ident = load_json(os.path.join(d, "runtime_identity.json"))
        rec["commit"] = rr.get("commit")
        rec["source_manifest_sha256"] = rr.get("source_manifest_sha256")
        rec["run_config_hash"] = rr.get("run_config_hash")
        rec["quadrature_run_seed"] = ident.get("quadrature_run_seed")
        rec["quadrature_state_mode"] = ident.get("quadrature_state_mode")
        rec["Z_sha256"] = ident.get("Z_sha256")
        rec["pgq_diag"] = ident.get("pgq_diag_path")
        rec["pgq_eval_diag"] = ident.get("pgq_eval_diag_path")
    return rec


def jsonl(p):
    if not os.path.isfile(p):
        return []
    with open(p, encoding="utf-8") as fh:
        return [json.loads(x) for x in fh if x.strip()]


def main():
    manifest = load_json(os.path.join(OUT, "stage1_run_manifest_final.json"))
    cells = []
    b0 = []
    for proto in ("P0", "P3"):
        for seed in (0, 1, 2):
            b0.append(read_cell(None, "B0-H6WEIGHT", proto, seed, is_b0=True))
    for job in manifest["done"]:
        cells.append(read_cell(job["run_root"], job["variant"], job["protocol"], job["seed"]))
    cell_df = pd.DataFrame([{k: v for k, v in c.items() if k not in ("matrix", "terminal")}
                            for c in cells])
    cell_df.to_csv(os.path.join(ANA, "canonical_cells.csv"), index=False)
    with open(os.path.join(ANA, "canonical_cells_full.json"), "w", encoding="utf-8") as fh:
        json.dump({"cells": cells, "b0": b0}, fh, indent=1, sort_keys=True)

    # paired metric contrasts per protocol/seed
    rows = []
    b0map = {(c["protocol"], c["seed"]): c for c in b0}
    cmap = {(c["variant"], c["protocol"], c["seed"]): c for c in cells}
    for proto in ("P0", "P3"):
        for seed in (0, 1, 2):
            base = b0map[(proto, seed)]
            for m in ("A_last", "A_inc", "F_last", "P_w"):
                rows.append({"protocol": proto, "seed": seed, "metric": m,
                             "B0": base[m], "PGQ": cmap[("PGQ", proto, seed)][m],
                             "QMC_GC": cmap[("QMC-GC", proto, seed)][m],
                             "PGQ_minus_B0": cmap[("PGQ", proto, seed)][m] - base[m],
                             "QMC_GC_minus_B0": cmap[("QMC-GC", proto, seed)][m] - base[m],
                             "PGQ_minus_QMC_GC": cmap[("PGQ", proto, seed)][m]
                                                  - cmap[("QMC-GC", proto, seed)][m]})
    paired = pd.DataFrame(rows)
    paired.to_csv(os.path.join(ANA, "paired_canonical_deltas.csv"), index=False)
    summary = paired.groupby(["protocol", "metric"]).agg(
        mean=("PGQ_minus_QMC_GC", "mean"), sd=("PGQ_minus_QMC_GC", "std"),
        per_seed=("PGQ_minus_QMC_GC", list)).reset_index()
    summary.to_csv(os.path.join(ANA, "paired_canonical_summary.csv"), index=False)

    # per-task terminal accuracy deltas
    taskrows = []
    for proto in ("P0", "P3"):
        for seed in (0, 1, 2):
            b = b0map[(proto, seed)]["terminal"]
            p = cmap[("PGQ", proto, seed)]["terminal"]
            q = cmap[("QMC-GC", proto, seed)]["terminal"]
            for i in range(len(b)):
                taskrows.append({"protocol": proto, "seed": seed, "task": i,
                                 "B0": b[i], "PGQ": p[i], "QMC_GC": q[i],
                                 "PGQ_minus_B0": p[i] - b[i], "QMC_GC_minus_B0": q[i] - b[i],
                                 "PGQ_minus_QMC_GC": p[i] - q[i]})
    pd.DataFrame(taskrows).to_csv(os.path.join(ANA, "per_task_terminal.csv"), index=False)

    # deployed-readout telemetry aggregation
    tel_rows = []
    hop_rows = []
    for c in cells:
        proto, seed, variant = c["protocol"], c["seed"], c["variant"]
        nc = 10 if proto == "P0" else 5
        recs = [r for r in jsonl(c["pgq_eval_diag"]) if r.get("split") == "test"]
        for r in recs:
            k = int(r["stage"])
            pc = r.get("per_class", {})
            old_ids = [int(x) for x in pc if int(x) < int(r["n_old_stage"])]
            margins = [pc[str(i)]["margin_mean"] for i in old_ids]
            medians = [pc[str(i)]["margin_median"] for i in old_ids]
            tel_rows.append({
                "variant": variant, "protocol": proto, "seed": seed, "stage": k,
                "eval_task": int(r["eval_task"]), "readout_kind": r.get("readout_kind"),
                "lebt_active": r.get("lebt_active"), "lebt_scope": r.get("lebt_scope"),
                "beta": r.get("beta"), "hybrid_tasks": r.get("hybrid_tasks"),
                "n_old_stage": int(r["n_old_stage"]), "n_seen": int(r["n_seen"]),
                "n_samples": int(r["n_samples"]),
                "all_seen_acc": r.get("all_seen_acc"),
                "old_query_all_proto_acc": r.get("old_query_all_proto_acc"),
                "old_query_old_proto_acc": r.get("old_query_old_proto_acc"),
                "new_query_all_proto_acc": r.get("new_query_all_proto_acc"),
                "old_count": int(r.get("old_count", 0)), "new_count": int(r.get("new_count", 0)),
                "old_class_margin_mean": float(np.mean(margins)) if margins else None,
                "old_class_margin_median": float(np.median(medians)) if medians else None,
                "old_class_count": len(old_ids),
                "pred_sha256": r.get("pred_sha256"),
                "confusion": r.get("old_vs_new_confusion"),
            })
            for i in old_ids:
                h = k - i // nc
                hop_rows.append({
                    "variant": variant, "protocol": proto, "seed": seed, "stage": k,
                    "class": i, "birth": i // nc, "hops": h,
                    "margin_mean": pc[str(i)]["margin_mean"],
                    "margin_median": pc[str(i)]["margin_median"],
                    "correct": pc[str(i)]["correct"], "count": pc[str(i)]["count"],
                })
    # Stage-1 telemetry used an off-by-one stage index (len(task_offset)-1),
    # which marked every seen class as old. Recompute old/new ALL-prototype
    # accuracy from saved per-class counts using the correct trained-task index
    # (stage-1). Restricted old-prototype accuracy is not recoverable offline.
    corr = []
    for r in tel_rows:
        proto = r["protocol"]
        nc = 10 if proto == "P0" else 5
        t = int(r["stage"]) - 1
        n_old = max(0, t * nc)
        n_seen = int(r["n_seen"])
        # recover per-class counts from the original telemetry record
        rec = next((x for x in jsonl(next(c for c in cells if c["variant"] == r["variant"]
                                         and c["protocol"] == proto and c["seed"] == r["seed"])["pgq_eval_diag"])
                    if x.get("stage") == r["stage"] and x.get("eval_task") == r["eval_task"]
                    and x.get("split") == "test"), None)
        if rec is None:
            continue
        pc = rec.get("per_class", {})
        def agg(lo, hi):
            cc = [pc[str(i)] for i in range(lo, hi) if str(i) in pc]
            n = sum(int(x["count"]) for x in cc)
            return (sum(int(x["correct"]) for x in cc) / n if n else None), n
        old_acc, old_n = agg(0, n_old)
        new_acc, new_n = agg(n_old, n_seen)
        z = dict(r)
        z.update({"trained_task": t, "n_old_corrected": n_old,
                  "old_query_all_proto_acc_corrected": old_acc,
                  "new_query_all_proto_acc_corrected": new_acc,
                  "old_count_corrected": old_n, "new_count_corrected": new_n,
                  "old_query_old_proto_acc_corrected": None,
                  "correction_note": "post-hoc from per-class counts; live telemetry used stage=len(task_offset)-1"})
        corr.append(z)
    pd.DataFrame(corr).to_csv(os.path.join(ANA, "deployed_readout_telemetry_corrected.csv"), index=False)
    pd.DataFrame(tel_rows).to_csv(os.path.join(ANA, "deployed_readout_telemetry.csv"), index=False)
    pd.DataFrame(hop_rows).to_csv(os.path.join(ANA, "hop_class_diagnostics.csv"), index=False)

    # telemetry paired contrasts (PGQ - QMC-GC) per protocol/seed/stage
    td = pd.DataFrame(corr) if corr else pd.DataFrame(tel_rows)
    contrasts = []
    for (proto, seed, k), g in td.groupby(["protocol", "seed", "stage"]):
        p = g[g["variant"] == "PGQ"]
        q = g[g["variant"] == "QMC-GC"]
        if p.empty or q.empty:
            continue
        for col in ("old_query_all_proto_acc_corrected", "new_query_all_proto_acc_corrected",
                    "old_class_margin_mean"):
            contrasts.append({"protocol": proto, "seed": seed, "stage": k, "metric": col,
                              "PGQ": float(p[col].mean()), "QMC_GC": float(q[col].mean()),
                              "delta": float(p[col].mean() - q[col].mean())})
    pd.DataFrame(contrasts).to_csv(os.path.join(ANA, "paired_telemetry_deltas.csv"), index=False)

    # transport diagnostics + resource
    diag_rows = []
    for c in cells:
        for r in jsonl(c["pgq_diag"]):
            diag_rows.append({k: r.get(k) for k in (
                "mode", "task", "phase", "quadrature_seed", "N", "S", "Z_sha256",
                "cloud_count", "state_sha256", "host_rss_mb", "cuda_memory",
                "transport_wall_sec", "birth_wall_sec", "mapped_skew_absmean_mean",
                "mapped_kurt_absmean_mean", "mapped_jitter_count", "mapped_fallback_count",
                "variant", "protocol", "seed")} | {"variant": c["variant"],
                                                    "protocol": c["protocol"], "seed": c["seed"]})
    pd.DataFrame(diag_rows).to_csv(os.path.join(ANA, "transport_diagnostics.csv"), index=False)

    # identity consistency: Z seed/sha and birth/hop1 hashes across matched pairs
    ids = []
    for proto in ("P0", "P3"):
        for seed in (0, 1, 2):
            p = cmap[("PGQ", proto, seed)]
            q = cmap[("QMC-GC", proto, seed)]
            hp = jsonl(p["pgq_diag"])
            hq = jsonl(q["pgq_diag"])
            pb = next((r for r in hp if r.get("task") == 0 and r.get("phase") == "birth"), {})
            qb = next((r for r in hq if r.get("task") == 0 and r.get("phase") == "birth"), {})
            pa = next((r for r in hp if r.get("task") == 1 and r.get("phase") == "adapt"), {})
            qa = next((r for r in hq if r.get("task") == 1 and r.get("phase") == "adapt"), {})
            ids.append({"protocol": proto, "seed": seed,
                        "Z_sha_match": pb.get("Z_sha256") == qb.get("Z_sha256"),
                        "quad_seed_match": pb.get("quadrature_seed") == qb.get("quadrature_seed"),
                        "birth_class_hashes_match": pb.get("class_hashes") == qb.get("class_hashes"),
                        "hop1_class_hashes_match": pa.get("class_hashes") == qa.get("class_hashes"),
                        "commit": p.get("commit"), "source_manifest_sha256": p.get("source_manifest_sha256"),
                        "run_config_hash": p.get("run_config_hash"),
                        "qmc_run_config_hash": q.get("run_config_hash")})
    pd.DataFrame(ids).to_csv(os.path.join(ANA, "identity_consistency.csv"), index=False)

    # robust telemetry summaries (margin outliers are expected near decision boundaries)
    tdf = pd.DataFrame(contrasts)
    robust = tdf.groupby(["protocol", "metric"])["delta"].agg(
        n="size", mean="mean", median="median",
        q25=lambda x: float(x.quantile(0.25)), q75=lambda x: float(x.quantile(0.75)),
        min="min", max="max", frac_positive=lambda x: float((x > 0).mean())).reset_index()
    robust.to_csv(os.path.join(ANA, "paired_telemetry_robust.csv"), index=False)
    stage_tel = tdf.groupby(["protocol", "stage", "metric"])["delta"].agg(
        mean="mean", median="median", n="size").reset_index()
    stage_tel.to_csv(os.path.join(ANA, "stage_telemetry_deltas.csv"), index=False)

    # per-task terminal coverage (descriptive at 10ep, NOT a promotion gate)
    taskdf = pd.DataFrame(taskrows)
    cov = taskdf.groupby(["protocol", "task"]).agg(
        PGQ_minus_B0=("PGQ_minus_B0", "mean"),
        QMC_GC_minus_B0=("QMC_GC_minus_B0", "mean"),
        PGQ_minus_QMC_GC=("PGQ_minus_QMC_GC", "mean")).reset_index()
    for col in ("PGQ_minus_B0", "QMC_GC_minus_B0"):
        cov[f"n_seeds_pos_{col}"] = taskdf.groupby(["protocol", "task"])[col].apply(
            lambda x: int((x > 0).sum())).values
    cov.to_csv(os.path.join(ANA, "per_task_terminal_summary.csv"), index=False)

    # mechanism signature + resource summary
    ddf = pd.DataFrame(diag_rows)
    mech = {"birth_hop1_class_hash_pairs_all_match": bool(
        all(all(v for k, v in r.items() if k.endswith("_match")) for r in ids)),
        "hop2plus_state_hash_differs": int(sum(1 for c in cells
            for r in jsonl(c["pgq_diag"]) if r.get("phase") == "adapt" and int(r.get("task", 0)) >= 2)),
        "mapped_skew_by_stage": {p: {v: {int(r["task"]): r.get("mapped_skew_absmean_mean")
            for r in jsonl(next(c for c in cells if c["variant"] == v and c["protocol"] == p
                                and c["seed"] == 0)["pgq_diag"]) if r.get("phase") == "adapt"}
            for v in ("PGQ", "QMC-GC")} for p in ("P0", "P3")},
    }
    with open(os.path.join(OUT, "mechanism_signature.json"), "w", encoding="utf-8") as fh:
        json.dump(mech, fh, indent=1, sort_keys=True)
    res = ddf.groupby(["protocol", "variant"]).agg(
        n_boundaries=("task", "size"),
        transport_wall_mean=("transport_wall_sec", "mean"),
        transport_wall_max=("transport_wall_sec", "max"),
        host_rss_max=("host_rss_mb", "max")).reset_index()
    res.to_csv(os.path.join(ANA, "resource_summary.csv"), index=False)

    # verdict summary (directional only; no promotion)
    verdict = {"n_runs": len(cells), "n_failed": sum(1 for d in manifest["done"] if d["rc"] != 0),
               "per_protocol": {}}
    pd_summary = paired.groupby(["protocol", "metric"]).agg(
        delta_mean=("PGQ_minus_QMC_GC", "mean"),
        per_seed=("PGQ_minus_QMC_GC", list)).reset_index()
    for proto in ("P0", "P3"):
        sub = pd_summary[pd_summary["protocol"] == proto].set_index("metric")
        tel_sub = pd.DataFrame(contrasts)
        tel_sub = tel_sub[tel_sub["protocol"] == proto]
        verdict["per_protocol"][proto] = {
            "canonical_PGQ_minus_QMC_GC": {
                m: {"mean": float(sub.loc[m, "delta_mean"]),
                    "per_seed": [float(x) for x in sub.loc[m, "per_seed"]]}
                for m in sub.index},
            "telemetry_delta_mean": {str(k): float(v) for k, v in
                                     tel_sub.groupby("metric")["delta"].mean().items()},
            "old_all_acc_delta_seeds": [float(x) for x in
                                        tel_sub[tel_sub["metric"] == "old_query_all_proto_acc_corrected"]
                                        .groupby("seed")["delta"].mean().tolist()],
        }
    with open(os.path.join(OUT, "stage1_analysis.json"), "w", encoding="utf-8") as fh:
        json.dump(verdict, fh, indent=1, sort_keys=True)
    print(json.dumps({"n_runs": len(cells), "n_failed": verdict["n_failed"],
                      "identity_all_ok": all(all(v for k, v in r.items() if k.endswith("_match")) for r in ids)},
                     indent=1))


if __name__ == "__main__":
    main()

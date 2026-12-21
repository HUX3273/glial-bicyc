#!/usr/bin/env python3
"""R376 canonical metrics + LBMT/RMT diagnostics. Usage: analyze_r376.py 10|30"""
import csv
import glob
import json
import os
import sys

import numpy as np

BASE = "/data/hxz/fsccl74_h6_autoresearch"
REPO = os.path.join(BASE, "repo_r376")
RUNS = os.path.join(BASE, "r376_runs")
OUT = os.path.join(RUNS, "outputs")
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.join(REPO, "src"))
from official_metrics import compute_official_metrics  # noqa: E402

stage = sys.argv[1]
assert stage in ("10", "30")
VAR = "QMC-GC-C016-RMT-LBMT"
CANDIDATE_HEAD = "ad137371a1f37a85d02e3715cf90184cb2f39c4d"
BRAIN_BASE_HEAD = "a96bfcb7a1f7fde28a7800100fad6abb2df226dc"
CAP = 1e4

if stage == "10":
    cells = json.load(open(os.path.join(
        REPO, "research", "r354_rapg", "outputs", "canonical_cells_full.json")))
    TAGS = [("P0", 0, "R376_LBMT10_P0_s0"), ("P3", 0, "R376_LBMT10_P3_s0")]
else:
    cells = json.load(open(os.path.join(
        REPO, "research", "r354_rapg", "outputs", "canonical_cells_full_30ep.json")))
    TAGS = [(p, s, f"R376_30ep_{p}_s{s}")
            for p in ("P0", "P3") for s in (0, 1, 2)]


def b0_matrix(proto, seed):
    if stage == "10":
        c = next(x for x in cells if x.get("role") == "B0" and x.get("protocol") == proto)
    else:
        c = next(x for x in cells if x.get("role") == "B0"
                 and x.get("protocol") == proto and int(x.get("seed")) == seed)
    return np.array(c["matrix"], dtype=float), c


def mat_from(run_dir):
    fs = glob.glob(os.path.join(run_dir, "**", "acc_tag-*.txt"), recursive=True)
    fs.sort(key=os.path.getmtime)
    return np.loadtxt(fs[-1]) * 100.0, fs[-1]


def metrics(mat, nc):
    m = compute_official_metrics(mat, [nc] * mat.shape[0])
    return {k: float(m[k]) for k in ("A_last", "A_inc", "F_last")}, m


def diag_summary(run_dir, seed):
    p = os.path.join(run_dir, "diag", f"lebt_s{seed}.jsonl")
    recs = []
    if os.path.exists(p):
        recs = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
    tasks = []
    for r in recs:
        t = int(r.get("task"))
        item = {
            "task": t,
            "lbmt_active": r.get("lbmt_readout_margin_transport"),
            "lbmt_n_classes": r.get("lbmt_n_classes"),
            "lbmt_n_competitors": r.get("lbmt_n_competitors"),
            "lbmt_diag_complete": r.get("lbmt_diag_complete"),
            "r375_diag_complete": r.get("r375_diag_complete"),
            "old_basis_src": r.get("old_basis_src"),
            "old_basis_rank": r.get("old_basis_rank"),
            "r375_loss_scale": r.get("r375_loss_scale"),
            "lbmt_loss_scale": r.get("lbmt_loss_scale"),
        }
        tasks.append(item)
    elig = [t for t in tasks if t.get("lbmt_diag_complete") is True]
    lbmt = {}
    if elig:
        keys = ("lbmt_raw", "lbmt_scaled", "lbmt_scale", "lbmt_class_loss_mean",
                "lbmt_class_loss_std", "lbmt_class_loss_max", "lbmt_margin_abs_error")
        for k in keys:
            vals = [t["lbmt_loss_scale"][k]["mean"] for t in elig if t.get("lbmt_loss_scale")]
            lbmt[k] = {
                "mean": float(np.mean(vals)),
                "min": float(np.min(vals)),
                "max": float(np.max(vals)),
                "per_task_mean": {str(t["task"]): t["lbmt_loss_scale"][k]["mean"]
                                  for t in elig if t.get("lbmt_loss_scale")},
            }
        lbmt["n_batches_per_task"] = {
            str(t["task"]): t["lbmt_loss_scale"]["lbmt_raw"]["n"]
            for t in elig if t.get("lbmt_loss_scale")}
        rmt = [t for t in elig if t.get("r375_loss_scale")]
        for k in ("r375_loss", "r375_ang_scale", "r375_rad_scale", "r375_ang_raw",
                  "r375_rad_raw", "r375_mse_ref"):
            vals = [t["r375_loss_scale"][k]["mean"] for t in rmt if k in t["r375_loss_scale"]]
            lbmt.setdefault("rmt", {})[k] = {
                "mean": float(np.mean(vals)), "min": float(np.min(vals)),
                "max": float(np.max(vals)),
            }
    # first eligible incremental task (0-based task index 5)
    first_elig = next((t for t in tasks if t["task"] == 5), None)
    return {
        "diag_path": p,
        "n_records": len(recs),
        "tasks": tasks,
        "eligible_tasks": [t["task"] for t in elig],
        "all_eligible_complete": len(elig) == len([t for t in tasks if t["task"] >= 5]),
        "first_eligible": first_elig,
        "lbmt_summary": lbmt,
        "cap_saturated": bool(elig and any(
            t["lbmt_loss_scale"]["lbmt_scale"]["last"] >= 0.99 * CAP
            or t["lbmt_loss_scale"]["lbmt_scale"]["mean"] >= 0.99 * CAP
            for t in elig if t.get("lbmt_loss_scale"))),
        "any_nonfinite": bool(elig and any(
            not np.isfinite(v) for t in elig
            for v in [t["lbmt_loss_scale"][k]["mean"] for k in (
                "lbmt_raw", "lbmt_scaled", "lbmt_scale", "lbmt_class_loss_mean",
                "lbmt_class_loss_std", "lbmt_class_loss_max", "lbmt_margin_abs_error")]
            if t.get("lbmt_loss_scale"))),
    }


records = []
diag_records = {}
for proto, seed, tag in TAGS:
    nc = 10 if proto == "P0" else 5
    mf = os.path.join(RUNS, f"manifest_stage{1 if stage == '10' else 2}_{tag}.json")
    man = json.load(open(mf))
    run_dir = man["run_dir"]
    assert run_dir, (tag, mf)
    cm, cp = mat_from(run_dir)
    bm, bcell = b0_matrix(proto, seed)
    cmt, cm_full = metrics(cm, nc)
    bmt, bm_full = metrics(bm, nc)
    delta = {k: cmt[k] - bmt[k] for k in cmt}
    pw = float(np.max(cm, axis=0).mean())
    b0pw = float(np.max(bm, axis=0).mean())
    diag_c = float(np.mean(np.diag(cm)))
    diag_b = float(np.mean(np.diag(bm)))
    term_delta = cm[-1] - bm[-1]
    diag_delta = np.diag(cm) - np.diag(bm)
    ident = {
        "h6_variant": None, "seed": None, "lambda_bi": None,
        "runtime_commit": None, "base_config_hash": None, "run_config_hash": None,
        "quadrature_state_mode": None, "quadrature_run_seed": None,
        "env_variant": None, "env_run_seed": None,
        "source_manifest_sha256": None, "acc_tag_sha256": None,
        "identity_ok": False,
    }
    rid_path = os.path.join(run_dir, "runtime_identity.json")
    if os.path.exists(rid_path):
        rid = json.load(open(rid_path))
        ident.update({k: rid.get(k) for k in (
            "h6_variant", "seed", "lambda_bi", "runtime_commit", "base_config_hash",
            "run_config_hash", "quadrature_state_mode", "quadrature_run_seed")})
        ident["runtime_commit_matches_fix"] = rid.get("runtime_commit") == CANDIDATE_HEAD
    envp = os.path.join(run_dir, "env.json")
    if os.path.exists(envp):
        env = json.load(open(envp))
        ident["env_variant"] = env.get("GLIA_H6_VARIANT")
        ident["env_run_seed"] = env.get("GLIA_H6_RUN_SEED")
    smp = os.path.join(run_dir, "source_manifest.json")
    if os.path.exists(smp):
        ident["source_manifest_sha256"] = json.load(open(smp)).get("manifest_sha256")
    sump = os.path.join(run_dir, "summary.json")
    if os.path.exists(sump):
        ident["acc_tag_sha256"] = json.load(open(sump)).get("acc_tag_sha256")
    ident["identity_ok"] = bool(
        ident["h6_variant"] == VAR and ident["seed"] == seed
        and abs(float(ident["lambda_bi"] or 0) - 2.95) < 1e-9
        and ident["env_variant"] == VAR and str(ident["env_run_seed"]) == str(seed)
        and ident.get("runtime_commit_matches_fix", False)
        and ident["quadrature_state_mode"] == "qmc_gaussian_closure"
        and ident["quadrature_run_seed"] is not None
        and int(ident["quadrature_run_seed"]) == seed)
    diag = diag_summary(run_dir, seed)
    diag_records[tag] = diag
    rec = {
        "stage": stage, "protocol": proto, "seed": seed, "tag": tag,
        "run_dir": run_dir, "matrix_path": cp, "log": man.get("log"),
        "rc": man.get("rc"), "elapsed_sec": man.get("elapsed_sec"),
        "candidate_metrics": cmt, "B0_metrics": bmt, "delta": delta,
        "candidate_P_w": pw, "B0_P_w": b0pw, "delta_P_w": pw - b0pw,
        "delta_identity_F_eq_Pw_minus_A": abs(delta["F_last"] - ((pw - b0pw) - delta["A_last"])) < 1e-9,
        "diagonal": diag_c, "B0_diagonal": diag_b, "delta_diagonal": diag_c - diag_b,
        "positive_tasks": int(np.sum(term_delta > 0)),
        "coverage_threshold": 8 if proto == "P0" else 16,
        "n_tasks": int(cm.shape[0]),
        "terminal_delta": [float(x) for x in term_delta],
        "diagonal_delta": [float(x) for x in diag_delta],
        "candidate_terminal": [float(x) for x in cm[-1]],
        "B0_terminal": [float(x) for x in bm[-1]],
        "candidate_diagonal_traj": [float(cm[i, i]) for i in range(cm.shape[0])],
        "B0_diagonal_traj": [float(bm[i, i]) for i in range(bm.shape[0])],
        "candidate_matrix": cm.tolist(), "B0_matrix": bm.tolist(),
        "identity": ident,
        "diagnostics": diag,
    }
    records.append(rec)

summary = {}
for proto in ("P0", "P3"):
    rs = [r for r in records if r["protocol"] == proto]
    summary[proto] = {}
    for k in ("A_last", "A_inc", "F_last", "delta_P_w", "delta_diagonal"):
        vals = [r["delta"][k] if k in r["delta"] else r[k] for r in rs]
        summary[proto][k] = {
            "values": vals,
            "mean": float(np.mean(vals)),
            "std": float(np.std(vals, ddof=1)) if len(vals) > 1 else None,
        }
    summary[proto]["coverage"] = {
        "values": [r["positive_tasks"] for r in rs],
        "threshold": rs[0]["coverage_threshold"],
        "n_tasks": rs[0]["n_tasks"],
    }
    summary[proto]["all_identity_ok"] = all(r["identity"]["identity_ok"] for r in rs)
    summary[proto]["all_rc_zero"] = all(r["rc"] == 0 for r in rs)
    summary[proto]["delta_identity_all_ok"] = all(
        r["delta_identity_F_eq_Pw_minus_A"] for r in rs)

sfx = "stage1" if stage == "10" else "stage2"
json.dump(records, open(os.path.join(OUT, sfx + "_records.json"), "w"),
          indent=1, sort_keys=True)
json.dump(summary, open(os.path.join(OUT, sfx + "_summary.json"), "w"),
          indent=1, sort_keys=True)
json.dump(diag_records, open(os.path.join(OUT, sfx + "_diag_summary.json"), "w"),
          indent=1, sort_keys=True)
with open(os.path.join(OUT, sfx + "_terminal_deltas.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["tag", "protocol", "seed", "task", "candidate_terminal", "B0_terminal",
                "terminal_delta", "candidate_diagonal", "B0_diagonal", "diagonal_delta"])
    for r in records:
        for i in range(r["n_tasks"]):
            w.writerow([r["tag"], r["protocol"], r["seed"], i,
                        round(r["candidate_terminal"][i], 4), round(r["B0_terminal"][i], 4),
                        round(r["terminal_delta"][i], 4),
                        round(r["candidate_diagonal_traj"][i], 4),
                        round(r["B0_diagonal_traj"][i], 4),
                        round(r["diagonal_delta"][i], 4)])
print(json.dumps(summary, indent=1, sort_keys=True))

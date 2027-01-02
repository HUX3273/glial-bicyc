"""Offline H6-PS v1 Gaussian Gate full forensics (strictly read-only).

Consumes diagnostic replay captures (evidence A + B) and computes:
  - strict numerical equivalence vs v1 Stage1 (acc_tag matrix, gate_state, sidecar ckpts)
  - evidence 1/2/3: per-class null q99 source decomposition, owned distributions,
    AUC / KS / overlap
  - evidence 5: five gate counterfactuals on real-image per-sample logits,
    with full canonical task matrices and old-class misactivation rates.

Run on server:
  /home/hxz/miniconda3/envs/jittor_env/bin/python analyze_full_forensics.py
"""
from __future__ import annotations

import csv
import glob
import json
import math
import os
import sys

import numpy as np
import torch

BASE = "/data/hxz/fsccl74_h6_autoresearch"
REPO = os.path.join(BASE, "repo_h6ps")
OUT = "/data/hxz/fsccl74_h6_autoresearch/h6ps_diag_runs/outputs"
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.join(REPO, "src"))
from official_metrics import compute_official_metrics

B0 = json.load(open(os.path.join(REPO, "tools", "autoresearch", "reference", "b0_10ep.json"), encoding="utf-8"))
V1_RESULTS = json.load(open(os.path.join(BASE, "h6ps_runs", "outputs", "stage1_results.json"), encoding="utf-8"))
EPS = 1e-8
LAMBDA = 0.5


def _load_pt(path):
    try:
        return torch.load(path, map_location="cpu", weights_only=False)
    except TypeError:
        return torch.load(path, map_location="cpu")


def _quantile(vals, q):
    if len(vals) == 0:
        return float("nan")
    return float(np.quantile(np.asarray(vals, dtype=np.float64), q))


def canon(mat, nc):
    m = compute_official_metrics(mat, [nc] * mat.shape[0])
    return {"A_last": float(m["A_last"]), "A_inc": float(m["A_inc"]), "F_last": float(m["F_last"])}


def cite_metrics(mat, b0m, proto):
    nc = 10 if proto == "P0" else 5
    K = mat.shape[0]
    cm, bb = canon(mat, nc), canon(b0m, nc)
    d = mat - b0m
    I = mat.diagonal() - b0m.diagonal()
    D = d[-1]
    R = (mat[-1] - mat.diagonal()) - (b0m[-1] - b0m.diagonal())
    n = 3 if proto == "P0" else 6
    return {
        "candidate_metrics": cm, "B0_metrics": bb,
        "signed_deltas": {"d_A_last": cm["A_last"] - bb["A_last"],
                          "d_A_inc": cm["A_inc"] - bb["A_inc"],
                          "d_F_last": bb["F_last"] - cm["F_last"]},
        "terminal_coverage": int(sum(x >= 0 for x in D)), "required_80": 8 if proto == "P0" else 16,
        "TailI": float(I[-n:].mean()), "TailD": float(D[-n:].mean()),
        "TailR": float(R[-n:].mean()),
        "TailCoverage": int(sum(x >= 0 for x in D[-n:])), "TailN": n,
        "I_j": I.tolist(), "D_j": D.tolist(), "R_j": R.tolist(),
    }


def _v1_paths(proto):
    tag = f"H6PS_10_{proto}_s0"
    rd = sorted(glob.glob(os.path.join(BASE, "runs", tag, "H6-RESET_s0_*")))[-1]
    acc = sorted(glob.glob(os.path.join(rd, "**", "acc_tag-*.txt"), recursive=True), key=os.path.getmtime)[-1]
    return rd, acc


def _diag_paths(proto):
    tag = f"H6PS_DIAG_10_{proto}_s0"
    rd = sorted(glob.glob(os.path.join(BASE, "runs", tag, "H6-RESET_s0_*")))[-1]
    acc = sorted(glob.glob(os.path.join(rd, "**", "acc_tag-*.txt"), recursive=True), key=os.path.getmtime)[-1]
    diag_root = os.path.join(BASE, "h6ps_diag_runs", tag)
    return rd, acc, diag_root


def analyze_gaussian(proto, diag_root):
    files = sorted(glob.glob(os.path.join(diag_root, "gaussian_t*_sc*.pt")))
    rows = []
    per_task_cov = {}
    per_class_records = {}
    for f in files:
        d = _load_pt(f)
        m = d["meta"]
        if m.get("reason") == "no_non_owned_classes":
            rows.append({
                "protocol": proto, "task": m["task_index"], "sidecar_index": m["sidecar_index"],
                "seen": m["seen_classes"], "n_owned": len(m["sidecar_class_ids"]), "n_non_owned": 0,
                "alpha": float("nan"), "gamma_pooled": float("nan"), "gamma_weak": float("nan"),
                "A": float("nan"), "valid": True, "parity_exact": True,
                "auc": float("nan"), "ks": float("nan"), "overlap_at_gamma": float("nan"),
                "top1_q99_frac": float("nan"), "max_null_class_q99": float("nan"),
                "median_null_class_q99": float("nan"), "min_owned_class_q50": float("nan"),
                "median_owned_class_q50": float("nan"), "max_owned_class_q50": float("nan"),
                "owned_classes_above_alpha": 0, "min_nearest_match_frac": float("nan"),
            })
            continue
        rows.append({
            "protocol": proto, "task": m["task_index"], "sidecar_index": m["sidecar_index"],
            "seen": m["seen_classes"], "n_owned": m["n_owned"], "n_non_owned": m["n_non_owned"],
            "alpha": m["null_q99"], "gamma_pooled": m["gamma_pooled"], "gamma_weak": m["gamma_weak"],
            "A": m["A"], "valid": m["parity"]["valid_match"], "parity_exact": m["parity"]["exact"],
            "auc": m["auc_owned_vs_null"], "ks": m["ks_owned_vs_null"],
            "overlap_at_gamma": m["overlap_at_gamma"],
            "top1_q99_frac": (max(m["top_null_tail_counts"].values()) / max(1, sum(m["top_null_tail_counts"].values())))
                              if m["top_null_tail_counts"] else float("nan"),
            "max_null_class_q99": max([v["q99"] for v in m["per_null_class"].values()] or [float("nan")]),
            "median_null_class_q99": _quantile([v["q99"] for v in m["per_null_class"].values()], 0.50),
            "min_owned_class_q50": min([v[50] for v in m["per_owned_class"].values()] or [float("nan")]),
            "median_owned_class_q50": _quantile([v[50] for v in m["per_owned_class"].values()], 0.50),
            "max_owned_class_q50": max([v[50] for v in m["per_owned_class"].values()] or [float("nan")]),
            "owned_classes_above_alpha": sum(1 for v in m["per_owned_class"].values() if v[50] > m["null_q99"]),
            "min_nearest_match_frac": min([v["nearest_gaussian_match_frac"] for v in m["per_null_class"].values()] or [float("nan")]),
        })
        if m["covariance_spectrum"] is not None:
            per_task_cov[m["task_index"]] = m["covariance_spectrum"]["summary"]
        per_class_records[(m["task_index"], m["sidecar_index"])] = {
            "per_null_class": m["per_null_class"],
            "per_owned_class": m["per_owned_class"],
            "top_null_tail_counts": m["top_null_tail_counts"],
            "non_owned_false_open_at_gamma": m["non_owned_false_open_at_gamma"],
        }
    with open(os.path.join(OUT, f"gaussian_boundary_{proto}.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    # per-generation-class null q99 decomposition (long form)
    null_rows = []
    for (t, sc), rec in per_class_records.items():
        for j, st in rec["per_null_class"].items():
            null_rows.append({"protocol": proto, "task": t, "sidecar": sc, "gen_class": j,
                              "n": st["n"], "q99": st["q99"], "median": st["median"],
                              "above_global_q99": st["above_global_q99"],
                              "nearest_gaussian_match_frac": st["nearest_gaussian_match_frac"]})
    with open(os.path.join(OUT, f"null_by_gen_class_{proto}.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(null_rows[0].keys()))
        w.writeheader(); w.writerows(null_rows)
    owned_rows = []
    for (t, sc), rec in per_class_records.items():
        for c, st in rec["per_owned_class"].items():
            owned_rows.append({"protocol": proto, "task": t, "sidecar": sc, "owned_class": c,
                               "q10": st[10], "q25": st[25], "q50": st[50],
                               "q75": st[75], "q90": st[90], "auc_vs_null": st["auc_vs_null"],
                               "ks_vs_null": st["ks_vs_null"]})
    with open(os.path.join(OUT, f"owned_by_class_{proto}.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(owned_rows[0].keys()))
        w.writeheader(); w.writerows(owned_rows)
    return rows, per_task_cov, per_class_records


def _cf_deltas(raw_logits, sc_recs, mode, per_class_alpha=None):
    """Return (B, n_classes) residual for a counterfactual mode."""
    B, n = raw_logits.shape
    out = torch.zeros((B, n), dtype=torch.float32)
    for s in sc_recs:
        A = float(s["A"]); cids = s["class_ids"]; r = s["r"]; g = s["g"]
        gu = s.get("g_unclamped")
        if mode == "v1":
            if not s.get("valid_gate", True):
                continue
            delta = LAMBDA * A * g.unsqueeze(1) * r
        elif mode == "gate_off":
            delta = LAMBDA * A * r
        elif mode == "no_global_reject_soft":
            if s.get("valid_gate", True):
                delta = LAMBDA * A * g.unsqueeze(1) * r
            else:
                gs = ((gu if gu is not None else torch.ones(B))).clamp(0.0, 1.0)
                delta = LAMBDA * A * gs.unsqueeze(1) * r
        elif mode == "no_global_reject_one":
            delta = LAMBDA * A * r
        elif mode == "per_class_gate":
            # per-owned-class threshold alpha_c = Q0.99(U_{t,c}); still min-over-nonowned u_t
            u = s.get("u")
            if u is None:
                continue
            if per_class_alpha is None:
                gs = g
            else:
                alphas = torch.tensor([per_class_alpha.get(c, float(s["alpha"])) for c in cids], dtype=torch.float32)
                gammas = torch.tensor([float(s["gamma"])] * len(cids), dtype=torch.float32)
                gs = ((u.unsqueeze(1) - alphas.unsqueeze(0)) /
                      (gammas.unsqueeze(0) - alphas.unsqueeze(0) + EPS)).clamp(0.0, 1.0)
            delta = LAMBDA * A * gs * r
        elif mode == "valid_margin_only_gate_off":
            delta = LAMBDA * A * r  # r already zero for invalid margin classes
        elif mode == "valid_margin_only_per_class_gate":
            u = s.get("u")
            if u is None:
                continue
            alphas = torch.tensor([per_class_alpha.get(c, float(s["alpha"])) for c in cids], dtype=torch.float32) \
                     if per_class_alpha else torch.full((len(cids),), float(s["alpha"]))
            gammas = torch.full((len(cids),), float(s["gamma"]))
            gs = ((u.unsqueeze(1) - alphas.unsqueeze(0)) /
                  (gammas.unsqueeze(0) - alphas.unsqueeze(0) + EPS)).clamp(0.0, 1.0)
            delta = LAMBDA * A * gs * r
        else:
            raise ValueError(mode)
        for k, cid in enumerate(cids):
            if 0 <= cid < n:
                out[:, cid] += delta[:, k]
    return out


def analyze_eval(proto, diag_root, per_class_records, v1_acc):
    K = 10 if proto == "P0" else 20
    nc = 10 if proto == "P0" else 5
    files = sorted(glob.glob(os.path.join(diag_root, "eval_call_*.pt")))
    test_files = [f for f in files if _load_pt(f)["split"] == "test"]
    if not test_files:
        return {"status": "UNAVAILABLE",
                "reason": "glial_mode=off for all matched 10ep tasks -> _evaluate_raw_gate never invoked -> zero eval_call captures; real-image counterfactuals require Brain authorization for an LEBT-active capture",
                "n_eval_call_files_total": len(files), "counterfactuals": {}}
    modes = ["v1", "gate_off", "no_global_reject_soft", "no_global_reject_one",
             "per_class_gate", "valid_margin_only_gate_off", "valid_margin_only_per_class_gate"]
    mats = {m: np.zeros((K, K), dtype=np.float64) for m in modes}
    counts = np.zeros(K, dtype=np.int64)
    old_misact = {m: {"old": 0, "old_total": 0} for m in modes}
    n_calls = 0
    for f in files:
        cap = _load_pt(f)
        if cap["split"] != "test":
            continue
        n_calls += 1
        t = int(cap["task"])
        batches = cap["batches"]
        raw = torch.cat([b["raw_logits"] for b in batches], dim=0)
        final = torch.cat([b["final_logits"] for b in batches], dim=0)
        target = torch.cat([b["target"] for b in batches], dim=0)
        # per-class alpha_c from synthetic owned-class null distribution at this task boundary
        per_class_alpha = {}
        for (tt, sc), rec in per_class_records.items():
            if tt != t:
                continue
            for c, st in rec["per_owned_class"].items():
                per_class_alpha[c] = st[50]  # gamma_c, used with u_t min-statistic
        # NOTE: alpha_c = Q0.99(U_{t,c}) stored in null_by_gen_class; load from gaussian file
        for gf in glob.glob(os.path.join(diag_root, f"gaussian_t{t:02d}_sc*.pt")):
            gd = _load_pt(gf)["meta"]
            for j, st in gd.get("per_null_class", {}).items():
                per_class_alpha[j] = st["q99"]
        sc_recs = batches[0]["sidecars"] if batches else []
        preds = {}
        for mode in modes:
            delta = _cf_deltas(raw, sc_recs, mode, per_class_alpha if "per_class" in mode else None)
            logits = final if mode == "v1" else (raw + delta)
            preds[mode] = logits.argmax(1)
        for mode in modes:
            hit = (preds[mode] == target).float().numpy()
            for lab in torch.unique(target).tolist():
                sel = (target == int(lab)).numpy()
                mats[mode][t, int(lab)] = float(hit[sel].mean())
            # old-class misactivation: true class < task_offset[t], predicted in later task classes
            old_sel = (target < (10 if proto == "P0" else 5 * t)).numpy()
            old_misact[mode]["old_total"] += int(old_sel.sum())
            old_misact[mode]["old"] += int(((preds[mode] != target) & torch.tensor(old_sel)).sum().item())
        counts[t] = int(target.numel())
    b0m = np.array(B0[proto]["0"]["matrix"], dtype=np.float64)
    v1_mat = np.loadtxt(v1_acc) * 100.0
    out = {"n_test_calls": n_calls, "n_samples_per_task": counts.tolist(),
           "v1_matrix_max_abs_diff": float(np.max(np.abs(mats["v1"] * 100.0 - v1_mat))) if n_calls else None,
           "counterfactuals": {}}
    for mode in modes:
        m = mats[mode] * 100.0
        c = cite_metrics(m, b0m, proto)
        c["old_class_error_rate"] = (old_misact[mode]["old"] / max(1, old_misact[mode]["old_total"]))
        out["counterfactuals"][mode] = c
    with open(os.path.join(OUT, f"counterfactual_matrix_{proto}.npz"), "wb") as f:
        np.savez_compressed(f, **{m: mats[m] * 100.0 for m in modes},
                            b0=b0m, v1_acc=v1_mat)
    return out


def main():
    summary = {"strict_equivalence": {}, "evidence_A": {}, "evidence_B_counterfactuals": {}}
    for proto in ("P0", "P3"):
        v1_rd, v1_acc = _v1_paths(proto)
        d_rd, d_acc, d_root = _diag_paths(proto)
        v1_m = np.loadtxt(v1_acc)
        d_m = np.loadtxt(d_acc)
        v1_man = json.load(open(os.path.join(v1_rd, "h6_ps", "manifest.json"), encoding="utf-8"))
        d_man = json.load(open(os.path.join(d_rd, "h6_ps", "manifest.json"), encoding="utf-8"))
        gate_keys = set(v1_man["gate_state"]) & set(d_man["gate_state"])
        gate_diffs = []
        for k in gate_keys:
            for field in ("alpha", "gamma", "A", "valid"):
                a, b = v1_man["gate_state"][k].get(field), d_man["gate_state"][k].get(field)
                if isinstance(a, bool) or isinstance(b, bool):
                    eq = (a == b)
                else:
                    eq = abs(float(a) - float(b)) <= 1e-12
                if not eq:
                    gate_diffs.append({"gate": k, "field": field, "v1": a, "diag": b})
        ckpt_diffs = []
        for a, b in zip(v1_man["sidecars"], d_man["sidecars"]):
            if a["sha256"] != b["sha256"]:
                ckpt_diffs.append({"task": a["task_index"], "v1": a["sha256"][:12], "diag": b["sha256"][:12]})
        equiv = {
            "acc_tag_shape_match": bool(v1_m.shape == d_m.shape),
            "acc_tag_max_abs_diff": float(np.max(np.abs(v1_m - d_m))),
            "acc_tag_exact": bool(np.array_equal(v1_m, d_m)),
            "gate_state_keys": len(gate_keys), "gate_diffs": gate_diffs,
            "sidecar_ckpt_count": len(d_man["sidecars"]), "ckpt_sha_diffs": ckpt_diffs,
            "v1_commit": v1_man.get("code_commit"), "diag_commit": d_man.get("code_commit"),
            "v1_manifest_sha": v1_man.get("source_manifest_sha256"),
            "diag_manifest_sha": d_man.get("source_manifest_sha256"),
        }
        equiv["strict_numerical_equivalence"] = bool(
            equiv["acc_tag_exact"] and not gate_diffs and not ckpt_diffs)
        summary["strict_equivalence"][proto] = equiv
        rows, cov, pcr = analyze_gaussian(proto, d_root)
        summary["evidence_A"][proto] = {
            "n_sidecar_boundaries": len(rows),
            "parity_all_exact": all(r["parity_exact"] for r in rows),
            "valid_gates": sum(1 for r in rows if r["valid"]),
            "auc_mean": float(np.nanmean([r["auc"] for r in rows])),
            "auc_median": float(np.nanmedian([r["auc"] for r in rows])),
            "top1_q99_frac_median": float(np.nanmedian([r["top1_q99_frac"] for r in rows])),
            "gamma_weak_above_alpha_count": sum(1 for r in rows if r["gamma_weak"] > r["alpha"]),
            "owned_classes_above_alpha_total": sum(r["owned_classes_above_alpha"] for r in rows),
            "covariance_spectrum_by_task": cov,
        }
        summary["evidence_B_counterfactuals"][proto] = analyze_eval(proto, d_root, pcr, v1_acc)
        print(proto, "EQUIV", equiv["strict_numerical_equivalence"],
              "acc_diff", equiv["acc_tag_max_abs_diff"], "gate_diffs", len(gate_diffs),
              "ckpt_diffs", len(ckpt_diffs), flush=True)
        for mode, c in summary["evidence_B_counterfactuals"][proto]["counterfactuals"].items():
            print("  CF", mode, json.dumps(c["signed_deltas"]), "cov", c["terminal_coverage"],
                  "TailI", round(c["TailI"], 2), "TailD", round(c["TailD"], 2),
                  "old_err", round(c["old_class_error_rate"], 4), flush=True)
    with open(os.path.join(OUT, "full_forensics_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=1, sort_keys=True)
    print("DONE")


if __name__ == "__main__":
    main()

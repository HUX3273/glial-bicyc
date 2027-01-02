#!/usr/bin/env python3
"""Read-only H6-PS v1 Gaussian gate forensic analysis from archived Stage1 artifacts.

No GPU, no training, no rerun, no candidate modification. Consumes only:
  gate_forensics/H6PS_10_{P0,P3}_s0/{manifest.json,telemetry.json,gate_state.pt}
  gate_forensics/stage1_results.json
"""
from __future__ import annotations

import csv
import json
import math
import os
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROTOS = ("P0", "P3")


def safe_float(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except Exception:
        return None


def analyze_proto(proto: str):
    d = ROOT / ("H6PS_10_%s_s0" % proto)
    man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    tel = json.loads((d / "telemetry.json").read_text(encoding="utf-8"))
    seen_final = 100  # final boundary has all 10 tasks x 10 classes (P0) or 20 x 5 (P3)
    gates = {frozenset(int(c) for c in json.loads(k)): v for k, v in man["gate_state"].items()}
    sidecars = man["sidecars"]
    gate_rows, margin_rows = [], []
    for idx, sc in enumerate(sidecars):
        key = frozenset(sc["class_ids"])
        g = gates.get(key, {})
        b = sc.get("b") or []
        q = sc.get("q") or []
        valid = sc.get("valid") or []
        gaps = [a - bb for bb, a, v in zip(b, q, valid) if v]
        gap_all = [a - bb for bb, a in zip(b, q)]
        mg = dict(safe_float(statistics.median(gaps)) if gaps else {"v": None})["v"] if False else (
            statistics.median(gaps) if gaps else None)
        alpha = safe_float(g.get("alpha")); gamma = safe_float(g.get("gamma")); A = safe_float(g.get("A"))
        gate_rows.append({
            "protocol": proto, "sidecar_index": idx, "class_ids": ";".join(map(str, sc["class_ids"])),
            "n_owned": len(sc["class_ids"]), "n_non_owned_final": seen_final - len(sc["class_ids"]),
            "alpha_q99_null": alpha, "gamma_q50_owned": gamma, "A_h6_scale": A,
            "gamma_minus_alpha": (gamma - alpha) if (alpha is not None and gamma is not None) else None,
            "gamma_over_alpha": (gamma / alpha) if (alpha not in (None, 0) and gamma is not None) else None,
            "gate_valid": bool(g.get("valid", False)), "reason": g.get("reason"),
            "null_false_open_frac": safe_float(g.get("null_false_open_frac")),
            "owned_open_frac": safe_float(g.get("owned_open_frac")),
            "param_count": sc.get("param_count"),
            "valid_margin_classes": int(sum(1 for v in valid if v)), "n_classes": len(valid),
            "median_valid_margin_gap": mg,
            "median_all_margin_gap": statistics.median(gap_all) if gap_all else None,
        })
        for j, (cid, bb, aa, vv) in enumerate(zip(sc["class_ids"], b, q, valid)):
            margin_rows.append({
                "protocol": proto, "sidecar_index": idx, "class_id": cid,
                "b_q95_neg": safe_float(bb), "q_q50_pos": safe_float(aa),
                "gap_q_minus_b": safe_float(aa - bb), "calibration_valid": bool(vv),
            })
    with open(ROOT / ("per_sidecar_gate_%s.csv" % proto), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(gate_rows[0].keys())); w.writeheader(); w.writerows(gate_rows)
    with open(ROOT / ("per_class_margin_%s.csv" % proto), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(margin_rows[0].keys())); w.writeheader(); w.writerows(margin_rows)

    tel_rows = []
    for rec in tel.get("records", []):
        tel_rows.append({
            "protocol": proto, "task_id": rec.get("task_id"),
            "num_seen_classes": rec.get("num_seen_classes"),
            "cov_max_cond": safe_float(rec.get("cov_max_cond")),
            "cov_median_cond": safe_float(rec.get("cov_median_cond")),
            "feature_effective_rank": safe_float(rec.get("feature_effective_rank")),
            "operator_ad_cond": safe_float(rec.get("operator_ad_cond")),
            "recency_logit_gap": safe_float(rec.get("recency_logit_gap")),
        })
    with open(ROOT / ("h6_telemetry_%s.csv" % proto), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(tel_rows[0].keys())); w.writeheader(); w.writerows(tel_rows)

    val_g = [r for r in gate_rows if r["gate_valid"]]
    a_all = [r["alpha_q99_null"] for r in gate_rows if r["alpha_q99_null"] is not None]
    g_all = [r["gamma_q50_owned"] for r in gate_rows if r["gamma_q50_owned"] is not None]
    A_all = [r["A_h6_scale"] for r in gate_rows if r["A_h6_scale"] is not None]
    gaps = [r["gamma_minus_alpha"] for r in gate_rows if r["gamma_minus_alpha"] is not None]
    covmax = [r["cov_max_cond"] for r in tel_rows if r["cov_max_cond"] is not None]
    covmed = [r["cov_median_cond"] for r in tel_rows if r["cov_median_cond"] is not None]
    frk = [r["feature_effective_rank"] for r in tel_rows if r["feature_effective_rank"] is not None]
    mgaps = [r["gap_q_minus_b"] for r in margin_rows if r["gap_q_minus_b"] is not None]
    return {
        "protocol": proto, "n_sidecars": len(gate_rows), "valid_gates": len(val_g),
        "valid_gate_indices": [r["sidecar_index"] for r in val_g],
        "alpha": {"min": min(a_all), "median": statistics.median(a_all), "max": max(a_all)},
        "gamma": {"min": min(g_all), "median": statistics.median(g_all), "max": max(g_all)},
        "A": {"min": min(A_all), "median": statistics.median(A_all), "max": max(A_all)},
        "gamma_minus_alpha": {"min": min(gaps), "median": statistics.median(gaps), "max": max(gaps)},
        "valid_gate_rows": val_g,
        "margin_calibration": {
            "total_classes": len(margin_rows), "valid_classes": sum(1 for r in margin_rows if r["calibration_valid"]),
            "median_gap": statistics.median(mgaps),
            "median_b": statistics.median([r["b_q95_neg"] for r in margin_rows if r["b_q95_neg"] is not None]),
            "median_q": statistics.median([r["q_q50_pos"] for r in margin_rows if r["q_q50_pos"] is not None]),
            "invalid_per_task": {str(idx): sum(1 for r in margin_rows
                                               if r["sidecar_index"] == idx and not r["calibration_valid"])
                                for idx in range(len(gate_rows))},
        },
        "h6_telemetry": {
            "n_records": len(tel_rows),
            "cov_max_cond": {"min": min(covmax), "median": statistics.median(covmax), "max": max(covmax)},
            "cov_median_cond": {"min": min(covmed), "median": statistics.median(covmed), "max": max(covmed)},
            "feature_effective_rank": {"min": min(frk), "median": statistics.median(frk), "max": max(frk)},
        },
    }


def main():
    out = {p: analyze_proto(p) for p in PROTOS}
    (ROOT / "forensics_summary.json").write_text(json.dumps(out, indent=1, sort_keys=True), encoding="utf-8")
    for p in PROTOS:
        s = out[p]
        print(p, "valid_gates", s["valid_gates"], "/", s["n_sidecars"],
              "alpha", {k: round(v, 2) for k, v in s["alpha"].items()},
              "gamma", {k: round(v, 2) for k, v in s["gamma"].items()},
              "A", {k: round(v, 2) for k, v in s["A"].items()},
              "margin_valid", s["margin_calibration"]["valid_classes"], "/", s["margin_calibration"]["total_classes"],
              "cov_max_cond", {k: round(v, 2) for k, v in s["h6_telemetry"]["cov_max_cond"].items()})
    print("CSVs and forensics_summary.json written to", ROOT)


if __name__ == "__main__":
    main()

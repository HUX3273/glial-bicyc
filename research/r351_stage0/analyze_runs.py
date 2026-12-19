#!/usr/bin/env python3
"""R351 Track A analysis: canonical metrics, deltas vs both controls, attribution."""
import glob
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

BASE = "/data/hxz/fsccl74_h6_autoresearch"
OUT = os.path.join(BASE, "r351_runs")
REPO = os.path.join(BASE, "repo_r343_stage10")
sys.path.insert(0, os.path.join(REPO, "src"))
from official_metrics import compute_official_metrics  # noqa: E402


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def find_run(root, tag):
    ds = glob.glob(os.path.join(root, f"H6-RESET_s0_*_{tag}"))
    return sorted(ds)[-1] if ds else None


def cell(run_dir, proto, role, arm):
    if not run_dir:
        return None
    tags = glob.glob(os.path.join(run_dir, "**", "acc_tag-*.txt"), recursive=True)
    if not tags:
        return {"role": role, "arm": arm, "protocol": proto, "status": "NO_ACC_TAG"}
    tags.sort(key=os.path.getmtime)
    acc = tags[-1]
    mat = np.loadtxt(acc) * 100.0
    K = 10 if proto == "P0" else 20
    nc = 10 if proto == "P0" else 5
    if mat.shape != (K, K):
        return {"role": role, "arm": arm, "protocol": proto, "status": "BAD_SHAPE", "shape": str(mat.shape)}
    met = compute_official_metrics(mat, [nc] * K)
    rr = os.path.join(run_dir, "run_record.json")
    rec = {"role": role, "arm": arm, "protocol": proto, "run_dir": run_dir,
           "acc_tag_sha256": sha(acc), "A_last": met["A_last"], "A_inc": met["A_inc"],
           "F_last": met["F_last"], "terminal": met["per_task_final_accuracy"],
           "matrix": mat.tolist(), "metric_version": met["metric_definition_version"]}
    if os.path.isfile(rr):
        r = json.load(open(rr))
        rec["commit"] = r.get("commit"); rec["source_manifest_sha256"] = r.get("source_manifest_sha256")
        rec["run_config_hash"] = r.get("run_config_hash")
    return rec


def main():
    manifest = json.load(open(os.path.join(OUT, "run_manifest.json")))
    runs = {}
    for d in manifest["done"]:
        runs[d["label"]] = d
    cells = []
    for arm in ("M0", "M1", "M2"):
        for proto in ("P0", "P3"):
            label = f"{arm}_{proto}_s0"
            d = runs.get(label)
            rd = find_run(os.path.join(BASE, "runs", f"R351_{arm}_s0"),
                          f"R351_{arm}_{proto}_s0") if d else None
            c = cell(rd, proto, "candidate", arm)
            if c: c["label"] = label; c["rc"] = d.get("rc") if d else None
            if c: cells.append(c)
    for proto in ("P0", "P3"):
        label = f"QMC_OFF_{proto}_s0"
        d = runs.get(label)
        rd = find_run(os.path.join(BASE, "runs", "R351_QMC_OFF_s0"),
                      f"R351_QMC_OFF_{proto}_s0") if d else None
        c = cell(rd, proto, "control_qmc", "off")
        if c: c["label"] = label; c["rc"] = d.get("rc") if d else None
        if c: cells.append(c)
        label = f"B0_{proto}_s0"
        d = runs.get(label)
        bdirs = glob.glob(os.path.join(BASE, "runs", "R351_B0_s0",
                                       f"B0-H6WEIGHT-{proto}_s0_*_R351_B0_{proto}_s0"))
        rd = sorted(bdirs)[-1] if bdirs else None
        c = cell(rd, proto, "control_b0", "official")
        if c: c["label"] = label; c["rc"] = d.get("rc") if d else None
        if c: cells.append(c)
    good = [c for c in cells if "A_last" in c]
    pd.DataFrame([{k: v for k, v in c.items() if k not in ("matrix", "terminal")} for c in good]).to_csv(
        os.path.join(OUT, "canonical_cells.csv"), index=False)
    json.dump(cells, open(os.path.join(OUT, "canonical_cells_full.json"), "w"), indent=1, sort_keys=True)

    rows = []
    for proto in ("P0", "P3"):
        q = next((c for c in good if c["role"] == "control_qmc" and c["protocol"] == proto), None)
        b = next((c for c in good if c["role"] == "control_b0" and c["protocol"] == proto), None)
        for arm in ("M0", "M1", "M2"):
            c = next((x for x in good if x["role"] == "candidate" and x["protocol"] == proto
                      and x["arm"] == arm), None)
            if not c or not q or not b:
                continue
            for m in ("A_last", "A_inc", "F_last"):
                rows.append({"protocol": proto, "arm": arm, "metric": m,
                             "candidate": c[m], "qmc_off": q[m], "b0": b[m],
                             "delta_vs_qmc": c[m] - q[m], "delta_vs_b0": c[m] - b[m]})
            for i in range(len(c["terminal"])):
                rows.append({"protocol": proto, "arm": arm, "metric": f"task{i}_final",
                             "candidate": c["terminal"][i], "qmc_off": q["terminal"][i],
                             "b0": b["terminal"][i],
                             "delta_vs_qmc": c["terminal"][i] - q["terminal"][i],
                             "delta_vs_b0": c["terminal"][i] - b["terminal"][i]})
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "deltas.csv"), index=False)
    summary = df[df["metric"].isin(["A_last", "A_inc", "F_last"])].groupby(["protocol", "arm", "metric"]).agg(
        candidate=("candidate", "first"), qmc_off=("qmc_off", "first"), b0=("b0", "first"),
        delta_vs_qmc=("delta_vs_qmc", "first"), delta_vs_b0=("delta_vs_b0", "first")).reset_index()
    summary.to_csv(os.path.join(OUT, "canonical_summary.csv"), index=False)
    print(json.dumps({"n_jobs": len(good), "n_failed": sum(1 for d in manifest["done"] if d["rc"] != 0)}, indent=1))
    print(summary.round(3).to_string(index=False))


if __name__ == "__main__":
    main()

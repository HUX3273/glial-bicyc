#!/usr/bin/env python3
"""R354 analysis: canonical metrics + 80% strict terminal coverage for RAPG."""
import glob, hashlib, json, os, sys
import numpy as np
import pandas as pd

BASE = "/data/hxz/fsccl74_h6_autoresearch"
OUT = os.path.join(BASE, "r354_runs")
REPO = os.path.join(BASE, "repo_r343_stage10")
sys.path.insert(0, os.path.join(REPO, "src"))
from official_metrics import compute_official_metrics  # noqa: E402


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def find_run(root, pat):
    ds = glob.glob(os.path.join(root, pat))
    return sorted(ds)[-1] if ds else None


def cell(run_dir, proto, role, flag):
    if not run_dir:
        return None
    tags = glob.glob(os.path.join(run_dir, "**", "acc_tag-*.txt"), recursive=True)
    if not tags:
        return {"status": "NO_ACC_TAG", "role": role, "flag": flag, "protocol": proto}
    tags.sort(key=os.path.getmtime)
    acc = tags[-1]
    mat = np.loadtxt(acc) * 100.0
    K = 10 if proto == "P0" else 20
    nc = 10 if proto == "P0" else 5
    met = compute_official_metrics(mat, [nc] * K)
    rec = {"role": role, "flag": flag, "protocol": proto, "run_dir": run_dir,
           "acc_tag_sha256": sha(acc), "A_last": met["A_last"], "A_inc": met["A_inc"],
           "F_last": met["F_last"], "matrix": mat.tolist(),
           "metric_version": met["metric_definition_version"]}
    rr = os.path.join(run_dir, "run_record.json")
    if os.path.isfile(rr):
        r = json.load(open(rr))
        rec.update({"commit": r.get("commit"),
                    "source_manifest_sha256": r.get("source_manifest_sha256"),
                    "run_config_hash": r.get("run_config_hash")})
    return rec


def coverage(cand, b0, proto):
    K = len(cand["matrix"])
    diffs = [cand["matrix"][K - 1][i] - b0["matrix"][K - 1][i] for i in range(K)]
    wins = sum(1 for x in diffs if x > 0)
    need = 8 if proto == "P0" else 16
    return diffs, wins, need, wins >= need


def main():
    cells = []
    for proto in ("P0", "P3"):
        for flag in ("on", "off"):
            rd = find_run(os.path.join(BASE, "runs", f"R354_RAPG_{flag}_s0"),
                          f"H6-RESET_s0_*_R354_RAPG_{flag}_{proto}_s0")
            c = cell(rd, proto, "candidate", flag)
            if c: cells.append(c)
    for proto in ("P0", "P3"):
        rd = find_run(os.path.join(BASE, "runs", "R351_B0_s0"),
                      f"B0-H6WEIGHT-{proto}_s0_*_R351_B0_{proto}_s0")
        c = cell(rd, proto, "B0", "b0")
        if c: cells.append(c)
    good = [c for c in cells if "A_last" in c]
    json.dump(cells, open(os.path.join(OUT, "canonical_cells_full.json"), "w"), indent=1, sort_keys=True)
    pd.DataFrame([{k: v for k, v in c.items() if k != "matrix"} for c in good]).to_csv(
        os.path.join(OUT, "canonical_cells.csv"), index=False)

    rows = []
    for proto in ("P0", "P3"):
        on = next((c for c in good if c["role"] == "candidate" and c["flag"] == "on" and c["protocol"] == proto), None)
        off = next((c for c in good if c["role"] == "candidate" and c["flag"] == "off" and c["protocol"] == proto), None)
        b0 = next((c for c in good if c["role"] == "B0" and c["protocol"] == proto), None)
        if not on:
            continue
        diffs, wins, need, cov_ok = coverage(on, b0, proto) if b0 else ([], 0, 0, False)
        for m in ("A_last", "A_inc", "F_last"):
            rows.append({"protocol": proto, "metric": m,
                         "ON": on[m], "OFF": off[m] if off else None,
                         "B0": b0[m] if b0 else None,
                         "ON_minus_OFF": (on[m] - off[m]) if off else None,
                         "ON_minus_B0": (on[m] - b0[m]) if b0 else None})
        rows.append({"protocol": proto, "metric": "coverage",
                     "ON": f"{wins}/{len(diffs)}", "OFF": "", "B0": "",
                     "ON_minus_OFF": "", "ON_minus_B0": f"need {need}/{len(diffs)}"})
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "canonical_summary.csv"), index=False)
    print(df.round(3).to_string(index=False))
    for proto in ("P0", "P3"):
        on = next((c for c in good if c["role"] == "candidate" and c["flag"] == "on" and c["protocol"] == proto), None)
        off = next((c for c in good if c["role"] == "candidate" and c["flag"] == "off" and c["protocol"] == proto), None)
        b0 = next((c for c in good if c["role"] == "B0" and c["protocol"] == proto), None)
        if on and b0:
            diffs, wins, need, cov_ok = coverage(on, b0, proto)
            print(f"\n{proto} coverage {wins}/{len(diffs)} (need {need}) ok={cov_ok}")
            print("  per-task diffs:", [round(x, 1) for x in diffs])
            print("  failing tasks (1-based):", [i + 1 for i, x in enumerate(diffs) if x <= 0])
            print(f"  {proto} ON A_last/A_inc/F_last/P_w:",
                  round(on["A_last"], 3), round(on["A_inc"], 3), round(on["F_last"], 3),
                  round(on["A_last"] + on["F_last"], 3))


if __name__ == "__main__":
    main()

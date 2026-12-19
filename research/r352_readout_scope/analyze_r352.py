#!/usr/bin/env python3
"""R352 analysis: canonical metrics, R351 raw comparison, dual telemetry, verdict."""
import glob, hashlib, json, os, sys
import numpy as np
import pandas as pd

BASE = "/data/hxz/fsccl74_h6_autoresearch"
OUT = os.path.join(BASE, "r352_runs")
REPO = os.path.join(BASE, "repo_r343_stage10")
sys.path.insert(0, os.path.join(REPO, "src"))
from official_metrics import compute_official_metrics  # noqa: E402


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def find_run(root, pat):
    ds = glob.glob(os.path.join(root, pat))
    return sorted(ds)[-1] if ds else None


def metrics_from_dir(run_dir, proto):
    if not run_dir:
        return None
    tags = glob.glob(os.path.join(run_dir, "**", "acc_tag-*.txt"), recursive=True)
    if not tags:
        return {"status": "NO_ACC_TAG"}
    tags.sort(key=os.path.getmtime)
    acc = tags[-1]
    mat = np.loadtxt(acc) * 100.0
    K = 10 if proto == "P0" else 20
    nc = 10 if proto == "P0" else 5
    met = compute_official_metrics(mat, [nc] * K)
    rec = {"protocol": proto, "run_dir": run_dir, "acc_tag_sha256": sha(acc),
           "A_last": met["A_last"], "A_inc": met["A_inc"], "F_last": met["F_last"],
           "matrix": mat.tolist(), "metric_version": met["metric_definition_version"]}
    rr = os.path.join(run_dir, "run_record.json")
    if os.path.isfile(rr):
        r = json.load(open(rr))
        rec.update({"commit": r.get("commit"),
                    "source_manifest_sha256": r.get("source_manifest_sha256"),
                    "run_config_hash": r.get("run_config_hash")})
    return rec


def main():
    cells = []
    for proto in ("P0", "P3"):
        rd = find_run(os.path.join(BASE, "runs", "R352_NORM_s0"),
                      f"H6-RESET_s0_*_R352_NORM_{proto}_s0")
        c = metrics_from_dir(rd, proto)
        if c:
            c["role"] = "R352_NORM"
            cells.append(c)
    # R351 raw control
    for proto in ("P0", "P3"):
        rd = find_run(os.path.join(BASE, "runs", "R351_QMC_OFF_s0"),
                      f"H6-RESET_s0_*_R351_QMC_OFF_{proto}_s0")
        c = metrics_from_dir(rd, proto)
        if c:
            c["role"] = "R352_RAW"
            cells.append(c)
    # B0
    for proto in ("P0", "P3"):
        rd = find_run(os.path.join(BASE, "runs", "R351_B0_s0"),
                      f"B0-H6WEIGHT-{proto}_s0_*_R351_B0_{proto}_s0")
        c = metrics_from_dir(rd, proto)
        if c:
            c["role"] = "B0"
            cells.append(c)

    good = [c for c in cells if "A_last" in c]
    pd.DataFrame([{k: v for k, v in c.items() if k != "matrix"} for c in good]).to_csv(
        os.path.join(OUT, "canonical_cells.csv"), index=False)
    json.dump(cells, open(os.path.join(OUT, "canonical_cells_full.json"), "w"), indent=1, sort_keys=True)

    rows = []
    for proto in ("P0", "P3"):
        n = next((c for c in good if c["role"] == "R352_NORM" and c["protocol"] == proto), None)
        r = next((c for c in good if c["role"] == "R352_RAW" and c["protocol"] == proto), None)
        b = next((c for c in good if c["role"] == "B0" and c["protocol"] == proto), None)
        for m in ("A_last", "A_inc", "F_last"):
            rows.append({"protocol": proto, "metric": m,
                         "NORM": n[m] if n else None, "RAW": r[m] if r else None, "B0": b[m] if b else None,
                         "NORM_minus_RAW": (n[m] - r[m]) if (n and r) else None,
                         "NORM_minus_B0": (n[m] - b[m]) if (n and b) else None})
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "canonical_summary.csv"), index=False)
    print(df.round(3).to_string(index=False))
    # per-task terminal accuracy
    if all(c for c in good):
        for proto in ("P0", "P3"):
            n = next(c for c in good if c["role"] == "R352_NORM" and c["protocol"] == proto)
            r = next(c for c in good if c["role"] == "R352_RAW" and c["protocol"] == proto)
            K = len(n["matrix"])
            nt = [n["matrix"][K - 1][i] for i in range(K)]
            rt = [r["matrix"][K - 1][i] for i in range(K)]
            print(proto, "terminal NORM:", [round(x, 1) for x in nt])
            print(proto, "terminal RAW :", [round(x, 1) for x in rt])


if __name__ == "__main__":
    main()

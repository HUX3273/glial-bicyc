#!/usr/bin/env python3
"""R354-RAPG 30ep analysis: 3-seed paired mean metrics + 70% terminal coverage."""
import glob, hashlib, json, os, sys
import numpy as np
import pandas as pd

BASE = "/data/hxz/fsccl74_h6_autoresearch"
OUT = os.path.join(BASE, "r354_30ep_runs")
REPO = os.path.join(BASE, "repo_r343_stage10")
sys.path.insert(0, os.path.join(REPO, "src"))
from official_metrics import compute_official_metrics  # noqa: E402


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def find_run(root, pat):
    ds = glob.glob(os.path.join(root, pat))
    return sorted(ds)[-1] if ds else None


def cell(run_dir, proto, seed, role):
    if not run_dir:
        return None
    tags = glob.glob(os.path.join(run_dir, "**", "acc_tag-*.txt"), recursive=True)
    if not tags:
        return None
    tags.sort(key=os.path.getmtime)
    acc = tags[-1]
    mat = np.loadtxt(acc) * 100.0
    K = 10 if proto == "P0" else 20
    nc = 10 if proto == "P0" else 5
    met = compute_official_metrics(mat, [nc] * K)
    rec = {"role": role, "protocol": proto, "seed": seed, "run_dir": run_dir,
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


def b0_dir(proto, seed):
    suffix = {0: "s0b", 1: "s1", 2: "s2"}[seed]
    root = os.path.join(BASE, "runs", f"R330_B0H6WEIGHT_{proto}_{suffix}")
    ds = glob.glob(os.path.join(root, "B0-H6WEIGHT*"))
    return ds[0] if ds else None


def main():
    cells = []
    for proto in ("P0", "P3"):
        for seed in (0, 1, 2):
            rd = find_run(os.path.join(BASE, "runs", f"R354_RAPG_on_{proto}_s{seed}_30ep"),
                          f"H6-RESET_s{seed}_*_R354_RAPG_on_{proto}_s{seed}_30ep")
            c = cell(rd, proto, seed, "candidate")
            if c:
                cells.append(c)
            b = cell(b0_dir(proto, seed), proto, seed, "B0")
            if b:
                cells.append(b)
    good = [c for c in cells if "A_last" in c]
    json.dump(cells, open(os.path.join(OUT, "canonical_cells_full_30ep.json"), "w"), indent=1, sort_keys=True)

    rows = []
    for proto in ("P0", "P3"):
        cands = [c for c in good if c["role"] == "candidate" and c["protocol"] == proto]
        b0s = [c for c in good if c["role"] == "B0" and c["protocol"] == proto]
        cands.sort(key=lambda c: c["seed"]); b0s.sort(key=lambda c: c["seed"])
        if len(cands) < 3 or len(b0s) < 3:
            rows.append({"protocol": proto, "metric": "status",
                         "value": f"incomplete cand={len(cands)} b0={len(b0s)}"})
            continue
        for m in ("A_last", "A_inc", "F_last"):
            cm = float(np.mean([c[m] for c in cands]))
            bm = float(np.mean([b[m] for b in b0s]))
            rows.append({"protocol": proto, "metric": m, "cand_mean": cm, "b0_mean": bm,
                         "delta": cm - bm})
        # per-task paired 3-seed mean terminal margin
        K = len(cands[0]["matrix"])
        diffs = []
        for i in range(K):
            d = np.mean([cands[s]["matrix"][K - 1][i] - b0s[s]["matrix"][K - 1][i] for s in range(3)])
            diffs.append(float(d))
        wins = sum(1 for d in diffs if d > 0)
        need = 7 if proto == "P0" else 14
        rows.append({"protocol": proto, "metric": "coverage_30", "cand_mean": wins,
                     "b0_mean": K, "delta": f"need {need}/{K} ({'PASS' if wins >= need else 'FAIL'})"})
        print(f"\n=== {proto} 30ep 3-seed mean ===")
        print("  A_last  cand %.3f  b0 %.3f  delta %+.3f" % (
            np.mean([c["A_last"] for c in cands]), np.mean([b["A_last"] for b in b0s]),
            np.mean([c["A_last"] for c in cands]) - np.mean([b["A_last"] for b in b0s])))
        print("  A_inc   cand %.3f  b0 %.3f  delta %+.3f" % (
            np.mean([c["A_inc"] for c in cands]), np.mean([b["A_inc"] for b in b0s]),
            np.mean([c["A_inc"] for c in cands]) - np.mean([b["A_inc"] for b in b0s])))
        print("  F_last  cand %.3f  b0 %.3f  delta %+.3f" % (
            np.mean([c["F_last"] for c in cands]), np.mean([b["F_last"] for b in b0s]),
            np.mean([c["F_last"] for c in cands]) - np.mean([b["F_last"] for b in b0s])))
        print("  coverage_30 %d/%d (need %d) -> %s" % (wins, K, need, "PASS" if wins >= need else "FAIL"))
        print("  per-task mean diffs:", [round(d, 1) for d in diffs])
        print("  failing tasks (1-based):", [i + 1 for i, d in enumerate(diffs) if d <= 0])
        for s in range(3):
            print(f"  seed{s}: A_last {cands[s]['A_last']:.3f} A_inc {cands[s]['A_inc']:.3f} F_last {cands[s]['F_last']:.3f} | B0 {b0s[s]['A_last']:.3f} {b0s[s]['A_inc']:.3f} {b0s[s]['F_last']:.3f}")
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "canonical_summary_30ep.csv"), index=False)


if __name__ == "__main__":
    main()

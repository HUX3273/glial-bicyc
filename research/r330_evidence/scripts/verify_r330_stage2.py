#!/usr/bin/env python3
"""R330 Stage 2 verification: 12 seeds1/2 runs vs original matched 30ep runs; bundles complete."""
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, "/data/hxz/fsccl74_h6_autoresearch/repo_r330_v3/src")
from official_metrics import compute_official_metrics  # noqa: E402

ROOT = "/data/hxz/fsccl74_h6_autoresearch/runs"
ORIG = {
    "B0-H6WEIGHT": {
        "P0": "BASELINE30_MATCHED_20261215/B0-H6WEIGHT-P0_s%d_73c9717621cf_B0H6W30P0",
        "P3": "BASELINE30_MATCHED_P3_20261215/B0-H6WEIGHT-P3_s%d_73c9717621cf_B0H6W30P3",
    },
    "C016": {
        "P0": "C016_STAGE30_P0_R325/H6-RESET_s%d_c9044ed1e9f9_5b7fdcd69de8_C016S30P0",
        "P3": "C016_STAGE30_P3_R325/H6-RESET_s%d_c9044ed1e9f9_5b7fdcd69de8_C016S30P3",
    },
    "C017": {
        "P0": "C017_STAGE30_P0_R328/H6-RESET_s%d_1a0018651faa_64077eaefdd8_C017S30P0",
        "P3": "C017_STAGE30_P3_R328/H6-RESET_s%d_1a0018651faa_64077eaefdd8_C017S30P3",
    },
}


def load(d):
    for name in ("summary.json", "b0_summary.json"):
        p = os.path.join(d, name)
        if os.path.isfile(p):
            s = json.load(open(p))
            acc = s["acc_tag"]
            acc = acc if os.path.isabs(acc) else os.path.join(d, acc)
            M = np.loadtxt(acc) * 100.0
            K = 10 if s["num_tasks"] == 10 else 20
            c = compute_official_metrics(M, [s["nc_first_task"]] * K)
            return {"A_last": c["A_last"], "A_inc": c["A_inc"], "F_last": c["F_last"],
                    "P_w": c["A_last"] + c["F_last"], "matrix": np.asarray(c["accuracy_matrix"], float),
                    "match": all(abs(c[k] - s[k]) < 1e-8 for k in ("A_last", "A_inc", "F_last"))}
    raise RuntimeError(d)


results = {}
for pr in ("P0", "P3"):
    for arm in ("B0-H6WEIGHT", "C016", "C017"):
        for seed in (1, 2):
            if arm == "B0-H6WEIGHT":
                root = f"{ROOT}/R330_B0H6WEIGHT_{pr}_s{seed}"
            else:
                root = f"{ROOT}/R330_H6_{arm}_{pr}_s{seed}"
            ds = [d for d in glob.glob(root + "/*")
                  if os.path.isfile(d + "/summary.json") or os.path.isfile(d + "/b0_summary.json")]
            if len(ds) != 1:
                print(pr, arm, seed, "BAD dir count", len(ds)); continue
            new = load(ds[0]); orig = load(os.path.join(ROOT, ORIG[arm][pr] % seed))
            diffs = {k: new[k] - orig[k] for k in ("A_last", "A_inc", "F_last", "P_w")}
            maxcell = float(np.max(np.abs(new["matrix"] - orig["matrix"])))
            ok = new["match"] and maxcell <= 0.05 and all(abs(diffs[k]) <= 0.03 for k in ("A_last", "A_inc", "F_last"))
            results[f"{pr}_{arm}_s{seed}"] = {"ok": ok, "maxcell": maxcell, "diffs": diffs,
                                              "new": {k: new[k] for k in ("A_last", "A_inc", "F_last", "P_w")},
                                              "commit": (json.load(open(ds[0] + "/run_record.json"))["commit"]
                                                         if os.path.isfile(ds[0] + "/run_record.json") else None)}
            print(f"{pr:2} {arm:13} s{seed} ok={ok} maxcell={maxcell:.4f} dA={diffs['A_last']:+.4f} "
                  f"dI={diffs['A_inc']:+.4f} dF={diffs['F_last']:+.4f}")
print("ALL_OK:", all(r["ok"] for r in results.values()))
json.dump(results, open("/tmp/r330_stage2_verify.json", "w"), indent=1)

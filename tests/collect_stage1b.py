"""Collect Stage 1B baseline/control results into one JSON."""
from __future__ import annotations

import glob
import hashlib
import json
import os

import numpy as np

ROOT = "/data/hxz/official_repro/BiCyc_official30_v1"
OUT = f"{ROOT}/runs_fsccl61/stage1b/baseline_controls.json"
H6_10EP = f"{ROOT}/runs_fsccl60/pipeline/10ep_summary.json"


def latest_acc(run_dir):
    ps = glob.glob(os.path.join(run_dir, "**", "results", "acc_tag-*.txt"), recursive=True)
    if not ps:
        return None, None, None
    p = max(ps, key=os.path.getmtime)
    b = open(p, "rb").read()
    return p, hashlib.sha256(b).hexdigest(), np.loadtxt(p) * 100.0


def metrics(a):
    return {
        "A_last": round(float(a[-1].mean()), 4),
        "A_inc_diag": round(float(np.mean(np.diag(a))), 4),
        "forget_max_minus_final": round(float(np.mean([a[:, j].max() - a[-1, j]
                                                        for j in range(a.shape[1])])), 4),
        "final": [round(float(x), 4) for x in a[-1]],
    }


def main():
    h6 = json.load(open(H6_10EP))["arms"]["H6"]["seeds"]
    h6_hash = {}
    for s in ("0", "1"):
        p, h, _ = latest_acc(f"{ROOT}/runs_fsccl60/pipeline/10ep/H6/s{s}")
        h6_hash[s] = h

    fixed = {}
    for s, d in (("0", "s0_retry2"), ("1", "s1")):
        p, h, a = latest_acc(f"{ROOT}/runs_fsccl61/stage1b/fixedbase/{d}")
        rec = {"path": p, "acc_tag_sha256": h, "H6_10ep_sha256": h6_hash[s],
               "byte_identical_to_H6": h == h6_hash[s] if h else False,
               "H6_summary_A_last": h6[s]["A_last"]}
        if a is not None:
            rec.update(metrics(a))
        fixed[s] = rec

    shuffle = {}
    for s in ("0", "1"):
        p, h, a = latest_acc(f"{ROOT}/runs_fsccl61/stage1b/shuffle/s{s}")
        rec = {"path": p, "acc_tag_sha256": h}
        if a is not None:
            rec.update(metrics(a))
        shuffle[s] = rec

    bank = np.load(f"{ROOT}/runs_fsccl61/stage1b/shuffle_bank_r44_s0.npy")
    out = {
        "h6_eff_10ep": {
            "seeds": ["0", "1"],
            "A_last": 19.395, "A_inc": 28.015, "Forget": 8.62,
            "mean_final": [32.3, 10.8, 20.15, 10.15, 29.75, 16.05, 19.65, 20.4, 19.4, 15.3],
            "per_seed": {s: {"A_last": h6[s]["A_last"], "A_inc": h6[s]["A_inc"],
                             "Forget": h6[s]["Forget"]} for s in ("0", "1")},
        },
        "h6_eff_30ep": {
            "A_last": 34.5033, "A_inc": 43.2467, "Forget": 8.7433,
            "mean_final": [54.7, 23.5667, 33.2667, 23.4667, 45.0, 25.4333,
                           39.6333, 33.3667, 37.7, 28.9],
            "seeds": [0, 1, 2],
        },
        "fixedbase_10ep": fixed,
        "state_shuffled_10ep": {
            "status": "COMPLETE" if all(
                v.get("final") and sum(abs(x) for x in v["final"]) > 0
                for v in shuffle.values()) else "RUNNING_OR_PARTIAL",
            "source_mechanism": "FSCCL-60 R44 seed0 10ep (historical real controller)",
            "bank": {
                "path": f"{ROOT}/runs_fsccl61/stage1b/shuffle_bank_r44_s0.npy",
                "shape": list(bank.shape),
                "mean": [round(float(x), 6) for x in bank.mean(0)],
                "std": [round(float(x), 6) for x in bank.std(0)],
                "min": [round(float(x), 6) for x in bank.min(0)],
                "max": [round(float(x), 6) for x in bank.max(0)],
                "neutral": bool(np.allclose(bank, [1.0, 0.10, 1.0], atol=1e-9)),
            },
            "per_seed": shuffle,
            "caveat": "dose-matched to R44, not to an R61 mechanism; template control only",
        },
        "official5_200ep": {
            "A_last": 52.066,
            "mean_final": [58.82, 38.16, 52.26, 41.64, 57.44, 45.4,
                           56.3, 53.14, 56.82, 60.68],
        },
        "baseline_config_hash": "NOT_RECORDED_IN_H6_30EP_SUMMARY",
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, sort_keys=True)
        f.write("\n")
    print(json.dumps({"fixed": fixed, "shuffle": shuffle}, indent=1))


if __name__ == "__main__":
    main()

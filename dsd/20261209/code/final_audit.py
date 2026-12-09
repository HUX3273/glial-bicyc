#!/usr/bin/env python3
"""Final file-level audit for FSCCL-DSD Gate 0.  No model/image access."""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
from pathlib import Path

import numpy as np

OUT_DEFAULT = "/data/hxz/official_repro/BiCyc_official30_v1/fsccl_dsd_gate0_20261209"


def rows(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def fnum(v):
    try:
        return float(v)
    except Exception:
        return float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT_DEFAULT)
    args = ap.parse_args()
    out = Path(args.out)
    checks = []
    errors = []

    def check(name, ok, detail=""):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})
        if not ok:
            errors.append(name + ": " + detail)

    all200 = rows(out / "results/DSD_ALL.csv")
    all30 = rows(out / "results/DSD_ALL_30EP.csv")
    tgt200 = rows(out / "results/OLD_MARGIN_TARGETS.csv")
    tgt30 = rows(out / "results/OLD_MARGIN_TARGETS_30EP.csv")
    ctl200 = rows(out / "results/CONTROL_FEATURES.csv")
    ctl30 = rows(out / "results/CONTROL_FEATURES_30EP.csv")
    task200 = rows(out / "results/DSD_TASK_SUMMARY.csv")

    check("200ep_dsd_rows_405", len(all200) == 405, "got %d" % len(all200))
    check("30ep_dsd_rows_135", len(all30) == 135, "got %d" % len(all30))
    check("200ep_target_rows_135", len(tgt200) == 135, "got %d" % len(tgt200))
    check("200ep_control_rows_135", len(ctl200) == 135, "got %d" % len(ctl200))
    check("200ep_task_summary_rows_81", len(task200) == 81, "got %d" % len(task200))

    # Primary cell uniqueness.
    cells = {(int(r["seed"]), int(r["new_task"]), int(r["old_task"])) for r in all200}
    check("200ep_unique_cells_135", len(cells) == 135, "got %d" % len(cells))
    for s in range(3):
        n = len([r for r in all200 if int(r["seed"]) == s])
        check("seed%d_rows_135" % s, n == 135, "got %d" % n)
        n10 = len([r for r in all200 if int(r["seed"]) == s and int(r["epoch"]) == 10])
        check("seed%d_epoch10_rows_45" % s, n10 == 45, "got %d" % n10)

    # Values finite, positive denominators, expected task geometry.
    for r in all200:
        s, j, i, e = int(r["seed"]), int(r["new_task"]), int(r["old_task"]), int(r["epoch"])
        num = fnum(r["pairwise_margin_drift_energy"])
        den = fnum(r["baseline_pair_score_energy"])
        dsd = fnum(r["normalized_dsd"])
        raw = fnum(r["raw_feature_drift"])
        un = fnum(r["update_norm"])
        if not all(np.isfinite(x) for x in (num, den, dsd, raw, un)):
            errors.append("nonfinite s%d j%d i%d e%d" % (s, j, i, e))
        if den <= 0:
            errors.append("nonpositive denominator s%d j%d i%d e%d" % (s, j, i, e))
        if dsd < 0:
            errors.append("negative dsd s%d j%d i%d e%d" % (s, j, i, e))
        if int(r["old_class_count"]) != 10 * j:
            errors.append("old_class_count s%d j%d: %s" % (s, j, r["old_class_count"]))
        expected = 10 * 10 * (j - 1) + 45
        if int(r["pair_count"]) != expected:
            errors.append("pair_count s%d j%d i%d: %s expected %d" % (s, j, i, r["pair_count"], expected))
        exp_view = "|".join(str(930000 + 10000 * s + 100 * j + v) for v in range(4))
        if r["view_seeds"] != exp_view:
            errors.append("view_seeds s%d j%d i%d" % (s, j, i))
        if int(r["n_samples"]) != 18000:
            errors.append("n_samples s%d j%d i%d: %s" % (s, j, i, r["n_samples"]))
        if int(r["n_views"]) != 4:
            errors.append("n_views s%d j%d i%d" % (s, j, i))
        if r.get("is_normalization") != "True":
            errors.append("normalization s%d j%d i%d: %s" % (s, j, i, r.get("is_normalization")))
    check("all_200ep_values_finite_and_nonnegative", not any("nonfinite" in x or "negative dsd" in x or "denominator" in x for x in errors),
          "see errors")
    check("all_200ep_task_geometry", not any("old_class_count" in x or "pair_count" in x for x in errors), "see errors")
    check("all_200ep_view_identity", not any("view_seeds" in x or "n_samples" in x or "n_views" in x for x in errors), "see errors")
    check("all_200ep_normalization_true", not any("normalization" in x for x in errors), "see errors")

    # Target exactness.
    tmap = {(int(r["seed"]), int(r["new_task"]), int(r["old_task"])): fnum(r["target_y"]) for r in tgt200}
    for r in all200:
        k = (int(r["seed"]), int(r["new_task"]), int(r["old_task"]))
        if abs(fnum(r["old_margin_target"]) - tmap[k]) > 1e-12:
            errors.append("target mismatch %s" % (k,))
    check("old_margin_target_matches_target_file", not any("target mismatch" in x for x in errors), "see errors")

    # Control exactness.
    cmap = {(int(r["seed"]), int(r["new_task"]), int(r["old_task"])): fnum(r["update_norm_10"]) for r in ctl200}
    for r in all200:
        if int(r["epoch"]) == 10:
            k = (int(r["seed"]), int(r["new_task"]), int(r["old_task"]))
            if abs(fnum(r["update_norm"]) - cmap[k]) > 1e-12:
                errors.append("update_norm mismatch %s" % (k,))
    check("update_norm_10_matches_control_file", not any("update_norm mismatch" in x for x in errors), "see errors")

    # Denominator degeneracy.
    dens = np.asarray([fnum(r["baseline_pair_score_energy"]) for r in all200], dtype=float)
    dsds = np.asarray([fnum(r["normalized_dsd"]) for r in all200], dtype=float)
    check("denominator_min_gt_0", float(np.min(dens)) > 0, "min=%g" % float(np.min(dens)))
    check("dsd_all_finite", bool(np.all(np.isfinite(dsds))), "nan/inf present")

    # 30ep geometry and target/control.
    cells30 = {(int(r["new_task"]), int(r["old_task"])) for r in all30}
    check("30ep_unique_cells_45", len(cells30) == 45, "got %d" % len(cells30))
    for s in [0]:
        n = len([r for r in all30 if int(r["seed"]) == s])
        check("30ep_seed%d_rows_135" % s, n == 135, "got %d" % n)
    check("30ep_epochs_3", sorted({int(r["epoch"]) for r in all30}) == [10, 20, 30],
          str(sorted({int(r["epoch"]) for r in all30})))
    check("30ep_n_samples_18000", all(int(r["n_samples"]) == 18000 for r in all30), "samples mismatch")
    check("30ep_normalization_true", all(r.get("is_normalization") == "True" for r in all30), "normalization mismatch")

    result = {
        "status": "PROCEED" if not errors else "STOP",
        "errors": errors,
        "checks": checks,
        "n_200ep_rows": len(all200), "n_30ep_rows": len(all30),
        "denominator_min": float(np.min(dens)),
        "denominator_median": float(np.median(dens)),
        "dsd_min": float(np.min(dsds)), "dsd_max": float(np.max(dsds)),
        "dsd_median": float(np.median(dsds)),
    }
    with open(out / "FINAL_AUDIT.json", "w") as f:
        json.dump(result, f, indent=2, sort_keys=True)
    with open(out / "logs/final_audit.log", "w") as f:
        f.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

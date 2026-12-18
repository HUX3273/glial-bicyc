#!/usr/bin/env python3
"""R341 Stage 0: read-only identity verification of the 12 B0-H6WEIGHT baselines.

Checks P0/P3 x {10ep,30ep} x seeds 0/1/2 using the frozen official B0 runs.
No training, no baseline rerun.
"""
from __future__ import annotations

import csv
import glob
import hashlib
import json
import os
import sys

import numpy as np

ROOT = "/data/hxz/fsccl74_h6_autoresearch"
REG = os.path.join(ROOT, "gate0_canonical_20261213", "baseline_registry.csv")
sys.path.insert(0, os.path.join(ROOT, "repo_r341_stage0", "src"))
from official_metrics import compute_official_metrics  # noqa: E402

OFFICIAL_COMMIT = "73c9717621cfdb9d47d2a07b74809b1c2156a046"
OUT = "/data/hxz/fsccl74_h6_autoresearch/r341_stage0_outputs"
os.makedirs(OUT, exist_ok=True)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    rows = []
    with open(REG, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if (r.get("arm") != "B0-H6WEIGHT" or r.get("protocol") not in ("P0", "P3")
                    or r.get("budget_ep") not in ("10", "30")
                    or r.get("status") != "COMPLETED"):
                continue
            tag = os.path.basename(r["run_dir"])
            if r["budget_ep"] == "10" and "H6W10P" not in tag:
                continue
            if r["budget_ep"] == "30" and "B0H6W30P" not in tag:
                continue
            rows.append(r)
    cells = []
    seen = set()
    for r in rows:
        key = (r["protocol"], int(r["budget_ep"]), int(r["seed"]))
        seen.add(key)
        d = r["run_dir"]
        rec = {"protocol": r["protocol"], "budget_ep": int(r["budget_ep"]),
               "seed": int(r["seed"]), "run_dir": d, "ok": True, "errors": []}
        try:
            ident = json.load(open(os.path.join(d, "b0_identity.json"), encoding="utf-8"))
            summ = json.load(open(os.path.join(d, "b0_summary.json"), encoding="utf-8"))
            checks = {
                "arm": ident.get("arm") == "B0-H6WEIGHT",
                "protocol": ident.get("protocol") == r["protocol"],
                "seed": int(ident.get("seed")) == int(r["seed"]),
                "nepochs": int(ident.get("nepochs")) == int(r["budget_ep"]),
                "official_commit": ident.get("official_repo", {}).get("commit") == OFFICIAL_COMMIT,
                "official_clean": ident.get("official_repo", {}).get("dirty") is False,
                "lambda_bi": abs(float(ident.get("hyperparameters", {}).get("lambda_bi")) - 2.95) < 1e-9,
                "S": int(ident.get("hyperparameters", {}).get("S")) == 64,
                "classifier": ident.get("hyperparameters", {}).get("classifier") == "bayes",
                "lebt_apg_off": ident.get("lebt_apg_enabled") is False,
                "n_tasks": int(ident.get("num_tasks")) == (10 if r["protocol"] == "P0" else 20),
                "nc_first": int(ident.get("nc_first_task")) == (10 if r["protocol"] == "P0" else 5),
            }
            rec["identity_checks"] = checks
            if not all(checks.values()):
                rec["errors"].append("identity mismatch")
            acc_path = summ["acc_tag"]
            rec["acc_tag_sha256"] = sha(acc_path)
            if rec["acc_tag_sha256"] != summ.get("acc_tag_sha256"):
                rec["errors"].append("acc_tag sha mismatch")
            mat = np.loadtxt(acc_path) * 100.0
            met = compute_official_metrics(mat, [10] * 10 if r["protocol"] == "P0" else [5] * 20)
            for k in ("A_last", "A_inc", "F_last"):
                rec[f"{k}_recomputed"] = met[k]
                rec[f"{k}_summary"] = summ.get(k)
                if abs(met[k] - float(summ.get(k))) > 1e-6:
                    rec["errors"].append(f"{k} recompute mismatch")
                if abs(round(met[k], 3) - float(r[k])) > 1e-6:
                    rec["errors"].append(f"{k} registry mismatch")
            rec["ok"] = not rec["errors"]
        except Exception as exc:
            rec["ok"] = False
            rec["errors"].append(f"{type(exc).__name__}:{exc}")
        cells.append(rec)
    expected = {(p, b, s) for p in ("P0", "P3") for b in (10, 30) for s in (0, 1, 2)}
    missing = sorted(expected - seen)
    out = {
        "purpose": "R341 Stage 0 verification of official B0-H6WEIGHT 10ep/30ep baselines (read-only)",
        "n_cells": len(cells), "n_ok": sum(1 for c in cells if c["ok"]),
        "missing_cells": [list(x) for x in missing],
        "all_ok": (len(cells) == 12 and all(c["ok"] for c in cells) and not missing),
        "cells": cells,
        "note": ("No baseline was rerun; exact identities are reused at Stage 1/2. "
                 "The B0 official source remains untouched."),
    }
    with open(os.path.join(OUT, "baseline_identity_check.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
    print(json.dumps({k: out[k] for k in ("n_cells", "n_ok", "missing_cells", "all_ok")}, indent=1))


if __name__ == "__main__":
    main()

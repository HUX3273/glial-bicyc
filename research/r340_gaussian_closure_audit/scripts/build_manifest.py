#!/usr/bin/env python3
"""R340: build source/version manifest and final output SHA256 manifest."""
from __future__ import annotations

import json
import os
import subprocess
import sys

import numpy as np
import scipy
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r340_lib as L  # noqa: E402


def git_head(repo):
    try:
        out = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
        dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=repo, text=True).strip()
        return {"commit": out, "dirty": bool(dirty)}
    except Exception as exc:
        return {"error": f"{type(exc).__name__}:{exc}"}


def main():
    scripts_dir = os.path.dirname(os.path.abspath(__file__))
    src_files = [
        "src/approach/bicyc.py", "src/approach/bicyc_lebt.py",
        "src/approach/bicyc_lebt_apg.py", "src/approach/lebt_controller.py",
        "src/approach/h6_invariant_ops.py", "src/approach/glia61/config.py",
        "src/approach/tals_recorder.py", "src/approach/models/resnet18.py",
        "src/official_metrics.py", "fsccl74/run_h6_reset.py", "fsccl74/run_b0_official.py",
    ]
    r330_hashes = {}
    for rel in src_files:
        p = os.path.join(L.REPO_R330, rel)
        r330_hashes[rel] = L.sha256_file(p) if os.path.isfile(p) else None
    off_hashes = {}
    for rel in ["src/approach/bicyc.py", "src/official_metrics.py"]:
        p = os.path.join(L.OFFICIAL_REPO, rel)
        off_hashes[rel] = L.sha256_file(p) if os.path.isfile(p) else None
    our_hashes = {}
    for fn in sorted(os.listdir(scripts_dir)):
        if fn.endswith(".py"):
            p = os.path.join(scripts_dir, fn)
            our_hashes[fn] = {"sha256": L.sha256_file(p), "bytes": os.path.getsize(p)}
    man = {
        "r340_taskbook": {
            "title": "R340 - Repeated Gaussian Closure and Transport Non-associativity Audit",
            "brain_branch": "brain/r338-h6-mathematical-reconstruction",
            "brain_head_reported": "f3d9469024e4cdfe49c5e5008740ee04054f5188",
            "pr30_head": "6aca91573f58fbef40d0d7cd1c3374b9ce9e1eba",
            "pr30_base_executor_head": "e2cb8be628b6aff47cf8944d5472a8768446ae50",
            "taskbook_blob_sha256": None,
            "note": "Executor did not merge PR #30; taskbook read from PR head ref.",
        },
        "executor_branch": "executor/h6-autoresearch",
        "executor_base_commit": "e2cb8be628b6aff47cf8944d5472a8768446ae50",
        "source_repos": {
            "repo_r330_v3": {"path": L.REPO_R330, "git": git_head(L.REPO_R330), "hashes": r330_hashes},
            "official_B0": {"path": L.OFFICIAL_REPO, "git": git_head(L.OFFICIAL_REPO), "hashes": off_hashes},
        },
        "r330_evidence_manifest_sha256": L.sha256_file(os.path.join(L.EVIDENCE, "MANIFEST.json")),
        "r331a_manifest_sha256": L.sha256_file(os.path.join(L.EVIDENCE, "R331A_MANIFEST.json")),
        "r340_scripts": our_hashes,
        "analysis_constants": {
            "QMC_SEED": L.QMC_SEED, "QMC_N": L.QMC_N, "QMC_DIM": L.QMC_DIM,
            "DIR_SEED": L.DIR_SEED, "N_DIRECTIONS": L.N_DIRECTIONS,
            "SHRINK_STATE": L.SHRINK_STATE, "SHRINK_READOUT": L.SHRINK_READOUT,
            "STATE_EPS": L.STATE_EPS, "MC_N": L.MC_N, "MC_REPEATS": L.MC_REPEATS,
        },
        "environment": {
            "python": sys.version,
            "torch": torch.__version__,
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "device": "cpu (float32 primary; float64 only for Bures/whitened metrics/eigendecomposition)",
        },
        "status": "offline read-only mechanism audit; no training, no optimizer, no backward, no candidate",
    }
    # taskbook blob sha if provided as env/input file
    tb = os.path.join(L.R340_ROOT, "inputs", "R340_REPEATED_GAUSSIAN_CLOSURE_AUDIT.md")
    if os.path.isfile(tb):
        man["r340_taskbook"]["taskbook_blob_sha256"] = L.sha256_file(tb)
    L.write_json(os.path.join(L.OUTPUTS, "manifest", "source_version_manifest.json"), man)

    # output manifest: all files under outputs (except tmp), plus server-only moments_full listing
    rows = []
    moments_rows = []
    for root, _, files in os.walk(L.OUTPUTS):
        for f in sorted(files):
            if f.endswith(".tmp"):
                continue
            p = os.path.join(root, f)
            rel = os.path.relpath(p, L.OUTPUTS)
            if rel in ("manifest/output_sha256_manifest.json", "manifest/moments_full_manifest.json"):
                continue
            rec = {"path": rel, "bytes": os.path.getsize(p), "sha256": L.sha256_file(p)}
            rows.append(rec)
            if f.startswith("moments_full__"):
                moments_rows.append(rec)
    rows.sort(key=lambda r: r["path"])
    L.write_json(os.path.join(L.OUTPUTS, "manifest", "output_sha256_manifest.json"),
                 {"n_files": len(rows), "files": rows})
    L.write_json(os.path.join(L.OUTPUTS, "manifest", "moments_full_manifest.json"),
                 {"note": "full float32 per-class/per-boundary moments (64-d means, 64x64 covariances); archived server-side because total size exceeds practical GitHub limits; row order matches closure_moments_shape.csv",
                  "n_files": len(moments_rows), "total_bytes": sum(r["bytes"] for r in moments_rows),
                  "files": moments_rows})
    print(json.dumps({"n_output_files": len(rows), "total_bytes": sum(r["bytes"] for r in rows),
                      "moments_full_files": len(moments_rows),
                      "moments_full_bytes": sum(r["bytes"] for r in moments_rows)}, indent=1))


if __name__ == "__main__":
    main()

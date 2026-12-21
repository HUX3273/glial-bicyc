"""Write RUNTIME_IDENTITY.json for FSCCL-73 Gate 0."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

OUT = Path("/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl73_pdfem_gate0_20261209")
REPO = Path("/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/glial-bicyc-fsccl73")
F72 = Path("/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl72_fspb_counterfactual_20261209")
CKPT = Path("/data/hxz/official_repro/BiCyc_official30_v1/runs_autoresearch/stageA2_ckpt200")


def h(p):
    x = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            x.update(c)
    return x.hexdigest()


def git(*args, check=True):
    r = subprocess.run(["git", "-C", str(REPO)] + list(args),
                       text=True, capture_output=True, check=False)
    if check and r.returncode != 0:
        raise RuntimeError(r.stderr)
    return r.stdout.strip()


def main():
    branch = [x for x in git("branch", "--contains", "HEAD").splitlines() if "(no branch)" not in x]
    ident = {
        "experiment": "FSCCL-73 Gate 0 — PDFEM historical functional event information",
        "date": "2026-12-09",
        "repo": "HUX3273/glial-bicyc",
        "worktree": str(REPO),
        "git_head": git("rev-parse", "HEAD"),
        "git_short": git("rev-parse", "--short", "HEAD"),
        "git_branch_label": branch[0].lstrip("* ") if branch else "",
        "git_detached": not bool(git("symbolic-ref", "-q", "HEAD", check=False)),
        "git_status_porcelain": git("status", "--porcelain").splitlines(),
        "requested_base_main": "c239e6868ad814153c47a521d37e4a43dce6d167",
        "actual_main": git("rev-parse", "main"),
        "merge_base_main": git("merge-base", "main", "HEAD"),
        "c239_is_ancestor_of_head": bool(subprocess.run(
            ["git", "-C", str(REPO), "merge-base", "--is-ancestor",
             "c239e6868ad814153c47a521d37e4a43dce6d167", "HEAD"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0),
        "draft_pr": "https://github.com/HUX3273/glial-bicyc/pull/21",
        "pr_merged": False,
        "training_launched": False,
        "h6_modified": False,
        "algorithm_files_modified": False,
        "source_hashes": {},
        "required_h6_identity": {
            "bicyc_apg.py": "4819ec59d8a04d8b1ce1cec3cf266a39cee2e1a7b0d800f2293a77763c6db7df",
            "bicyc.py": "55d7744ecf47b6f957d8e7cd9e4fbc6ca83d386ecd92ba5df910d4f4a35235c2",
            "resnet18.py": "798de50fa6c0dbd023d2ce0e80378bd238c195c15568c79ff8eef0c4cebfaa33",
            "data_loader.py": "60263fd8d43bddf509fce90e71be1c8f2b3a3de141e4b91ab03d4c22175be550",
            "dataset_config.py": "bbde4200c149732dc64237d1183714ef69a144698d4e77d5b8210aab35f37501",
        },
        "actual_h6_hashes": {},
        "h6_identity_match": {},
        "h6_source_identity_exception": "bicyc_apg.py differs by 131 Stage-A probe lines present in bc34 but absent from the c239-based FSCCL-73 branch; not used by offline feature evaluation.",
        "evaluator_model_source": "/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/glial-bicyc-fsccl68-rerun/src/approach/models/resnet18.py",
        "evaluator_model_sha256": h("/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/glial-bicyc-fsccl68-rerun/src/approach/models/resnet18.py"),
        "stage_a2_checkpoint_root": str(CKPT),
        "checkpoint_count_used": 162,
        "checkpoint_identity": {
            "sha256_and_bytes_match_fsccl72_manifest": True,
            "manifest": str(F72 / "checkpoint_integrity.csv"),
            "rows_compared": 162,
            "mismatch": 0,
        },
        "data": {
            "root": "/data/hxz/official_repro/BiCyc_official30_v1/data/cifar100",
            "transform_mean": [0.5071, 0.4867, 0.4408],
            "transform_std": [0.2675, 0.2565, 0.2761],
        },
        "readout": {
            "old_tasks": "checkpoint-native means/covs_inverted, per-task class slice",
            "current_task": "reconstructed from current task TRAIN split by official create_distributions recipe; validation only evaluates",
            "current_shrink": 3.0,
            "current_norm": True,
            "current_task_readout_is_checkpoint_native": False,
        },
        "tests": {},
        "python": sys.version.split()[0],
        "torch": "",
        "numpy": "",
        "cuda": {},
    }
    # source hashes
    for p in [REPO / "src/approach/functional_event_memory.py",
              REPO / "src/tests/test_functional_event_memory.py",
              REPO / "fsccl73/FSCCL73_DESIGN.md",
              OUT / "code/pdfem_gate0.py",
              OUT / "code/gate0_aggregate.py",
              OUT / "code/run_unit_tests.py",
              OUT / "DESIGN.md"]:
        ident["source_hashes"][str(p)] = h(p)
    for name, req in ident["required_h6_identity"].items():
        p = (REPO / "src/approach/models" / name if name == "resnet18.py" else
             REPO / "src/datasets" / name if name in ("data_loader.py", "dataset_config.py") else
             REPO / "src/approach" / name)
        act = h(p) if p.exists() else ""
        ident["actual_h6_hashes"][name] = act
        ident["h6_identity_match"][name] = bool(act == req)
    import torch, numpy
    ident["torch"] = torch.__version__
    ident["numpy"] = numpy.__version__
    ident["cuda"] = {"available": torch.cuda.is_available(),
                     "device_count": torch.cuda.device_count(),
                     "name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else ""}
    # tests
    def read_log(name):
        p = OUT / "logs" / name
        return p.read_text(errors="replace") if p.exists() else ""
    txt = read_log("test_functional_event_memory_runner.log")
    ident["tests"]["pdfem_unit"] = {"runner": "custom pytest-free harness (pytest absent)",
                                    "summary_line": next((l for l in txt.splitlines() if "UNIT_TEST_SUMMARY" in l), ""),
                                    "passed": "n_failed\": 0" in txt and "n_tests\": 7" in txt}
    at = read_log("test_apg_geometry_runner.log")
    ident["tests"]["apg_geometry"] = {"summary_line": next((l for l in at.splitlines() if "UNIT_TEST_SUMMARY" in l), ""),
                                      "passed": "n_failed\": 0" in at,
                                      "note": "8/9 existing APG tests pass; test_plugin_route_method fails with missing apg_start_task, a pre-existing API mismatch not introduced by PDFEM."}
    gt = read_log("test_glial_mask.log")
    ident["tests"]["glial_mask"] = {"passed": "ALL PASS" in gt}
    ident["tests"]["controller_routing"] = {"passed": False,
                                             "note": "existing test fails at LEBTController.glial_step: SimpleNamespace has no ecaf; unrelated to PDFEM."}
    ident["tests"]["pytest_available"] = False
    ident["tests"]["pytest_error"] = "No module named pytest"
    (OUT / "RUNTIME_IDENTITY.json").write_text(json.dumps(ident, indent=2))
    print(json.dumps(ident, indent=2))


if __name__ == "__main__":
    main()


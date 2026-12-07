"""Generate Stage 1F full test evidence (per-test names + results).

Run on the server with PYTHONPATH=fsccl61/pipeline:src.  Test IDs are collected
BEFORE suite.run() because unittest.TestSuite.run() consumes its _tests list.
"""
from __future__ import annotations

import datetime
import json
import os
import platform
import subprocess
import sys
import unittest
import importlib.util

# This script lives in fsccl61/pipeline; ensure the repo root is first so
# discover() resolves fsccl61.pipeline.* and tests.* consistently.
_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _REPO_ROOT in sys.path:
    sys.path.remove(_REPO_ROOT)
sys.path.insert(0, _REPO_ROOT)


def collect_ids(suite):
    """Recursively collect test case ids BEFORE running the suite."""
    out = []
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            out.extend(collect_ids(item))
        elif item is not None and hasattr(item, "id"):
            out.append(item.id())
    return out


def short_id(full_id):
    """e.g. fsccl61.pipeline.test_stage1d_server.XTest.test_y -> XTest.test_y"""
    parts = full_id.split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else full_id


def main():
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    branch = subprocess.check_output(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"], text=True).strip()
    status = subprocess.check_output(
        ["git", "status", "--porcelain"], text=True).strip()
    code_head_env = os.environ.get("FSCCL61_CODE_HEAD", head)

    # Use discover with explicit top-level dir for ALL modules.  This avoids
    # loadTestsFromName('fsccl61.pipeline.X') picking up the wrong namespace
    # when this script itself lives in fsccl61/pipeline (sys.path[0]).
    def load_module(path, name):
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        return mod

    def suite_of(mod):
        return unittest.defaultTestLoader.loadTestsFromModule(mod)

    loaders = [
        ("test_stage1d_server.py",
         suite_of(load_module("fsccl61/pipeline/test_stage1d_server.py", "test_stage1d_server"))),
        ("test_pipeline61_server.py",
         suite_of(load_module("fsccl61/pipeline/test_pipeline61_server.py", "test_pipeline61_server"))),
        ("test_stage1d_promotion_paths.py",
         suite_of(load_module("fsccl61/pipeline/test_stage1d_promotion_paths.py", "test_stage1d_promotion_paths"))),
        ("tests/test_glia61_infra.py",
         suite_of(load_module("tests/test_glia61_infra.py", "test_glia61_infra"))),
        ("tests/test_stage1e_runtime.py",
         suite_of(load_module("tests/test_stage1e_runtime.py", "test_stage1e_runtime"))),
        ("tests/test_stage1f_log_integrity.py",
         suite_of(load_module("tests/test_stage1f_log_integrity.py", "test_stage1f_log_integrity"))),
    ]

    records = []
    total = fails = 0
    for label, suite in loaders:
        ids = collect_ids(suite)  # BEFORE run: run() empties the suite
        res = unittest.TestResult()
        suite.run(res)
        n = res.testsRun
        failed_names = set()
        for case, _ in res.failures + res.errors:
            failed_names.add(case.id())
        f = len(res.failures) + len(res.errors)
        total += n
        fails += f
        details = []
        for full_id in ids:
            status_name = "FAIL" if full_id in failed_names else "PASS"
            details.append({"name": short_id(full_id), "status": status_name,
                            "id": full_id})
        records.append({
            "module": label,
            "n_tests": n,
            "n_failures": f,
            "ok": f == 0 and n == len(ids),
            "tests": details,
            "collected_ids_count": len(ids),
        })

    payload = {
        "artifact": "stage1f_test_evidence",
        "generated_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "commit": head,
        "commit_short": head[:12],
        "code_commit_under_test": code_head_env,
        "branch": branch,
        "worktree_clean_at_test": status == "",
        "status_porcelain_at_test": status,
        "python": platform.python_version(),
        "numpy": __import__("numpy").__version__,
        "per_test_names_recorded": True,
        "collection_note": ("Test ids collected BEFORE suite.run(); unittest "
                            "consumes _tests during run, which caused the "
                            "Stage 1E empty-tests-array defect."),
        "modules": records,
        "total_tests": total,
        "total_failures": fails,
        "all_pass": fails == 0,
        "synthetic": True,
        "note": ("Promotion tests use synthetic immutable run dirs; runtime/log "
                 "tests exercise real production parsers and policies. No GPU, "
                 "no network training, no M01-M20 started."),
    }
    os.makedirs("fsccl61/stage1f", exist_ok=True)
    out = "fsccl61/stage1f/stage1f_test_evidence.json"
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True)
        fh.write("\n")
    print(json.dumps({
        "out": out, "commit": head[:12], "total": total, "fails": fails,
        "all_pass": fails == 0,
        "per_test_recorded": sum(len(r["tests"]) for r in records),
    }))


if __name__ == "__main__":
    main()

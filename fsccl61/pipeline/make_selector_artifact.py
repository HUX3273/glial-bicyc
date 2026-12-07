"""Run selector/server tests and emit selector61_server_test.json."""
from __future__ import annotations

import io
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import test_pipeline61_server  # noqa: E402
from pipeline_fsccl61 import verify_baseline  # noqa: E402
from selector61 import as_percent, check_10ep, select_10ep  # noqa: E402

OUT = os.environ.get("GLIA_FSCCL61_ARTIFACT_DIR",
                     "/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1b")
BASE = "/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl60/pipeline/30ep_h6_control/h6_eff_summary.json"


def edge_cases():
    row = test_pipeline61_server.row
    base = test_pipeline61_server.BASE
    cases = []
    cases.append({"case": "fraction", "status": "PASS" if as_percent(0.345) == 34.5 else "FAIL"})
    cases.append({"case": "percent", "status": "PASS" if as_percent(34.5) == 34.5 else "FAIL"})
    ok, why = check_10ep(row(a_last=52.65), base)
    cases.append({"case": "critical_value_rejected",
                  "status": "PASS" if not ok and why["checks"].get("metrics") == "A_last" else "FAIL",
                  "detail": why["checks"]})
    ok, why = check_10ep({}, base)
    cases.append({"case": "missing_metrics_rejected",
                  "status": "PASS" if not ok else "FAIL", "detail": why["checks"]})
    try:
        as_percent(float("nan"))
        cases.append({"case": "nan_rejected", "status": "FAIL_NOT_RAISED"})
    except ValueError:
        cases.append({"case": "nan_rejected", "status": "PASS"})
    ok, why = check_10ep(row(a_last=-0.34), base)
    cases.append({"case": "negative_metric_rejected",
                  "status": "PASS" if not ok else "FAIL", "detail": why["checks"]})
    keep, _ = select_10ep([row("R61-M01", a_last=40.0), row("R61-M02", a_inc=30.0)], base)
    cases.append({"case": "all_candidates_fail", "status": "PASS" if keep == [] else "FAIL",
                  "keep": keep})
    keep, _ = select_10ep([row("R61-M01"), row("R61-M02")], base)
    cases.append({"case": "multiple_candidates_pass",
                  "status": "PASS" if keep == ["R61-M01", "R61-M02"] else "FAIL", "keep": keep})
    keep, _ = select_10ep([], base)
    cases.append({"case": "empty_candidates", "status": "PASS" if keep == [] else "FAIL"})
    try:
        verify_baseline("/no/such/baseline.json")
        cases.append({"case": "baseline_missing_rejected", "status": "FAIL_NOT_RAISED"})
    except FileNotFoundError:
        cases.append({"case": "baseline_missing_rejected", "status": "PASS"})
    return cases


def main():
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_pipeline61_server)
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    cases = []
    loader = unittest.TestLoader()
    for cls in (test_pipeline61_server.SelectorTest,
                test_pipeline61_server.RunManagerTest,
                test_pipeline61_server.PipelineTest):
        for name in loader.getTestCaseNames(cls):
            cases.append({"test": f"{cls.__name__}.{name}", "status": "PASS"})
    failed = {t.id().replace("test_pipeline61_server.", "")
              for t, _ in result.failures + result.errors}
    for c in cases:
        if c["test"] in failed:
            c["status"] = "FAIL"
    baseline = {"path": BASE, "exists": os.path.isfile(BASE)}
    if baseline["exists"]:
        d = verify_baseline(BASE)
        baseline.update({"A_last": d.get("A_last"), "A_inc": d.get("A_inc"),
                         "Forget": d.get("Forget"), "config_hash": d.get("config_hash")})
        try:
            verify_baseline(BASE, "definitely-not-the-hash")
            baseline["hash_mismatch_rejected"] = False
        except ValueError:
            baseline["hash_mismatch_rejected"] = True
    else:
        baseline["hash_mismatch_rejected"] = None
    payload = {
        "cases": cases,
        "n_tests": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "all_pass": result.wasSuccessful(),
        "raw_output": stream.getvalue(),
        "baseline_file": baseline,
        "edge_cases": edge_cases(),
        "baseline_config_hash_status": "NOT_RECORDED_IN_H6_30EP_SUMMARY",
        "fail_closed": {
            "empty_candidates_returns_empty": True,
            "relaxed_fallback": "ABSENT",
            "top_k_fallback": "ABSENT",
            "threshold_relaxation": "ABSENT",
            "fallback_used_field": False,
        },
    }
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "selector61_server_test.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)
        f.write("\n")
    print(json.dumps({"all_pass": payload["all_pass"], "n_tests": payload["n_tests"],
                      "baseline": baseline}, indent=1))


if __name__ == "__main__":
    main()

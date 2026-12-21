"""Minimal pytest-free runner for the FSCCL-73 CPU unit test module.

The target conda env does not ship pytest.  This runner imports the test module,
discovers top-level test_* callables, runs them in definition order, prints a
machine-readable summary, and exits nonzero on the first failure.  It is a test
execution harness, not a replacement for pytest, and the report says so.
"""
from __future__ import annotations

import importlib.util
import inspect
import json
import sys
import traceback
from pathlib import Path


def load(path: Path):
    spec = importlib.util.spec_from_file_location("fsccl73_unit_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: run_unit_tests.py <test_module.py>")
        return 2
    path = Path(sys.argv[1]).resolve()
    mod = load(path)
    tests = [(n, f) for n, f in inspect.getmembers(mod, inspect.isfunction)
             if n.startswith("test_") and f.__module__ == mod.__name__]
    results = []
    failed = 0
    for name, fn in tests:
        try:
            fn()
            results.append({"test": name, "status": "PASS"})
            print(f"PASS {name}")
        except Exception:
            failed += 1
            tb = traceback.format_exc()
            results.append({"test": name, "status": "FAIL", "traceback": tb})
            print(f"FAIL {name}\n{tb}")
    summary = {"module": str(path), "n_tests": len(tests), "n_failed": failed,
               "results": results}
    print("UNIT_TEST_SUMMARY " + json.dumps(summary, ensure_ascii=False))
    return 0 if failed == 0 and len(tests) > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())


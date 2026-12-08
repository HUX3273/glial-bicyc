#!/usr/bin/env python3
"""Fixed-path entrypoint for the FSCCL-61 stage aggregator through the bridge."""
import pathlib
import runpy
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
TARGET = REPO / "fsccl61" / "pipeline" / "aggregate61.py"
if not TARGET.is_file():
    raise SystemExit("FSCCL aggregate entrypoint is missing: %s" % TARGET)
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "fsccl61" / "pipeline"))
runpy.run_path(str(TARGET), run_name="__main__")

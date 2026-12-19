#!/usr/bin/env python3
"""R351 Stage 0: real-data integration smoke.

Runs a tiny 2-task/1-epoch QMC-GC H6 job with margin=M1 and instruments the
adapter backward to assert: (a) margin loss is active, (b) A receives nonzero
gradient through both paths, (c) backbone and distiller receive NO gradient
from the margin term, (d) temporary current prototypes match official
create_distributions. This is a Stage-0 diagnostic, not a candidate run.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = "/data/hxz/fsccl74_h6_autoresearch/repo_r343_stage10"
BASE = "/data/hxz/fsccl74_h6_autoresearch"
sys.path.insert(0, os.path.join(REPO, "src"))
sys.path.insert(0, os.path.join(REPO, "fsccl74"))

# instrumentation flags consumed by the test oracle
os.environ["R351_INTEGRATION_PROBE"] = "1"
os.environ["GLIA_H6_MARGIN_ARM"] = "M1"
os.environ["GLIA_H6_VARIANT"] = "QMC-GC"
os.environ["GLIA_H6_RUN_SEED"] = "0"
os.environ["GLIA_H6_CAPSULE_DIR"] = ""
os.environ["GLIA_H6_TELEMETRY_PATH"] = os.path.join(BASE, "r351_stage0", "integration_telemetry.json")

import run_h6_reset as runner  # noqa: E402

# override args for a tiny smoke run
sys.argv = [
    "run_h6_reset.py", "--arm", "H6-RESET", "--lossnorm", "off",
    "--h6-variant", "QMC-GC", "--margin-arm", "M1",
    "--nepochs", "2", "--seed", "0", "--protocol", "P0",
    "--tag", "R351_STAGE0_INTEGRATION", "--gpu", "1",
    "--run-root", os.path.join(BASE, "runs", "R351_STAGE0_INTEGRATION"),
]
rc = runner.main()
print("INTEGRATION_RC", rc)

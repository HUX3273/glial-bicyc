#!/usr/bin/env python3
"""FAMe Stage 0 identity/isolation audit."""
import ast
import hashlib
import json
import os
import platform
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, REPO)

import numpy as np  # noqa: E402
import torch  # noqa: E402

import fame  # noqa: E402
from fame import margin, solver, learner, baselines, synthetic  # noqa: E402

out = {}
out["repo"] = {
    "head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip(),
    "status_porcelain": subprocess.check_output(["git", "status", "--porcelain"], cwd=REPO, text=True).strip(),
    "branch": subprocess.check_output(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=REPO, text=True).strip(),
}
out["environment"] = {
    "python": sys.version.split()[0],
    "platform": platform.platform(),
    "numpy": np.__version__,
    "torch": torch.__version__,
    "cuda_available": bool(torch.cuda.is_available()),
    "cuda_device_count": int(torch.cuda.device_count()) if torch.cuda.is_available() else 0,
    "device": "cpu",
    "precision": "float32 (facets: fp16 sparse values, fp32 scalars; tests use float64 models)",
}
# static import isolation audit
fame_dir = os.path.join(REPO, "fame")
imports = {}
for fn in sorted(os.listdir(fame_dir)):
    if not fn.endswith(".py"):
        continue
    tree = ast.parse(open(os.path.join(fame_dir, fn), encoding="utf-8").read())
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            mods.update(a.name.split(".")[0] for a in n.names)
        elif isinstance(n, ast.ImportFrom):
            if n.level == 0 and n.module:
                mods.add(n.module.split(".")[0])
            elif n.level > 0:
                mods.add("." * n.level + (n.module or ""))
    imports[fn] = sorted(mods)
out["fame_imports"] = imports
forbidden = {"approach", "datasets", "fsccl61", "fsccl74", "official_metrics",
             "main_incremental", "bicyc", "bicyc_lebt", "lebt_controller"}
out["forbidden_imports_found"] = sorted(
    m for ms in imports.values() for m in ms if m in forbidden)
out["module_origin"] = {
    "fame": fame.__file__,
    "margin": margin.__file__, "solver": solver.__file__,
    "learner": learner.__file__, "baselines": baselines.__file__,
    "synthetic": synthetic.__file__,
}
out["margin_observable"] = {
    "formula": "m_tau = z_y - tau*logsumexp_{c!=y}(z_c/tau)",
    "tau_default": 1.0,
    "output_space": "fixed known label universe C from initialization; unseen-class logits included",
    "eligibility": "acquired margin m_tau >= 0 at post-update theta",
}
# source manifest of fame package + tests + experiment scripts
files = {}
for root in ("fame", "tests", "research/fame_forensics"):
    for dirpath, _, names in os.walk(os.path.join(REPO, root)):
        for name in sorted(names):
            if not name.endswith((".py", ".md")):
                continue
            p = os.path.join(dirpath, name)
            rel = os.path.relpath(p, REPO).replace("\\", "/")
            if root == "tests" and not name.startswith("test_fame"):
                continue
            if root == "research/fame_forensics" and "/outputs/" in "/" + rel:
                continue
            files[rel] = hashlib.sha256(open(p, "rb").read()).hexdigest()
payload = json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
out["source_manifest"] = {
    "n_files": len(files), "files": files,
    "manifest_sha256": hashlib.sha256(payload).hexdigest(),
}
assert not out["forbidden_imports_found"], out["forbidden_imports_found"]
print(json.dumps(out, indent=1, sort_keys=True))

#!/usr/bin/env python3
"""Build a compact, reproducible H6-Generalization executor handoff ZIP."""
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "dist" / "H6-Generalization-Executor-v1.zip"

ROOT_DOCS = {
    "README.md", "HANDOFF.md", "DECISION_LOG.md", "EXPERIMENT_REGISTRY.md",
    "HYPOTHESIS_REGISTRY.md", "MECHANISM_EVIDENCE.md", "FINAL_REPORT.md",
    "STATUS_2026-12-05.md", "BASELINE_CODE_LOCK.md", "BASELINE_SELECTION.md",
    "TABLES.md", "VERIFICATION.md", "STAGE_A2_2026-12-05.md",
    "STAGE_A_2026-12-05.md",
}
EXACT = {
    "tests/test_h6_task_conditioned_projection.py",
    "tests/test_glia61_infra.py",
    "tests/make_source_manifest.py",
    "server_shims/sitecustomize.py",
    "server_shims/run_single.sh",
}
PREFIXES = (
    "src/",
    "FSCCL76/",
    "H6_GENERALIZATION/",
    "fsccl61/pipeline/",
    "server_shims/",
    "envs/",
    "research/LEBT_APG_INTEGRATION/",
)
RESEARCH_EXACT = {
    "research/BTAPG_R1_PROTOCOL.md",
    "research/BTAPG_R1_REPORT.md",
    "research/BTAPG_R1S_PROTOCOL.md",
    "research/BTAPG_R1S_REPORT.md",
    "research/BTAPG_R1_IMPLEMENTATION_AUDIT.md",
    "research/FULL_BUDGET_REPRO/README.md",
}
RESULT_PREFIXES = (
    "results/LEBT_APG_INTEGRATION/metrics/",
    "results/LEBT_APG_INTEGRATION/tables/",
    "results/LEBT_APG_INTEGRATION/code_hashes/",
)
EXTRA_EXACT = {
    "results/BTAPG_R1S/README.md",
    "results/BTAPG_R1S/summary.json",
    "evidence/verification.json",
    "evidence/b_causal.py",
    "evidence/b_causal_result.json",
    "evidence/tag_pool_sim.py",
    "evidence/tag_pool_sim.json",
    "evidence/tag_pool_sim.stdout",
}

def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

def selected(path: str) -> bool:
    if path in ROOT_DOCS or path in EXACT or path in RESEARCH_EXACT or path in EXTRA_EXACT:
        return True
    if any(path.startswith(p) for p in PREFIXES + RESULT_PREFIXES):
        if "/logs/" in path or "/raw_logs/" in path or "/plots/" in path:
            return False
        return True
    return False

def main() -> None:
    commit = git("rev-parse", "HEAD")
    dirty = git("status", "--porcelain")
    if dirty:
        raise SystemExit("Refusing to package a dirty worktree; commit all source and profile changes first.")
    tracked = [x for x in git("ls-files").splitlines() if x and selected(x)]
    missing = [x for x in sorted(ROOT_DOCS | EXACT | RESEARCH_EXACT | EXTRA_EXACT) if not (ROOT / x).is_file()]
    # A few historical optional artifacts may not exist in older trees; record, do not fabricate.
    files = {}
    for rel in tracked:
        p = ROOT / rel
        if p.is_file():
            raw = p.read_bytes()
            files[rel] = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
    manifest = {
        "bundle": "H6-Generalization-Executor-v1",
        "repository": "HUX3273/glial-bicyc",
        "branch": __import__("os").environ.get("GITHUB_REF_NAME") or git("branch", "--show-current"),
        "commit": commit,
        "clean_worktree": True,
        "included_file_count": len(files),
        "included_bytes": sum(x["bytes"] for x in files.values()),
        "files": files,
        "omitted_by_design": [
            "raw training logs and checkpoints",
            "large duplicate historical result dumps",
            "old closed mechanism source trees not imported by the H6 runner",
            "datasets and pretrained weights (must be mounted from the executor environment)",
        ],
        "missing_optional_paths": missing,
    }
    manifest_bytes = json.dumps(manifest, indent=2, sort_keys=True).encode()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for rel in files:
            z.write(ROOT / rel, arcname=f"H6-Generalization-Executor-v1/{rel}")
        z.writestr("H6-Generalization-Executor-v1/BUNDLE_MANIFEST.json", manifest_bytes)
    print(json.dumps({
        "zip": str(OUT),
        "commit": commit,
        "included_file_count": len(files),
        "included_bytes": manifest["included_bytes"],
        "zip_bytes": OUT.stat().st_size,
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
    }, indent=2))

if __name__ == "__main__":
    main()

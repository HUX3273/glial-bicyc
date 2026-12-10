#!/usr/bin/env python3
"""Build a compact, self-contained H6-Generalization executor ZIP with a minimal Git repo."""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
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
    ".gitignore",
    "tests/test_h6_task_conditioned_projection.py",
    "fsccl74/run_iusm.py",
    "tests/test_glia61_infra.py",
    "tests/make_source_manifest.py",
    "tools/build_h6_executor_bundle.py",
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
}
RESULT_PREFIXES = (
    "results/LEBT_APG_INTEGRATION/metrics/",
    "results/LEBT_APG_INTEGRATION/tables/",
    "results/LEBT_APG_INTEGRATION/code_hashes/",
)
EXTRA_EXACT = {
    "evidence/verification.json",
    "evidence/b_causal.py",
    "evidence/b_causal_result.json",
    "evidence/tag_pool_sim.py",
    "evidence/tag_pool_sim.json",
    "evidence/tag_pool_sim.stdout",
}

def git(cwd: pathlib.Path, *args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()

def selected(path: str) -> bool:
    if path in ROOT_DOCS or path in EXACT or path in RESEARCH_EXACT or path in EXTRA_EXACT:
        return True
    if any(path.startswith(p) for p in PREFIXES + RESULT_PREFIXES):
        if "/logs/" in path or "/raw_logs/" in path or "/plots/" in path:
            return False
        return True
    return False

def main() -> None:
    upstream_commit = git(ROOT, "rev-parse", "HEAD")
    dirty = git(ROOT, "status", "--porcelain")
    if dirty:
        raise SystemExit("Refusing to package a dirty worktree; commit all source and profile changes first.")
    tracked = [x for x in git(ROOT, "ls-files").splitlines() if x and selected(x)]
    missing = [x for x in sorted(ROOT_DOCS | EXACT | RESEARCH_EXACT | EXTRA_EXACT) if not (ROOT / x).is_file()]
    files: dict[str, dict[str, int | str]] = {}
    for rel in tracked:
        p = ROOT / rel
        if p.is_file():
            raw = p.read_bytes()
            files[rel] = {"sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}

    manifest = {
        "bundle": "H6-Generalization-Executor-v1",
        "repository": "HUX3273/glial-bicyc",
        "upstream_branch": os.environ.get("GITHUB_REF_NAME", "h6-generalization-v1"),
        "upstream_commit": upstream_commit,
        "clean_upstream_worktree": True,
        "included_file_count": len(files),
        "included_bytes": sum(int(x["bytes"]) for x in files.values()),
        "files": files,
        "omitted_by_design": [
            "raw training logs and checkpoints",
            "large duplicate historical result dumps",
            "closed mechanism source trees not imported by the H6 runner",
            "datasets and pretrained weights (must be mounted from the executor environment)",
        ],
        "missing_optional_paths": missing,
        "git_metadata": "A minimal, clean Git repository is included so the runner can use git rev-parse, git ls-files and git hash-object directly from the unzipped root. Its commit is a curated snapshot; upstream_commit above identifies the exact source revision.",
    }
    manifest_bytes = json.dumps(manifest, indent=2, sort_keys=True).encode()

    with tempfile.TemporaryDirectory(prefix="h6_executor_bundle_") as td:
        bundle_root = pathlib.Path(td) / "H6-Generalization-Executor-v1"
        bundle_root.mkdir()
        for rel in files:
            dest = bundle_root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, dest)
        (bundle_root / "BUNDLE_MANIFEST.json").write_bytes(manifest_bytes)
        (bundle_root / "UPSTREAM_COMMIT.txt").write_text(
            f"repository=HUX3273/glial-bicyc\nbranch={manifest['upstream_branch']}\ncommit={upstream_commit}\n",
            encoding="utf-8",
        )

        git(bundle_root, "init", "-q")
        git(bundle_root, "config", "user.name", "H6-Generalization Bundle Builder")
        git(bundle_root, "config", "user.email", "h6-generalization-bundle@users.noreply.github.com")
        git(bundle_root, "checkout", "-q", "-b", "h6-generalization-v1")
        git(bundle_root, "add", "-A")
        git(bundle_root, "commit", "-q", "-m", f"Curated executor snapshot from {upstream_commit}")
        if git(bundle_root, "status", "--porcelain"):
            raise SystemExit("Curated bundle Git repository is not clean.")

        OUT.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for p in sorted(bundle_root.rglob("*")):
                if p.is_file():
                    z.write(p, arcname=f"H6-Generalization-Executor-v1/{p.relative_to(bundle_root)}")

    print(json.dumps({
        "zip": str(OUT),
        "upstream_commit": upstream_commit,
        "included_file_count": len(files),
        "included_bytes": manifest["included_bytes"],
        "zip_bytes": OUT.stat().st_size,
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "git_metadata_included": True,
    }, indent=2))

if __name__ == "__main__":
    main()

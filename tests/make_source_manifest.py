"""Generate code-only source manifest for FSCCL-61."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess

REPO = "/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl61_dev"
OUT = "/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1b/source_manifest.json"
PREFIXES = ("src/", "runners/", "tests/", "fsccl61/pipeline/")


def main():
    os.chdir(REPO)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], universal_newlines=True).strip()
    branch = subprocess.check_output(["git", "rev-parse", "--abbrev-ref", "HEAD"], universal_newlines=True).strip()
    status = subprocess.check_output(["git", "status", "--porcelain"], universal_newlines=True).strip()
    files = [f for f in subprocess.check_output(["git", "ls-files"], universal_newlines=True).splitlines()
             if f.startswith(PREFIXES)]
    manifest = {}
    for f in files:
        h = hashlib.sha256()
        with open(f, "rb") as fh:
            for b in iter(lambda: fh.read(1 << 20), b""):
                h.update(b)
        manifest[f] = h.hexdigest()
    payload = {
        "repo": REPO,
        "branch": branch,
        "head": head,
        "status_clean": status == "",
        "runtime_commits": {
            "zero_equiv_v4": "b63661eaea28f9d9b27773eb9a211bb490337ac8",
            "fixedbase_10ep": "a385146876c00d7f2eb3291fe6243cb6e799e197",
            "state_shuffled_10ep": "a385146876c00d7f2eb3291fe6243cb6e799e197",
        },
        "historical_runtime_commit": "cfe2593d61e6907792d17bacb5aaf75cc6b36f3f",
        "historical_runtime_is_ancestor": subprocess.run(
            ["git", "merge-base", "--is-ancestor",
             "cfe2593d61e6907792d17bacb5aaf75cc6b36f3f", head]).returncode == 0,
        "code_only": True,
        "n_files": len(manifest),
        "total_bytes": sum(os.path.getsize(f) for f in files),
        "source_sha256": manifest,
    }
    payload["manifest_sha256"] = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, sort_keys=True)
        f.write("\n")
    print(json.dumps({k: payload[k] for k in ("branch", "head", "status_clean",
                                              "n_files", "total_bytes",
                                              "manifest_sha256")}, indent=1))


if __name__ == "__main__":
    main()

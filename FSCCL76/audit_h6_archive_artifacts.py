#!/usr/bin/env python3
"""Read-only inventory of archived H6 run artifacts needed for transport diagnosis.

This script never imports the training stack, never opens checkpoints for deserialization,
never changes files under a run directory, and never launches training. It only inventories
paths/metadata and hashes small text/metadata files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

KEY_PATTERNS = {
    "prototype_or_state": re.compile(
        r"(means?|covs?|prototype|gauss|state[_-]?dump|task[_-]?state|snapshot)", re.I
    ),
    "adapter_or_distiller": re.compile(
        r"(adapter|distiller|lebt|transport|map[_-]?A|map[_-]?D)", re.I
    ),
    "apg_or_update": re.compile(
        r"(apg|projector|operator|gradient|update[_-]?trace)", re.I
    ),
    "metrics_or_audit": re.compile(
        r"(acc[_-]?tag|summary|task[_-]?audit|diagnostic|trace|manifest|run[_-]?record)", re.I
    ),
}
TEXT_SUFFIXES = {".json", ".jsonl", ".txt", ".log", ".yaml", ".yml", ".csv", ".md"}
HASH_LIMIT = 32 * 1024 * 1024


def sha256_small(path: Path) -> str | None:
    if path.stat().st_size > HASH_LIMIT:
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def under(path: Path, root: Path) -> bool:
    try:
        return os.path.commonpath([str(path.resolve()), str(root.resolve())]) == str(root.resolve())
    except ValueError:
        return False


def scan_run(run: dict[str, Any], archive_root: Path) -> dict[str, Any]:
    raw = Path(str(run.get("run_dir", "")))
    run_dir = raw.resolve()
    result: dict[str, Any] = {
        "protocol": run.get("protocol"),
        "method": run.get("method"),
        "seed": run.get("seed"),
        "run_dir": str(raw),
        "exists": run_dir.is_dir(),
        "within_archive_root": under(run_dir, archive_root),
        "file_count": 0,
        "total_bytes": 0,
        "matches": {k: [] for k in KEY_PATTERNS},
        "text_hits": [],
        "errors": [],
    }
    if not result["exists"]:
        result["errors"].append("run_dir_missing")
        return result
    if not result["within_archive_root"]:
        result["errors"].append("run_dir_outside_archive_root_refused")
        return result

    for base, dirs, files in os.walk(run_dir, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not (Path(base) / d).is_symlink())
        for name in sorted(files):
            p = Path(base) / name
            try:
                if p.is_symlink() or not p.is_file():
                    continue
                rel = str(p.relative_to(run_dir))
                size = p.stat().st_size
                result["file_count"] += 1
                result["total_bytes"] += size
                entry = {"path": rel, "size": size}
                for category, pattern in KEY_PATTERNS.items():
                    if pattern.search(rel):
                        result["matches"][category].append(entry)
                if p.suffix.lower() in TEXT_SUFFIXES and size <= HASH_LIMIT:
                    try:
                        data = p.read_text(encoding="utf-8", errors="replace")
                        for needle in ("GLIA_DUMP_STATE_DIR", "means", "covs", "adapter", "distiller"):
                            if needle.lower() in data.lower():
                                result["text_hits"].append({
                                    "path": rel,
                                    "terms": [needle],
                                    "sha256": sha256_small(p),
                                })
                                break
                    except OSError as exc:
                        result["errors"].append(f"read_text:{rel}:{exc}")
            except OSError as exc:
                result["errors"].append(f"stat:{p}:{exc}")

    # Keep the report compact and deterministic.
    for category in result["matches"]:
        result["matches"][category].sort(key=lambda x: x["path"])
    result["text_hits"].sort(key=lambda x: x["path"])
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--audit-json", required=True, help="FSCCL76/stage2r_forgetting_audit.json")
    ap.add_argument("--output", required=True, help="Output JSON path outside the archived run root")
    args = ap.parse_args()

    audit_path = Path(args.audit_json).resolve()
    output_path = Path(args.output).resolve()
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    archive_root = Path(audit["run_root"]).resolve()
    if not archive_root.is_dir():
        raise SystemExit(f"archive root does not exist: {archive_root}")
    if under(output_path, archive_root):
        raise SystemExit("refusing to write inventory inside archived run root")

    runs = audit.get("validation_runs")
    if not isinstance(runs, list) or not runs:
        raise SystemExit("audit JSON has no validation_runs list")

    report = {
        "audit": "read_only_h6_archive_artifact_inventory",
        "source_audit_json": str(audit_path),
        "archive_root": str(archive_root),
        "run_count_expected": len(runs),
        "run_count_scanned": 0,
        "runs": [],
        "summary": {
            "missing_run_dirs": [],
            "runs_with_prototype_or_state_files": [],
            "runs_with_adapter_or_distiller_files": [],
            "runs_with_apg_or_update_files": [],
            "runs_with_state_dump_env_mentions": [],
        },
        "safety": {
            "training_launched": False,
            "checkpoint_deserialization": False,
            "archive_files_modified": False,
            "large_binary_hashing": False,
        },
    }
    for run in runs:
        item = scan_run(run, archive_root)
        report["runs"].append(item)
        report["run_count_scanned"] += 1
        label = f'{item["protocol"]}/{item["method"]}/seed{item["seed"]}'
        if not item["exists"]:
            report["summary"]["missing_run_dirs"].append(label)
        for category, target in (
            ("prototype_or_state", "runs_with_prototype_or_state_files"),
            ("adapter_or_distiller", "runs_with_adapter_or_distiller_files"),
            ("apg_or_update", "runs_with_apg_or_update_files"),
        ):
            if item["matches"][category]:
                report["summary"][target].append(label)
        if any("GLIA_DUMP_STATE_DIR" in h["terms"] for h in item["text_hits"]):
            report["summary"]["runs_with_state_dump_env_mentions"].append(label)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(output_path),
        "runs_scanned": report["run_count_scanned"],
        "missing": report["summary"]["missing_run_dirs"],
        "state_file_runs": report["summary"]["runs_with_prototype_or_state_files"],
        "adapter_file_runs": report["summary"]["runs_with_adapter_or_distiller_files"],
        "training_launched": False,
        "archive_modified": False,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

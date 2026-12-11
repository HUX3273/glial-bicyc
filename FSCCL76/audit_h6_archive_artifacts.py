#!/usr/bin/env python3
"""Read-only inventory of archived H6 run artifacts; never loads checkpoints or trains."""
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
    "checkpoint_or_weights": re.compile(
        r"(checkpoint|(^|[/_.-])model([/_.-]|$)|weights?|state[_-]?dict|\.pt$|\.pth$|\.ckpt$|\.safetensors$)",
        re.I,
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


def scan_run(run: dict[str, Any], allowed_roots: list[Path]) -> dict[str, Any]:
    raw = Path(str(run.get("run_dir", "")))
    run_dir = raw.resolve()
    matched_root = next((str(root) for root in allowed_roots if under(run_dir, root)), None)
    result: dict[str, Any] = {
        "protocol": run.get("protocol"),
        "method": run.get("method"),
        "seed": run.get("seed"),
        "run_dir": str(raw),
        "exists": run_dir.is_dir(),
        "allowed_root": matched_root,
        "file_count": 0,
        "total_bytes": 0,
        "matches": {k: [] for k in KEY_PATTERNS},
        "text_hits": [],
        "errors": [],
    }
    if not result["exists"]:
        result["errors"].append("run_dir_missing")
        return result
    if matched_root is None:
        result["errors"].append("run_dir_outside_all_authorized_roots_refused")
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
                        terms = [
                            needle for needle in (
                                "GLIA_DUMP_STATE_DIR", "means", "covs",
                                "adapter", "distiller", "task_offset",
                                "transport", "projector", "apg"
                            ) if needle.lower() in data.lower()
                        ]
                        if terms:
                            result["text_hits"].append({
                                "path": rel,
                                "terms": terms,
                                "sha256": sha256_small(p),
                            })
                    except OSError as exc:
                        result["errors"].append(f"read_text:{rel}:{exc}")
            except OSError as exc:
                result["errors"].append(f"stat:{p}:{exc}")

    for category in result["matches"]:
        result["matches"][category].sort(key=lambda x: x["path"])
    result["text_hits"].sort(key=lambda x: x["path"])
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--audit-json", required=True, help="FSCCL76/stage2r_forgetting_audit.json")
    ap.add_argument("--output", required=True, help="Output JSON outside all archived run roots")
    args = ap.parse_args()

    audit_path = Path(args.audit_json).resolve()
    output_path = Path(args.output).resolve()
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    allowed_roots = [Path(audit["run_root"]).resolve()]
    if audit.get("smoke_root"):
        allowed_roots.append(Path(audit["smoke_root"]).resolve())
    if any(under(output_path, root) for root in allowed_roots):
        raise SystemExit("refusing to write inventory inside an archived run root")
    for root in allowed_roots:
        if not root.is_dir():
            raise SystemExit(f"authorized archive root does not exist: {root}")

    validation = audit.get("validation_runs")
    if not isinstance(validation, list) or not validation:
        raise SystemExit("audit JSON has no validation_runs list")
    smoke_obj = audit.get("smoke_runs") or {}
    smoke = list(smoke_obj.values()) if isinstance(smoke_obj, dict) else smoke_obj
    runs = list(validation) + list(smoke)
    seen: set[str] = set()
    unique_runs = []
    for run in runs:
        run_dir = str(run.get("run_dir", ""))
        if run_dir and run_dir not in seen:
            seen.add(run_dir)
            unique_runs.append(run)

    report = {
        "audit": "read_only_h6_archive_artifact_inventory",
        "source_audit_json": str(audit_path),
        "authorized_roots": [str(root) for root in allowed_roots],
        "run_count_expected": len(unique_runs),
        "run_count_scanned": 0,
        "runs": [],
        "summary": {
            "missing_run_dirs": [],
            "runs_with_prototype_or_state_files": [],
            "runs_with_adapter_or_distiller_files": [],
            "runs_with_apg_or_update_files": [],
            "runs_with_checkpoint_or_weights": [],
            "runs_with_state_dump_env_mentions": [],
        },
        "safety": {
            "training_launched": False,
            "checkpoint_deserialization": False,
            "archive_files_modified": False,
            "large_binary_hashing": False,
        },
    }
    for run in unique_runs:
        item = scan_run(run, allowed_roots)
        report["runs"].append(item)
        report["run_count_scanned"] += 1
        label = f'{item["protocol"]}/{item["method"]}/seed{item["seed"]}'
        if not item["exists"]:
            report["summary"]["missing_run_dirs"].append(label)
        for category, target in (
            ("prototype_or_state", "runs_with_prototype_or_state_files"),
            ("adapter_or_distiller", "runs_with_adapter_or_distiller_files"),
            ("apg_or_update", "runs_with_apg_or_update_files"),
            ("checkpoint_or_weights", "runs_with_checkpoint_or_weights"),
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
        "apg_file_runs": report["summary"]["runs_with_apg_or_update_files"],
        "checkpoint_file_runs": report["summary"]["runs_with_checkpoint_or_weights"],
        "training_launched": False,
        "archive_modified": False,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Immutable run directory manager for FSCCL-61."""
from __future__ import annotations

import json
import os
import re
import time
from typing import Dict


def _safe(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(s))[:80]


def make_run_id(arm: str, seed: int, commit: str, config_hash: str,
                tag: str = "") -> str:
    return "_".join([
        _safe(arm), f"s{int(seed)}", _safe(commit)[:12],
        _safe(config_hash)[:12], _safe(tag) or time.strftime("%Y%m%dT%H%M%S"),
    ])


def reserve_run_dir(root: str, run_id: str) -> str:
    """Create a new run directory atomically; never delete or reuse one."""
    path = os.path.join(root, run_id)
    os.makedirs(root, exist_ok=True)
    try:
        os.mkdir(path)  # exclusive: fails if it already exists
    except FileExistsError:
        raise FileExistsError(f"run_id already exists, refusing to overwrite: {path}")
    return path


def write_run_record(path: str, record: Dict) -> str:
    p = os.path.join(path, "run_record.json")
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(record, f, indent=2, sort_keys=True)
        f.write("\n")
    os.replace(tmp, p)
    return p


def run_stage(root: str, arm: str, seed: int, commit: str, config_hash: str,
              tag: str, record: Dict) -> str:
    """Reserve an immutable run dir and persist its launch record."""
    rid = make_run_id(arm, seed, commit, config_hash, tag)
    path = reserve_run_dir(root, rid)
    rec = dict(record)
    rec.update({"run_id": rid, "arm": arm, "seed": int(seed),
                "commit": commit, "config_hash": config_hash})
    write_run_record(path, rec)
    return path

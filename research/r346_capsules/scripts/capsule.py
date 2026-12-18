#!/usr/bin/env python3
"""R346 boundary capsule reader/verifier (research-side tool)."""
from __future__ import annotations

import hashlib, json, os
from pathlib import Path

import torch


def load_capsule(path, verify=True):
    """Load a capsule directory; return (manifest, tensors, complete)."""
    path = Path(path)
    mp = path / "manifest.json"
    if not mp.is_file():
        return None, {}, False
    meta = json.loads(mp.read_text(encoding="utf-8"))
    tensors = {}
    complete = bool(meta.get("complete"))
    for name, rec in meta.get("files", {}).items():
        p = path / f"{name}.pt"
        if not p.is_file():
            complete = False
            continue
        if verify:
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            if h != rec.get("sha256"):
                complete = False
                continue
        t = torch.load(p, map_location="cpu")
        if verify:
            if list(t.shape) != rec.get("shape") or str(t.dtype) != rec.get("dtype"):
                complete = False
            if not bool(torch.isfinite(t.float()).all()):
                complete = False
        tensors[name] = t
    return meta, tensors, complete

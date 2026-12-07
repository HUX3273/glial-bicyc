"""Step-level trace for zero-intervention bit-equivalence tests.

Only active when GLIA_FSCCL61_TRACE_PATH is set.  Hashing is read-only and
does not consume RNG or modify parameters.
"""
from __future__ import annotations

import hashlib
import json
import os
from typing import Iterable

import torch


def trace_path() -> str:
    return os.environ.get("GLIA_FSCCL61_TRACE_PATH", "").strip()


def _tensor_bytes(t: torch.Tensor) -> bytes:
    t = t.detach().float().cpu().contiguous()
    return str(tuple(t.shape)).encode() + t.numpy().tobytes()


def tensor_checksum(params: Iterable[torch.Tensor]) -> str:
    h = hashlib.sha256()
    for p in params:
        if p is None:
            continue
        h.update(_tensor_bytes(p))
    return h.hexdigest()


def grad_checksum(params: Iterable[torch.Tensor]) -> str:
    h = hashlib.sha256()
    for p in params:
        if p is None:
            continue
        h.update(_tensor_bytes(p.grad if p.grad is not None else torch.zeros_like(p)))
    return h.hexdigest()


def optimizer_checksum(optimizer) -> str:
    sd = optimizer.state_dict()
    h = hashlib.sha256()
    h.update(json.dumps(sd.get("param_groups", []), sort_keys=True, default=str).encode())
    state = sd.get("state", {})
    for key in sorted(state, key=str):
        h.update(str(key).encode())
        for k in sorted(state[key], key=str):
            v = state[key][k]
            if torch.is_tensor(v):
                h.update(str(k).encode())
                h.update(_tensor_bytes(v))
            else:
                h.update(f"{k}={v}".encode())
    return h.hexdigest()


def write_step_trace(*, task: int, epoch: int, batch_idx: int,
                     loss: float, cls_loss: float, kd_loss: float,
                     params: Iterable[torch.Tensor],
                     optimizer=None, lr: float, action: dict | None = None) -> None:
    path = trace_path()
    if not path:
        return
    rec = {
        "task": int(task),
        "epoch": int(epoch),
        "batch_idx": int(batch_idx),
        "loss": float(loss),
        "cls_loss": float(cls_loss),
        "kd_loss": float(kd_loss),
        "param_sha256": tensor_checksum(params),
        "grad_sha256": grad_checksum(params),
        "lr": float(lr),
        "action": action or {},
    }
    if optimizer is not None:
        rec["optimizer_sha256"] = optimizer_checksum(optimizer)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, sort_keys=True) + "\n")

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


def tensor_checksum(params: Iterable[torch.Tensor]) -> str:
    h = hashlib.sha256()
    for p in params:
        if p is None:
            continue
        t = p.detach().float().cpu().contiguous()
        h.update(str(tuple(t.shape)).encode())
        h.update(t.numpy().tobytes())
    return h.hexdigest()


def write_step_trace(*, task: int, epoch: int, batch_idx: int,
                     loss: float, cls_loss: float, kd_loss: float,
                     params: Iterable[torch.Tensor],
                     lr: float, action: dict | None = None) -> None:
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
        "lr": float(lr),
        "action": action or {},
    }
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, sort_keys=True) + "\n")

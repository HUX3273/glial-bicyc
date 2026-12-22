"""Small state-transfer helpers for H6-AR's boundary-local A optimizer."""
from __future__ import annotations

import copy
import json
import math
import os

import torch


def capture_momentum_state(optimizer):
    """Snapshot optimizer buffers and parameter order, excluding scheduler state."""
    state = optimizer.state_dict()
    return {
        "param_groups": [{"params": list(group["params"])}
                         for group in state.get("param_groups", [])],
        "state": copy.deepcopy(state.get("state", {})),
    }


def restore_momentum_state(optimizer, saved):
    """Restore compatible SGD momentum buffers without changing fresh group options.

    Returns the number of restored parameter buffers and their joint L2 norm.
    A structure or shape mismatch fails closed and leaves the new optimizer alone.
    """
    if not isinstance(saved, dict):
        return 0, 0.0

    current = optimizer.state_dict()
    old_groups = saved.get("param_groups")
    old_state = saved.get("state")
    new_groups = current.get("param_groups")
    if not isinstance(old_groups, list) or not isinstance(old_state, dict):
        return 0, 0.0
    if not isinstance(new_groups, list) or len(old_groups) != len(new_groups):
        return 0, 0.0

    restored = {}
    norm_sq = 0.0
    count = 0
    for group_index, (old_group, new_group) in enumerate(zip(old_groups, new_groups)):
        old_ids = old_group.get("params", [])
        new_ids = new_group.get("params", [])
        params = optimizer.param_groups[group_index].get("params", [])
        if len(old_ids) != len(new_ids) or len(new_ids) != len(params):
            return 0, 0.0
        for old_id, new_id, param in zip(old_ids, new_ids, params):
            entry = old_state.get(old_id, {})
            if not isinstance(entry, dict) or "momentum_buffer" not in entry:
                continue
            buffer = entry["momentum_buffer"]
            if not torch.is_tensor(buffer) or tuple(buffer.shape) != tuple(param.shape):
                return 0, 0.0
            if not bool(torch.isfinite(buffer).all()):
                return 0, 0.0
            restored[new_id] = copy.deepcopy(entry)
            norm_sq += float(buffer.detach().float().pow(2).sum().item())
            count += 1

    if count == 0:
        return 0, 0.0
    current["state"] = restored
    optimizer.load_state_dict(current)
    return count, norm_sq ** 0.5


def parameter_update_norm(module, before):
    """Return the joint L2 parameter change from a detached start snapshot."""
    params = list(module.parameters())
    if before is None or len(params) != len(before):
        return 0.0
    norm_sq = 0.0
    for param, initial in zip(params, before):
        if tuple(param.shape) != tuple(initial.shape):
            return 0.0
        norm_sq += float((param.detach().float() - initial.float()).pow(2).sum().item())
    return norm_sq ** 0.5


def append_applied_record(path, route, restored_buffers,
                          momentum_norm, optimizer_steps, update_norm,
                          current_pair_loss):
    """Append one JSONL row only when a nonzero carried buffer was used."""
    if (not str(path or "").strip() or int(restored_buffers) <= 0
            or not math.isfinite(float(momentum_norm)) or float(momentum_norm) <= 0.0
            or int(optimizer_steps) <= 0):
        return False
    record = {
        "kind": "h6_a_optimizer_momentum_reuse",
        "route": str(route),
        "restored_buffers": int(restored_buffers),
        "momentum_buffer_norm": float(momentum_norm),
        "optimizer_steps_after_restore": int(optimizer_steps),
        "a_parameter_update_norm": float(update_norm),
        "last_current_pair_loss": float(current_pair_loss),
    }
    try:
        parent = os.path.dirname(os.path.abspath(path))
        os.makedirs(parent, exist_ok=True)
        with open(path, "a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, sort_keys=True) + "\n")
        return True
    except Exception:
        # Telemetry must not interrupt training.
        return False

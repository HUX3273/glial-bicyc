# -*- coding: utf-8 -*-
"""C117 AMOC — A-map optimizer-state continuity across the task/boundary split.

Scientific object
-----------------
H6-AR trains its companion adapter during the task phase inside
``bicyc_apg.Appr.train_backbone``: the adapter is one of ``flat_params`` and
receives SGD-with-momentum updates for ``nepochs`` epochs (lr = 0.1 * lr for
t > 0, momentum 0.9, weight_decay 5e-4).  At the end of the task the adapter
weights are saved as ``adapter_module``.

At the immediately following task boundary (t > 0), ``bicyc_lebt.Appr``
warm-starts a fresh adapter from those exact weights and fits the boundary
transport map ``A_g`` with ``get_adapter_optimizer``, which uses the *same*
SGD hyperparameters (lr = lr_adapter = 0.01, momentum 0.9, weight_decay 5e-4)
but a brand-new optimizer with an empty state.  The momentum buffer that the
adapter accumulated on the same parameter vector is discarded, so the first
refit updates are driven by a single minibatch gradient instead of the low-pass
averaged task-phase descent direction.

This module carries that one state object across the phase boundary:

    b_0^{refit} = b_T^{task}          (same parameter vector, same optimizer law)

No loss, prototype, routing mask, schedule or hyper-parameter changes.  The
captured buffers are validated (shape, dtype, finiteness) and restored
fail-closed into the new SGD optimizer's state before the first refit step.

Why this is a protocol-invariant mechanism: the boundary refit step budget is
protocol dependent (17 batches/epoch on P0 vs 8 on P3; 85 vs 40 steps at 10ep,
255 vs 120 at 30ep) and the number of boundaries is 2x larger on P3.  A cold
optimizer start is a fixed-duration transient whose share of each boundary fit
is larger when the fit is shorter; carrying the state removes that transient
without introducing any task-index, class-count or protocol branch.
"""
from __future__ import annotations

import os
from typing import Dict, List, Optional

import torch

ENV_FLAG = "GLIA_H6_C117"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the C117 flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_amap_momentum_continuity", False))


def capture_module_momentum(optimizer, module) -> Optional[Dict[str, object]]:
    """Snapshot ``module``'s SGD momentum buffers from ``optimizer`` on CPU.

    Fails closed (returns ``None``) if any parameter lacks a finite,
    correctly shaped momentum buffer: a partial parameter-order match would
    silently inject a misaligned vector and is never acceptable.
    """
    try:
        params = list(module.parameters())
        if not params:
            return None
        buffers: List[torch.Tensor] = []
        norm_sq = 0.0
        for p in params:
            st = optimizer.state.get(p) if isinstance(optimizer.state, dict) else None
            if not isinstance(st, dict) or "momentum_buffer" not in st:
                return None
            buf = st.get("momentum_buffer")
            if not torch.is_tensor(buf) or tuple(buf.shape) != tuple(p.shape):
                return None
            b = buf.detach()
            if not bool(torch.isfinite(b).all()):
                return None
            b_cpu = b.to(device="cpu", dtype=torch.float32).clone()
            buffers.append(b_cpu)
            norm_sq += float(b_cpu.pow(2).sum().item())
        return {
            "buffers": buffers,
            "shapes": [tuple(p.shape) for p in params],
            "param_count": len(params),
            "momentum_norm": float(norm_sq) ** 0.5,
        }
    except Exception:
        return None


def restore_module_momentum(optimizer, module, saved) -> Dict[str, float]:
    """Install saved momentum buffers into a fresh optimizer for ``module``.

    Returns a telemetry dict; ``restored_buffers`` is 0 when the saved state is
    missing, malformed, mismatched or non-finite (the fresh optimizer is then
    left untouched, reproducing the parent cold start).
    """
    info = {
        "restored_buffers": 0,
        "param_count": 0,
        "momentum_norm": 0.0,
        "param_norm": 0.0,
        "predicted_offset_norm": 0.0,
    }
    try:
        params = list(module.parameters())
        info["param_count"] = len(params)
        with torch.no_grad():
            p_norm_sq = sum(float(p.detach().float().pow(2).sum().item()) for p in params)
        info["param_norm"] = float(p_norm_sq) ** 0.5
        if not isinstance(saved, dict):
            return info
        buffers = saved.get("buffers")
        if not isinstance(buffers, (list, tuple)) or len(buffers) != len(params) or not params:
            return info
        validated = []
        for p, buf in zip(params, buffers):
            if not torch.is_tensor(buf) or tuple(buf.shape) != tuple(p.shape):
                return info
            b = buf.detach().to(device=p.device, dtype=p.dtype)
            if not bool(torch.isfinite(b).all()):
                return info
            validated.append(b.clone())
        for p, b in zip(params, validated):
            st = optimizer.state.get(p)
            if not isinstance(st, dict):
                st = {}
                optimizer.state[p] = st
            st["momentum_buffer"] = b
        norm_sq = sum(float(b.detach().float().pow(2).sum().item()) for b in validated)
        mom_norm = float(norm_sq) ** 0.5
        lr = 0.01
        mu = 0.9
        if getattr(optimizer, "param_groups", None):
            g0 = optimizer.param_groups[0]
            lr = float(g0.get("lr", lr))
            mu = float(g0.get("momentum", mu))
        denom = max(1.0 - mu, 1e-9)
        # PyTorch SGD applies buf_k = mu^k * b_0 (k >= 1) added to the cold
        # iterates, so the total asymptotic parameter offset is
        # -lr * mu/(1-mu) * b_0.
        info.update({
            "restored_buffers": len(validated),
            "momentum_norm": mom_norm,
            "predicted_offset_norm": float(lr) * float(mu) * mom_norm / denom,
        })
    except Exception:
        return {
            "restored_buffers": 0,
            "param_count": 0,
            "momentum_norm": 0.0,
            "param_norm": 0.0,
            "predicted_offset_norm": 0.0,
        }
    return info


def snapshot_module_params(module) -> List[torch.Tensor]:
    """Detached float32 CPU copies of ``module`` parameters (for update norms)."""
    return [p.detach().to(device="cpu", dtype=torch.float32).clone()
            for p in module.parameters()]


def module_update_norm(module, before) -> float:
    """L2 parameter displacement from a detached start snapshot."""
    try:
        params = list(module.parameters())
        if before is None or len(params) != len(before):
            return 0.0
        total = 0.0
        for p, b0 in zip(params, before):
            if tuple(p.shape) != tuple(b0.shape):
                return 0.0
            total += float((p.detach().to("cpu", dtype=torch.float32)
                            - b0.to("cpu", dtype=torch.float32)).pow(2).sum().item())
        return float(total) ** 0.5
    except Exception:
        return 0.0


def telemetry_record(info: Dict[str, float], task: int, epochs: int,
                     steps: int, update_norm: float) -> Dict[str, float]:
    """Numeric telemetry record (event prefix ``h6_`` -> diag_counts)."""
    info = info or {}
    return {
        "event": "h6_c117_amoc",
        "phase": "boundary_refit",
        "task": int(task),
        "c117_active": 1,
        "c117_restored_buffers": int(info.get("restored_buffers", 0)),
        "c117_param_count": int(info.get("param_count", 0)),
        "c117_momentum_norm": float(info.get("momentum_norm", 0.0)),
        "c117_param_norm": float(info.get("param_norm", 0.0)),
        "c117_predicted_offset_norm": float(info.get("predicted_offset_norm", 0.0)),
        "c117_refit_epochs": int(epochs),
        "c117_refit_steps": int(steps),
        "c117_refit_update_norm": float(update_norm),
    }

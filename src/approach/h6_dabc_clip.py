"""DABC: dominance-aware clipping for H6 shared/private parameter blocks.

The original H6 loop clips the concatenated gradient of
(model + classifier criterion + distiller + adapter) to one L2 ball.
DABC keeps that same global norm bound, but when the private KD modules
dominate the shared model/criterion block, it projects each block into an
equal-radius sub-ball.  The branch is parameter-free and batch-local.
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence

import torch


def validate_parameter_partition(flat_params, shared_params, private_params):
    """Require shared/private blocks to be a disjoint exhaustive partition."""
    flat_ids = [id(p) for p in flat_params]
    shared_ids = [id(p) for p in shared_params]
    private_ids = [id(p) for p in private_params]
    block_ids = shared_ids + private_ids
    if len(flat_ids) != len(set(flat_ids)):
        raise ValueError("flat_params contains duplicate parameter objects")
    if len(block_ids) != len(set(block_ids)):
        raise ValueError("DABC shared/private blocks overlap")
    if set(flat_ids) != set(block_ids):
        raise ValueError("DABC shared/private blocks do not cover flat_params")
    return {
        "flat_parameter_tensors": len(flat_ids),
        "shared_parameter_tensors": len(shared_ids),
        "private_parameter_tensors": len(private_ids),
    }


def _block_norm(params: Sequence[torch.nn.Parameter]) -> float:
    # clip_grad_norm_ with an infinite cap is a no-op for finite gradients and
    # uses PyTorch's optimized foreach norm implementation.  Non-finite norms
    # fail before any gradient is modified.
    norm = torch.nn.utils.clip_grad_norm_(
        params, float("inf"), error_if_nonfinite=True
    )
    return float(norm.detach().cpu())


def _scale_gradients(params: Sequence[torch.nn.Parameter], scale: float) -> None:
    if scale >= 1.0:
        return
    with torch.no_grad():
        for parameter in params:
            if parameter.grad is not None:
                parameter.grad.mul_(float(scale))


def dominance_aware_block_clip(
    flat_params: Sequence[torch.nn.Parameter],
    shared_params: Sequence[torch.nn.Parameter],
    private_params: Sequence[torch.nn.Parameter],
    max_norm: float = 1.0,
):
    """Clip one H6 batch while preventing private-block dominance.

    Let g_S be gradients of the shared feature model + classifier criterion,
    and g_P gradients of the private distiller + adapter.  The inherited
    global trust-region radius is tau=max_norm.

    - If ||g|| <= tau, do nothing.
    - If ||g_P|| <= ||g_S||, retain the exact original global clipping rule.
    - If ||g_P|| > ||g_S|| > 0 and ||g|| > tau, clip both blocks to
      tau/sqrt(2).  Their concatenated norm therefore remains <= tau.

    At ||g_P||=||g_S|| the two branches agree exactly whenever clipping is
    active.  No loss, optimizer, learning-rate, or schedule is changed.
    """
    tau = float(max_norm)
    if not math.isfinite(tau) or tau <= 0.0:
        raise ValueError(f"max_norm must be finite and positive, got {max_norm!r}")

    shared_norm = _block_norm(shared_params)
    private_norm = _block_norm(private_params)
    global_norm = math.hypot(shared_norm, private_norm)
    global_reference_scale = min(1.0, tau / (global_norm + 1e-6))
    active_blocks = int(shared_norm > 0.0) + int(private_norm > 0.0)
    private_dominant = bool(
        private_norm > shared_norm and shared_norm > 0.0 and private_norm > 0.0
    )

    block_radius = None
    if global_norm <= tau:
        strategy = "no_clip"
        shared_scale = 1.0
        private_scale = 1.0
    elif private_dominant:
        strategy = "private_dominant_balanced"
        block_radius = tau / math.sqrt(2.0)
        shared_scale = min(1.0, block_radius / (shared_norm + 1e-6))
        private_scale = min(1.0, block_radius / (private_norm + 1e-6))
        _scale_gradients(shared_params, shared_scale)
        _scale_gradients(private_params, private_scale)
    else:
        strategy = "global"
        shared_scale = global_reference_scale
        private_scale = global_reference_scale
        _scale_gradients(flat_params, global_reference_scale)

    shared_post = shared_norm * shared_scale
    private_post = private_norm * private_scale
    global_post = math.hypot(shared_post, private_post)
    if global_post > tau + 1e-5:
        raise RuntimeError(
            f"DABC exceeded inherited global norm bound: {global_post} > {tau}"
        )

    return {
        "strategy": strategy,
        "private_dominant": int(private_dominant),
        "active_blocks": int(active_blocks),
        "global_bound": tau,
        "block_radius": block_radius,
        "shared_pre_norm": shared_norm,
        "private_pre_norm": private_norm,
        "global_pre_norm": global_norm,
        "shared_scale": float(shared_scale),
        "private_scale": float(private_scale),
        "global_reference_scale": float(global_reference_scale),
        "shared_post_norm": float(shared_post),
        "private_post_norm": float(private_post),
        "global_post_norm": float(global_post),
    }

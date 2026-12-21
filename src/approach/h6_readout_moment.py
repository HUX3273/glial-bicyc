# -*- coding: utf-8 -*-
"""R375 readout-aligned angular + radial-moment transport objective.

The old H6 D-anchor is a pointwise Euclidean regression.  R375 separates its
exact radial/tangential decomposition, keeps the readout-consumed angular
geometry, and replaces pointwise radial matching with batch radial first/second
moment matching.  Each component is dose-matched to the corresponding component
of the frozen coordinate MSE using detached EMAs.  No parameters, replay,
task-index schedule, or external controller are introduced.
"""
from __future__ import annotations

import math
from typing import Dict, Optional

import torch
import torch.nn.functional as F


def _dose_match(value: torch.Tensor, reference: torch.Tensor,
                state: Dict[str, Optional[float]], beta: float = 0.99,
                cap: float = 1e4):
    v = float(value.detach().item())
    r = float(reference.detach().item())
    old_v, old_r = state.get("value"), state.get("reference")
    state["value"] = v if old_v is None else beta * float(old_v) + (1.0 - beta) * v
    state["reference"] = r if old_r is None else beta * float(old_r) + (1.0 - beta) * r
    scale = float(state["reference"]) / max(float(state["value"]), 1e-8)
    if not math.isfinite(scale):
        raise RuntimeError("R375 dose-matching scale is non-finite")
    scale = min(max(scale, 0.0), float(cap))
    return value * scale, scale


def readout_moment_transport_loss(z_ref: torch.Tensor, z_map: torch.Tensor,
                                  state: Optional[dict] = None,
                                  beta: float = 0.99, cap: float = 1e4):
    """Return R375 D-anchor and finite diagnostics.

    For each paired feature x,y:
      ||y-x||^2 = (||y||-||x||)^2
                   + ||y|| ||x|| ||y/||y|| - x/||x||||^2.

    The angular component is measured on normalized features, as consumed by
    the official normalized Mahalanobis readout.  The radial component matches
    only the batch mean and variance of feature radii, not per-example radii;
    this preserves coarse radial calibration while releasing samplewise radial
    degrees of freedom.  Both losses are divided by feature dimension to use
    the same units as F.mse_loss.

    Detached EMA ratios independently match the value scale of each new
    component to the corresponding radial/tangential component of the original
    coordinate MSE.  The total reference dose is therefore conserved without
    making the gradient direction revert to pointwise Euclidean regression.
    """
    if not isinstance(z_ref, torch.Tensor) or not isinstance(z_map, torch.Tensor):
        raise TypeError("z_ref and z_map must be tensors")
    if z_ref.ndim != 2 or z_map.shape != z_ref.shape:
        raise ValueError(f"expected matching [batch, feature] tensors, got {z_ref.shape}, {z_map.shape}")
    if z_ref.shape[0] < 2 or z_ref.shape[1] < 1:
        raise ValueError("R375 requires at least two samples and one feature")
    if not torch.isfinite(z_ref).all() or not torch.isfinite(z_map).all():
        raise RuntimeError("R375 received non-finite features")

    x = z_ref.detach().float()
    y = z_map.float()
    dim = int(x.shape[1])
    eps = 1e-8
    rx = torch.linalg.vector_norm(x, dim=1).clamp_min(eps)
    ry = torch.linalg.vector_norm(y, dim=1).clamp_min(eps)
    ux = F.normalize(x, p=2.0, dim=-1, eps=eps)
    uy = F.normalize(y, p=2.0, dim=-1, eps=eps)
    chord2 = (uy - ux).pow(2).sum(dim=1)

    # Tangential term in the exact decomposition of pointwise coordinate MSE.
    ang = chord2.mean() / float(dim)
    with torch.no_grad():
        ang_ref = (rx * ry.detach() * chord2.detach()).mean() / float(dim)
        mse_ref = F.mse_loss(y.detach(), x)
        # Exact radial part of the pointwise coordinate MSE (for dose reference).
        rad_ref = (ry.detach() - rx).pow(2).mean() / float(dim)

    # Distributional radial constraint: preserve first and second radius moments,
    # not sample-to-sample radial correspondence.
    mean_x, mean_y = rx.mean(), ry.mean()
    var_x = (rx - mean_x).pow(2).mean()
    var_y = (ry - mean_y).pow(2).mean()
    radius_scale = mean_x.detach().clamp_min(eps)
    rad = ((mean_y - mean_x).pow(2) + (var_y - var_x).pow(2) / radius_scale.pow(2)) / float(dim)

    if state is None:
        state = {}
    ang_state = state.setdefault("angular", {})
    rad_state = state.setdefault("radial", {})
    ang_scaled, ang_scale = _dose_match(ang, ang_ref, ang_state, beta=beta, cap=cap)
    rad_scaled, rad_scale = _dose_match(rad, rad_ref, rad_state, beta=beta, cap=cap)
    loss = ang_scaled + rad_scaled
    if not torch.isfinite(loss):
        raise RuntimeError("R375 readout-moment transport loss is non-finite")
    stats = {
        "r375_active": True,
        "r375_ang_raw": float(ang.detach().item()),
        "r375_ang_ref": float(ang_ref.detach().item()),
        "r375_ang_scale": float(ang_scale),
        "r375_rad_raw": float(rad.detach().item()),
        "r375_rad_ref": float(rad_ref.detach().item()),
        "r375_rad_scale": float(rad_scale),
        "r375_mse_ref": float(mse_ref.detach().item()),
        "r375_loss": float(loss.detach().item()),
        "r375_radius_mean_ref": float(mean_x.detach().item()),
        "r375_radius_mean_map": float(mean_y.detach().item()),
        "r375_radius_var_ref": float(var_x.detach().item()),
        "r375_radius_var_map": float(var_y.detach().item()),
    }
    return loss, stats

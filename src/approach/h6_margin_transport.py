# -*- coding: utf-8 -*-
"""R376 long-horizon balanced readout-margin transport.

Uses only stored old-class Gaussian sufficient statistics.  At each task
boundary, each old class mean is paired with its nearest readout competitors.
During training, the existing A/D transport cycle is required to preserve
those *actual Mahalanobis readout margins*.  A class-balanced risk term
penalizes concentration of transport error in a subset of old classes.
No old images, replay, task index, schedule, or trainable state is introduced.
"""
from __future__ import annotations

from typing import Dict, Optional

import torch
import torch.nn.functional as F


def _scores(z: torch.Tensor, means: torch.Tensor,
            precision: torch.Tensor, normalize: bool) -> torch.Tensor:
    if normalize:
        z = F.normalize(z, dim=-1)
        means = F.normalize(means, dim=-1)
    cols = []
    for c in range(int(means.shape[0])):
        d = z - means[c].unsqueeze(0)
        cols.append(-0.5 * torch.einsum("bi,ij,bj->b", d, precision[c], d))
    return torch.stack(cols, dim=1)


@torch.no_grad()
def build_margin_reference(means: torch.Tensor, precision: torch.Tensor,
                           normalize: bool = False, max_competitors: int = 4):
    """Freeze old-readout margins and nearest competitors for every old class."""
    if means.ndim != 2 or precision.ndim != 3:
        raise ValueError("means must be [C,S] and precision [C,S,S]")
    c, s = means.shape
    if c < 2 or tuple(precision.shape) != (c, s, s):
        raise ValueError("invalid old-class readout statistics")
    mu = means.detach().float()
    q = precision.detach().float()
    if not torch.isfinite(mu).all() or not torch.isfinite(q).all():
        raise RuntimeError("non-finite old-class readout statistics")
    scores = _scores(mu, mu, q, bool(normalize))
    competitors = min(int(max_competitors), c - 1)
    if competitors < 1:
        raise ValueError("at least one competitor is required")
    ranking = scores.clone()
    ranking.fill_diagonal_(-torch.inf)
    neighbor_idx = ranking.topk(competitors, dim=1, largest=True).indices
    own = scores.diagonal().unsqueeze(1)
    rival = scores.gather(1, neighbor_idx)
    margins = own - rival
    scale = margins.pow(2).mean(dim=1, keepdim=True).sqrt().clamp_min(1e-6)
    return {
        "means": mu,
        "precision": q,
        "normalize": bool(normalize),
        "neighbor_idx": neighbor_idx.detach(),
        "margin_ref": margins.detach(),
        "margin_scale": scale.detach(),
        "n_classes": int(c),
        "n_features": int(s),
    }


def _dose_match(value: torch.Tensor, reference: torch.Tensor,
                state: Dict[str, Optional[float]], beta: float = 0.99,
                cap: float = 1e4):
    v = float(value.detach().item())
    r = float(reference.detach().item())
    old_v, old_r = state.get("value"), state.get("reference")
    state["value"] = v if old_v is None else beta * float(old_v) + (1.0 - beta) * v
    state["reference"] = r if old_r is None else beta * float(old_r) + (1.0 - beta) * r
    scale = float(state["reference"]) / max(float(state["value"]), 1e-8)
    if not torch.isfinite(torch.tensor(scale)):
        raise RuntimeError("R376 margin dose scale is non-finite")
    scale = min(max(scale, 0.0), float(cap))
    return value * scale, scale


def balanced_readout_margin_cycle_loss(adapter, distiller, reference: dict,
                                       state: Optional[dict],
                                       dose_reference: torch.Tensor,
                                       beta: float = 0.99, cap: float = 1e4):
    """Preserve old-readout margins after the live A->D prototype transport cycle.

    The objective uses per-class nearest competitors, not posterior KL.  Margin
    errors are normalized by each class's own frozen margin RMS, then aggregated
    as mean(class error) + variance(class error): the mean prevents uniform
    damage from hiding, while the variance penalizes damage concentrated in a
    subset of classes.
    """
    if not isinstance(reference, dict):
        raise TypeError("R376 requires a frozen margin reference")
    mu = reference["means"]
    q = reference["precision"]
    idx = reference["neighbor_idx"]
    margin_ref = reference["margin_ref"]
    margin_scale = reference["margin_scale"]
    if mu.ndim != 2 or idx.ndim != 2 or idx.shape[0] != mu.shape[0]:
        raise ValueError("malformed R376 margin reference")

    # Both maps remain live: gradients flow through A_g and D_g, while the
    # sufficient-statistic teacher and competitor selection stay detached.
    mapped = distiller(adapter(mu))
    if mapped.shape != mu.shape or not torch.isfinite(mapped).all():
        raise RuntimeError("R376 prototype cycle produced invalid features")
    query = F.normalize(mapped, dim=-1) if reference["normalize"] else mapped
    prototypes = F.normalize(mu, dim=-1) if reference["normalize"] else mu

    d_pos = query - prototypes
    own_q = q
    own_score = -0.5 * torch.einsum("bi,bij,bj->b", d_pos, own_q, d_pos)

    rival_mu = prototypes[idx]
    rival_q = q[idx]
    d_neg = query.unsqueeze(1) - rival_mu
    rival_score = -0.5 * torch.einsum("bki,bkij,bkj->bk", d_neg, rival_q, d_neg)
    margins = own_score.unsqueeze(1) - rival_score
    normalized_error = (margins - margin_ref) / margin_scale
    per_class = F.smooth_l1_loss(
        normalized_error, torch.zeros_like(normalized_error), reduction="none"
    ).mean(dim=1)
    mean_error = per_class.mean()
    imbalance = per_class.var(unbiased=False)
    raw = mean_error + imbalance

    if state is None:
        state = {}
    scaled, scale = _dose_match(raw, dose_reference.detach(), state,
                                beta=beta, cap=cap)
    stats = {
        "lbmt_active": True,
        "lbmt_raw": float(raw.detach().item()),
        "lbmt_scaled": float(scaled.detach().item()),
        "lbmt_scale": float(scale),
        "lbmt_class_loss_mean": float(mean_error.detach().item()),
        "lbmt_class_loss_std": float(per_class.detach().std(unbiased=False).item()),
        "lbmt_class_loss_max": float(per_class.detach().max().item()),
        "lbmt_margin_abs_error": float((margins - margin_ref).abs().mean().detach().item()),
        "lbmt_n_classes": int(mu.shape[0]),
        "lbmt_n_competitors": int(idx.shape[1]),
    }
    if not torch.isfinite(scaled):
        raise RuntimeError("R376 balanced margin loss is non-finite")
    return scaled, stats

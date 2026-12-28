"""Norm-preserving Pareto merge for conflicting CE/KD feature gradients.

The operator is identity unless the two observed shared-feature gradients
conflict (negative inner product). In the conflict case it computes the
minimum-norm convex combination (the two-objective MGDA solution), then
rescales that direction to preserve the norm of the original CE+KD sum.
No loss coefficient, task schedule, replay, or parameter-block rescaling.
"""
from __future__ import annotations

from typing import Dict, Tuple

import torch


def pareto_feature_merge(
    grad_ce: torch.Tensor,
    grad_kd: torch.Tensor,
    *,
    eps: float = 1e-12,
) -> Tuple[torch.Tensor, Dict[str, float]]:
    """Return a norm-preserving Pareto direction and auditable scalar stats.

    For conflicting gradients g_c, g_k, solve
        min_{a in [0,1]} ||a g_c + (1-a) g_k||^2.
    The solution is the minimum-norm point on their convex hull and, when
    non-degenerate, has non-negative inner product with both objectives.
    Its direction is rescaled to ||g_c + g_k||, so the intervention changes
    direction but not the original combined gradient budget.

    Exact/near antiparallel gradients have no useful common descent direction;
    the function fails closed to the original sum in that degenerate case.
    """
    if grad_ce.shape != grad_kd.shape:
        raise ValueError(
            f"CE/KD feature-gradient shape mismatch: {grad_ce.shape} vs {grad_kd.shape}"
        )
    if grad_ce.device != grad_kd.device:
        raise ValueError("CE/KD feature gradients must share a device")
    if not (torch.isfinite(grad_ce).all() and torch.isfinite(grad_kd).all()):
        raise FloatingPointError("non-finite CE/KD feature gradient")

    with torch.no_grad():
        ce = grad_ce.detach()
        kd = grad_kd.detach()
        ce_flat = ce.reshape(-1)
        kd_flat = kd.reshape(-1)
        ce_sq = torch.dot(ce_flat, ce_flat)
        kd_sq = torch.dot(kd_flat, kd_flat)
        dot = torch.dot(ce_flat, kd_flat)
        ce_norm = torch.sqrt(ce_sq)
        kd_norm = torch.sqrt(kd_sq)
        original = ce + kd
        original_norm = original.norm()
        denom = (ce_flat - kd_flat).pow(2).sum()
        cosine = dot / (ce_norm * kd_norm).clamp_min(eps)

        active = bool(dot < 0.0 and ce_sq > eps and kd_sq > eps)
        alpha = 0.5
        merged = original
        degenerate = False
        if active and float(denom) > eps:
            alpha_t = ((kd_sq - dot) / denom).clamp(0.0, 1.0)
            alpha = float(alpha_t)
            pareto = alpha_t * ce + (1.0 - alpha_t) * kd
            pareto_norm = pareto.norm()
            # The norm-preserving direction is ill-conditioned if the
            # Pareto point nearly vanishes (near-antiparallel objectives).
            if (float(pareto_norm) > eps
                    and float(original_norm) > eps
                    and float(pareto_norm) > 1e-6 * float(original_norm)):
                merged = pareto * (original_norm / pareto_norm)
                if (float((merged * ce).sum()) < -1e-6 * float(original_norm * ce_norm)
                        or float((merged * kd).sum()) < -1e-6 * float(original_norm * kd_norm)):
                    merged = original
                    degenerate = True
            else:
                degenerate = True
        else:
            active = False

        merged_norm = merged.norm()
        stats = {
            "pareto_active": float(active and not degenerate),
            "pareto_degenerate": float(degenerate),
            "pareto_cos": float(cosine),
            "pareto_alpha_ce": float(alpha),
            "pareto_ce_norm": float(ce_norm),
            "pareto_kd_norm": float(kd_norm),
            "pareto_original_norm": float(original_norm),
            "pareto_merged_norm": float(merged_norm),
            "pareto_norm_ratio": float(merged_norm / original_norm.clamp_min(eps)),
            "pareto_dot_ce_after": float((merged * ce).sum()),
            "pareto_dot_kd_after": float((merged * kd).sum()),
        }
        return merged, stats

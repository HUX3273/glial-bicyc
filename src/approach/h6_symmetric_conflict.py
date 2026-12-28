"""Symmetric removal of conflicting CE/KD feature-gradient components.

Unlike a minimum-norm convex compromise, this operator does not reweight the
two objectives according to their relative gradient magnitudes. Each objective
loses only the component pointing against the other objective. The resulting
sum is rescaled to the norm of the original sum, preserving the shared-feature
gradient budget.
"""
from __future__ import annotations

from typing import Dict, Tuple

import torch


def symmetric_conflict_merge(
    grad_ce: torch.Tensor,
    grad_kd: torch.Tensor,
    *,
    eps: float = 1e-12,
) -> Tuple[torch.Tensor, Dict[str, float]]:
    """Remove both objectives' mutually harmful components symmetrically.

    If d=<ce,kd><0:
        ce_perp = ce - d/||kd||^2 * kd
        kd_perp = kd - d/||ce||^2 * ce
        merged = ce_perp + kd_perp

    Then rescale merged to ||ce+kd||. The projection identities ensure
    <merged,ce> and <merged,kd> are positive in non-degenerate cases.
    For non-conflict, zero, or nearly antiparallel/degenerate inputs, return
    the original sum unchanged.
    """
    if grad_ce.shape != grad_kd.shape:
        raise ValueError("CE/KD feature-gradient shape mismatch")
    if grad_ce.device != grad_kd.device:
        raise ValueError("CE/KD feature gradients must share a device")
    if not (torch.isfinite(grad_ce).all() and torch.isfinite(grad_kd).all()):
        raise FloatingPointError("non-finite CE/KD feature gradient")

    with torch.no_grad():
        ce, kd = grad_ce.detach(), grad_kd.detach()
        cf, kf = ce.reshape(-1), kd.reshape(-1)
        ce_sq, kd_sq = torch.dot(cf, cf), torch.dot(kf, kf)
        dot = torch.dot(cf, kf)
        ce_norm, kd_norm = ce_sq.sqrt(), kd_sq.sqrt()
        original = ce + kd
        original_norm = original.norm()
        cosine = dot / (ce_norm * kd_norm).clamp_min(eps)

        merged = original
        active = False
        degenerate = False
        ce_removed_ratio = 0.0
        kd_removed_ratio = 0.0
        projected_norm = original_norm

        if float(dot) < 0.0 and float(ce_sq) > eps and float(kd_sq) > eps:
            ce_removed = (dot / kd_sq) * kd
            kd_removed = (dot / ce_sq) * ce
            ce_perp = ce - ce_removed
            kd_perp = kd - kd_removed
            projected = ce_perp + kd_perp
            projected_norm = projected.norm()
            ce_removed_ratio = float(ce_removed.norm() / ce_norm.clamp_min(eps))
            kd_removed_ratio = float(kd_removed.norm() / kd_norm.clamp_min(eps))

            # The projected direction collapses as the objectives approach
            # exact antiparallelism. In that case no stable common direction
            # exists; preserve the original sum rather than amplify noise.
            # Near-antiparallel objectives have no stable common descent
            # direction even if finite precision leaves a tiny residual.
            # Detect the angle directly before restoring the original norm.
            if (float(cosine) > -1.0 + 1e-6
                    and float(projected_norm) > eps
                    and float(original_norm) > eps
                    and float(projected_norm) > 1e-6 * float(original_norm)):
                candidate = projected * (original_norm / projected_norm)
                dot_ce = torch.dot(candidate.reshape(-1), cf)
                dot_kd = torch.dot(candidate.reshape(-1), kf)
                tol_ce = -1e-6 * original_norm * ce_norm
                tol_kd = -1e-6 * original_norm * kd_norm
                if float(dot_ce) >= float(tol_ce) and float(dot_kd) >= float(tol_kd):
                    merged = candidate
                    active = True
                else:
                    degenerate = True
            else:
                degenerate = True

        merged_norm = merged.norm()
        stats = {
            "scc_active": float(active),
            "scc_degenerate": float(degenerate),
            "scc_cos": float(cosine),
            "scc_ce_norm": float(ce_norm),
            "scc_kd_norm": float(kd_norm),
            "scc_original_norm": float(original_norm),
            "scc_projected_norm": float(projected_norm),
            "scc_merged_norm": float(merged_norm),
            "scc_norm_ratio": float(merged_norm / original_norm.clamp_min(eps)),
            "scc_ce_removed_ratio": float(ce_removed_ratio),
            "scc_kd_removed_ratio": float(kd_removed_ratio),
            "scc_dot_ce_after": float(torch.dot(merged.reshape(-1), cf)),
            "scc_dot_kd_after": float(torch.dot(merged.reshape(-1), kf)),
        }
        return merged, stats

"""C051 SRWA: support-relevance weighting of the LEBT new->old anchor.

The LEBT routed distillation anchors every current-task sample's feature
``z_new`` to the frozen previous-model feature ``z_old`` through the routed
distiller ``D_g``:  L_new2old = mean_i ||D_g(z_new_i) - z_old_i||^2.

The stored old-class prototypes ``means[:n_old]`` live in the same frame as
``z_old`` (the previous task's backbone output) during the whole current task
because boundary transport writes them into the frame of the model that then
becomes ``old_model``.  C051 re-allocates the same total anchor dose across the
batch by each sample's *old-support relevance*: how strongly its old-frame
feature is aligned with the nearest stored old-class prototype direction.

All quantities are means, not weights, of the model's own stored state; there
is no task index, no protocol label and no future information.
"""
from __future__ import annotations

import torch
import torch.nn.functional as F


def support_relevance_weights(
    z_old: torch.Tensor,
    old_means: torch.Tensor,
    eps: float = 0.1,
    max_weight: float = 4.0,
):
    """Return ``(w, stats)`` or ``(None, None)`` for degenerate inputs.

    ``z_old`` is the [B, S] frozen previous-model feature of the current
    minibatch; ``old_means`` is the [C, S] stored old-class prototype matrix in
    the same frame.  For each sample

        s_i  = max(0, max_c cos(z_old_i, mu_c))          in [0, 1]
        w_i  = (s_i + eps) / mean_j(s_j + eps),  clipped at max_weight,
               re-normalised so that mean_i w_i = 1 exactly.

    The unit mean keeps the aggregate anchor dose identical to the parent; if
    every sample has the same support relevance the weights are all 1.0 and
    the anchor reduces to the parent MSE.
    """
    with torch.no_grad():
        if z_old is None or old_means is None:
            return None, None
        z = z_old.detach()
        m0 = old_means.detach()
        if z.ndim != 2 or m0.ndim != 2 or z.shape[0] < 1 or z.shape[1] < 1:
            return None, None
        if m0.shape[0] < 1 or m0.shape[1] != z.shape[1]:
            return None, None
        zf = z.float()
        mf = m0.to(device=zf.device).float()
        if not (torch.isfinite(zf).all() and torch.isfinite(mf).all()):
            return None, None
        u = F.normalize(zf, p=2, dim=1, eps=1e-12)
        m = F.normalize(mf, p=2, dim=1, eps=1e-12)
        s = (u @ m.t()).max(dim=1).values.clamp_min(0.0)
        raw = s + float(eps)
        raw_mean = raw.mean().clamp_min(1e-12)
        w = raw / raw_mean
        w = w.clamp(max=float(max_weight))
        w = w / w.mean().clamp_min(1e-12)
        stats = {
            "n": int(w.numel()),
            "mean": float(w.mean()),
            "min": float(w.min()),
            "max": float(w.max()),
            "std": float(w.std(unbiased=False)),
            "s_mean": float(s.mean()),
            "s_min": float(s.min()),
            "s_max": float(s.max()),
            "degenerate": bool(float(w.std(unbiased=False)) < 1e-8),
        }
        return w.to(dtype=z.dtype), stats


def weighted_anchor_loss(z_old_hat: torch.Tensor, z_old: torch.Tensor, w: torch.Tensor) -> torch.Tensor:
    """Mean over the batch of ``w_i * mean_s (z_old_hat_ij - z_old_ij)^2``."""
    per_sample = ((z_old_hat - z_old) ** 2).mean(dim=1)
    return (per_sample * w.to(device=per_sample.device, dtype=per_sample.dtype)).mean()

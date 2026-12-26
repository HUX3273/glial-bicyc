# -*- coding: utf-8 -*-
"""C065 (FGC): feature-level gradient-conflict projection for the routed stability anchor.

At a LEBT-active task the shared backbone feature tensor ``z`` receives two
gradient signals on every batch:

    g_acq  = d/dz [ CE(features_cls) + alpha * L_ac(features_cls) ]   (plasticity)
    g_stab = d/dz [ kd ]                                              (stability)

where ``kd`` is the routed bidirectional distillation term built in
``bicyc_lebt.Appr._distill_routed`` (only ``L_new2old`` and ``L_pair`` depend
on ``z``; ``features_cls`` is the APG-routed view of ``z`` with identity
forward, so its gradient is ``P_APG^T`` times the CE/AC gradient).

Hypothesis: the stability anchor and the acquisition objective compete
*destructively at the shared representation*.  A scalar rescale of the anchor
(C051 per-sample dose, C064 temporal ramp) cannot separate the agreeing from
the conflicting part of the anchor because the conflict is per sample.  The
PCGrad-style projection below removes exactly the component of ``g_stab`` that
opposes ``g_acq`` on each sample:

    for row i with <g_stab_i, g_acq_i> < 0:
        c_i = - (<g_stab_i, g_acq_i> / max(||g_acq_i||^2, eps)) * g_acq_i
        g_stab_i <- g_stab_i + c_i          (=> <g_stab_i + c_i, g_acq_i> = 0)
    otherwise c_i = 0.

Properties (all deterministic, parameter-free, task-agnostic):
  * rows where the anchor is aligned or orthogonal to acquisition are
    unchanged (c_i = 0);
  * ||g_stab_i + c_i|| = ||g_stab_i|| sqrt(1 - cos^2) <= ||g_stab_i||: the
    surgery never amplifies the stability gradient;
  * c_i is invariant to positive rescaling of ``g_acq_i`` (the coefficient
    cancels the norm), so it depends only on the relative direction;
  * the correction enters the loss as the linear term ``<stopgrad(c), z>``:
    d/dz [kd + <c, z>] = g_stab + c, while the gradients of the distiller,
    adapter, prototype paths (everything that does not flow through z) are
    unchanged;
  * no task index, no protocol label, no RNG, no extra state.
"""
from __future__ import annotations

from typing import Dict, Optional, Tuple

import torch


def feature_conflict_projection(
    g_stab: torch.Tensor,
    g_acq: torch.Tensor,
    eps: float = 1e-12,
) -> Tuple[torch.Tensor, Dict[str, float]]:
    """Per-sample PCGrad-style projection of ``g_stab`` away from ``g_acq``.

    Both inputs are [B, S] gradient tensors for the same batch.  Returns the
    detached correction ``corr`` (same shape/dtype as ``g_stab``; zero on
    non-conflicting rows) and an activation/effect statistics dict.
    """
    if g_stab.ndim != 2 or g_acq.ndim != 2 or g_stab.shape != g_acq.shape:
        raise ValueError(
            "feature_conflict_projection expects two matching [B, S] tensors, "
            f"got {tuple(g_stab.shape)} and {tuple(g_acq.shape)}")
    gs = g_stab.detach().float()
    ga = g_acq.detach().float()
    dot = (gs * ga).sum(dim=1)
    ga_sq = (ga * ga).sum(dim=1)
    conflict = (dot < 0.0) & (ga_sq > eps)
    safe = ga_sq.clamp_min(eps)
    coeff = torch.where(conflict, -dot / safe, torch.zeros_like(dot))
    corr = coeff.unsqueeze(1) * ga
    stab_norm = gs.norm(dim=1)
    acq_norm = ga.norm(dim=1)
    corr_norm = corr.norm(dim=1)
    cos = dot / (stab_norm * acq_norm + eps)
    removed_frac = corr_norm / (stab_norm + eps)
    n = int(gs.shape[0])
    n_conf = int(conflict.sum().item())
    stats: Dict[str, float] = {
        "samples": n,
        "conflict_samples": n_conf,
        "conflict_fraction": float(n_conf) / float(n) if n else 0.0,
        "cosine_mean": float(cos.mean().item()) if n else 0.0,
        "cosine_conflict_mean": (float(cos[conflict].mean().item())
                                 if n_conf > 0 else 0.0),
        "removed_frac_mean": float(removed_frac.mean().item()) if n else 0.0,
        "removed_frac_conflict_mean": (float(removed_frac[conflict].mean().item())
                                       if n_conf > 0 else 0.0),
        "stab_norm_mean": float(stab_norm.mean().item()) if n else 0.0,
        "corr_norm_mean": float(corr_norm.mean().item()) if n else 0.0,
    }
    return corr.to(dtype=g_stab.dtype), stats


def apply_feature_conflict_projection(
    base_loss: torch.Tensor,
    kd: torch.Tensor,
    z_new: torch.Tensor,
    raw_features: Optional[torch.Tensor],
    features_cls: Optional[torch.Tensor],
    alpha: float = 0.0,
    beta: float = 1.0,
    loss_ac_fn=None,
) -> Tuple[Optional[torch.Tensor], Optional[Dict[str, float]]]:
    """Build the linear correction term for the current graph.

    Returns ``(correction_term, stats)`` where ``correction_term`` is the
    scalar ``<stopgrad(c), z_new>`` to be added to the loss that goes through
    ``backward()``.  Returns ``(None, None)`` when either gradient cannot be
    obtained (e.g. detached features at the start of a 200ep task, or an
    unused graph branch); the caller then keeps the parent loss untouched.

    Must be called before ``.backward()`` while the graph is alive; both
    ``autograd.grad`` calls use ``retain_graph=True`` and never populate
    ``.grad`` buffers.
    """
    if not (isinstance(kd, torch.Tensor) and kd.requires_grad):
        return None, None
    if raw_features is None or not bool(getattr(raw_features, "requires_grad", False)):
        return None, None
    if features_cls is None:
        features_cls = raw_features
    with torch.enable_grad():
        acq = base_loss
        if loss_ac_fn is not None and float(alpha) > 0.0:
            try:
                ac, _ = loss_ac_fn(features_cls, beta)
                if bool(torch.isfinite(ac).all()):
                    acq = base_loss + float(alpha) * ac
            except Exception:
                acq = base_loss
        g_acq = torch.autograd.grad(
            acq, raw_features, retain_graph=True, allow_unused=True)[0]
        g_stab = torch.autograd.grad(
            kd, z_new, retain_graph=True, allow_unused=True)[0]
    if g_acq is None or g_stab is None:
        return None, None
    if not (bool(torch.isfinite(g_acq).all()) and bool(torch.isfinite(g_stab).all())):
        return None, None
    corr, stats = feature_conflict_projection(g_stab, g_acq)
    correction = (corr.detach() * z_new).sum()
    return correction, stats


class FGCTracker:
    """Per-task telemetry accumulator for the conflict projection."""

    def __init__(self):
        self.reset()

    def reset(self) -> None:
        self.calls = 0
        self.samples = 0
        self.conflict_samples = 0
        self.conflict_batches = 0
        self.cosine_sum = 0.0
        self.cos_conf_sum = 0.0
        self.removed_sum = 0.0
        self.removed_conf_sum = 0.0
        self.stab_norm_sum = 0.0
        self.corr_norm_sum = 0.0
        self.skipped = 0

    def observe(self, stats: Dict[str, float]) -> None:
        n = int(stats.get("samples", 0))
        cs = int(stats.get("conflict_samples", 0))
        self.calls += 1
        self.samples += n
        self.conflict_samples += cs
        if cs > 0:
            self.conflict_batches += 1
        self.cosine_sum += float(stats.get("cosine_mean", 0.0)) * n
        self.removed_sum += float(stats.get("removed_frac_mean", 0.0)) * n
        self.stab_norm_sum += float(stats.get("stab_norm_mean", 0.0)) * n
        self.corr_norm_sum += float(stats.get("corr_norm_mean", 0.0)) * n
        if cs > 0:
            self.cos_conf_sum += float(stats.get("cosine_conflict_mean", 0.0)) * cs
            self.removed_conf_sum += float(
                stats.get("removed_frac_conflict_mean", 0.0)) * cs

    def note_skip(self) -> None:
        self.skipped += 1

    def summary(self) -> Dict[str, object]:
        return {
            "calls": int(self.calls),
            "samples": int(self.samples),
            "conflict_samples": int(self.conflict_samples),
            "conflict_batches": int(self.conflict_batches),
            "conflict_sample_fraction": (float(self.conflict_samples) / float(self.samples)
                                         if self.samples else 0.0),
            "conflict_batch_fraction": (float(self.conflict_batches) / float(self.calls)
                                        if self.calls else 0.0),
            "cosine_mean": (float(self.cosine_sum) / float(self.samples)
                            if self.samples else None),
            "cosine_conflict_mean": (float(self.cos_conf_sum) / float(self.conflict_samples)
                                     if self.conflict_samples else None),
            "removed_frac_mean": (float(self.removed_sum) / float(self.samples)
                                  if self.samples else None),
            "removed_frac_conflict_mean": (float(self.removed_conf_sum) / float(self.conflict_samples)
                                           if self.conflict_samples else None),
            "stab_norm_mean": (float(self.stab_norm_sum) / float(self.samples)
                               if self.samples else None),
            "corr_norm_mean": (float(self.corr_norm_sum) / float(self.samples)
                               if self.samples else None),
            "skipped": int(self.skipped),
        }

# -*- coding: utf-8 -*-
"""C114 PVT — Pooled-View Training (training-side statistic parity with PVQ).

C101 PVQ scores the canonical readout on the pooled two-view query statistic

    z_pool(x) = 0.5 * (f(x) + f(flip(x))),    u_pool = z_pool / ||z_pool||,

against prototypes built by the same pooled estimator (``create_distributions``
concatenates ``f(x)`` and ``f(flip(x))``, whose mean equals the pooled mean).
Before C114 the training path was computed on the *single-view* feature
``f(x)`` (CE, anti-collapse, new->old anchor and cycles) and the frozen old
teacher was evaluated on the unflipped view only, so the statistic that the
optimiser shapes is not the statistic the stored memory and the readout
consume.

When the ``H6InvariantConfig`` flag ``use_pooled_view_consistent_training`` is
on, PVT replaces every training-side feature statistic by its two-view pooled
version:

    z_new <- 0.5 * (f(x) + f(flip(x)))
    z_old <- 0.5 * (f_old(x) + f_old(flip(x)))

using the same losses, weights, masks, optimiser, state writes and readout.
No new parameters, no new loss term, no task index, no protocol branch.

Properties
----------
* Flag off: helpers are never called; parent arithmetic is bit-for-bit.
* Pooled feature: arithmetic mean of the two view features, so each view
  receives exactly 0.5 of the gradient of any downstream loss; the optimiser
  trains the pooled statistic that PVQ reads out.
* Pooled old teacher: computed under ``torch.no_grad`` and equals the mean of
  the two views, matching the stored two-view pooled prototype estimator.
* Observable counters (telemetry only, detached): mean normalised view chord
  ``||u_+ - u_-||``, pooling convention shift ``||normalize(z_pool) -
  0.5(u_+ + u_-)||``, pooled/single norm ratio, and for the old teacher the
  single-vs-pooled relative delta.
"""
from __future__ import annotations

import os
from typing import Dict, Tuple

import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_PVT"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the PVT flag and env allows."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_pooled_view_consistent_training", False))


@torch.no_grad()
def pooled_view_stats(z_pos: torch.Tensor, z_neg: torch.Tensor,
                      z_pool: torch.Tensor) -> Dict[str, float]:
    """Detached effect counters for one pooled two-view batch."""
    out = {
        "pvt_view_chord_mean": 0.0,
        "pvt_pool_shift_mean": 0.0,
        "pvt_pool_norm_ratio_mean": 0.0,
        "pvt_view_cosine_mean": 0.0,
        "pvt_queries": 0.0,
    }
    if z_pos is None or z_neg is None or z_pool is None:
        return out
    a = z_pos.detach().float().reshape(-1, z_pos.shape[-1])
    b = z_neg.detach().float().reshape(-1, z_neg.shape[-1])
    p = z_pool.detach().float().reshape(-1, z_pool.shape[-1])
    n = int(min(a.shape[0], b.shape[0], p.shape[0]))
    if n < 1:
        return out
    a, b, p = a[:n], b[:n], p[:n]
    ua = F.normalize(a, p=2, dim=1)
    ub = F.normalize(b, p=2, dim=1)
    up = F.normalize(p, p=2, dim=1)
    chord = (ua - ub).norm(dim=1)
    shift = (up - 0.5 * (ua + ub)).norm(dim=1)
    cos = (ua * ub).sum(dim=1)
    denom = (0.5 * (a.norm(dim=1) + b.norm(dim=1))).clamp_min(1e-12)
    ratio = p.norm(dim=1) / denom
    out.update({
        "pvt_view_chord_mean": float(chord.mean()),
        "pvt_pool_shift_mean": float(shift.mean()),
        "pvt_pool_norm_ratio_mean": float(ratio.mean()),
        "pvt_view_cosine_mean": float(cos.mean()),
        "pvt_queries": float(n),
    })
    return out


def pool_features(z_pos: torch.Tensor, z_neg: torch.Tensor) -> Tuple[torch.Tensor, Dict[str, float]]:
    """Return ``(0.5 (z_pos + z_neg), stats)``; gradients flow 0.5 to each view."""
    if z_pos.ndim < 2 or z_pos.shape != z_neg.shape:
        raise ValueError(
            "pool_features expects matching 2-D view tensors, got %s / %s"
            % (tuple(z_pos.shape), tuple(z_neg.shape)))
    if not (torch.isfinite(z_pos).all() and torch.isfinite(z_neg).all()):
        raise FloatingPointError("non-finite two-view feature input")
    z_pool = 0.5 * (z_pos + z_neg)
    if not bool(torch.isfinite(z_pool).all()):
        raise FloatingPointError("non-finite pooled feature")
    return z_pool, pooled_view_stats(z_pos, z_neg, z_pool)


@torch.no_grad()
def pooled_old_features(z_single: torch.Tensor, old_model, images: torch.Tensor
                        ) -> Tuple[torch.Tensor, Dict[str, float]]:
    """Pooled frozen old-teacher feature ``0.5 (f_old(x) + f_old(flip x))``."""
    if old_model is None:
        raise ValueError("old_model is required for pooled old teacher")
    z_flip = old_model(torch.flip(images, dims=(3,)))
    if z_flip.shape != z_single.shape:
        raise ValueError(
            "old teacher view shape mismatch: %s vs %s"
            % (tuple(z_single.shape), tuple(z_flip.shape)))
    if not (torch.isfinite(z_single).all() and torch.isfinite(z_flip).all()):
        raise FloatingPointError("non-finite old teacher feature")
    z_pool = 0.5 * (z_single.float() + z_flip.float())
    a = z_single.detach().float()
    b = z_flip.detach().float()
    p = z_pool.detach().float()
    ua = F.normalize(a, p=2, dim=1)
    ub = F.normalize(b, p=2, dim=1)
    up = F.normalize(p, p=2, dim=1)
    delta = (p - a).norm(dim=1) / a.norm(dim=1).clamp_min(1e-12)
    stats = {
        "pvt_old_view_chord_mean": float((ua - ub).norm(dim=1).mean()),
        "pvt_old_pool_shift_mean": float((up - 0.5 * (ua + ub)).norm(dim=1).mean()),
        "pvt_old_pool_delta_mean": float(delta.mean()),
        "pvt_old_calls": 1.0,
    }
    return z_pool, stats


def accumulate(owner, stats: Dict[str, float]) -> None:
    """Add numeric counters of one call into ``owner._pvt_acc`` (task scope)."""
    acc = getattr(owner, "_pvt_acc", None)
    if not isinstance(acc, dict):
        acc = {"task": None, "batches": 0, "active": 0, "fail": 0, "sums": {}}
    if not isinstance(stats, dict) or not stats:
        owner._pvt_acc = acc
        return
    if "pvt_batch" in stats:
        acc["batches"] = int(acc.get("batches", 0)) + 1
    if float(stats.get("pvt_active", 0.0)) > 0.5:
        acc["active"] = int(acc.get("active", 0)) + 1
    if float(stats.get("pvt_fail_closed", 0.0)) > 0.5:
        acc["fail"] = int(acc.get("fail", 0)) + 1
    skip = ("pvt_batch", "pvt_epoch", "pvt_batch_size", "pvt_reason_code",
            "pvt_active", "pvt_fail_closed")
    for key, val in stats.items():
        if key in skip:
            continue
        try:
            fv = float(val)
        except Exception:
            continue
        if fv == fv and abs(fv) != float("inf"):
            acc["sums"][key] = float(acc["sums"].get(key, 0.0)) + fv
    owner._pvt_acc = acc

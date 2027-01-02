# -*- coding: utf-8 -*-
"""C144 BTCD — boundary transport competition damping.

Scientific object
-----------------
The boundary adapter refit (bicyc_lebt._adapt_routed / _adapt_unrouted_quadrature)
is fitted only on the current task's (z_old, z_new) pairs.  Because the frozen
old model maps new-task images into old-class regions, the refit is free to
increase the alignment between the stored old prototypes (in the new space,
via A_g) and the current task's class centroids beyond the alignment the old
model already had, dragging old prototypes toward the newborn cluster.

Mechanism
---------
One-sided self-calibrated hinge on that alignment increase, added to the
adapter refit objective:

    M_j     = mu_j / ||mu_j||                       (stored old prototypes, detached)
    C_k^old = normalize(mean_{i:y_i=k} z_old_i)     (current-task classes, detached)
    C_k^new = normalize(mean_{i:y_i=k} z_new_i)     (current-task classes, detached)
    P_j     = normalize(A_g(mu_j))                  (differentiable through A_g)
    align_old = mean_{j,k} <M_j, C_k^old>
    align_new = mean_{j,k} <P_j, C_k^new>
    L_BTCD = weight * relu(align_new - align_old)

Only classes with at least two samples in the batch contribute (a single
sample has no centroid).  Degenerate batches (no class with >= 2 samples, or
n_old == 0) return a zero scalar.  Targets carry no gradient (detached); only
adapter parameters receive gradient through A_g(mu_j).  The average over
n_old * K pairs makes the term a mild perturbation at 10ep.

The module exposes ``flag_enabled`` so the mechanism only switches on through
the H6-AR ``H6InvariantConfig`` flag
``use_c144_transport_competition_damping`` (disable with GLIA_H6_C144_BTCD=0).
"""
from __future__ import annotations

import os
from typing import Dict, Optional, Tuple

import torch

ENV_FLAG = "GLIA_H6_C144_BTCD"
PENALTY_WEIGHT = 1.0
_EPS = 1e-8

_TELEMETRY_KEYS = (
    "btcd_active",
    "btcd_batches",
    "btcd_pairs",
    "btcd_align_old",
    "btcd_align_new",
    "btcd_gain",
    "btcd_hinge",
)


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the BTCD flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_c144_transport_competition_damping", False))


def old_prototype_directions(old_means) -> Optional[torch.Tensor]:
    """Unit directions M_j = mu_j / ||mu_j|| (detached) of stored old prototypes."""
    if old_means is None:
        return None
    om = old_means.detach().float()
    if om.ndim != 2 or om.shape[0] <= 0:
        return None
    norms = torch.linalg.vector_norm(om, dim=-1, keepdim=True).clamp_min(_EPS)
    M = om / norms
    if not bool(torch.isfinite(M).all()):
        return None
    return M


def _zero_stats() -> Dict[str, float]:
    return {
        "btcd_valid": 0.0,
        "btcd_batches": 0.0,
        "btcd_pairs": 0.0,
        "btcd_align_old": 0.0,
        "btcd_align_new": 0.0,
        "btcd_gain": 0.0,
        "btcd_hinge": 0.0,
    }


def _class_centroids(z, targets):
    """Unit centroids of classes with >= 2 samples in the batch (detached)."""
    zf = z.detach().float()
    tgt = targets.detach().view(-1).to(zf.device)
    out = []
    for u in torch.unique(tgt):
        mask = tgt == u
        if int(mask.sum()) < 2:
            continue
        mu = zf[mask].mean(0)
        n = torch.linalg.vector_norm(mu)
        if not bool(torch.isfinite(n)) or float(n) <= _EPS:
            continue
        out.append(mu / n)
    if not out:
        return None
    return torch.stack(out, dim=0)


def penalty(A_g, M_old, z_old, z_new, targets, old_means,
            weight: float = PENALTY_WEIGHT) -> Tuple[torch.Tensor, Dict[str, float]]:
    """One-sided alignment-increase penalty for one refit batch.

    Returns (loss_scalar, stats_dict).  The scalar is zero (with a stats dict
    reporting no valid batch) when the batch is degenerate or n_old == 0.
    """
    stats = _zero_stats()
    dev = z_new.device if torch.is_tensor(z_new) else torch.device("cpu")
    zero = z_new.new_zeros(()) if torch.is_tensor(z_new) else torch.zeros((), device=dev)
    if old_means is None or M_old is None:
        return zero, stats
    n_old = int(M_old.shape[0])
    if n_old <= 0 or targets is None:
        return zero, stats
    C_old = _class_centroids(z_old, targets)
    C_new = _class_centroids(z_new, targets)
    if C_old is None or C_new is None or C_old.shape[0] != C_new.shape[0]:
        return zero, stats
    K = int(C_old.shape[0])
    M = M_old.to(device=C_old.device, dtype=C_old.dtype)
    align_old_t = (M @ C_old.t()).mean()
    align_old = float(align_old_t.detach())
    if not torch.isfinite(align_old_t.detach()):
        return zero, stats
    # differentiable transported prototypes in the new space
    P = A_g(old_means)
    if P.ndim != 2 or P.shape[0] != n_old:
        return zero, stats
    Pn = torch.linalg.vector_norm(P.float(), dim=-1, keepdim=True).clamp_min(_EPS)
    P = P.float() / Pn
    C_new_d = C_new.to(device=P.device, dtype=P.dtype)
    align_new = (P @ C_new_d.t()).mean()
    if not torch.isfinite(align_new.detach()):
        return zero, stats
    gain = align_new - align_old
    hinge = torch.clamp(gain, min=0.0)
    loss = float(weight) * hinge
    stats["btcd_valid"] = 1.0
    stats["btcd_batches"] = 1.0
    stats["btcd_pairs"] = float(n_old * K)
    stats["btcd_align_old"] = align_old
    stats["btcd_align_new"] = float(align_new.detach())
    stats["btcd_gain"] = float(gain.detach())
    stats["btcd_hinge"] = float(hinge.detach())
    return loss, stats


def new_state() -> Dict[str, float]:
    """Fresh per-boundary accumulator."""
    return {
        "batches": 0.0,
        "pairs": 0.0,
        "align_old_sum": 0.0,
        "align_new_sum": 0.0,
        "gain_sum": 0.0,
        "hinge_sum": 0.0,
        "hinge_max": 0.0,
    }


def accumulate(state: Dict[str, float], stats: Optional[Dict[str, float]]) -> Dict[str, float]:
    """Fold one batch's stats into the boundary accumulator."""
    if not stats or float(stats.get("btcd_batches", 0.0)) <= 0.0:
        return state
    state["batches"] = float(state.get("batches", 0.0)) + 1.0
    state["pairs"] = float(state.get("pairs", 0.0)) + float(stats.get("btcd_pairs", 0.0))
    state["align_old_sum"] = float(state.get("align_old_sum", 0.0)) + float(stats.get("btcd_align_old", 0.0))
    state["align_new_sum"] = float(state.get("align_new_sum", 0.0)) + float(stats.get("btcd_align_new", 0.0))
    state["gain_sum"] = float(state.get("gain_sum", 0.0)) + float(stats.get("btcd_gain", 0.0))
    state["hinge_sum"] = float(state.get("hinge_sum", 0.0)) + float(stats.get("btcd_hinge", 0.0))
    state["hinge_max"] = max(float(state.get("hinge_max", 0.0)), float(stats.get("btcd_hinge", 0.0)))
    return state


def telemetry_record(state: Optional[Dict[str, float]], task: int,
                     phase: str = "adapt") -> Dict[str, float]:
    """Build the h6_c144_btcd JSONL telemetry record (all counters numeric)."""
    st = state or new_state()
    b = float(st.get("batches", 0.0))
    denom = max(1.0, b)
    rec: Dict[str, float] = {
        "event": "h6_c144_btcd",
        "phase": str(phase),
        "task": float(int(task)),
        "btcd_active": 1.0,
        "btcd_batches": float(b),
        "btcd_pairs": float(st.get("pairs", 0.0)),
        "btcd_align_old": float(st.get("align_old_sum", 0.0)) / denom if b > 0 else 0.0,
        "btcd_align_new": float(st.get("align_new_sum", 0.0)) / denom if b > 0 else 0.0,
        "btcd_gain": float(st.get("gain_sum", 0.0)) / denom if b > 0 else 0.0,
        "btcd_hinge": float(st.get("hinge_sum", 0.0)) / denom if b > 0 else 0.0,
        "btcd_hinge_max": float(st.get("hinge_max", 0.0)),
    }
    return rec

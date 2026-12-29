# -*- coding: utf-8 -*-
"""C105 BRAS — Boundary-Refreshed A-router Subspace.

Scientific object
-----------------
The LEBT A-router acts through

    A_g(x) = x + (Anet(x) - x) @ P_A,
    P_A    = U_new diag(M_A) U_new^T,
    M_A    = floor_A + (1 - floor_A) * ca_new,

where ``U_new`` is the hypergraph-Laplacian eigenbasis of the *current task's*
feature activity and ``ca_new`` is the slow-Ca consolidation profile of that
basis (LEBTController.build).  ``build()`` is called in ``pre_train_process``,
i.e. with the **pre-training** model (the old model) evaluated on the new
task's data.  The boundary transport of the stored old-class Gaussians,
however, happens *after* the backbone has trained on the new task
(``adapt_distributions``), when the model's activity geometry has changed.
``P_A`` therefore still mixes the frame the transport is asked to leave with a
subspace basis measured before the frame moved.

C105 hypothesis: the boundary A-map is spectrally mis-located; rebuilding the
new-space basis ``U_new`` (and with it ``M_A, P_A, W_cyc_new``) from the
*post-training* model's current-task activity — with the identical formulas
and parameters of ``build()`` — before the boundary refit and QMC transport
aligns the transport's movable subspace with the feature geometry the model
actually converged to.

Scope of the change
-------------------
Only the boundary transport (boundary refit + QMC push-forward) uses the
refreshed router.  Backbone training of the current task is already finished
when the refresh runs, and the next task's ``pre_train_process`` rebuilds the
controller state from scratch, so the training losses and the stored state
outside the transport are untouched.  No new scalar parameter, no task index,
no protocol literal: the refresh consumes only the current model's features
on the current task's training data.

Fail-open contract: degenerate or non-finite inputs leave the controller
state exactly as ``build()`` produced it (parent behaviour bit-for-bit).
"""
from __future__ import annotations

import os

import torch

ENV_FLAG = "GLIA_H6_C105"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the BRAS flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_boundary_router_refresh", False))


@torch.no_grad()
def hypergraph_basis(Z: torch.Tensor, k: int):
    """Exact copy of ``LEBTController._hypergraph_basis`` (kept pure/testable)."""
    Zc = Z - Z.mean(0, keepdim=True)
    a = Zc.abs()
    idx = a.topk(min(k, a.shape[1]), dim=1).indices
    H = torch.zeros_like(a)
    H.scatter_(1, idx, torch.gather(a, 1, idx))
    A = H.t() @ H / H.shape[0]
    d = A.sum(1).clamp_min(1e-8)
    dinv = d.rsqrt()
    L = torch.eye(A.shape[0], device=A.device) - dinv[:, None] * A * dinv[None, :]
    evals, U = torch.linalg.eigh(L)
    e = (Zc @ U).var(0)
    order = torch.argsort(e, descending=True)
    e = e[order]
    return U[:, order].detach(), (e / e.sum().clamp_min(1e-8)).detach()


@torch.no_grad()
def consolidation(v: torch.Tensor, cover: float = 0.9, width: float = 0.7):
    """Exact copy of ``LEBTController._consolidation`` (kept pure/testable)."""
    s, _ = torch.sort(v, descending=True)
    cum = torch.cumsum(s, 0)
    K = int((cum < cover).sum().item()) + 1
    K = max(1, min(K, v.numel() - 1))
    thr = s[K - 1].clamp_min(1e-10)
    ca = torch.sigmoid((torch.log(v.clamp_min(1e-12)) - torch.log(thr)) / width)
    return ca, K


@torch.no_grad()
def overlap(e_cur: torch.Tensor, e_ref: torch.Tensor, width: float = 1.0):
    """Exact copy of ``LEBTController._overlap`` (kept pure/testable)."""
    return torch.sigmoid(
        (torch.log(e_cur.clamp_min(1e-12)) - torch.log(e_ref.clamp_min(1e-12))) / width)


@torch.no_grad()
def new_space_router_terms(U_new, Z, C_slow, floor_A, ca_width, ov_width):
    """Build the A-router quantities of ``build()`` from a given basis U_new.

    Returns a dict with ``v_new, ca_new, K90, e_cur_new, ov_new, M_A, P_A,
    W_cyc_new``; every formula is identical to ``LEBTController.build``.
    """
    Zc = Z - Z.mean(0, keepdim=True)
    v_new = torch.diagonal(U_new.t() @ C_slow @ U_new).clamp_min(0)
    v_new_p = v_new / v_new.sum().clamp_min(1e-8)
    ca_new, K90 = consolidation(v_new_p, width=ca_width)
    e_cur = (Zc @ U_new).var(0)
    e_cur = e_cur / e_cur.sum().clamp_min(1e-8)
    ov_new = overlap(e_cur, v_new_p, width=ov_width)
    M_A = float(floor_A) + (1.0 - float(floor_A)) * ca_new
    P_A = (U_new * M_A) @ U_new.t()
    W_cyc_new = (ca_new / ca_new.mean()) if float(ca_new.mean()) > 1e-6 else torch.ones_like(ca_new)
    return {
        "v_new": v_new, "ca_new": ca_new, "K90": int(K90), "e_cur_new": e_cur,
        "ov_new": ov_new, "M_A": M_A, "P_A": P_A, "W_cyc_new": W_cyc_new,
    }


@torch.no_grad()
def basis_overlap_stats(U_prev: torch.Tensor, U_new: torch.Tensor):
    """Mean squared best-match cosine between two orthonormal bases.

    ``C = U_prev^T U_new`` is orthogonal when both bases span R^S, so
    ``mean_j max_i C_ij^2`` is 1 iff the bases coincide up to column
    permutation/sign and drops towards (log S)/S for an unrelated rotation.
    """
    C = U_prev.t() @ U_new
    ov = (C * C).max(dim=0).values.mean()
    ov = float(ov.clamp(0.0, 1.0))
    return {"c105_basis_overlap": ov, "c105_basis_change": 1.0 - ov}


@torch.no_grad()
def prototype_displacement(adapter, old_means, P_prev, P_new):
    """Relative RMS prototype displacement caused by the mask change.

    A_g_new(x) - A_g_prev(x) = (adapter(x) - x) @ (P_new - P_prev), so the
    statistic measures exactly how far the stored old-class prototype means
    are moved by the refreshed router before the refit.  Returns None when
    the input is degenerate.
    """
    if adapter is None or old_means is None:
        return None
    m = torch.as_tensor(old_means).detach().float()
    if m.ndim != 2 or m.shape[0] == 0:
        return None
    if not bool(torch.isfinite(m).all()):
        return None
    if m.shape[0] > 256:
        m = m[:256]
    y = adapter(m.to(device=next(adapter.parameters()).device,
                     dtype=next(adapter.parameters()).dtype)).float().to(m.device)
    dP = (P_new.to(device=m.device, dtype=m.dtype) - P_prev.to(device=m.device, dtype=m.dtype))
    disp = (y - m) @ dP
    num = float(disp.norm(dim=1).mean())
    den = float(m.norm(dim=1).mean()) + 1e-8
    if not (num == num) or num in (float("inf"),):
        return None
    return num / den


@torch.no_grad()
def refresh_new_space_basis(ctl, Z, adapter=None, old_means=None):
    """Rebuild U_new / M_A / P_A of *ctl* from post-training activity Z.

    Returns a telemetry stats dict on success.  Returns None (and leaves the
    controller state untouched) when the controller has no active router or
    the inputs are degenerate/non-finite.
    """
    if ctl is None:
        return None
    U_prev = getattr(ctl, "U_new", None)
    P_prev = getattr(ctl, "P_A", None)
    C_slow = getattr(ctl, "C_slow", None)
    if U_prev is None or P_prev is None or C_slow is None:
        return None
    if Z is None or Z.ndim != 2 or Z.shape[0] < 2:
        return None
    if not bool(torch.isfinite(Z).all()):
        return None
    S = int(U_prev.shape[0])
    if int(Z.shape[1]) != S or int(U_prev.shape[1]) != S:
        return None
    if not bool(torch.isfinite(C_slow).all()) or not bool(torch.isfinite(P_prev).all()):
        return None
    try:
        U_new, _e_profile = hypergraph_basis(Z.to(device=U_prev.device), int(ctl.k_act))
    except Exception:
        return None
    if not bool(torch.isfinite(U_new).all()):
        return None
    terms = new_space_router_terms(
        U_new, Z.to(device=U_prev.device), C_slow.to(device=U_prev.device),
        ctl.floor_A, ctl.ca_width, ctl.ov_width)
    P_new = terms["P_A"]
    if not bool(torch.isfinite(P_new).all()):
        return None
    M_prev = getattr(ctl, "M_A", None)
    stats = {}
    stats.update(basis_overlap_stats(U_prev.float(), U_new.float()))
    denom = float(P_prev.float().norm()) + 1e-12
    stats["c105_pa_delta_rel"] = float((P_new.float() - P_prev.float()).norm()) / denom
    if M_prev is not None:
        stats["c105_trace_ratio"] = float(terms["M_A"].float().mean()) / (
            float(torch.as_tensor(M_prev).float().mean()) + 1e-12)
    else:
        stats["c105_trace_ratio"] = 1.0
    shift = prototype_displacement(adapter, old_means, P_prev, P_new)
    stats["c105_proto_shift"] = float(shift) if shift is not None else 0.0
    stats["c105_n_old"] = int(old_means.shape[0]) if old_means is not None else 0
    # commit (last step so that failures above never mutate state)
    ctl.U_new = U_new.detach()
    ctl.ca_new = terms["ca_new"].detach()
    ctl.ov_new = terms["ov_new"].detach()
    ctl.M_A = terms["M_A"].detach()
    ctl.P_A = P_new.detach()
    ctl.W_cyc_new = terms["W_cyc_new"].detach()
    ctl.version = int(getattr(ctl, "version", 0)) + 1
    ctl._wrap_cache = {}
    stats["c105_refresh_events"] = 1
    return stats


def telemetry_record(stats: dict, task: int) -> dict:
    """Build the h6_c105_bras telemetry record (numeric fields for diag_counts)."""
    rec = {"event": "h6_c105_bras", "phase": "boundary", "task": int(task)}
    for k in ("c105_refresh_events", "c105_basis_overlap", "c105_basis_change",
              "c105_pa_delta_rel", "c105_trace_ratio", "c105_proto_shift",
              "c105_n_old"):
        if k in stats and stats[k] is not None:
            rec[k] = float(stats[k])
    return rec

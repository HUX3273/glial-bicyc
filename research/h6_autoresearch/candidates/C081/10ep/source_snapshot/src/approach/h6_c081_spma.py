# -*- coding: utf-8 -*-
"""C081 SPMA — spectral-mask-aligned distillation anchor.

Scientific object
-----------------
On H6-AR's LEBT-active tasks the new->old distillation anchor is measured in
the raw Euclidean feature metric over all ``S`` modes::

    L_new2old = mean_b || D_g(z_new) - z_old ||^2 ,
    D_g(x)    = x + (D(x) - x) P_D ,      P_D = U_old diag(M_D) U_old^T ,

where ``P_D`` is the LEBT controller's own D-router spectral mask with
eigenvalues in ``[floor_D, 1]``.  The operator can transport old memory only
where ``P_D`` has mass, but the anchor penalises every mode with equal weight.
On the *plastic* majority of modes (``M_D ~ floor_D = 0.15``) the operator
degenerates to ``D_g(x) = 0.85 x + 0.15 D(x)``, so the Euclidean anchor becomes
a raw coordinate pin ``z_new ~ z_old`` on precisely the directions LEBT's own
mask declares free; on the consolidated modes the anchor is loose relative to
the protection the mask assigns.

Mechanism
---------
Measure the same anchor error in the operator's own PSD spectral metric::

    L_new2old^SPMA = (S / tr(P_D)) * mean_b [ e^T P_D e ],
    e = D_g(z_new) - z_old .

The normalisation ``S / tr(P_D)`` keeps the average mode weight equal to the
parent's Euclidean unit (trace of the normalised metric equals S), so only the
*allocation* of the anchor across modes changes, never the scalar dose.  The
map is exact:

  * ``P_D = I``            -> parent MSE bit-for-bit (scale S/S = 1);
  * ``P_D = c I`` (c > 0)  -> parent MSE bit-for-bit (scale c / c = 1);
  * in general             -> mode j carries weight ``S * m_j / tr(P_D)``:
    consolidated modes (m_j ~ 1) are anchored more strongly, plastic modes
    (m_j ~ floor_D) are released in proportion to the operator's own reach.

No new hyper-parameter, no task index, no class count, no protocol literal,
no images or future information: the metric is read from the existing
``ctl.P_D`` buffer, which is rebuilt from stored old-class sufficient
statistics at every LEBT boundary exactly as before.

Telemetry counters (recorded on the Appr and emitted per stage as an
``h6_c081_spma`` record) expose whether the mechanism is active and whether
the mask allocation actually differs from uniform:
``spma_terms`` (anchor terms evaluated), ``spma_ratio`` (SPMA / Euclidean
anchor value), ``spma_mask_scale`` (= S / tr(P_D)),
``spma_weight_plastic`` / ``spma_weight_core`` (mean normalised metric weight
on plastic m<=0.5 vs consolidated m>0.5 modes).
"""
from __future__ import annotations

import os

import torch

ENV_FLAG = "GLIA_H6_SPMA"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the SPMA flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_spectral_mask_aligned_anchor", False))


def spectral_mask_normalizer(P: torch.Tensor):
    """Return ``(scale, tr)`` for a symmetric PSD mask: scale = S / tr(P).

    Returns ``(None, tr)`` when the mask is degenerate (non-finite, wrong
    shape or zero trace) so the caller can fail closed to the parent MSE.
    """
    if P is None or not torch.is_tensor(P) or P.ndim != 2 or P.shape[0] != P.shape[1]:
        return None, 0.0
    s = int(P.shape[0])
    tr = float(torch.diagonal(P.detach().float()).sum())
    if not (tr == tr) or tr <= 1e-12:
        return None, tr
    return float(s) / tr, tr


def masked_anchor_mse(error: torch.Tensor, P: torch.Tensor):
    """Spectral-mask-aligned anchor on the per-sample residual ``error``.

    ``error`` has shape ``(B, S)`` (``D_g(z_new) - z_old``) and must keep its
    autograd graph.  ``P`` is the symmetric PSD router mask (``S, S``).

    Returns ``(loss, stats)`` where
      loss = (S / tr(P)) * mean_{b, s} [ error_b^T P error_b ]
    and ``stats`` holds detached floats for telemetry.  Raises ``ValueError``
    on degenerate masks so the caller can fall back to the parent MSE.
    """
    if error.ndim != 2:
        raise ValueError(f"error must be (B, S), got {tuple(error.shape)}")
    if P is None or P.ndim != 2 or P.shape[0] != error.shape[1] or P.shape[1] != error.shape[1]:
        raise ValueError("mask shape does not match the residual dimension")
    P_t = P.to(device=error.device, dtype=error.dtype)
    scale, tr = spectral_mask_normalizer(P_t)
    if scale is None:
        raise ValueError(f"degenerate spectral mask trace {tr!r}")
    quad = ((error @ P_t) * error).mean()
    loss = quad * float(scale)
    with torch.no_grad():
        mse = (error.detach().float() ** 2).mean().clamp_min(1e-12)
        stats = {
            "spma_trace_scale": float(scale),
            "spma_pd_trace": float(tr),
            "spma_ratio": float(loss.detach().float() / mse),
            "spma_mask_min": float(P_t.detach().float().min()),
            "spma_mask_max": float(P_t.detach().float().max()),
        }
    return loss, stats


@torch.no_grad()
def mask_weight_profile(P: torch.Tensor):
    """Normalised spectral weight summary of a router mask (telemetry only).

    Uses the eigenvalue multiplicities of ``P`` via the diagonal of the mask
    in its own eigenbasis (the controller stores ``P_D`` in the U_old basis
    where it is exactly diagonal up to round-off; eigvalsh recovers it
    without assuming that property).
    """
    if P is None or not torch.is_tensor(P) or P.ndim != 2 or P.shape[0] != P.shape[1]:
        return {"spma_weight_plastic": 0.0, "spma_weight_core": 0.0,
                "spma_rank_consolidated": 0}
    M = 0.5 * (P.detach().float() + P.detach().float().t())
    try:
        ev = torch.linalg.eigvalsh(M)
    except Exception:
        return {"spma_weight_plastic": 0.0, "spma_weight_core": 0.0,
                "spma_rank_consolidated": 0}
    ev = ev.clamp_min(0.0)
    tr = float(ev.sum())
    if tr <= 1e-12:
        return {"spma_weight_plastic": 0.0, "spma_weight_core": 0.0,
                "spma_rank_consolidated": 0}
    w = ev * (float(ev.numel()) / tr)          # normalised metric weights
    core = ev > 0.5
    plastic = ~core
    return {
        "spma_weight_core": float(w[core].mean()) if bool(core.any()) else 0.0,
        "spma_weight_plastic": float(w[plastic].mean()) if bool(plastic.any()) else 0.0,
        "spma_rank_consolidated": int(core.sum()),
    }

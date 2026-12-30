# -*- coding: utf-8 -*-
"""C124 HCR - hubness-calibrated readout via prototype-cloud centrality bias.

Scientific object
-----------------
The canonical H6-AR readout classifies a query by the per-class quadratic form

    q_c(u) = (u - m_c)^T P_c (u - m_c),      u = normalize(f(x)),  m_c = normalize(mean_c),

with the stored old-class prototypes and their correlation-normalised
precisions.  With the heavy 3 x mean-diagonal ridge of ``bicyc.Appr`` the
metric is close to the cosine nearest-prototype rule, and the decision is a
*market share* competition among the stored prototypes.

That competition has a well-known bias in high-dimensional nearest-neighbour
search: **hubness**.  A prototype that sits in a dense region of the
prototype cloud (large mean similarity to the other prototypes) is closer to
an arbitrary query than an isolated prototype at the same true class
likelihood, so it wins queries it should not.  In H6-AR the boundary
transport map is applied only to the *old* prototypes (the newborn classes of
the current task are never transported), and the transported prototypes are
progressively displaced toward the dense central region of the feature
distribution (off-support mean reversion of the boundary adapter plus the
per-hop contraction of the stored cloud).  The result is a cohort-structured
centrality bias: old prototypes become hubs, absorb queries of the newborn
task, and the bias grows with the number of boundary hops -- the exact
signature of the long-horizon acquisition collapse (immediate accuracy on
LEBT-active tasks declines with task index while the aggregate row-mean
accuracy is conserved).

Cross-domain similarity local scaling (CSLS) removes exactly this hubness bias
by penalising each database item by its mean similarity to the rest of the
database.  In distance form, with the readout's own quadratic form as the
distance, the class-level centrality of prototype ``c`` is

    kappa_c = mean_{c' != c} q_c(m_c')            (mean squared readout
                                                   distance from m_c to the
                                                   other stored prototypes
                                                   under c's own precision)

and the calibrated score is

    q~_c(u) = q_c(u) - (kappa_c - mean_{c'} kappa_{c'}).

Prototypes that are central to the memory cloud (small kappa_c: close to many
other prototypes) receive a positive score offset and lose their excess
market share; isolated prototypes receive a negative offset.  The correction
is a per-class constant computed *only* from the stored prototypes and
precisions that the readout already consumes: no task index, no class age, no
task count, no labels, no training-path change, no state write.  It is
parameter-free (unit weight, the whole memory as neighbourhood), reduces to
the parent readout when the prototype cloud has uniform centrality (kappa_c
identical across classes), and shifts decisions by exactly the measured
centrality dispersion, which is negligible at short horizons and grows with
the accumulated transport distortion.
"""
from __future__ import annotations

import os

import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_C124"
_EPS = 1e-12


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the HCR flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_hubness_calibrated_readout", False))


@torch.no_grad()
def centrality_bias(means: torch.Tensor, covs_inverted: torch.Tensor,
                    normalize: bool = True) -> dict:
    """Per-class prototype-cloud centrality kappa_c and its centred bias.

    ``kappa_c = mean_{c' != c} q_c(m_c')`` with
    ``q_c(m') = (m' - m_c)^T P_c (m' - m_c)`` and ``P_c`` the stored readout
    precision (``covs_inverted[c]``).  The returned ``bias`` is
    ``kappa - mean(kappa)`` so that the correction is shift-free; it is zero
    for fewer than three classes or on non-finite statistics.
    """
    M = means.detach().float()
    P = covs_inverted.detach().float()
    C = int(M.shape[0])
    zero = torch.zeros(C, device=M.device, dtype=torch.float32)
    out = {"kappa": zero, "bias": zero, "n_classes": C, "valid": 0}
    if C < 3 or int(P.shape[0]) < C:
        return out
    if normalize:
        M = F.normalize(M, p=2, dim=-1)
    kappa = torch.zeros(C, device=M.device, dtype=torch.float32)
    for c in range(C):
        d = M - M[c].unsqueeze(0)                  # (C, S)
        Pd = d @ P[c]                              # (C, S)
        q = (Pd * d).sum(dim=1)                    # (C,)
        q[c] = 0.0
        kappa[c] = q.sum() / float(C - 1)
    if not bool(torch.isfinite(kappa).all()):
        return out
    out["kappa"] = kappa
    out["bias"] = kappa - kappa.mean()
    out["valid"] = 1
    return out


@torch.no_grad()
def calibrated_dist(dist: torch.Tensor, means: torch.Tensor,
                    covs_inverted: torch.Tensor, normalize: bool = True):
    """Subtract the centred centrality bias from every class score column.

    ``dist`` is the parent readout distance matrix ``(B, C)``.  Returns
    ``(dist_new, info)``; ``dist_new == dist`` (same tensor) when the bias is
    unavailable or identically zero.
    """
    cb = centrality_bias(means, covs_inverted, normalize=normalize)
    bias = cb["bias"]
    if cb["valid"] != 1 or int(bias.numel()) != int(dist.shape[1]):
        return dist, cb
    max_abs = float(bias.abs().max())
    if max_abs <= 0.0:
        return dist, cb
    return dist - bias.unsqueeze(0).to(device=dist.device, dtype=dist.dtype), cb


@torch.no_grad()
def bias_stats(bias: torch.Tensor, n_newest: int = 0) -> dict:
    """Summary statistics of the centrality bias (telemetry only)."""
    out = {
        "hcr_bias_absmean": 0.0,
        "hcr_bias_range": 0.0,
        "hcr_bias_std": 0.0,
        "hcr_bias_max": 0.0,
        "hcr_cohort_gap": 0.0,
    }
    if bias is None or bias.numel() == 0:
        return out
    b = bias.detach().float()
    out["hcr_bias_absmean"] = float(b.abs().mean())
    out["hcr_bias_range"] = float(b.max() - b.min())
    out["hcr_bias_std"] = float(b.std(unbiased=False))
    out["hcr_bias_max"] = float(b.abs().max())
    k = int(n_newest)
    if 0 < k < int(b.numel()):
        out["hcr_cohort_gap"] = float(b[-k:].mean() - b[:-k].mean())
    return out

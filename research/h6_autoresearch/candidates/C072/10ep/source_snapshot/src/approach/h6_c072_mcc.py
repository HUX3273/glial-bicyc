"""C072 MCC — prototype-centroid (mean-centred) cosine readout.

Scientific object
-----------------
The canonical readout (``bicyc.Appr.eval``) compares the L2-normalised query
feature ``u = z / ||z||`` with the L2-normalised stored class prototype
``m_c = mu_c / ||mu_c||`` through the stored correlation metric
``P_c = C_c^{-1}``:

    d_c(u) = (u - m_c)^T P_c (u - m_c) ,   C_c = norm_cov(shrink_cov(Sigma_c, 3)).

L2 normalisation removes the radial scale of a vector but **not** a common
additive offset: cosine similarity is not translation invariant.  When the
stored class prototypes share a large common direction (a "feature cone",
the usual geometry of deep feature embeddings), every pair of prototypes has
a high cosine similarity, the angular contrast between classes shrinks and the
between-class margins that decide the cross-task competition become tiny.

Mechanism
---------
Center the readout coordinates on the stored prototype centroid

    c_t = (1 / n_t) * sum_{c < n_t} mu_c ,

    u'(z)  = normalize(z  - c_t) ,     m'_c = normalize(mu_c - c_t) ,
    d'_c(u) = (u' - m'_c)^T P_c (u' - m'_c) ,

with the same stored metric matrices ``P_c``.  Properties:

* exact invariance to a common additive shift of the whole representation
  (if every prototype and every feature is shifted by delta, ``c`` shifts by
  delta and every centered vector is unchanged);
* if the prototype centroid is zero the readout is identical to the parent
  (centering is a strict generalisation);
* task-agnostic / protocol-generic: ``c_t`` is the running mean of whatever
  prototypes are stored at that stage, uses no task index, no class count and
  no protocol constant; parameter-free;
* readout-only: no training loss, no prototype, no transport, no stored
  covariance and no hyper-parameter is changed.

The module exposes ``flag_enabled`` so the mechanism switches on only via the
H6-AR ``H6InvariantConfig`` flag (and can be disabled in tests with
``GLIA_H6_MCC=0``).
"""
from __future__ import annotations

import os
from typing import Dict

import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_MCC"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the MCC flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_readout_mean_centered_cosine", False))


@torch.no_grad()
def prototype_center(means: torch.Tensor) -> torch.Tensor:
    """Centroid ``c = mean_c mu_c`` over the stored class means (float32 CPU)."""
    if means is None or means.ndim != 2 or int(means.shape[0]) == 0:
        return torch.zeros(0, dtype=torch.float32)
    m = means.detach().float()
    return m.mean(dim=0).to("cpu").to(torch.float32)


@torch.no_grad()
def center_features_and_means(features: torch.Tensor, means: torch.Tensor,
                              center: torch.Tensor):
    """Return ``(features - c, means - c)`` when ``c`` matches the feature dim."""
    if center is None or int(center.numel()) == 0:
        return features, means
    if int(center.numel()) != int(means.shape[1]):
        return features, means
    cf = center.reshape(1, -1).to(device=features.device, dtype=features.dtype)
    cm = center.reshape(1, -1).to(device=means.device, dtype=means.dtype)
    return features - cf, means - cm


@torch.no_grad()
def centered_cosine_stats(means: torch.Tensor, center: torch.Tensor) -> Dict[str, float]:
    """Mean off-diagonal pairwise cosine of the stored prototypes before/after
    centering: the direct observable of the common-mode compression removed by
    MCC (``mcc_pair_cos_gap = before - after``)."""
    out = {
        "mcc_classes": 0,
        "mcc_center_norm": float(center.norm()) if center is not None and center.numel() else 0.0,
        "mcc_mean_norm": 0.0,
        "mcc_center_rel": 0.0,
        "mcc_pair_cos_before": 0.0,
        "mcc_pair_cos_after": 0.0,
        "mcc_pair_cos_gap": 0.0,
    }
    if means is None or means.ndim != 2 or int(means.shape[0]) == 0:
        return out
    m = means.detach().float().cpu()
    n = int(m.shape[0])
    out["mcc_classes"] = n
    out["mcc_mean_norm"] = float(m.norm(dim=1).mean())
    if out["mcc_mean_norm"] > 1e-12:
        out["mcc_center_rel"] = float(out["mcc_center_norm"] / out["mcc_mean_norm"])
    if n < 2:
        return out

    def _pair_cos(x):
        u = F.normalize(x, p=2, dim=1)
        g = u @ u.t()
        off = g - torch.diag(torch.diagonal(g))
        return float(off.sum() / float(n * (n - 1)))

    before = _pair_cos(m)
    after = _pair_cos(m - center.reshape(1, -1).to(dtype=m.dtype))
    out["mcc_pair_cos_before"] = before
    out["mcc_pair_cos_after"] = after
    out["mcc_pair_cos_gap"] = float(before - after)
    return out

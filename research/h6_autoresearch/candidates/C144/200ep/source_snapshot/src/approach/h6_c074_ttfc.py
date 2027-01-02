# -*- coding: utf-8 -*-
"""C074 TTFC — two-view flip-consistent readout of the canonical classifier.

Scientific object
-----------------
H6-AR's stored prototypes are built by ``bicyc.Appr.create_distributions``
from the **pooled two-view features** of the task's training images: for every
image the forward pass stores both ``f(x)`` and ``f(flip(x))`` into the same
per-class buffer, and the mean/covariance are estimated over the pooled
sample (C060 archive: exact ANOVA decomposition
``cov_pool = [2(n-1)/(2n-1)] Cov_within + [n/(2(2n-1))] d d^T``,
``mu_pool = mu0 - d/2`` with ``d = E[f(flip(x))] - E[f(x)]``).

The canonical evaluation (``bicyc.Appr.eval`` via ``patch_eval_official``),
however, classifies each query image **once, unflipped**: the query feature is
a single-view draw while every stored prototype is a two-view pooled mean.
Whenever a class's flip transform moves features systematically (``d != 0``,
which is the generic case for natural images under horizontal mirroring),
the query and the prototype are expressed in **different view conventions**:
the query never receives the ``-d/2`` centre correction the prototypes carry,
and the discriminant inherits a class-dependent view offset that no
candidate has ever corrected (C072 subtracted the prototype centroid; C060
replaced the birth estimator — neither aligned the *query's* view with the
*stored* view).

Mechanism
---------
Evaluate the query in the same two-view convention the prototypes were built
in: score class ``c`` by the **mean of the quadratic form over the query's
two views**

    u_+ = normalize(f(x)),        u_- = normalize(f(flip(x))),
    s_c(x) = 0.5 * [ d_c(u_+) + d_c(u_-) ],

with the *stored* prototypes and metric matrices unchanged.  Because the
discriminant is a sum of two per-view distances with shared parameters, this
is exactly the readout of a two-view pooled query — the same reduction that
built the prototypes, applied to the query side.  It is parameter-free,
uses no task index, no class count, no protocol literal, changes no
training path, no prototype, no transport and no covariance; and it reduces
to the parent readout when the flip leaves features unchanged (``d = 0``).

Expected decision effect: for a class with a large flip displacement ``d_c``,
the single-view query sits ``d/2`` away from the pooled prototype on the flip
axis; the two-view mean removes that systematic offset, so the *between-class*
margin (dgap) — the exact channel where the C015 lineage loses (dtaw > 0,
dgap < 0) — is widened without touching any stored state.

The module exposes ``flag_enabled`` so the mechanism switches on only via
the H6-AR ``H6InvariantConfig`` flag (disable in tests with ``GLIA_H6_TTFC=0``).
"""
from __future__ import annotations

import os
from typing import Dict

import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_TTFC"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the TTFC flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_two_view_flip_consistent_readout", False))


@torch.no_grad()
def two_view_features(model, images):
    """Return ``(f(x), f(flip(x)))`` for a batch of images (no grad)."""
    z_pos = model(images)
    z_neg = model(torch.flip(images, dims=(3,)))
    return z_pos, z_neg


@torch.no_grad()
def two_view_dist(z_pos: torch.Tensor, z_neg: torch.Tensor, means: torch.Tensor,
                  covs_inverted: torch.Tensor, normalize: bool):
    """Mean of the parent quadratic form over the query's two views.

    ``dist[b, c] = 0.5 * (d_c(u_+[b]) + d_c(u_-[b]))`` with the parent's exact
    arithmetic per view (optional shared L2 normalisation of features and
    means, per-class precision ``covs_inverted``).  Returns ``(dist, per_view)``
    where ``per_view`` is the ``(pos, neg)`` tuple for telemetry.
    """
    if normalize:
        diff_pos = (F.normalize(z_pos, p=2, dim=-1).unsqueeze(1)
                   - F.normalize(means, p=2, dim=-1).unsqueeze(0))
        diff_neg = (F.normalize(z_neg, p=2, dim=-1).unsqueeze(1)
                   - F.normalize(means, p=2, dim=-1).unsqueeze(0))
    else:
        diff_pos = z_pos.unsqueeze(1) - means.unsqueeze(0)
        diff_neg = z_neg.unsqueeze(1) - means.unsqueeze(0)
    res = diff_pos.unsqueeze(2) @ covs_inverted.unsqueeze(0)
    res = res @ diff_pos.unsqueeze(3)
    d_pos = res.squeeze(2).squeeze(2)
    res = diff_neg.unsqueeze(2) @ covs_inverted.unsqueeze(0)
    res = res @ diff_neg.unsqueeze(3)
    d_neg = res.squeeze(2).squeeze(2)
    return 0.5 * (d_pos + d_neg), (d_pos, d_neg)


@torch.no_grad()
def flip_displacement_stats(z_pos: torch.Tensor, z_neg: torch.Tensor) -> Dict[str, float]:
    """Direct observables of the query-side flip displacement.

    ``ttfc_pair_dist_rel`` is the mean ||normalize(f(flip(x))) - normalize(f(x))||
    relative to the mean feature norm; ``ttfc_view_shift_rel`` is the relative
    norm of the mean displacement ``mean(u_- - u_+)``.  These quantify the
    systematic offset the parent single-view readout ignores.
    """
    out = {
        "ttfc_queries": 0,
        "ttfc_flip_dist_mean": 0.0,
        "ttfc_flip_dist_median": 0.0,
        "ttfc_flip_dist_rel": 0.0,
        "ttfc_view_shift_rel": 0.0,
    }
    if z_pos is None or z_neg is None:
        return out
    a = z_pos.detach().float().reshape(-1, z_pos.shape[-1])
    b = z_neg.detach().float().reshape(-1, z_neg.shape[-1])
    n = min(int(a.shape[0]), int(b.shape[0]))
    if n < 1:
        return out
    a = a[:n]
    b = b[:n]
    ua = F.normalize(a, p=2, dim=1)
    ub = F.normalize(b, p=2, dim=1)
    pair = (ub - ua).norm(dim=1)
    denom = float(ua.norm(dim=1).mean())
    out.update({
        "ttfc_queries": int(n),
        "ttfc_flip_dist_mean": float(pair.mean()),
        "ttfc_flip_dist_median": float(pair.median()),
        "ttfc_flip_dist_rel": float(pair.mean() / max(denom, 1e-12)),
        "ttfc_view_shift_rel": float((ub - ua).mean(dim=0).norm() / max(denom, 1e-12)),
    })
    return out


@torch.no_grad()
def decision_change_stats(dist_pos: torch.Tensor, dist_two: torch.Tensor) -> Dict[str, float]:
    """Fractions of queries whose argmin differs between the parent and TTFC."""
    out = {
        "ttfc_changed_frac": 0.0,
        "ttfc_pos_vs_two_changed": 0.0,
    }
    if dist_pos is None or dist_two is None or dist_pos.numel() == 0:
        return out
    p = torch.argmin(dist_pos, dim=1)
    q = torch.argmin(dist_two, dim=1)
    out["ttfc_changed_frac"] = float((p != q).float().mean())
    out["ttfc_pos_vs_two_changed"] = float((p != q).float().sum())
    return out

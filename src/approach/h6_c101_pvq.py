# -*- coding: utf-8 -*-
"""C101 PVQ — pooled-view query readout.

H6-AR's stored class memory is a two-view pooled Gaussian:
``bicyc.Appr.create_distributions`` pools ``f(x)`` and ``f(flip(x))`` of the
clean training images into one sample and stores the mean ``mu_c`` and
covariance ``Sigma_c`` of that pooled sample.  The canonical readout
(``bicyc.Appr.eval`` with ``is_normalization=True``) L2-normalises both the
query feature and the stored prototype and evaluates the quadratic form

    q_c(u) = (u - m_c)^T P_c (u - m_c),   m_c = normalize(mu_c).

The C074 parent (TTFC) scores a query by the mean of this quadratic form over
the two *separately* normalised views:

    s_c^{TTFC}(x) = 0.5 [ q_c(u_+) + q_c(u_-) ],
    u_+ = normalize(f(x)),  u_- = normalize(f(flip(x))).

For any symmetric PSD ``P_c`` the exact algebraic identity

    0.5 [q_c(u_+) + q_c(u_-)] = q_c(u_bar) + 0.25 (u_+ - u_-)^T P_c (u_+ - u_-)

holds, with ``u_bar = (u_+ + u_-)/2``.  TTFC therefore keeps a *class
dependent* flip-chord penalty ``0.25 delta^T P_c delta`` (``delta = u_+ - u_-``)
on top of the pooled score, and it normalises each view *before* averaging
while the stored prototype is ``normalize(mean_raw_two_view_feature)`` -- the
two estimator conventions do not commute.

PVQ scores the L2-normalised pooled raw query feature once with the unchanged
stored prototypes and precision matrices:

    z_pool(x) = 0.5 (f(x) + f(flip(x))),
    u_pool(x) = z_pool(x) / ||z_pool(x)||,
    s_c^{PVQ}(x) = q_c(u_pool(x)).

Properties
----------
* Exactly the prototype's averaging-then-normalising convention: the query
  statistic is formed by the same reduction that built the stored memory.
* Removes the class-dependent flip-chord term from the discriminant.
* Pools the two views' within-view noise before the quadratic form (the
  sample mean is the sufficient statistic of two equal-covariance Gaussian
  observations), lowering the true-class score noise relative to wrong
  classes while still cancelling the systematic view offset.
* Parameter-free, eval-only (no training path, state, prototype, covariance
  or metric change); reduces bit-for-bit to the parent readout (and to TTFC)
  when ``f(flip(x)) == f(x)``.

The module exposes ``flag_enabled`` (``H6InvariantConfig`` flag
``use_pooled_view_query_readout`` plus the ``GLIA_H6_PVQ=0`` kill switch),
``parent_single_view_dist``, ``pooled_two_view_dist`` and ``pooled_view_stats``.
"""
from __future__ import annotations

import os
from typing import Dict, Tuple

import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_PVQ"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the PVQ flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_pooled_view_query_readout", False))


@torch.no_grad()
def parent_single_view_dist(z: torch.Tensor, means: torch.Tensor,
                            covs_inverted: torch.Tensor, normalize: bool):
    """Exact parent single-view normalized/un-normalized Mahalanobis score."""
    if normalize:
        diff = (F.normalize(z, p=2, dim=-1).unsqueeze(1)
                - F.normalize(means, p=2, dim=-1).unsqueeze(0))
    else:
        diff = z.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ covs_inverted.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    return res.squeeze(2).squeeze(2)


@torch.no_grad()
def pooled_view_stats(z_pos: torch.Tensor, z_neg: torch.Tensor,
                      z_pool: torch.Tensor) -> Dict[str, float]:
    """Direct observables of the pooling-then-normalising convention gap.

    ``pvq_pool_shift_mean`` is the mean norm of the difference between the
    L2-normalised pooled raw feature and the mean of the separately
    normalised views (the exact convention gap between PVQ and TTFC).
    ``pvq_flip_dist_mean`` is the mean chord between the two normalised views.
    """
    out = {
        "pvq_queries": 0,
        "pvq_pool_shift_mean": 0.0,
        "pvq_pool_shift_rel": 0.0,
        "pvq_flip_dist_mean": 0.0,
    }
    if z_pos is None or z_neg is None or z_pool is None:
        return out
    a = z_pos.detach().float().reshape(-1, z_pos.shape[-1])
    b = z_neg.detach().float().reshape(-1, z_neg.shape[-1])
    p = z_pool.detach().float().reshape(-1, z_pool.shape[-1])
    n = min(int(a.shape[0]), int(b.shape[0]), int(p.shape[0]))
    if n < 1:
        return out
    ua = F.normalize(a[:n], p=2, dim=1)
    ub = F.normalize(b[:n], p=2, dim=1)
    up = F.normalize(p[:n], p=2, dim=1)
    shift = (up - 0.5 * (ua + ub)).norm(dim=1)
    chord = (ua - ub).norm(dim=1)
    out.update({
        "pvq_queries": int(n),
        "pvq_pool_shift_mean": float(shift.mean()),
        "pvq_pool_shift_rel": float(shift.mean() / max(float(up.norm(dim=1).mean()), 1e-12)),
        "pvq_flip_dist_mean": float(chord.mean()),
    })
    return out


@torch.no_grad()
def pooled_two_view_dist(z_pos: torch.Tensor, z_neg: torch.Tensor,
                         means: torch.Tensor, covs_inverted: torch.Tensor,
                         normalize: bool):
    """Return ``(dist_pvq, dist_ttfc, stats)`` for the pooled-view readout.

    ``dist_pvq[b, c] = q_c(normalize(0.5 (z_+ + z_-)))`` and
    ``dist_ttfc[b, c] = 0.5 (q_c(normalize(z_+)) + q_c(normalize(z_-)))``.
    The PVQ score is returned as the decision score; TTFC is returned only for
    paired telemetry (decision-change counting).
    """
    if z_pos.ndim != 2 or z_neg.ndim != 2 or z_pos.shape != z_neg.shape:
        raise ValueError(
            "pooled_two_view_dist expects matching [B,S] tensors, got %s / %s" % (
                tuple(z_pos.shape), tuple(z_neg.shape)))
    z_pool = 0.5 * (z_pos.float() + z_neg.float())
    dist_pvq = parent_single_view_dist(z_pool, means, covs_inverted, normalize)
    d_pos = parent_single_view_dist(z_pos, means, covs_inverted, normalize)
    d_neg = parent_single_view_dist(z_neg, means, covs_inverted, normalize)
    dist_ttfc = 0.5 * (d_pos + d_neg)
    stats = pooled_view_stats(z_pos, z_neg, z_pool)
    if dist_pvq.numel() > 0:
        changed = (torch.argmin(dist_pvq, dim=1) != torch.argmin(dist_ttfc, dim=1))
        stats["pvq_changed_count"] = float(changed.float().sum())
        stats["pvq_changed_frac"] = float(changed.float().mean())
    else:
        stats["pvq_changed_count"] = 0.0
        stats["pvq_changed_frac"] = 0.0
    return dist_pvq, dist_ttfc, stats

# -*- coding: utf-8 -*-
"""C127 R2V — two-view flip-consistent scoring of the deployed LEBT readout.

Scientific object
-----------------
Every stored prototype is a **two-view pooled** object: ``bicyc.Appr.
create_distributions`` (and the inherited call inside ``bicyc_lebt.Appr``)
pools ``f(x)`` and ``f(flip(x))`` for each class image into one mean and one
covariance, and every later boundary transports that pooled Gaussian cloud
through ``A_g``.  The readout that actually runs on the LEBT-active tasks
(``bicyc_lebt.Appr._evaluate_raw_gate``, from the LEBT onset on) scores each
query **once, unflipped**, with raw (non-L2-normalised) features:

    d_c(u) = (u - m_c)^T P_c (u - m_c),   P_c = covs_inverted[c].

For a class with view means ``mu_+`` and ``mu_- = mu_+ + d_c`` the pooled
prototype sits at ``mu_+ + d_c / 2``.  Writing ``u_+ = mu_{+,y} + e_+`` and
``u_- = mu_{+,y} + d_y + e_-`` for a query of class y, the single-view score
of a competing class c has expectation

    E[d_+(c)] = (Delta_yc - d_c/2)^T P_c (Delta_yc - d_c/2) + tr(P_c Sigma),

while the two-view average has expectation

    E[d_2(c)] = E[d_+(c)] + (Delta_yc - d_c/2)^T d_y + (1/2) d_y^T P_c d_y,

which equals E[d_+(y)] for the true class (Delta = 0, d_c = d_y) and charges
every competing class the cross-view displacement term (on average
+(1/2) d_y^T P_c d_y over an isotropic competitor cloud).  The C074 TTFC and
C076 VMMP view-alignment candidates were wired only into
``bicyc.Appr.eval``, which is bypassed whenever LEBT is active, so the
deployed readout never received either mechanism.

Mechanism
---------
Score each query by the **mean of the deployed quadratic form over its two
views**:

    u_+ = f(x),  u_- = f(flip(x)),
    s_c(x) = -0.5 * [ d_c(u_+) + d_c(u_-) ],

with the stored prototypes, the stored precision matrices, the raw-feature
convention and the protection gate unchanged.  This is exactly the quadratic
discriminant of a two-view pooled query under the same stored Gaussian (the
prototypes were built from the same two-view pooling); it removes the
class-dependent cross-view mismatch from the competition and adds no
parameter, no state, no training-path change and no protocol/task
dependence.  It reduces to the parent readout when the flip leaves features
unchanged (d = 0).

The module exposes ``flag_enabled`` so the mechanism switches on only through
the H6-AR ``H6InvariantConfig`` flag (disable in tests with ``GLIA_H6_R2V=0``).
"""
from __future__ import annotations

import os
from typing import Dict, Tuple

import torch

ENV_FLAG = "GLIA_H6_R2V"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the R2V flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_raw_two_view_readout", False))


@torch.no_grad()
def raw_quad_dist(features: torch.Tensor, means: torch.Tensor,
                  covs_inverted: torch.Tensor) -> torch.Tensor:
    """Parent deployed raw-feature quadratic form, verbatim arithmetic.

    ``dist[b, c] = clamp_min((f_b - m_c)^T P_c (f_b - m_c), 0)``.
    """
    diff = features.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ covs_inverted.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    return res.squeeze(2).squeeze(2).clamp_min(0)


@torch.no_grad()
def two_view_raw_dist(z_pos: torch.Tensor, z_neg: torch.Tensor,
                      means: torch.Tensor, covs_inverted: torch.Tensor
                      ) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """Return ``(dist_two, d_pos, d_neg)`` with ``dist_two = 0.5*(d_pos+d_neg)``."""
    d_pos = raw_quad_dist(z_pos, means, covs_inverted)
    d_neg = raw_quad_dist(z_neg, means, covs_inverted)
    return 0.5 * (d_pos + d_neg), d_pos, d_neg


@torch.no_grad()
def batch_view_stats(z_pos: torch.Tensor, z_neg: torch.Tensor,
                     d_pos: torch.Tensor, d_two: torch.Tensor,
                     targets: torch.Tensor) -> Dict[str, float]:
    """Per-batch observables of the view offset and the two-view decision change.

    ``r2v_changed`` counts queries whose argmin changes between the parent
    single-view score and the two-view score.  ``r2v_margin_gain_sum`` is the
    mean increase of the true-class distance margin
    ``min_{c != y} d(c) - d(y)`` (positive when the two-view average widens
    the competition gap of the true class).  ``r2v_flip_rel`` is the mean
    ||z_- - z_+|| relative to the mean feature norm (the raw view offset).
    """
    out = {
        "r2v_queries": 0,
        "r2v_changed": 0.0,
        "r2v_flip_sum": 0.0,
        "r2v_margin_gain_sum": 0.0,
        "r2v_margin_n": 0,
    }
    if d_pos is None or d_two is None or d_pos.numel() == 0:
        return out
    n = int(d_pos.shape[0])
    pred_pos = torch.argmin(d_pos, dim=1)
    pred_two = torch.argmin(d_two, dim=1)
    changed = float((pred_pos != pred_two).float().sum())
    flip = float((z_neg.detach().float() - z_pos.detach().float()).norm(dim=1).mean())
    out["r2v_queries"] = n
    out["r2v_changed"] = changed
    out["r2v_flip_sum"] = flip * float(n)
    if (targets is not None and int(targets.numel()) == n
            and int(d_pos.shape[1]) >= 2):
        tgt = targets.long().reshape(-1)
        if int(tgt.min()) >= 0 and int(tgt.max()) < int(d_pos.shape[1]):
            def _gap(d):
                masked = d.clone()
                masked.scatter_(1, tgt.unsqueeze(1), float("inf"))
                return masked.min(dim=1).values - d.gather(1, tgt.unsqueeze(1)).squeeze(1)
            gain = _gap(d_two) - _gap(d_pos)
            out["r2v_margin_gain_sum"] = float(gain.sum())
            out["r2v_margin_n"] = n
    return out


def accumulate_state(owner, stats: Dict[str, float]) -> None:
    """Accumulate per-batch observables on the appr instance (no globals)."""
    owner._r2v_queries = float(getattr(owner, "_r2v_queries", 0.0)) + float(stats.get("r2v_queries", 0))
    owner._r2v_changed = float(getattr(owner, "_r2v_changed", 0.0)) + float(stats.get("r2v_changed", 0.0))
    owner._r2v_flip_sum = float(getattr(owner, "_r2v_flip_sum", 0.0)) + float(stats.get("r2v_flip_sum", 0.0))
    owner._r2v_margin_gain_sum = float(getattr(owner, "_r2v_margin_gain_sum", 0.0)) + float(stats.get("r2v_margin_gain_sum", 0.0))
    owner._r2v_margin_n = float(getattr(owner, "_r2v_margin_n", 0.0)) + float(stats.get("r2v_margin_n", 0))


def telemetry_delta(owner) -> Dict[str, float]:
    """Stage delta of the accumulated observables (resets the reported cursor)."""
    q = float(getattr(owner, "_r2v_queries", 0.0))
    ch = float(getattr(owner, "_r2v_changed", 0.0))
    fl = float(getattr(owner, "_r2v_flip_sum", 0.0))
    gp = float(getattr(owner, "_r2v_margin_gain_sum", 0.0))
    gn = float(getattr(owner, "_r2v_margin_n", 0.0))
    q0 = float(getattr(owner, "_r2v_reported_queries", 0.0))
    ch0 = float(getattr(owner, "_r2v_reported_changed", 0.0))
    fl0 = float(getattr(owner, "_r2v_reported_flip", 0.0))
    gp0 = float(getattr(owner, "_r2v_reported_gain", 0.0))
    gn0 = float(getattr(owner, "_r2v_reported_gain_n", 0.0))
    owner._r2v_reported_queries = q
    owner._r2v_reported_changed = ch
    owner._r2v_reported_flip = fl
    owner._r2v_reported_gain = gp
    owner._r2v_reported_gain_n = gn
    dq = max(0.0, q - q0)
    dch = max(0.0, ch - ch0)
    dfl = max(0.0, fl - fl0)
    dgp = gp - gp0
    dgn = max(0.0, gn - gn0)
    return {
        "r2v_queries_delta": dq,
        "r2v_changed_delta": dch,
        "r2v_changed_frac_delta": (dch / dq) if dq > 0 else 0.0,
        "r2v_flip_dist_mean_delta": (dfl / dq) if dq > 0 else 0.0,
        "r2v_margin_gain_mean_delta": (dgp / dgn) if dgn > 0 else 0.0,
    }


def telemetry_record(owner, task: int) -> Dict[str, float]:
    rec = {
        "event": "h6_c127_r2v",
        "phase": "task_end",
        "task": int(task),
        "r2v_active": 1,
    }
    rec.update(telemetry_delta(owner))
    return rec

# -*- coding: utf-8 -*-
"""C125 ADG: angular-dispersion gauge at the boundary prototype write.

Scientific object
-----------------
The H6-AR boundary transport maps every stored old-class Gaussian through the
deployed adapter ``A_g`` at each task boundary.  The canonical readout is the
L2-normalised Mahalanobis readout of ``bicyc.Appr.eval`` (``is_normalization``
true, ``covs_inverted = inv(norm_cov(shrink_cov(covs, 3)))``), which in this
regime is cosine-dominated: prototypes and queries are compared by direction.

The boundary map is fitted on current-task pairs only.  Off the current-task
support its output reverts towards the mean of its targets, so every hop pulls
the transported old-class prototype *directions* towards a common direction:
the cohort's angular dispersion around its own centroid direction shrinks
(hub cosine rises, C123 10ep telemetry 0.648 -> 0.702 per boundary; C074 200ep
LEBT telemetry between-class scatter stays flat while the feature scale grows
~2.5x, i.e. the angular dispersion of the stored old prototypes collapses with
hop count).  Under the cosine readout a concentrated transported cohort is a
set of central hubs that win queries of the newly born (peripheral) classes;
the newborn diagonal accuracy therefore falls linearly with the number of
hops (C122 200ep P3 s0 -2.0 at t5 -> -19.6 at t18) and recovers one boundary
later, when the task joins the transported cohort.

Mechanism
---------
After the boundary write of the old-class means, measure the cohort angular
dispersion of the unit prototype directions before transport,

    D_pre  = mean_c || u_c - mean_c'(u_c') ||^2,   u_c = mu_c / ||mu_c||,

and solve for the unique scalar gauge s > 0 on the centred configuration

    mu_c(s) = mubar' + s * (mu'_c - mubar'),      mubar' = mean_c mu'_c,

such that the post-gauge angular dispersion equals the pre-transport value,
D(s) = D_pre.  D(s) is continuous and strictly increasing in s (D(0) = 0,
s -> inf gives the dispersion of the centred directions), so the scalar root
is unique and is found by deterministic bisection in float64.  The first-order
estimate sqrt(D_pre / D_post) is recorded for telemetry but the exact root is
used for the write, because normalisation makes D(s) non-linear in s.

The factor is parameter-free and self-calibrating: s = 1 exactly when the
transport preserves the cohort's angular dispersion (healthy state, no
intervention), s > 1 exactly when the transport concentrates the cohort.  It
is a cohort-level gauge on the *mean* write only; the QMC-GC covariance write
(``covs`` / ``covs_raw``) is untouched because a common displacement of the
centred means does not change any class covariance.  Degenerate (n_old < 2,
zero norm, zero dispersion, non-finite), unreachable (D_pre above the maximal
dispersion of the centred directions) or out-of-bounds (s outside [1/8, 8])
states fail closed to the parent write and are reported.
"""
from __future__ import annotations

import math
import os

import torch

EVENT = "h6_c125_adg"
_ENV_OFF = "GLIA_H6_ADG"
FACTOR_LO = 0.125
FACTOR_HI = 8.0
BISECT_ITERS = 60


def flag_enabled(cfg) -> bool:
    """True only when the H6-AR flag is on and the kill switch is not set."""
    if cfg is None:
        return False
    if not bool(getattr(cfg, "use_angular_dispersion_gauge", False)):
        return False
    return str(os.environ.get(_ENV_OFF, "1")).strip() != "0"


def _unit_rows(means: torch.Tensor):
    x = means.detach().float().double()
    if x.ndim != 2 or x.shape[0] < 1 or x.shape[1] < 1:
        return None
    if not bool(torch.isfinite(x).all()):
        return None
    norms = x.norm(dim=1, keepdim=True)
    if float(norms.min()) <= 1e-12:
        return None
    return x / norms


def angular_dispersion(means: torch.Tensor):
    """Mean squared chordal dispersion of unit prototype directions in [0, 4].

    D = mean_c ||u_c - mean_c'(u_c')||^2 with u_c = mu_c / ||mu_c||.  Returns
    None on malformed / degenerate / non-finite input (fail closed).
    """
    u = _unit_rows(means)
    if u is None or int(u.shape[0]) < 2:
        return None
    ubar = u.mean(dim=0, keepdim=True)
    d = (u - ubar).pow(2).sum(dim=1).mean()
    if not math.isfinite(float(d)):
        return None
    return float(d)


def hub_cosine(means: torch.Tensor):
    """Mean cosine of unit prototype directions to their own centroid direction."""
    u = _unit_rows(means)
    if u is None:
        return None
    ubar = u.mean(dim=0, keepdim=True)
    nb = ubar.norm()
    if float(nb) <= 1e-12:
        return None
    ubar = ubar / nb
    return float((u @ ubar.t()).squeeze(1).mean())


def gauge_factor(disp_pre, disp_post):
    """First-order estimate s0 = sqrt(D_pre / D_post) (telemetry / diagnostics)."""
    if disp_pre is None or disp_post is None:
        return 1.0, "degenerate"
    if not (math.isfinite(disp_pre) and math.isfinite(disp_post)):
        return 1.0, "nonfinite"
    if disp_pre <= 1e-12:
        return 1.0, "degenerate_pre"
    if disp_post <= 1e-12:
        return 1.0, "degenerate_post"
    s = math.sqrt(disp_pre / disp_post)
    if not math.isfinite(s):
        return 1.0, "nonfinite"
    if s < FACTOR_LO or s > FACTOR_HI:
        return 1.0, "out_of_bounds"
    return float(s), "ok"


def apply_gauge(means_post: torch.Tensor, factor: float) -> torch.Tensor:
    """Scale the centred configuration around the transported centroid."""
    if float(factor) == 1.0:
        return means_post
    mu = means_post.mean(dim=0, keepdim=True)
    return mu + float(factor) * (means_post - mu)


def _dispersion_at(means_post: torch.Tensor, s: float):
    return angular_dispersion(apply_gauge(means_post, s))


def solve_gauge(means_post: torch.Tensor, target_disp):
    """Return (s, reason) with D(apply_gauge(means_post, s)) == target_disp.

    Deterministic float64 bisection on the monotone scalar function D(s).
    Fail-closed (1.0, reason) on degenerate / unreachable / out-of-bounds.
    """
    if target_disp is None:
        return 1.0, "degenerate_pre"
    if not math.isfinite(float(target_disp)):
        return 1.0, "nonfinite"
    if float(target_disp) <= 1e-12:
        return 1.0, "degenerate_pre"
    d0 = angular_dispersion(means_post)
    if d0 is None:
        return 1.0, "degenerate_post"
    if abs(d0 - float(target_disp)) <= 1e-13 * max(1.0, float(target_disp)):
        return 1.0, "identity"
    d_hi = _dispersion_at(means_post, FACTOR_HI)
    if d_hi is None:
        return 1.0, "degenerate"
    if d_hi < float(target_disp):
        return 1.0, "unreachable"
    lo, hi = 0.0, FACTOR_HI
    for _ in range(BISECT_ITERS):
        mid = 0.5 * (lo + hi)
        dm = _dispersion_at(means_post, mid)
        if dm is None:
            return 1.0, "degenerate"
        if dm < float(target_disp):
            lo = mid
        else:
            hi = mid
    s = 0.5 * (lo + hi)
    if not math.isfinite(s) or s < FACTOR_LO or s > FACTOR_HI:
        return 1.0, "out_of_bounds"
    return float(s), "ok"


def _emit(emit, rec):
    if emit is None:
        return
    try:
        emit(rec)
    except Exception as exc:  # telemetry must never break a run
        print(f"[c125-adg] telemetry skipped: {exc!r}", flush=True)


def apply_after_transport(appr, old_means, task, emit=None):
    """Apply the ADG gauge to ``appr.means[:n_old]`` after the transport write.

    ``old_means`` is the pre-transport stored prototype matrix (n_old x S);
    ``appr.means[:n_old]`` already holds the transported means written by the
    parent loop.  Returns the telemetry record (or None when the flag is off).
    """
    cfg = getattr(getattr(appr, "_h6_hooks", None), "cfg", None)
    if not flag_enabled(cfg):
        return None
    rec = {
        "event": EVENT, "phase": "adapt", "task": int(task),
        "adg_active": 1, "adg_applied": 0, "adg_n_old": 0,
        "adg_disp_pre": 0.0, "adg_disp_post": 0.0, "adg_disp_after": 0.0,
        "adg_hub_pre": 0.0, "adg_hub_post": 0.0, "adg_hub_after": 0.0,
        "adg_factor": 1.0, "adg_linear_factor": 1.0, "adg_reason": "skipped",
    }
    try:
        n_old = int(old_means.shape[0]) if (
            old_means is not None and old_means.ndim == 2) else 0
        n_seen = int(appr.means.shape[0])
        rec["adg_n_old"] = n_old
        if n_old < 2 or n_seen < n_old:
            rec["adg_reason"] = "too_few_classes"
            _emit(emit, rec)
            return rec
        post = appr.means[:n_old].detach().clone()
        d_pre = angular_dispersion(old_means)
        d_post = angular_dispersion(post)
        h_pre = hub_cosine(old_means)
        h_post = hub_cosine(post)
        s_lin, lin_reason = gauge_factor(d_pre, d_post)
        s, reason = solve_gauge(post, d_pre)
        rec["adg_disp_pre"] = float(d_pre) if d_pre is not None else 0.0
        rec["adg_disp_post"] = float(d_post) if d_post is not None else 0.0
        rec["adg_hub_pre"] = float(h_pre) if h_pre is not None else 0.0
        rec["adg_hub_post"] = float(h_post) if h_post is not None else 0.0
        rec["adg_factor"] = float(s)
        rec["adg_linear_factor"] = float(s_lin)
        rec["adg_linear_reason"] = str(lin_reason)
        rec["adg_reason"] = str(reason)
        if reason == "ok" and s != 1.0:
            new_means = apply_gauge(post, s)
            if bool(torch.isfinite(new_means).all()):
                appr.means[:n_old] = new_means.to(
                    dtype=appr.means.dtype, device=appr.means.device)
                rec["adg_applied"] = 1
                after = appr.means[:n_old]
                d_after = angular_dispersion(after)
                h_after = hub_cosine(after)
                rec["adg_disp_after"] = float(d_after) if d_after is not None else 0.0
                rec["adg_hub_after"] = float(h_after) if h_after is not None else 0.0
            else:
                rec["adg_reason"] = "nonfinite_write"
        elif reason == "ok":
            rec["adg_reason"] = "identity"
            rec["adg_disp_after"] = rec["adg_disp_post"]
            rec["adg_hub_after"] = rec["adg_hub_post"]
    except Exception as exc:  # never break training; fail closed
        rec["adg_reason"] = "error"
        rec["adg_error"] = repr(exc)[:200]
    _emit(emit, rec)
    return rec


def telemetry_record(stats: dict, task: int) -> dict:
    """Build the canonical h6_c125_adg record from a stats dict."""
    rec = {"event": EVENT, "phase": "adapt", "task": int(task),
           "adg_active": 1, "adg_applied": 0, "adg_n_old": 0,
           "adg_disp_pre": 0.0, "adg_disp_post": 0.0, "adg_disp_after": 0.0,
           "adg_hub_pre": 0.0, "adg_hub_post": 0.0, "adg_hub_after": 0.0,
           "adg_factor": 1.0, "adg_linear_factor": 1.0, "adg_reason": "skipped"}
    if isinstance(stats, dict):
        for k, v in stats.items():
            if k in rec:
                rec[k] = v
    return rec

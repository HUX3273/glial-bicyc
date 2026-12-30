# -*- coding: utf-8 -*-
"""C126 NPCT: newborn precision-conditioning tempering at class birth.

Scientific object
-----------------
The canonical H6 readout (``bicyc.Appr.eval`` with ``is_normalization`` and
``covs_inverted = inv(norm_cov(shrink_cov(covs, 3)))``) scores class c by

    q_c(u) = (u - m_c)^T P_c (u - m_c),     P_c = inv(C_c),
    C_c    = norm_cov(sym(cov_c + 3 * mean_diag(cov_c) * I)).

A correlation matrix C_c has unit diagonal and trace S (S = 64), so its
eigenvalues average to 1 and the precision P_c has

    tr(P_c) / S = mean_i (1 / lambda_i(C_c)) >= 1,

with equality iff C_c = I.  An anisotropic covariance therefore gives a
*sharpened* metric whose trace exceeds S; for a rank-1 covariance of condition
number kappa, tr(P)/S can reach ~1.25-1.3 and the precision anisotropy
~kappa/4.  Because the query score of the correct class is
E[q_c(u)] = tr(P_c Sigma_query) ~ (tr(P_c)/S) * S * sigma_query^2, every
anisotropic class carries a systematic self-score handicap in the argmin
competition against classes with milder metrics.

Newborn classes at 200ep are the most anisotropic cohort: their covariance is
estimated once from the current model's *training* features (the model has
memorised the task), while transported classes have been re-estimated through
the QMC push-forward of a nonlinear map, which mixes directions and lowers the
condition number (C074 200ep telemetry: stored covariance condition numbers
300-720 across stages, median falling from ~395 at task 0 to ~80 at task 19).
The newborn cohort is therefore handicapped relative to the transported cohort
at birth, and one boundary later its covariance is re-estimated through the
map and the handicap relaxes - which is why the newborn diagonal accuracy
collapses with hop count at 200ep and recovers one hop later.

Mechanism
---------
At class birth, temper each newborn covariance's *shape* (trace-preserving
spectral tempering) with the state-derived exponent

    gamma_c = 1 / (1 + ln kappa_c),   kappa_c = cond(P_c^0) >= 1,

where P_c^0 is the precision the frozen pipeline would build from that
covariance.  Let R = cov / mean_diag(cov), eig(R) = lambda_i; the tempered
covariance is cov' = m * V diag(lambda_i^gamma / mean_j(lambda_j^gamma)) V^T.
Properties: symmetric, PSD, mean and trace preserved exactly; gamma_c = 1
(exact no-op) when kappa_c = 1 (isotropic covariance); the precision condition
number contracts from kappa to at most kappa^(1 - gamma); parameter-free and
self-calibrating (no threshold, no tuned coefficient).  Only ``self.covs`` of
the classes born at this boundary is tempered; ``self.covs_raw``, the LEBT/APG
routing statistics and the training path are untouched.  Degenerate or
non-finite covariances fail closed to the parent covariance.
"""
from __future__ import annotations

import math
import os

import torch

EVENT = "h6_c126_npct"
_ENV_OFF = "GLIA_H6_NPCT"
RIDGE = 3.0
TRACE_RTOL = 1e-6


def flag_enabled(cfg) -> bool:
    """True only when the H6-AR flag is on and the kill switch is not set."""
    if cfg is None:
        return False
    if not bool(getattr(cfg, "use_newborn_precision_tempering", False)):
        return False
    return str(os.environ.get(_ENV_OFF, "1")).strip() != "0"


def _corr_matrix(cov: torch.Tensor) -> torch.Tensor:
    """Exact frozen readout correlation matrix norm_cov(sym(cov + 3*m*I))."""
    c = cov.detach().double()
    c = 0.5 * (c + c.t())
    d = int(c.shape[0])
    m = torch.diagonal(c).mean().clamp_min(1e-12)
    c = c + RIDGE * m * torch.eye(d, dtype=torch.float64, device=c.device)
    sd = torch.sqrt(torch.diagonal(c).clamp_min(1e-12))
    return c / (sd[:, None] * sd[None, :])


def precision_stats(cov: torch.Tensor):
    """Return (cond(P0), tr(P0)/S) of the frozen readout metric P0 = inv(C)."""
    C = _corr_matrix(cov)
    ev = torch.linalg.eigvalsh(C)
    if not bool(torch.isfinite(ev).all()):
        return None, None
    ev = ev.clamp_min(1e-12)
    cond = float((ev.max() / ev.min()).item())
    trp = float((1.0 / ev).mean().item())
    if not (math.isfinite(cond) and math.isfinite(trp)):
        return None, None
    return cond, trp


def tempering_gamma(cond) -> float:
    """State-derived exponent gamma = 1 / (1 + ln kappa), in (0, 1]."""
    if cond is None:
        return 1.0
    cond = float(cond)
    if not math.isfinite(cond) or cond <= 1.0:
        return 1.0
    return float(1.0 / (1.0 + math.log(cond)))


def temper_covariance(cov: torch.Tensor):
    """Trace-preserving spectral tempering of one covariance shape.

    Returns (new_cov, stats).  ``stats["applied"] == 0`` means the parent
    covariance is returned unchanged (isotropic no-op or fail-closed).
    """
    stats = {"cond_before": 0.0, "cond_after": 0.0, "trp_before": 1.0,
             "trp_after": 1.0, "gamma": 1.0, "applied": 0, "reason": "ok"}
    try:
        if cov is None or cov.ndim != 2 or cov.shape[0] != cov.shape[1]:
            stats["reason"] = "malformed"
            return cov, stats
        if not bool(torch.isfinite(cov).all()):
            stats["reason"] = "nonfinite"
            return cov, stats
        cond0, trp0 = precision_stats(cov)
        if cond0 is None:
            stats["reason"] = "nonfinite_spectrum"
            return cov, stats
        stats["cond_before"] = float(cond0)
        stats["trp_before"] = float(trp0)
        gamma = tempering_gamma(cond0)
        stats["gamma"] = float(gamma)
        if gamma >= 1.0:
            stats["cond_after"] = float(cond0)
            stats["trp_after"] = float(trp0)
            stats["reason"] = "isotropic"
            return cov, stats
        c = cov.detach().double()
        c = 0.5 * (c + c.t())
        d = int(c.shape[0])
        tr0 = float(torch.diagonal(c).sum().item())
        if not math.isfinite(tr0) or tr0 <= 1e-12:
            stats["reason"] = "degenerate_trace"
            return cov, stats
        m = tr0 / float(d)
        R = c / m
        ev, V = torch.linalg.eigh(0.5 * (R + R.t()))
        if not bool(torch.isfinite(ev).all()):
            stats["reason"] = "nonfinite_eig"
            return cov, stats
        ev = ev.clamp_min(1e-12)
        ev2 = ev.pow(gamma)
        s2 = ev2.sum()
        if not math.isfinite(float(s2)) or float(s2) <= 1e-12:
            stats["reason"] = "degenerate_power"
            return cov, stats
        ev2 = ev2 * (float(d) / s2)
        R2 = (V * ev2) @ V.t()
        R2 = 0.5 * (R2 + R2.t())
        c2 = R2 * m
        tr1 = float(torch.diagonal(c2).sum().item())
        if (not math.isfinite(tr1)
                or abs(tr1 - tr0) > TRACE_RTOL * max(1.0, abs(tr0))
                or float(torch.linalg.eigvalsh(c2).min().item()) <= 0.0):
            stats["reason"] = "invariant_violation"
            return cov, stats
        cond1, trp1 = precision_stats(c2)
        if cond1 is None:
            stats["reason"] = "nonfinite_after"
            return cov, stats
        stats["cond_after"] = float(cond1)
        stats["trp_after"] = float(trp1)
        stats["applied"] = 1
        stats["reason"] = "tempered"
        return c2.to(dtype=cov.dtype, device=cov.device), stats
    except Exception as exc:  # fail closed, never break training
        stats["reason"] = "error"
        stats["error"] = repr(exc)[:200]
        return cov, stats


def _emit(emit, rec):
    if emit is None:
        return
    try:
        emit(rec)
    except Exception as exc:  # telemetry must never break a run
        print(f"[c126-npct] telemetry skipped: {exc!r}", flush=True)


def apply_newborn_tempering(appr, task, n_new, emit=None):
    """Temper the covariances of the classes born at this boundary.

    The newborn rows are the last ``n_new`` rows of ``appr.covs`` after the
    parent ``create_distributions`` appended them.  Returns the telemetry
    record (or None when the flag is off).
    """
    cfg = getattr(getattr(appr, "_h6_hooks", None), "cfg", None)
    if not flag_enabled(cfg):
        return None
    rec = {
        "event": EVENT, "phase": "birth", "task": int(task),
        "npct_active": 1, "npct_n_new": 0, "npct_classes_total": 0,
        "npct_tempered": 0, "npct_fail_closed": 0,
        "npct_cond_before_max": 1.0, "npct_cond_before_mean": 1.0,
        "npct_cond_after_max": 1.0, "npct_cond_after_mean": 1.0,
        "npct_trp_before_max": 1.0, "npct_trp_before_mean": 1.0,
        "npct_trp_after_max": 1.0, "npct_trp_after_mean": 1.0,
        "npct_gamma_min": 1.0, "npct_gamma_mean": 1.0,
    }
    try:
        n_seen = int(appr.means.shape[0])
        n_new = int(n_new)
        rec["npct_n_new"] = n_new
        if n_new < 1 or n_seen < n_new:
            _emit(emit, rec)
            return rec
        start = n_seen - n_new
        c0, c1, t0, t1, gs = [], [], [], [], []
        for c in range(start, n_seen):
            cov = appr.covs[c].detach()
            new_cov, st = temper_covariance(cov)
            rec["npct_classes_total"] += 1
            if st.get("applied"):
                if bool(torch.isfinite(new_cov).all()):
                    appr.covs[c] = new_cov.to(dtype=appr.covs.dtype,
                                              device=appr.covs.device)
                    rec["npct_tempered"] += 1
                else:
                    rec["npct_fail_closed"] += 1
                    st["applied"] = 0
            elif st.get("reason") not in ("isotropic", "ok"):
                rec["npct_fail_closed"] += 1
            c0.append(float(st["cond_before"]))
            c1.append(float(st["cond_after"]))
            t0.append(float(st["trp_before"]))
            t1.append(float(st["trp_after"]))
            gs.append(float(st["gamma"]))
        if c0:
            rec["npct_cond_before_max"] = float(max(c0))
            rec["npct_cond_before_mean"] = float(sum(c0) / len(c0))
            rec["npct_cond_after_max"] = float(max(c1))
            rec["npct_cond_after_mean"] = float(sum(c1) / len(c1))
            rec["npct_trp_before_max"] = float(max(t0))
            rec["npct_trp_before_mean"] = float(sum(t0) / len(t0))
            rec["npct_trp_after_max"] = float(max(t1))
            rec["npct_trp_after_mean"] = float(sum(t1) / len(t1))
            rec["npct_gamma_min"] = float(min(gs))
            rec["npct_gamma_mean"] = float(sum(gs) / len(gs))
    except Exception as exc:  # fail closed, never break training
        rec["npct_fail_closed"] = int(rec.get("npct_fail_closed", 0)) + 1
        rec["npct_error"] = repr(exc)[:200]
    _emit(emit, rec)
    return rec

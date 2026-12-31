# -*- coding: utf-8 -*-
"""C137 CNCT - cohort-referenced newborn correlation tempering.

Scientific object
-----------------
On every task the deployed readout is ``bicyc.Appr.eval`` (the official
runner's ``patch_eval_official`` routes LEBT-active evaluation there): queries
and prototypes are L2-normalised and scored by the correlation-metric
quadratic form

    d_c(z) = (z' - m_c')^T P_c (z' - m_c') ,
    P_c    = inv(C_deployed(Sigma_c)) ,
    C_deployed(Sigma) = norm_cov(shrink_cov(Sigma, 3)) .

Under this readout the expected self-distance of a class scales with its own
stored correlation shape: C126's synthetic calibration of the exact frozen
readout gives newborn accuracy 0.515 / 0.343 / 0.167 for newborn covariance
condition numbers 1 / 50 / 400 (tr(P_c)/S 1.00 / 1.10 / 1.25), and the C074
200ep telemetry shows the stored covariance condition number is highest on the
newborn cohort (~395 median at birth) and falls to ~80 as classes age through
the boundary transport map.  The newborn cohort therefore carries a
self-precision handicap relative to the aged cohort it competes with, and the
gap grows with the number of boundary transports.

Mechanism
---------
At class birth (``create_distributions``, after the parent has written the
newborn rows and before any quadrature state is generated from them) measure
the *deployed* correlation condition number ``kappa_c`` of every newborn class
and the median ``kappa_ref`` of the already stored old cohort.  For each
newborn class with ``kappa_c > kappa_ref`` shrink its correlation matrix
toward the identity (convex combination with I, which preserves unit diagonal
and PSD) until the *deployed* condition number equals ``kappa_ref`` and apply
only a mastery-gated fraction of that shrinkage:

    g(D)   = min(1, (D / 20)^2)          D = mastery-integrated CE epochs
    t*     = argmin_t { cond(C_deployed(D0 ((1-t) C + t I) D0)) <= kappa_ref }
    t_eff  = g(D) * t*
    Sigma  <- D0 ((1 - t_eff) C + t_eff I) D0

with ``C`` the raw correlation of the stored covariance and
``D0 = diag(sqrt(diag(Sigma)))`` so the stored marginal variances are
preserved exactly.  At ``t_eff = 0`` the stored covariance is bit-identical to
the parent's.  The gauge never sharpens: a class at or below the old median is
untouched.  No task id, task count, protocol literal or future information is
used: ``kappa_ref`` is computed from the model's own stored old-class
Gaussians and ``D`` from the task's own CE trajectory (tracked by the base
MGO module).

The module exposes ``flag_enabled`` so the mechanism switches on only through
the H6-AR ``H6InvariantConfig`` flag (disable in tests with GLIA_H6_CNCT=0).
"""
from __future__ import annotations

import math
import os
from typing import Dict

import torch

ENV_FLAG = "GLIA_H6_CNCT"
D_SCALE = 20.0
SHRINK_RIDGE = 3.0
_SHRINK_EPS = 1e-8
_NORM_EPS = 1e-12
_COND_FLOOR = 1e-8


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the CNCT flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_cohort_newborn_correlation_tempering", False))


def mastery_dose(D: float) -> float:
    """Quadratic mastery ramp g(D) = min(1, (D / 20)^2) in [0, 1]."""
    try:
        d = float(D)
    except Exception:
        return 0.0
    if not math.isfinite(d) or d <= 0.0:
        return 0.0
    return float(min(1.0, (d / float(D_SCALE)) ** 2))


def deployed_correlation(cov: torch.Tensor) -> torch.Tensor:
    """Exact float64 replica of the deployed readout correlation matrix.

    Mirrors ``bicyc.Appr.shrink_cov(cov, 3)`` (alpha1=3, alpha2=0) followed by
    ``_symmetrize`` and ``norm_cov`` (the ``is_normalization`` branch).
    Works on a single [S, S] covariance or a batch [N, S, S].
    """
    c = cov.detach().double()
    c = 0.5 * (c + c.transpose(-1, -2))
    d = torch.diagonal(c, dim1=-2, dim2=-1)
    mean_diag = d.mean(dim=-1).unsqueeze(-1).unsqueeze(-1)
    eye = torch.eye(c.shape[-1], dtype=c.dtype, device=c.device)
    a = c + (float(SHRINK_RIDGE) * mean_diag + float(_SHRINK_EPS)) * eye
    a = 0.5 * (a + a.transpose(-1, -2))
    std = torch.sqrt(torch.diagonal(a, dim1=-2, dim2=-1).clamp_min(0.0) + _NORM_EPS)
    corr = a / (std.unsqueeze(-1) * std.unsqueeze(-2) + _NORM_EPS)
    return 0.5 * (corr + corr.transpose(-1, -2))


def correlation_cond(corr: torch.Tensor) -> torch.Tensor:
    """Condition number max/min eigenvalue of a symmetric correlation matrix."""
    ev = torch.linalg.eigvalsh(corr)
    lo = ev[..., 0].clamp_min(_COND_FLOOR)
    hi = ev[..., -1].clamp_min(_COND_FLOOR)
    return hi / lo


def kappa_of_cov(cov: torch.Tensor) -> float:
    """Deployed correlation condition number of one stored covariance."""
    return float(correlation_cond(deployed_correlation(cov)))


def _raw_corr_and_scale(cov: torch.Tensor):
    c = cov.detach().double()
    c = 0.5 * (c + c.t())
    d = torch.diagonal(c).clamp_min(1e-12)
    D0 = torch.sqrt(d)
    C = c / (D0.unsqueeze(1) * D0.unsqueeze(0))
    C = 0.5 * (C + C.t())
    return C, D0


def shrink_correlation(cov: torch.Tensor, t: float) -> torch.Tensor:
    """Return D0 ((1-t) C + t I) D0 (float64) for a stored covariance."""
    C, D0 = _raw_corr_and_scale(cov)
    eye = torch.eye(C.shape[0], dtype=C.dtype, device=C.device)
    Ct = (1.0 - float(t)) * C + float(t) * eye
    out = (D0.unsqueeze(1) * Ct) * D0.unsqueeze(0)
    return 0.5 * (out + out.t())


def temper_cov_to_cond(cov: torch.Tensor, kappa_target: float,
                       max_iter: int = 48):
    """Smallest correlation shrinkage t in [0, 1] hitting ``kappa_target``.

    Returns ``(cov_new_float32, t, kappa_before)``.  If the class is already at
    or below ``kappa_target`` the covariance is returned unchanged with t = 0.
    Bisection is on the *deployed* condition number, i.e. the exact quantity
    the readout uses after its own 3-ridge shrink and correlation normalisation.
    """
    k0 = kappa_of_cov(cov)
    if not math.isfinite(k0) or k0 <= float(kappa_target) * (1.0 + 1e-9):
        return cov.detach().float(), 0.0, k0
    eye = torch.eye(cov.shape[0], dtype=torch.float64, device=cov.device)

    def _kappa(t: float) -> float:
        return float(correlation_cond(deployed_correlation(shrink_correlation(cov, t))))

    k1 = _kappa(1.0)
    if k1 >= float(kappa_target):
        t = 1.0
    else:
        lo, hi = 0.0, 1.0
        for _ in range(int(max_iter)):
            mid = 0.5 * (lo + hi)
            if _kappa(mid) > float(kappa_target):
                lo = mid
            else:
                hi = mid
        t = 0.5 * (lo + hi)
    out = shrink_correlation(cov, t).float()
    return out, float(t), k0


def apply_newborn_tempering(covs: torch.Tensor, n_old: int, n_new: int,
                            dose: float, task: int = 0, D: float = 0.0) -> Dict[str, float]:
    """Temper the newborn rows of ``covs`` toward the old-cohort anisotropy.

    ``covs`` is the Appr's stored covariance table [n_seen, S, S] (modified in
    place on the newborn rows only).  Fail-closed: any structural or non-finite
    condition leaves the table untouched and records ``applied = 0``.
    """
    n_seen = int(covs.shape[0])
    n_old = max(0, min(int(n_old), n_seen))
    n_new = max(0, min(int(n_new), n_seen - n_old))
    stats: Dict[str, float] = {
        "cnct_active": 1, "cnct_applied": 0, "cnct_task": int(task),
        "cnct_mastery_epochs": float(D), "cnct_dose": float(dose),
        "cnct_old_classes": int(n_old), "cnct_new_classes": int(n_new),
        "cnct_tempered_classes": 0, "cnct_t_max": 0.0, "cnct_t_mean": 0.0,
        "cnct_kappa_ref": 0.0, "cnct_kappa_new_mean_before": 0.0,
        "cnct_kappa_new_mean_after": 0.0, "cnct_kappa_new_max_before": 0.0,
        "cnct_log_cond_drop": 0.0, "cnct_cov_rel_change": 0.0,
    }
    try:
        if n_new <= 0 or n_old <= 0:
            return stats
        old_k = correlation_cond(deployed_correlation(covs[:n_old]))
        if not bool(torch.isfinite(old_k).all()):
            return stats
        k_ref = float(torch.median(old_k))
        stats["cnct_kappa_ref"] = k_ref
        if not math.isfinite(k_ref) or k_ref <= 0.0:
            return stats
        dose = float(dose)
        if not math.isfinite(dose) or dose < 0.0:
            dose = 0.0
        dose = min(1.0, dose)
        start = n_seen - n_new
        k_before, k_after, t_list = [], [], []
        drop = 0.0
        rel_changes = []
        tempered = 0
        for c in range(start, n_seen):
            cov_c = covs[c]
            k0 = kappa_of_cov(cov_c)
            if not math.isfinite(k0) or k0 <= 0.0:
                continue
            k_before.append(k0)
            cov_new, t_star, _ = temper_cov_to_cond(cov_c, k_ref)
            t_eff = dose * t_star if (dose > 0.0 and t_star > 0.0) else 0.0
            if t_eff > 1e-12:
                cov_eff = shrink_correlation(cov_c, t_eff).float()
                if not bool(torch.isfinite(cov_eff).all()):
                    k_after.append(k0)
                    continue
                denom = float(cov_c.detach().float().norm().clamp_min(1e-12))
                rel_changes.append(float((cov_eff - cov_c.detach().float()).norm()) / denom)
                covs[c] = cov_eff
                k1 = kappa_of_cov(cov_eff)
                k_after.append(k1 if math.isfinite(k1) and k1 > 0.0 else k0)
                if k1 > 0.0 and k1 < k0:
                    drop += math.log(k0 / k1)
                tempered += 1
                t_list.append(t_eff)
            else:
                k_after.append(k0)
        stats["cnct_tempered_classes"] = int(tempered)
        stats["cnct_applied"] = int(tempered > 0)
        if k_before:
            stats["cnct_kappa_new_mean_before"] = float(sum(k_before) / len(k_before))
            stats["cnct_kappa_new_max_before"] = float(max(k_before))
        if k_after:
            stats["cnct_kappa_new_mean_after"] = float(sum(k_after) / len(k_after))
        if t_list:
            stats["cnct_t_max"] = float(max(t_list))
            stats["cnct_t_mean"] = float(sum(t_list) / len(t_list))
        stats["cnct_log_cond_drop"] = float(drop)
        stats["cnct_cov_rel_change"] = (
            float(sum(rel_changes) / len(rel_changes)) if rel_changes else 0.0)
        return stats
    except Exception:
        return stats


def telemetry_record(stats: Dict[str, float], task: int) -> Dict[str, float]:
    rec = {
        "event": "h6_c137_cnct",
        "phase": "task_end",
        "task": int(task),
    }
    for k, v in stats.items():
        if k == "cnct_task":
            continue
        rec[k] = float(v) if isinstance(v, (int, float)) else v
    return rec

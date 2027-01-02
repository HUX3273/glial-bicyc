# -*- coding: utf-8 -*-
"""C143 CRB — cohort-referenced radial parity of the newborn covariance.

Scientific object
-----------------
The deployed readout (h6_invariant_ops / bicyc.Appr.eval, --normalize) scores
L2-normalised queries u against L2-normalised stored prototypes m_c:

    d_c(u) = (u - m_c)^T P_c (u - m_c),   P_c = inv(norm_cov(sym(shrink_cov(Sigma_c, 3))))

Expanding the quadratic form gives the query-independent class constant

    s_c = m_c^T P_c m_c .

Repeated boundary transports inflate the stored covariance of the aged cohort
along its own mean direction: the radial / tangential variance ratio
rho_c = rad_c / tau_c (rad_c = m_c^T Sigma_c m_c,
tau_c = (tr(Sigma_c) - rad_c) / (S - 1)) is ~2.06 for aged classes versus
1.23-1.64 for newborn classes on the archived 200ep state, which lowers the
aged class constant to ~0.86 while the newborn cohort sits at ~1.00.

Mechanism
---------
Equalise the cohort constant from the NEWBORN side only, at class birth,
without touching any aged row:

    rho_ref = median_{j < n_old} rho_j             (aged cohort, after transport)
    Sigma_c <- Sigma_c + (rho_ref * tau_c - rad_c) m_c m_c^T   (newborn c only)

The same rank-one update is applied to covs_raw[c].  The tangential block
Q Sigma_c Q is unchanged, symmetry is preserved, the radial variance becomes
rho_ref * tau_c so the newborn ratio equals the aged median, and the aged
rows are bit-identical.  Task 0 (n_old < 2) is a strict no-op.

The module exposes ``flag_enabled`` so the mechanism only switches on through
the H6-AR ``H6InvariantConfig`` flag ``use_c143_cohort_radial_parity``
(disable in tests with GLIA_H6_C143_CRB=0).
"""
from __future__ import annotations

import os
from typing import Dict, Optional, Tuple

import numpy as np
import torch

ENV_FLAG = "GLIA_H6_C143_CRB"
_EPS = 1e-12

_TELEMETRY_KEYS = (
    "crb_active",
    "crb_applied",
    "crb_rho_ref",
    "crb_ratio_before_mean",
    "crb_ratio_after_mean",
    "crb_sc_new_before_mean",
    "crb_sc_new_after_mean",
    "crb_sc_old_median",
    "crb_delta_rad_abs_max",
)


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the CRB flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_c143_cohort_radial_parity", False))


def unit_direction(mean_vec) -> Optional[torch.Tensor]:
    """Unit direction of a prototype (float32), or None for a zero vector."""
    v = mean_vec.detach().float()
    n = torch.linalg.vector_norm(v)
    if not bool(torch.isfinite(n)) or float(n) <= _EPS:
        return None
    return v / n


def radial_stats(mean_vec, cov) -> Tuple[Optional[torch.Tensor], float, float, float]:
    """Return (m, rad, tau, rho): radial variance, mean tangential variance, ratio."""
    m = unit_direction(mean_vec)
    c = 0.5 * (cov.detach().float() + cov.detach().float().t())
    S = int(c.shape[0])
    if m is None or S < 2:
        return None, 0.0, _EPS, 0.0
    rad = float(m @ c @ m)
    tr = float(torch.diagonal(c).sum())
    tau = (tr - rad) / float(S - 1)
    if not np.isfinite(tau) or tau <= _EPS:
        tau = _EPS
    rho = rad / tau
    return m, float(rad), float(tau), float(rho)


def readout_precision(cov) -> torch.Tensor:
    """Exact deployed per-class precision P_c = inv(norm_cov(sym(shrink_cov(Sigma, 3))))."""
    c = cov.detach().float()
    c = 0.5 * (c + c.t())
    S = int(c.shape[0])
    eye = torch.eye(S, device=c.device, dtype=c.dtype)
    diag_mean = float(torch.diagonal(c).mean())
    scaled = c + (3.0 * diag_mean + 1e-8) * eye
    diag = torch.diagonal(scaled)
    std = torch.sqrt(diag + 1e-12)
    R = scaled / (std.unsqueeze(1) * std.unsqueeze(0) + 1e-12)
    return torch.linalg.inv(R)


def class_constant(mean_vec, cov) -> float:
    """Query-independent readout constant s_c = m_c^T P_c m_c."""
    m = unit_direction(mean_vec)
    if m is None:
        return 0.0
    P = readout_precision(cov)
    return float(m.to(P.device, dtype=P.dtype) @ P @ m.to(P.device, dtype=P.dtype))


def _apply_rank_one(cov, m, delta: float):
    """Apply cov + delta * m m^T; if delta < 0 keep PSD by shrinking delta only."""
    c = 0.5 * (cov.detach().float() + cov.detach().float().t())
    mm = torch.outer(m, m)
    if delta >= 0.0:
        return (c + float(delta) * mm), float(delta)
    # Negative delta: keep the exact rank-one step unless it would break PSD.
    alpha = 1.0
    accepted = None
    for _ in range(12):
        cand = c + float(delta * alpha) * mm
        cand = 0.5 * (cand + cand.t())
        try:
            torch.linalg.cholesky(cand)
            accepted = cand
            break
        except Exception:
            alpha *= 0.5
    if accepted is None:
        return c, 0.0
    return accepted, float(delta * alpha)


@torch.no_grad()
def apply_cohort_radial_parity(means, covs, covs_raw=None,
                               num_classes_in_t: int = 0) -> Dict[str, float]:
    """Rewrite newborn covariance rows so their radial/tangential ratio equals
    the aged cohort's median ratio.  Aged rows are never modified.

    Returns a numeric diagnostic record (all values float).
    """
    rec: Dict[str, float] = {k: 0.0 for k in _TELEMETRY_KEYS}
    rec["crb_active"] = 1.0
    n_seen = int(means.shape[0])
    n_new = int(num_classes_in_t or 0)
    n_old = n_seen - n_new
    if n_new <= 0 or n_old < 2:
        return rec

    # Aged cohort stats (rows 0 .. n_old-1, already transported).
    aged_rhos = []
    aged_scs = []
    for c in range(n_old):
        _m, _rad, _tau, rho = radial_stats(means[c], covs[c])
        if _m is None or not np.isfinite(rho):
            continue
        aged_rhos.append(float(rho))
        aged_scs.append(class_constant(means[c], covs[c]))
    if len(aged_rhos) < 1:
        return rec
    rho_ref = float(np.median(np.asarray(aged_rhos, dtype=np.float64)))
    sc_old_median = float(np.median(np.asarray(aged_scs, dtype=np.float64))) if aged_scs else 0.0

    ratio_before = []
    ratio_after = []
    sc_before = []
    sc_after = []
    applied = 0
    delta_abs_max = 0.0
    has_raw = covs_raw is not None and int(getattr(covs_raw, "shape", [0])[0]) >= n_seen

    for c in range(n_old, n_seen):
        m, rad, tau, rho_before = radial_stats(means[c], covs[c])
        if m is None or not np.isfinite(rho_before):
            continue
        sc_b = class_constant(means[c], covs[c])
        delta = rho_ref * tau - rad
        try:
            new_cov, used_delta = _apply_rank_one(covs[c], m, delta)
        except Exception:
            continue
        if used_delta == 0.0 and abs(delta) > 0.0:
            continue
        covs[c] = new_cov.to(dtype=covs.dtype, device=covs.device)
        if has_raw:
            raw = covs_raw[c].detach().float()
            raw_new = 0.5 * (raw + raw.t()) + float(used_delta) * torch.outer(
                m.to(raw.device), m.to(raw.device))
            covs_raw[c] = raw_new.to(dtype=covs_raw.dtype, device=covs_raw.device)
        _m2, _rad2, _tau2, rho_after = radial_stats(means[c], covs[c])
        sc_a = class_constant(means[c], covs[c])
        ratio_before.append(float(rho_before))
        ratio_after.append(float(rho_after))
        sc_before.append(float(sc_b))
        sc_after.append(float(sc_a))
        delta_abs_max = max(delta_abs_max, abs(float(used_delta)))
        applied += 1

    rec["crb_applied"] = float(applied)
    rec["crb_rho_ref"] = float(rho_ref)
    rec["crb_sc_old_median"] = float(sc_old_median)
    if applied > 0:
        rec["crb_ratio_before_mean"] = float(np.mean(ratio_before))
        rec["crb_ratio_after_mean"] = float(np.mean(ratio_after))
        rec["crb_sc_new_before_mean"] = float(np.mean(sc_before))
        rec["crb_sc_new_after_mean"] = float(np.mean(sc_after))
        rec["crb_delta_rad_abs_max"] = float(delta_abs_max)
    return rec


def telemetry_record(stats: Dict[str, float], task: int) -> Dict[str, float]:
    """Build the h6_c143_crb JSONL telemetry record (all counters numeric)."""
    rec: Dict[str, float] = {
        "event": "h6_c143_crb",
        "phase": "birth",
        "task": float(int(task)),
    }
    for k in _TELEMETRY_KEYS:
        try:
            rec[k] = float((stats or {}).get(k, 0.0))
        except Exception:
            rec[k] = 0.0
    return rec

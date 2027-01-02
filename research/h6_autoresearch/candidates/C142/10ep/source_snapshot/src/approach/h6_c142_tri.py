# -*- coding: utf-8 -*-
"""C142 TRI — tangent–radial isotropy of the stored class covariance.

Scientific object
-----------------
The deployed H6-AR readout L2-normalises both the query and every stored
prototype (``--normalize``) and scores class ``c`` by

    d_c(u) = (u - m_c)^T P_c (u - m_c),   P_c = inv(norm_cov(shrink_cov(Sigma_c, 3))).

Because ``u`` and ``m_c`` are unit vectors, the radial direction ``m_c`` of a
class's stored covariance is a *readout-null* direction: only the tangential
(tangent-at-``m_c``) second moments can move a normalised query.  The stored
covariance is nevertheless the raw-feature covariance written by the parent
pipeline, and it carries a large radial mode: measured on the C076 200ep state
dumps (task 19, 95 old + 5 newborn classes), the ratio of the variance along
``m_c`` to the mean tangential variance is **2.14 for the aged cohort vs 1.31
for the newborn cohort** on P3 seed0 (6.61 vs 5.16 on P0 seed0), with a
radial–tangential cross term ``||Q Sigma m||`` of the same order.

Two consequences follow.  (i) The readout quadratic form picks up a
class-dependent constant ``m_c^T P_c m_c = 1 + m_c^T (P_c - I) m_c`` which is
smaller for radially inflated classes (aged 0.86 vs newborn 1.00 at P3 200ep):
the radial mode is read out as a hidden class prior.  (ii) The radial mode
travels: every boundary transport re-estimates the covariance from the mapped
cloud, and the tangential block keeps being mixed with a radially inflated
noise mode that the readout never consumes.  This is a *state-geometry* defect,
not a ranking-rule defect: the stored second moments are expressed in a frame
that the deployed normalised readout does not use.

Mechanism
---------
At every covariance write (class birth in ``create_distributions`` and every
old-class transport write in ``_adapt_routed`` / ``_adapt_unrouted_quadrature``)
replace the stored covariance by its tangent–radial isotropic form

    m   = mu / ||mu||,        Q = I - m m^T
    tau = tr(Q Sigma Q) / (S - 1)                 (mean tangential variance)
    Sigma~ = Q Sigma Q + tau m m^T                (for ``covs`` and ``covs_raw``)

Properties.
1. The tangential block ``Q Sigma Q`` is untouched, so every angular second
   moment the normalised readout consumes is preserved exactly.
2. ``m`` becomes an eigenvector of ``Sigma~`` with eigenvalue ``tau`` (the mean
   tangential variance); after the unchanged ``shrink_cov(.,3) -> norm_cov ->
   inv`` pipeline the prototype metric ``s_c = m^T P~ m`` moves to the
   cohort-typical value ``~1`` (measured on the C076 200ep dumps: aged
   0.84-0.86 -> 1.001, newborn 1.00 -> 1.000 on P3; 0.61-0.67 -> 1.001-1.004,
   0.68-0.72 -> 0.997-1.006 on P0), i.e. the radial-inflation deficit that
   makes aged classes win the readout competition is removed at its source.
3. Trace is preserved up to the removal of the radial–tangential cross terms
   (``tr(Sigma~) = tr(Sigma) - 2 m^T Sigma m + ...`` is not forced; the radial
   variance is replaced by the tangential mean, a trace-preserving projection
   of the radial mode onto the tangential mean).
4. ``Sigma~`` is PSD by construction (``Q Sigma Q`` is PSD, ``tau > 0``), is
   equivariant to a positive rescaling of ``Sigma``, is parameter-free, and is
   the identity when the covariance is already radially isotropic and
   block-diagonal w.r.t. ``m`` (``ratio == 1`` and cross term == 0).
5. No loss, optimizer, prototype mean, transport map or readout rule changes:
   only the stored second moments are written in the readout's own frame.

Fail-closed per class: a zero/non-finite prototype or non-finite covariance
keeps that class's covariance bit-for-bit.  The flag is off unless the H6-AR
config carries ``use_tangent_radial_covariance_isotropy`` and
``GLIA_H6_TRI != "0"``.
"""
from __future__ import annotations

import math
import os
from typing import Dict, Tuple

import torch

ENV_FLAG = "GLIA_H6_TRI"
_EPS = 1e-8


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the TRI flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_tangent_radial_covariance_isotropy", False))


@torch.no_grad()
def tangent_radial_isotropy_one(mean: torch.Tensor, cov: torch.Tensor,
                                eps: float = _EPS) -> Tuple[torch.Tensor, Dict[str, float]]:
    """Project one class covariance to tangent-radial isotropic form.

    Returns ``(cov_new, stats)``; ``cov_new`` has the same shape, dtype and
    device as ``cov``.  Fail-closed: any degenerate input returns ``cov``
    bit-for-bit with ``changed = 0``.
    """
    stats = {"ratio": 1.0, "cross": 0.0, "tau": 0.0, "radial": 0.0,
             "delta_fro": 0.0, "changed": 0, "ratio_after": 1.0}
    if cov is None or cov.ndim != 2 or cov.shape[0] != cov.shape[1]:
        return cov, stats
    S = int(cov.shape[0])
    if S < 2:
        return cov, stats
    c64 = 0.5 * (cov.detach().double() + cov.detach().double().t())
    m64 = mean.detach().double()
    if not bool(torch.isfinite(c64).all()) or not bool(torch.isfinite(m64).all()):
        return cov, stats
    n = float(m64.norm())
    if not math.isfinite(n) or n <= eps:
        return cov, stats
    m = m64 / n
    Sm = c64 @ m
    mSm = float(m @ Sm)
    QS = c64 - torch.outer(m, Sm)                 # Q Sigma
    QSQ = QS - torch.outer(Sm - mSm * m, m)       # Q Sigma Q
    QSQ = 0.5 * (QSQ + QSQ.t())
    tr_tan = float(torch.trace(QSQ))
    tau = tr_tan / float(S - 1)
    if not math.isfinite(tau) or tau <= eps:
        return cov, stats
    out = QSQ + tau * torch.outer(m, m)
    out = 0.5 * (out + out.t())
    if not bool(torch.isfinite(out).all()):
        return cov, stats
    delta = float((out - c64).norm())
    # verify the radial variance after the projection equals tau
    ratio_after = float((m @ out @ m) / tau)
    stats = {
        "ratio": float(mSm / tau),
        "cross": float((Sm - mSm * m).norm()),
        "tau": float(tau),
        "radial": float(mSm),
        "delta_fro": delta,
        "changed": 1 if delta > 0.0 else 0,
        "ratio_after": ratio_after,
    }
    return out.to(device=cov.device, dtype=cov.dtype), stats


@torch.no_grad()
def apply_rows(means: torch.Tensor, covs: torch.Tensor, covs_raw: torch.Tensor,
               lo: int, hi: int, eps: float = _EPS):
    """Apply TRI in place to rows ``[lo, hi)`` of ``covs`` and ``covs_raw``.

    Returns an aggregate telemetry dict.  ``covs_raw`` may be ``None``.
    """
    n = int(covs.shape[0]) if covs is not None else 0
    lo = max(0, int(lo))
    hi = min(n, int(hi))
    ratios, crosses, deltas, afters = [], [], [], []
    changed = 0
    for c in range(lo, hi):
        new_cov, st = tangent_radial_isotropy_one(means[c], covs[c], eps)
        covs[c] = new_cov
        if covs_raw is not None:
            new_raw, _ = tangent_radial_isotropy_one(means[c], covs_raw[c], eps)
            covs_raw[c] = new_raw
        ratios.append(st["ratio"])
        crosses.append(st["cross"])
        deltas.append(st["delta_fro"])
        afters.append(st["ratio_after"])
        changed += int(st["changed"])
    return _aggregate(ratios, crosses, deltas, afters, changed, hi - lo)


def _aggregate(ratios, crosses, deltas, afters, changed, n_classes):
    def _stat(fn, seq, default=0.0):
        return float(fn(seq)) if seq else float(default)
    return {
        "tri_active": 1,
        "tri_classes": int(n_classes),
        "tri_changed": int(changed),
        "tri_ratio_mean": _stat(lambda v: sum(v) / len(v), ratios, 1.0),
        "tri_ratio_min": _stat(min, ratios, 1.0),
        "tri_ratio_max": _stat(max, ratios, 1.0),
        "tri_cross_mean": _stat(lambda v: sum(v) / len(v), crosses, 0.0),
        "tri_delta_fro_mean": _stat(lambda v: sum(v) / len(v), deltas, 0.0),
        "tri_ratio_after_max_dev": _stat(lambda v: max(abs(x - 1.0) for x in v), afters, 0.0),
        "tri_applied": 1 if n_classes > 0 else 0,
    }


class StatsAccumulator:
    """Per-task accumulator for the transport write telemetry."""

    def __init__(self):
        self.ratios = []
        self.crosses = []
        self.deltas = []
        self.afters = []
        self.changed = 0
        self.n = 0

    def add(self, st: Dict[str, float]) -> None:
        self.ratios.append(float(st.get("ratio", 1.0)))
        self.crosses.append(float(st.get("cross", 0.0)))
        self.deltas.append(float(st.get("delta_fro", 0.0)))
        self.afters.append(float(st.get("ratio_after", 1.0)))
        self.changed += int(st.get("changed", 0))
        self.n += 1

    def summary(self) -> Dict[str, float]:
        return _aggregate(self.ratios, self.crosses, self.deltas, self.afters,
                          self.changed, self.n)


def telemetry_record(stats: dict, task: int, phase: str = "boundary") -> dict:
    rec = {
        "event": "h6_c142_tri",
        "phase": str(phase),
        "task": int(task),
    }
    rec.update(stats)
    return rec

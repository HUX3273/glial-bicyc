# -*- coding: utf-8 -*-
"""C130 SCTW — scale-consistent boundary transport write.

Scientific object
-----------------
The deployed H6-AR readout is the official L2-normalised Mahalanobis
discriminant (``bicyc.Appr.eval`` via ``patch_eval_official``), scored on the
two query views (C074 TTFC):

    d_c(u) = 0.5 * sum_{v in {+,-}} (u_v^ - m_c^)^T P_c (u_v^ - m_c^),
    P_c    = inv(Sigma_c + 3 * mean_diag(Sigma_c) * I) ,

with ``u^ = u/||u||``, ``m^ = m/||m||``.  Because the precision is built from
the RAW covariance but applied to unit vectors, each class carries an
effective inverse temperature ``1 / (4 * mean_diag(Sigma_c))``: a class whose
stored covariance trace is large has a *smaller* precision and therefore a
*broader* basin in the argmin competition.

At every task boundary the stored old-class covariances are pushed through
the routed boundary map ``A_g`` (QMC-GC cloud transport) and re-estimated as
the sample covariance of the pushed cloud.  That pushforward is not tied to
the model's actual feature-scale change: the routed map is near-identity on
the complement of ``P_A`` (floor_A = 0.15), while the backbone's feature
second moment on the current task's images changes by an arbitrary factor
``r = E||z_new||^2 / E||z_old||^2`` during the task.  The per-hop ratio
``mean_c tr(Sigma_c^trans) / tr(Sigma_c^old)`` therefore drifts away from
``r`` and compounds over hops; the stored old cohort's precision scale ends
up mismatched to the newborn cohort's, which is measured directly in the
current feature scale.  The 200ep newborn diagonal collapse (C122/C128:
-2.0 at t5 to -19.6 at t18 on P3, with old-class retention strongly
positive) is consistent with old-class basins broadening as hops accumulate.

Mechanism
---------
At each boundary write, measure

    r   = sum_batches ||z_new||^2 / sum_batches ||z_old||^2   (same pairs as
          the adapter refit, computed with no_grad on the current-task data),
    d_c = tr(Sigma_c^trans) / tr(Sigma_c^old)  for every transported old class,
    d   = mean_c d_c ,
    x   = log(d / r) ,

and rescale the transported old cohort by one scalar

    g = exp( -sign(x) * max(|x| - delta, 0) )  clipped to [0.5, 2.0],
    Sigma_c <- g * Sigma_c^trans ,  Sigma_c^raw <- g * Sigma_c^raw,trans ,

so that the cohort's transported covariance trace follows the measured
feature-scale change (up to the dead-zone delta = 0.05).  Properties:

  1. ``|x| <= delta  =>  g = 1`` exactly: the write is bit-identical to the
     parent whenever the transport is already scale-consistent (short-budget
     and healthy regimes).
  2. One scalar per boundary for the whole old cohort: class shapes, class
     mean positions, relative traces across classes, and the newborn cohort
     are untouched; only the cohort's common precision scale is corrected.
  3. No task index, class count, protocol literal or fitted constant enters
     beyond the dead-zone and the safety clip; ``r`` is measured from the
     model's own features on the current task's data.
  4. No training-path change: the mechanism acts only on the stored state
     written at the boundary (and therefore on ``covs_inverted`` and on the
     LEBT within-class statistics derived from ``covs_raw``).

The module exposes ``flag_enabled`` so the mechanism switches on only through
the H6-AR ``H6InvariantConfig`` flag (disable in tests with ``GLIA_H6_SCTW=0``).
"""
from __future__ import annotations

import math
import os
from typing import Dict, Tuple

ENV_FLAG = "GLIA_H6_SCTW"
DELTA = 0.05
G_MIN = 0.5
G_MAX = 2.0
_EPS = 1e-8


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the SCTW flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_transport_scale_consistency", False))


def _init_state(owner) -> None:
    if not hasattr(owner, "_sctw_new_sum"):
        owner._sctw_new_sum = 0.0
        owner._sctw_old_sum = 0.0
        owner._sctw_pairs = 0
        owner._sctw_tr_new_sum = 0.0
        owner._sctw_tr_old_sum = 0.0
        owner._sctw_classes = 0
        owner._sctw_last = {}


def reset_task(owner) -> None:
    """Reset the per-boundary pair accumulators (called at task start)."""
    owner._sctw_new_sum = 0.0
    owner._sctw_old_sum = 0.0
    owner._sctw_pairs = 0
    owner._sctw_tr_new_sum = 0.0
    owner._sctw_tr_old_sum = 0.0
    owner._sctw_classes = 0
    owner._sctw_last = {}


def accumulate_pairs(owner, z_new, z_old) -> None:
    """Accumulate the feature second moments of the refit pairs (no_grad)."""
    _init_state(owner)
    try:
        with __import__("torch").no_grad():
            n_new = float(z_new.detach().float().pow(2).sum())
            n_old = float(z_old.detach().float().pow(2).sum())
            n = int(z_new.shape[0])
        if math.isfinite(n_new) and math.isfinite(n_old) and n > 0:
            owner._sctw_new_sum += n_new
            owner._sctw_old_sum += n_old
            owner._sctw_pairs += n
    except Exception:
        pass


def accumulate_class(owner, tr_new: float, tr_old: float) -> None:
    """Accumulate the per-class trace ratio of the transported covariances."""
    _init_state(owner)
    try:
        tn = float(tr_new)
        to = float(tr_old)
        if math.isfinite(tn) and math.isfinite(to) and to > _EPS and tn > 0.0:
            owner._sctw_tr_new_sum += tn
            owner._sctw_tr_old_sum += to
            owner._sctw_classes += 1
    except Exception:
        pass


def feature_scale_ratio(owner) -> float:
    _init_state(owner)
    if owner._sctw_pairs <= 0 or owner._sctw_old_sum <= _EPS:
        return 0.0
    return float(owner._sctw_new_sum) / float(owner._sctw_old_sum)


def cohort_dilation(owner) -> float:
    _init_state(owner)
    if owner._sctw_classes <= 0 or owner._sctw_tr_old_sum <= _EPS:
        return 0.0
    return float(owner._sctw_tr_new_sum) / float(owner._sctw_tr_old_sum)


def gauge_of(dilation: float, r: float) -> Tuple[float, float]:
    """Return ``(g, x)`` with ``x = log(dilation / r)`` and the dead-zone gauge."""
    if not (dilation > 0.0 and r > 0.0) or not (math.isfinite(dilation) and math.isfinite(r)):
        return 1.0, 0.0
    x = math.log(float(dilation) / float(r))
    if not math.isfinite(x):
        return 1.0, 0.0
    ax = abs(x)
    if ax <= DELTA:
        return 1.0, float(x)
    g = math.exp(-math.copysign(ax - DELTA, x))
    g = float(min(G_MAX, max(G_MIN, g)))
    return g, float(x)


def compute_gauge(owner) -> Dict[str, float]:
    """Compute and record the boundary gauge from the accumulated statistics."""
    _init_state(owner)
    r = feature_scale_ratio(owner)
    d = cohort_dilation(owner)
    g, x = gauge_of(d, r)
    rec = {
        "sctw_active": 1,
        "sctw_classes": float(owner._sctw_classes),
        "sctw_pairs": float(owner._sctw_pairs),
        "sctw_r": float(r),
        "sctw_dilation": float(d),
        "sctw_log_dev": float(x),
        "sctw_gain": float(g),
        "sctw_applied": 1.0 if abs(g - 1.0) > 1e-12 else 0.0,
    }
    owner._sctw_last = dict(rec)
    return rec


def telemetry_record(owner, task: int) -> Dict[str, float]:
    rec = {
        "event": "h6_c130_sctw",
        "phase": "boundary",
        "task": int(task),
    }
    last = getattr(owner, "_sctw_last", None) or {}
    for k, v in last.items():
        rec[k] = v
    rec.setdefault("sctw_active", 1)
    return rec

# -*- coding: utf-8 -*-
"""C128 SRDH — scale-referenced distillation homeostasis.

Scientific object
-----------------
H6-AR's distillation anchor is a **raw-coordinate** squared-distance objective
(``L_new2old = mean ||D_g(z_new) - z_old||^2`` and its A/cycle partners).  Its
value is homogeneous of degree 2 in the feature scale and its gradient with
respect to the features is homogeneous of degree 1, while the CE channel is a
softmax objective whose feature gradient is set by the classifier head.  At
long budgets the feature second moment drifts upward with the number of
boundaries (C074 200ep telemetry: APG K_trace 1.1e5 -> 4.45e6 and q_mean
1.3 -> 10.0 on P3; 1.5e5 -> 2.5e5 and 1.7 -> 2.4 on P0), and the measured
distillation/classification feature-gradient ratio drifts with it
(P3 t6..t19: 0.38 -> 1.14; P0 t6..t9: 0.43 -> 0.87).  The anchor therefore
overtakes the plastic channel exactly on the late tasks, pinning the newborn
task's features to the old coordinate geometry - the mechanism behind the
hop-growing newborn diagonal collapse (C122 200ep P3 s0: -2.0 at t5 to -19.6
at t18, one-hop recovery, row mean conserved).

Mechanism
---------
Make the anchor force scale-equivariant with respect to the feature scale
drift **relative to the first learned task**:

    E_t   = EMA (decay 0.9) of the batch mean squared feature norm,
    E_ref = E_t captured at the first end-of-task boundary (reference),
    s_t   = clip( sqrt(E_ref / E_t), 0.1, 1.0 ),

and multiply only the scale-covariant squared-distance terms (the anchor and
cycle MSE terms) by ``s_t``; the angular pair/SCC terms, the CE base loss,
every state write and every readout stay untouched.  ``s_t = 1`` whenever the
feature scale has not grown above the first-task reference (the healthy
short-budget regime), so the map is an exact no-op there; as the scale drifts
up by rho = sqrt(E_t / E_ref), the anchor gradient is divided by rho and the
distillation/classification force ratio returns to its first-task operating
point.  No task index, class count, protocol literal or fitted constant
enters the dose beyond the safety clip bounds.

The module exposes ``flag_enabled`` so the mechanism switches on only through
the H6-AR ``H6InvariantConfig`` flag (disable in tests with ``GLIA_H6_SRDH=0``).
"""
from __future__ import annotations

import math
import os
from typing import Dict

import torch

ENV_FLAG = "GLIA_H6_SRDH"
EMA_DECAY = 0.9
DOSE_MIN = 0.1
DOSE_MAX = 1.0
_EPS = 1e-8


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the SRDH flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_scale_referenced_kd", False))


def feature_scale(features: torch.Tensor) -> float:
    """Batch mean squared feature norm (detached scalar, clamped positive)."""
    with torch.no_grad():
        return float(features.detach().float().pow(2).mean().clamp_min(_EPS))


def _init_state(owner) -> None:
    if not hasattr(owner, "_srdh_ema"):
        owner._srdh_ema = None
    if not hasattr(owner, "_srdh_ref"):
        owner._srdh_ref = None
    if not hasattr(owner, "_srdh_calls"):
        owner._srdh_calls = 0
        owner._srdh_s_sum = 0.0
        owner._srdh_s_min = 1.0
        owner._srdh_s_max = 1.0
        owner._srdh_damped = 0
        owner._srdh_e_sum = 0.0
        owner._srdh_reported = None


def update_ema(owner, features: torch.Tensor) -> float:
    """Update the running feature-scale EMA and return the current dose."""
    _init_state(owner)
    e = feature_scale(features)
    ema = owner._srdh_ema
    owner._srdh_ema = e if ema is None else (EMA_DECAY * float(ema) + (1.0 - EMA_DECAY) * e)
    return dose_of(owner)


def dose_of(owner) -> float:
    """Scale-equivariant dose s = clip(sqrt(E_ref / E_ema), DOSE_MIN, DOSE_MAX)."""
    _init_state(owner)
    ref = owner._srdh_ref
    ema = owner._srdh_ema
    if ref is None or ema is None or float(ref) <= 0.0 or float(ema) <= 0.0:
        return 1.0
    r = math.sqrt(float(ref) / float(ema))
    if not math.isfinite(r):
        return 1.0
    return float(min(DOSE_MAX, max(DOSE_MIN, r)))


def record_dose(owner, s: float) -> None:
    """Accumulate per-batch dose statistics for the task telemetry."""
    _init_state(owner)
    owner._srdh_calls += 1
    owner._srdh_s_sum += float(s)
    owner._srdh_s_min = min(float(owner._srdh_s_min), float(s))
    owner._srdh_s_max = max(float(owner._srdh_s_max), float(s))
    owner._srdh_e_sum += float(owner._srdh_ema) if owner._srdh_ema is not None else 0.0
    if float(s) < 1.0 - 1e-12:
        owner._srdh_damped += 1


def apply_dose(owner, features: torch.Tensor) -> float:
    """Update the scale EMA, compute the dose and record it; returns s."""
    s = update_ema(owner, features)
    record_dose(owner, s)
    return s


def capture_reference(owner) -> bool:
    """Freeze E_ref at the first end-of-task boundary (first task only).

    Called from ``create_distributions`` (end of every task).  The first call
    stores the current EMA as the reference; later calls are no-ops, so the
    reference is the feature scale of the first *learned* task and carries no
    task index.
    """
    _init_state(owner)
    if owner._srdh_ref is None and owner._srdh_ema is not None and float(owner._srdh_ema) > 0.0:
        owner._srdh_ref = float(owner._srdh_ema)
        return True
    return False


def telemetry_delta(owner) -> Dict[str, float]:
    """Task-level summary of the dose since the last emission (resets cursor)."""
    _init_state(owner)
    calls = int(owner._srdh_calls)
    s_sum = float(owner._srdh_s_sum)
    s_min = float(owner._srdh_s_min)
    s_max = float(owner._srdh_s_max)
    damped = int(owner._srdh_damped)
    e_sum = float(owner._srdh_e_sum)
    prev = owner._srdh_reported or {}
    p_calls = int(prev.get("calls", 0))
    p_ssum = float(prev.get("s_sum", 0.0))
    p_damped = int(prev.get("damped", 0))
    p_esum = float(prev.get("e_sum", 0.0))
    dcalls = max(0, calls - p_calls)
    dssum = max(0.0, s_sum - p_ssum)
    ddamp = max(0, damped - p_damped)
    desum = max(0.0, e_sum - p_esum)
    owner._srdh_reported = {"calls": calls, "s_sum": s_sum, "damped": damped, "e_sum": e_sum}
    out = {
        "srdh_calls_delta": float(dcalls),
        "srdh_s_mean_delta": (dssum / dcalls) if dcalls > 0 else 0.0,
        "srdh_s_min_delta": s_min,
        "srdh_s_max_delta": s_max,
        "srdh_damped_frac_delta": (ddamp / dcalls) if dcalls > 0 else 0.0,
        "srdh_ema_mean_delta": (desum / dcalls) if dcalls > 0 else 0.0,
    }
    # reset per-task extremes so the next task reports its own range
    owner._srdh_s_min = 1.0
    owner._srdh_s_max = 1.0
    return out


def telemetry_record(owner, task: int) -> Dict[str, float]:
    rec = {
        "event": "h6_c128_srdh",
        "phase": "task_end",
        "task": int(task),
        "srdh_active": 1,
        "srdh_ref": float(owner._srdh_ref) if getattr(owner, "_srdh_ref", None) is not None else 0.0,
    }
    rec.update(telemetry_delta(owner))
    return rec

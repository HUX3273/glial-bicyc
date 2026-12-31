# -*- coding: utf-8 -*-
r"""C136 ARPR-A - anchor-redundant protection release on the acquisition channel.

Scientific object
-----------------
On H6-AR's LEBT-active tasks the backbone feature tensor receives two
gradient channels:

  acquisition  g_ce  = grad_z [ CE + alpha * loss_ac ]   (APG-routed)
  stability    g_kd  = grad_z [ lambda_bi * L_new2old ]   (NOT APG-routed)

The APG plastic-channel operator (``bicyc_lebt_apg.Appr._current_operator``)
routes the acquisition gradient as

    P_eff = 0.975 I + 0.025 P_APG - 0.375 Q_eff Q_eff^T,

where ``Q_eff`` are the top-16 stored old-class between-class directions
weighted by the relative support confidence.  The old-class projection term
removes up to 32% of the CE+AC feature gradient along the old-class
discriminative subspace at every task from the APG onset, on top of the anchor
which already pulls the backbone toward the old frame.  On the C131-lineage
200ep P3 telemetry the measured KD/CE feature-gradient ratio climbs from 0.38
(task 6) to 1.14 (task 19) and the routed CE gradient is shrunk to 0.84 of its
pre-routing norm; the anchor already supplies the dominant stabilizing force
along the old subspace at late hops, so the extra suppression is redundant
double protection that biases the new-task equilibrium away from the most
informative directions (late-hop newborn diagonal deltas -16..-23pp remain
after C131 opened the anchor gate P_D itself).

Mechanism
---------
Scale the net old-class projection coefficient by a state-derived release
factor

    r        = EMA( ||g_kd|| / ||g_ce|| )      (measured per batch at the
                                                 feature tensor by the existing
                                                 APG gradient probes)
    rho(r)   = 1 / (1 + (r / r0)^2),   r0 = 1
    g(D)     = min(1, (D / D_RAMP)^2), D_RAMP = 20   (mastery-integrated CE epochs)
    s        = clamp(1 - g(D) * (1 - rho(r)), 0.25, 1.0)

    P_old    = I - (apg_old_proj * exposure_gain * s) * Q_eff Q_eff^T

so the net coefficient on ``Q_eff Q_eff^T`` is 0.375 * s: full protection
while the acquisition channel still dominates (r small) and released toward
0.25x as the anchor dominates (r >= 1).  The activity preconditioner
(0.9 I + 0.1 P_APG), the APG free-gain support prior, the anchor gate P_D, the
loss, the state writes, the transport and the readout are untouched.

Relation to C134 (the failed sibling)
-------------------------------------
C134 (ARPR, sha 43683b4154e3) used the same release with a dead zone
``g = clamp((D - 10)/20, 0, 1)^2``: on a 10-epoch task g is exactly zero, so
s == 1 on every batch and the compliance guard rejected it as an empty op
("effect counter arpr_r_ema_delta=0.977 < 1 (mechanism is an empty op)";
release_frac / proj_trace counters were 0).  C136 removes the dead zone (the
only change to the mechanism): g(D) = min(1, (D/20)^2) is strictly positive as
soon as D > 0, is ~0.1-0.2 on a 10-epoch task and reaches 1.0 by D = 20.  The
mechanism is therefore actually exercised by the 10ep screen while staying
mild there, and the C134 scientific hypothesis / falsifier are preserved.

Properties
----------
1. Mild and bounded: s in [0.25, 1.0]; s = 1 before any force ratio is
   measured, at task start and whenever the anchor is weak (r -> 0).
2. State-derived: r is measured from the current batch's own gradient probes
   (previous batch feeds the next operator), D from the task's own CE
   trajectory; no task id, task count, protocol literal or future information.
3. Fail-closed: missing or non-finite state returns s = 1 (parent operator).
4. Exact parent operator when s = 1 (bit-identical P_eff).

The module exposes ``flag_enabled`` so the mechanism switches on only through
the H6-AR ``H6InvariantConfig`` flag (disable in tests with GLIA_H6_C136_ARPR=0).
"""
from __future__ import annotations

import math
import os
from typing import Dict

ENV_FLAG = "GLIA_H6_C136_ARPR"
EMA_CE = 0.95
EMA_R = 0.05
R0 = 1.0
S_MIN = 0.25
D_RAMP = 20.0
_EPS = 1e-12


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the ARPR flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_anchor_redundant_protection_release", False))


def _init_state(owner) -> None:
    if not hasattr(owner, "_arpr_B"):
        owner._arpr_B = 1
    if not hasattr(owner, "_arpr_ema"):
        owner._arpr_ema = None
        owner._arpr_ref_sum = 0.0
        owner._arpr_ref_n = 0
        owner._arpr_ref = None
        owner._arpr_D = 0.0
        owner._arpr_batches = 0
        owner._arpr_r_ema = None
        owner._arpr_r_n = 0
        owner._arpr_s_sum = 0.0
        owner._arpr_s_min = 1.0
        owner._arpr_s_max = 1.0
        owner._arpr_release_n = 0
        owner._arpr_proj_delta_sum = 0.0
        owner._arpr_s_last = 1.0
        owner._arpr_reported = {}


def reset_task(owner, batches_per_epoch: int) -> None:
    """Reset per-task mastery / force-ratio state and telemetry accumulators."""
    _init_state(owner)
    owner._arpr_B = max(1, int(batches_per_epoch or 1))
    owner._arpr_ema = None
    owner._arpr_ref_sum = 0.0
    owner._arpr_ref_n = 0
    owner._arpr_ref = None
    owner._arpr_D = 0.0
    owner._arpr_batches = 0
    owner._arpr_r_ema = None
    owner._arpr_r_n = 0
    owner._arpr_s_sum = 0.0
    owner._arpr_s_min = 1.0
    owner._arpr_s_max = 1.0
    owner._arpr_release_n = 0
    owner._arpr_proj_delta_sum = 0.0
    owner._arpr_s_last = 1.0
    owner._arpr_reported = {}


def mastery_gate(D: float) -> float:
    """Quadratic mastery ramp g(D) = min(1, (D/D_RAMP)^2); no dead zone."""
    try:
        D = float(D)
    except Exception:
        return 0.0
    if not math.isfinite(D) or D <= 0.0:
        return 0.0
    u = D / D_RAMP
    if u >= 1.0:
        return 1.0
    return float(u * u)


def force_release(r_ema) -> float:
    """rho(r) = 1 / (1 + (r / r0)^2) in (0, 1]; 1 when unmeasured."""
    if r_ema is None:
        return 1.0
    try:
        r = float(r_ema)
    except Exception:
        return 1.0
    if not math.isfinite(r) or r <= 0.0:
        return 1.0
    return float(1.0 / (1.0 + (r / R0) ** 2))


def release_factor(owner) -> float:
    """State-derived release factor s in [S_MIN, 1]; 1 when inert/unmeasured."""
    try:
        if not hasattr(owner, "_arpr_D"):
            return 1.0
        g = mastery_gate(float(getattr(owner, "_arpr_D", 0.0)))
        if g <= 0.0:
            return 1.0
        rho = force_release(getattr(owner, "_arpr_r_ema", None))
        s = 1.0 - g * (1.0 - rho)
        if not math.isfinite(s):
            return 1.0
        return float(min(1.0, max(S_MIN, s)))
    except Exception:
        return 1.0


def _pold_weight_sum(owner) -> float:
    try:
        w = getattr(owner, "_h6_apg_pold_weights", None)
        if w is None:
            return 0.0
        return float(sum(float(x) for x in w))
    except Exception:
        return 0.0


def observe_batch(owner, base_loss, probe_cls, probe_kd) -> float:
    """Per-batch mastery + force-ratio update and telemetry accumulation.

    ``probe_cls["before"]`` / ``probe_kd["before"]`` are the feature-gradient
    norms recorded by the APG routing probes during backward of this batch.
    Returns the current release factor s.
    """
    _init_state(owner)
    # ---- mastery-integrated CE time D (same observable as C131/C129) ----
    try:
        l = float(base_loss.detach()) if hasattr(base_loss, "detach") else float(base_loss)
    except Exception:
        l = 0.0
    if not math.isfinite(l) or l < 0.0:
        l = 0.0
    ema = owner._arpr_ema
    owner._arpr_ema = l if ema is None else (EMA_CE * float(ema) + (1.0 - EMA_CE) * l)
    B = max(1, int(owner._arpr_B))
    owner._arpr_batches += 1
    if owner._arpr_ref is None:
        owner._arpr_ref_sum += l
        owner._arpr_ref_n += 1
        if owner._arpr_ref_n >= B:
            owner._arpr_ref = max(float(owner._arpr_ref_sum) / float(owner._arpr_ref_n), _EPS)
    else:
        ref = float(owner._arpr_ref)
        mu = 1.0 - float(owner._arpr_ema) / max(ref, _EPS)
        mu = min(1.0, max(0.0, mu))
        owner._arpr_D += mu / float(B)
    # ---- measured anchor-to-acquisition force ratio r = ||g_kd|| / ||g_ce|| ----
    try:
        gc = float((probe_cls or {}).get("before", 0.0))
        gk = float((probe_kd or {}).get("before", 0.0))
        if (math.isfinite(gc) and math.isfinite(gk) and gc > _EPS and gk > _EPS):
            r = gk / gc
            if math.isfinite(r) and r > 0.0:
                prev = owner._arpr_r_ema
                owner._arpr_r_ema = r if prev is None else (
                    (1.0 - EMA_R) * float(prev) + EMA_R * r)
                owner._arpr_r_n += 1
    except Exception:
        pass
    # ---- release factor for the next batch + telemetry ----
    s = release_factor(owner)
    owner._arpr_s_last = float(s)
    owner._arpr_s_sum += float(s)
    owner._arpr_s_min = min(float(owner._arpr_s_min), float(s))
    owner._arpr_s_max = max(float(owner._arpr_s_max), float(s))
    if s < 1.0 - 1e-9:
        owner._arpr_release_n += 1
    wsum = _pold_weight_sum(owner)
    owner._arpr_proj_delta_sum += float(0.375 * (1.0 - s) * wsum)
    return float(s)


def telemetry_record(owner, task: int) -> Dict[str, float]:
    """Task-level delta summary of the ARPR release since the previous emission."""
    _init_state(owner)
    prev = getattr(owner, "_arpr_reported", {}) or {}
    cur_b = int(getattr(owner, "_arpr_batches", 0))
    cur_rn = int(getattr(owner, "_arpr_r_n", 0))
    cur_s = float(getattr(owner, "_arpr_s_sum", 0.0))
    cur_rel = int(getattr(owner, "_arpr_release_n", 0))
    cur_pd = float(getattr(owner, "_arpr_proj_delta_sum", 0.0))
    pb = int(prev.get("batches", 0))
    prn = int(prev.get("r_n", 0))
    ps = float(prev.get("s_sum", 0.0))
    prel = int(prev.get("release_n", 0))
    ppd = float(prev.get("proj_delta_sum", 0.0))
    db = max(0, cur_b - pb)
    drn = max(0, cur_rn - prn)
    ds = max(0.0, cur_s - ps)
    drel = max(0, cur_rel - prel)
    dpd = max(0.0, cur_pd - ppd)
    owner._arpr_reported = {
        "batches": cur_b, "r_n": cur_rn, "s_sum": cur_s,
        "release_n": cur_rel, "proj_delta_sum": cur_pd,
    }
    r_ema = getattr(owner, "_arpr_r_ema", None)
    D = float(getattr(owner, "_arpr_D", 0.0))
    return {
        "event": "h6_c136_arpr",
        "phase": "task_end",
        "task": int(task),
        "arpr_active": 1.0 if db > 0 else 0.0,
        "arpr_batches_delta": float(db),
        "arpr_r_n_delta": float(drn),
        "arpr_r_ema_delta": float(r_ema) if r_ema is not None else 0.0,
        "arpr_s_mean_delta": (ds / db) if db > 0 else 0.0,
        "arpr_s_last_delta": float(getattr(owner, "_arpr_s_last", 1.0)),
        "arpr_s_min_delta": float(getattr(owner, "_arpr_s_min", 1.0)),
        "arpr_release_frac_delta": (float(drel) / float(db)) if db > 0 else 0.0,
        "arpr_proj_trace_delta_mean_delta": (dpd / db) if db > 0 else 0.0,
        "arpr_mastery_epochs_delta": D,
        "arpr_gate_g_delta": mastery_gate(D),
    }

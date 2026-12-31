# -*- coding: utf-8 -*-
"""C129 MGBR — mastery-gated release of the routed anchor's raw-coordinate bypass.

Scientific object
-----------------
On the LEBT-active tasks the backbone-reaching distillation anchor is

    L_new2old = mean_i || D_g(z_new_i) - z_old_i ||^2 ,
    D_g(x)    = x + (D(x) - x) P_D ,

with ``P_D = U_old diag(M_D) U_old^T`` the old-space discriminative router
(``M_D`` in [floor_D, 1], floor_D = 0.15).  Its input Jacobian is

    dD_g/dx = (I - P_D) + J_D P_D ,

so on the complement of the 8-12 dimensional old-class discriminative subspace
(where ``M_D ~ 0.15``) the map is dominated by the *identity bypass*
``(I - P_D)``: the anchor directly pins ``z_new`` to the previous model's
feature coordinates ``z_old`` there, with stiffness ~(1 - M_D) * lambda_bi
(~2.5 at lambda_bi = 2.95).  On the pre-LEBT tasks (t < 5) the official
distiller is a free MLP without this bypass, and the 200ep evidence shows the
newborn diagonal delta is positive there and turns negative exactly at the
LEBT onset (C122/C128 200ep P0 s0: t0..t4 = +0.1/+2.5/+1.1/+1.9/+2.3, then
t5..t9 = -0.4/-3.6/-3.3/-4.5/-3.3).

Budget dependence: the task-local CE head is a ``local_C``-way linear
classifier (5 or 10 classes) on a frozen-architecture feature extractor, so
the CE training loss saturates within the first epochs of a task.  After
saturation the CE feature gradient decays while the raw-coordinate anchor
gradient does not; the longer the task budget, the longer the backbone spends
in the anchor-dominated regime, and the more the newborn task's features are
pulled back into the old coordinate frame.  At 10ep/30ep the task ends near
the saturation point, at 200ep it continues for ~170 epochs.  The damage grows
with the hop count because the old frame's discriminative subspace is crowded
by more stored classes.

Mechanism
---------
Release *only the identity-bypass Jacobian* of ``D_g`` progressively as a
function of the task's own *mastery-integrated* training time:

    l_ref  = mean CE loss of the task's first epoch (frozen after B batches),
    l_ema  = EMA(decay 0.95) of the batch CE loss,
    mu_b   = clamp(1 - l_ema / l_ref, 0, 1)            (task mastery in [0,1]),
    D      = sum_b mu_b / B                            (mastery-integrated epochs),
    m      = clamp(1 / (1 + (max(0, D - D_start)/D_scale)^2), m_min, 1),

and replace ``D_g`` by the straight-through gated map

    D_g^m(x) = D_g(x) + (m - 1) * (x - detach(x)) @ (I - P_D) ,

whose forward value is identical to ``D_g(x)`` (``x - detach(x) == 0``) and
whose input Jacobian is ``m (I - P_D) + J_D P_D``.  Parameter gradients of
the distiller MLP are untouched, ``P_D`` and the discriminative-subspace
anchor are untouched, and every other loss term (CE, loss_ac, angular SCC,
cycles, boundary transport, readout) is unchanged.

Properties:
  1. m == 1 (exact parent arithmetic, no extra op) while D <= D_start: the
     release is a dead-zone no-op in the healthy short-budget regime where the
     bypass pin is load-bearing (C045/C083 removed it at all times and failed
     the 10ep screen).
  2. m -> m_min only after a long post-mastery horizon: the dose is a pure
     function of the task's own observed CE mastery, never of a task id,
     class count, protocol literal or future information.
  3. No new parameters; no state is written to the stored Gaussians; the
     forward pass of the network and of the readout are bit-identical to the
     parent for every m.

The module exposes ``flag_enabled`` so the mechanism switches on only through
the H6-AR ``H6InvariantConfig`` flag (disable in tests with ``GLIA_H6_MGBR=0``).
"""
from __future__ import annotations

import math
import os
from typing import Dict

import torch

ENV_FLAG = "GLIA_H6_MGBR"
EMA_DECAY = 0.95
D_START = 8.0
D_SCALE = 20.0
M_MIN = 0.2
_EPS = 1e-8


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the MGBR flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_mastery_gated_bypass_release", False))


def _init_state(owner) -> None:
    if not hasattr(owner, "_mgbr_B"):
        owner._mgbr_B = 1
    if not hasattr(owner, "_mgbr_ema"):
        owner._mgbr_ema = None
    if not hasattr(owner, "_mgbr_ref_sum"):
        owner._mgbr_ref_sum = 0.0
        owner._mgbr_ref_n = 0
        owner._mgbr_ref = None
        owner._mgbr_D = 0.0
        owner._mgbr_batches = 0
        owner._mgbr_dose_sum = 0.0
        owner._mgbr_dose_min = 1.0
        owner._mgbr_dose_last = 1.0
        owner._mgbr_release_n = 0
        owner._mgbr_bypass_dim = 0.0
        owner._mgbr_reported = {}


def reset_task(owner, batches_per_epoch: int) -> None:
    """Reset the per-task mastery state (called at task start)."""
    owner._mgbr_B = max(1, int(batches_per_epoch or 1))
    owner._mgbr_ema = None
    owner._mgbr_ref_sum = 0.0
    owner._mgbr_ref_n = 0
    owner._mgbr_ref = None
    owner._mgbr_D = 0.0
    owner._mgbr_batches = 0
    owner._mgbr_dose_sum = 0.0
    owner._mgbr_dose_min = 1.0
    owner._mgbr_dose_last = 1.0
    owner._mgbr_release_n = 0
    owner._mgbr_bypass_dim = 0.0
    owner._mgbr_reported = {}


def dose_from_mastery(D: float) -> float:
    """Quadratic dead-zone release dose m(D) in [M_MIN, 1]."""
    excess = max(0.0, float(D) - D_START)
    if excess <= 0.0:
        return 1.0
    m = 1.0 / (1.0 + (excess / D_SCALE) ** 2)
    return float(min(1.0, max(M_MIN, m)))


def update(owner, base_loss, bypass_dim: float = 0.0) -> float:
    """Per-batch mastery update; returns the current release dose m."""
    _init_state(owner)
    try:
        l = float(base_loss.detach()) if hasattr(base_loss, "detach") else float(base_loss)
    except Exception:
        l = 0.0
    if not math.isfinite(l) or l < 0.0:
        l = 0.0
    ema = owner._mgbr_ema
    owner._mgbr_ema = l if ema is None else (EMA_DECAY * float(ema) + (1.0 - EMA_DECAY) * l)
    B = max(1, int(owner._mgbr_B))
    owner._mgbr_batches += 1
    if owner._mgbr_ref is None:
        # Reference = mean CE of the task's first epoch (B batches).
        owner._mgbr_ref_sum += l
        owner._mgbr_ref_n += 1
        if owner._mgbr_ref_n >= B:
            owner._mgbr_ref = max(float(owner._mgbr_ref_sum) / float(owner._mgbr_ref_n), _EPS)
        m = 1.0
    else:
        ref = float(owner._mgbr_ref)
        mu = 1.0 - float(owner._mgbr_ema) / max(ref, _EPS)
        mu = min(1.0, max(0.0, mu))
        owner._mgbr_D += mu / float(B)
        m = dose_from_mastery(owner._mgbr_D)
    owner._mgbr_dose_sum += float(m)
    owner._mgbr_dose_min = min(float(owner._mgbr_dose_min), float(m))
    owner._mgbr_dose_last = float(m)
    if float(m) < 1.0 - 1e-9:
        owner._mgbr_release_n += 1
    if bypass_dim:
        owner._mgbr_bypass_dim = float(bypass_dim)
    return float(m)


class GatedBypassMap(torch.nn.Module):
    """Straight-through gate on the identity bypass of a routed map.

    ``base`` is the parent routed transport ``y = x + (net(x) - x) P`` (or a
    plain MLP when ``P`` is None, in which case the gate is the identity).
    With ``m == 1`` the forward call is exactly ``base(x)``.  For ``m < 1``
    the forward value is unchanged (``x - x.detach() == 0``) and the input
    Jacobian becomes ``m (I - P) + J_net P`` instead of ``(I - P) + J_net P``.
    """

    def __init__(self, base: torch.nn.Module, P, m: float):
        super().__init__()
        self.base = base
        self.m = float(m)
        if P is not None:
            Pf = P.detach().float()
            self.register_buffer("P", Pf, persistent=False)
            eye = torch.eye(Pf.shape[0], dtype=Pf.dtype, device=Pf.device)
            self.register_buffer("ImP", eye - Pf, persistent=False)
        else:
            self.register_buffer("P", torch.zeros(0), persistent=False)
            self.register_buffer("ImP", torch.zeros(0), persistent=False)

    def forward(self, x):
        y = self.base(x)
        if self.m >= 1.0 - 1e-12 or self.ImP.numel() == 0:
            return y
        d = x - x.detach()
        if d.dtype != self.ImP.dtype:
            d = d.to(self.ImP.dtype)
        return y + (self.m - 1.0) * (d @ self.ImP).to(y.dtype)


def bypass_dimension(P) -> float:
    """Number of effective identity-bypass dimensions: tr(I - P) = S - tr(P)."""
    if P is None:
        return 0.0
    try:
        return float(P.shape[0]) - float(torch.diagonal(P.detach().float()).sum())
    except Exception:
        return 0.0


def gate_map(base_map: torch.nn.Module, P, m: float):
    """Return the gated map (the parent object itself when m == 1)."""
    if float(m) >= 1.0 - 1e-12 or P is None:
        return base_map
    return GatedBypassMap(base_map, P, float(m))


def telemetry_delta(owner) -> Dict[str, float]:
    """Task-level summary of the release since the previous emission."""
    _init_state(owner)
    calls = int(owner._mgbr_batches)
    dsum = float(owner._mgbr_dose_sum)
    rel = int(owner._mgbr_release_n)
    prev = owner._mgbr_reported or {}
    p_calls = int(prev.get("calls", 0))
    p_dsum = float(prev.get("dose_sum", 0.0))
    p_rel = int(prev.get("release_n", 0))
    dcalls = max(0, calls - p_calls)
    ddsum = max(0.0, dsum - p_dsum)
    drel = max(0, rel - p_rel)
    owner._mgbr_reported = {"calls": calls, "dose_sum": dsum, "release_n": rel}
    out = {
        "mgbr_batches_delta": float(dcalls),
        "mgbr_dose_mean_delta": (ddsum / dcalls) if dcalls > 0 else 1.0,
        "mgbr_dose_min_delta": float(owner._mgbr_dose_min),
        "mgbr_dose_last_delta": float(owner._mgbr_dose_last),
        "mgbr_release_frac_delta": (drel / dcalls) if dcalls > 0 else 0.0,
        "mgbr_mastery_epochs_delta": float(owner._mgbr_D),
        "mgbr_ref_delta": float(owner._mgbr_ref) if owner._mgbr_ref is not None else 0.0,
    }
    owner._mgbr_dose_min = 1.0
    return out


def telemetry_record(owner, task: int) -> Dict[str, float]:
    rec = {
        "event": "h6_c129_mgbr",
        "phase": "task_end",
        "task": int(task),
        "mgbr_active": 1,
        "mgbr_batches": int(getattr(owner, "_mgbr_batches", 0)),
        "mgbr_mastery_epochs": float(getattr(owner, "_mgbr_D", 0.0)),
        "mgbr_bypass_dim": float(getattr(owner, "_mgbr_bypass_dim", 0.0)),
    }
    rec.update(telemetry_delta(owner))
    return rec

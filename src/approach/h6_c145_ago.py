# -*- coding: utf-8 -*-
"""C145 AGO — mastery-gated opening of the boundary adapter gate P_A.

Scientific object
-----------------
The LEBT A-router gates the boundary transport map (old -> new) with the PSD
mask

    A_g(x) = x + (A(x) - x) P_A ,   P_A = U_new diag(M_A) U_new^T ,
    M_A    = floor_A + (1 - floor_A) * ca_new ,   floor_A = 0.15 ,

where ``ca_new`` is the consolidation profile of the stored old-memory energy
in the current task's new-space basis ``U_new``.  The C131 evolve round showed
that opening the *distiller* gate ``P_D`` after CE mastery (MGO) lifts the
200ep terminal coverage from [6,6]/[8,11] to [8,7]/[13,11] by removing the
coordinate pin the routed D_g imposed on the backbone anchor gradient.  With
the backbone freed, the per-boundary frame drift it produces must be absorbed
by the boundary transport map A_g.  The A-gate, however, is still closed:
at late hops the old-memory energy profile flattens (the stored covariance
correlation condition number is 2.5-2.9 and the LEBT diag reports
``M_A_mean ~ 0.60`` at P3 t19), so ``P_A ~ 0.60 I`` damps the adapter residual
*uniformly* by ~40% exactly when the transport has to track the largest
frame motion.  A damped residual cannot represent the pair map; the deployed
transport then lags, the transported old-class Gaussians are misplaced, and
the post-birth recovery of the late newborn classes (measured +5..+11 pp one
hop after birth in the 200ep matrices, the coverage-relevant channel for
P3 t11..t18) is capped.

Mechanism
---------
After the task's own CE mastery has been established, open the *adapter gate
itself* on the deployed boundary map (refit objective AND the QMC transport
write use the same opened map):

    m(D)   = clamp((D - D0) / W, 0, 1) ** 2          (D0 = 10, W = 20)
    D      = mastery-integrated CE epochs of the task (the base MGO observable)
    P_A^(m) = (1 - m) P_A + m I
    A_g^(m)(x) = x + (A(x) - x) P_A^(m)

Properties
----------
1. m == 0 while D <= D0 (a 10-epoch task accumulates at most ~9 mastery
   epochs), so the 10ep screening regime is an exact no-op and the parent
   routed transport object is used bit-for-bit.
2. m = 1 for D >= D0 + W: P_A^(1) = I and A_g^(1)(x) = A(x), the official
   free-MLP boundary adapter of B0: the refit can represent the pair map
   without the uniform 0.6 residual damping and the transported old-class
   Gaussians follow the post-MGO frame drift.
3. Single object change: only the gate of the boundary adapter map used by
   the refit and the transport write is opened.  The within-task adapter
   training path (L_old2new / L_cycle_new / L_pair inside _distill_routed),
   the distiller gate, the anchor, the readout and the stored statistics
   are untouched.  No task id, task count, protocol literal or future
   information enters: m is a function of the task's own observed CE
   trajectory only.

The module exposes ``flag_enabled`` so the mechanism switches on only through
the H6-AR ``H6InvariantConfig`` flag
``use_c145_boundary_adapter_gate_opening`` (disable with GLIA_H6_AGO=0).
"""
from __future__ import annotations

import math
import os
from typing import Dict, Optional

import torch

ENV_FLAG = "GLIA_H6_AGO"
D_START = 10.0
D_RAMP = 20.0


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the AGO flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_c145_boundary_adapter_gate_opening", False))


def open_fraction(D: float) -> float:
    """Quadratic mastery ramp of the adapter-gate opening in [0, 1]."""
    try:
        d = float(D)
    except Exception:
        return 0.0
    if not math.isfinite(d) or d <= 0.0:
        return 0.0
    u = (d - D_START) / D_RAMP
    if u <= 0.0:
        return 0.0
    if u >= 1.0:
        return 1.0
    return float(u * u)


def current_mastery(owner) -> float:
    """Read the task's mastery-integrated CE epochs from the MGO state."""
    D = getattr(owner, "_mgo_D", None)
    if D is None:
        return 0.0
    return open_fraction(float(D))


def bypass_dimension(P) -> float:
    """Effective identity-bypass dimension tr(I - P_A) = S - tr(P_A)."""
    if P is None:
        return 0.0
    try:
        Pf = P.detach().float()
        return max(0.0, float(Pf.shape[0]) - float(torch.diagonal(Pf).sum()))
    except Exception:
        return 0.0


def gate_trace_delta(P, m: float) -> float:
    """tr(P_A^(m)) - tr(P_A) = m * (S - tr(P_A))."""
    if P is None or m <= 0.0:
        return 0.0
    return float(m) * bypass_dimension(P)


class GateOpenedAdapter(torch.nn.Module):
    """Boundary transport with the adapter gate opened to P^(m)=(1-m)P+mI.

    Forward ``y = x + (net(x) - x) @ P_m``; at m = 0 this equals the parent
    routed transport, at m = 1 it equals the bare adapter ``net(x)``.
    """

    def __init__(self, net: torch.nn.Module, P, m: float):
        super().__init__()
        self.net = net
        self.m = float(m)
        Pf = P.detach().float()
        eye = torch.eye(Pf.shape[0], dtype=Pf.dtype, device=Pf.device)
        Pm = (1.0 - self.m) * Pf + self.m * eye
        self.register_buffer("P", Pm.detach(), persistent=False)

    def forward(self, x):
        return x + (self.net(x) - x) @ self.P.to(dtype=x.dtype)


def open_adapter_map(ctl, adapter: torch.nn.Module, m: float):
    """Build the gate-opened adapter map (parent wrapper when m == 0)."""
    if float(m) <= 1e-12 or getattr(ctl, "P_A", None) is None:
        return ctl.wrap(adapter, "A")
    return GateOpenedAdapter(adapter, ctl.P_A, float(m))


def telemetry_record(owner, task: int, m: float, P_A) -> Dict[str, float]:
    """Boundary telemetry record (numeric fields aggregated by diag_counts)."""
    bypass = bypass_dimension(P_A)
    tr_pa = 0.0
    if P_A is not None:
        try:
            tr_pa = float(torch.diagonal(P_A.detach().float()).sum())
        except Exception:
            tr_pa = 0.0
    rec = {
        "event": "h6_c145_ago",
        "phase": "boundary",
        "task": int(task),
        "ago_active": 1.0,
        "ago_m_last_delta": float(m),
        "ago_opened_delta": 1.0 if float(m) > 0.0 else 0.0,
        "ago_boundaries_delta": 1.0,
        "ago_pa_trace_delta": float(tr_pa),
        "ago_pa_bypass_dim_delta": float(bypass),
        "ago_gate_trace_delta": gate_trace_delta(P_A, float(m)),
        "ago_gate_trace_last_delta": gate_trace_delta(P_A, float(m)),
        "ago_mastery_epochs_delta": float(getattr(owner, "_mgo_D", 0.0) or 0.0),
    }
    return rec

# -*- coding: utf-8 -*-
"""C131 MGO — mastery-gated opening of the routed distiller gate.

Scientific object
-----------------
On the LEBT-active tasks the only backbone-reaching distillation term is

    L_new2old = mean_i || D_g(z_new_i) - z_old_i ||^2 ,
    D_g(x)    = x + (D(x) - x) P_D ,
    P_D       = U_old diag(M_D) U_old^T ,   M_D in [floor_D, 1] = [0.15, 1].

On the ~52 modes of the non-discriminative complement M_D ~ 0.15, i.e.

    D_g(x) = 0.85 x + 0.15 D(x) ,

so the map is a 0.85-weighted identity bypass plus a 0.15-weighted learned
distiller.  The C129 evolve parent (MGBR) released only the *bypass Jacobian*
(I - P_D) after CE mastery through a straight-through factor m, keeping the
forward map D_g and the distiller gate P_D unchanged.  Its 200ep telemetry
shows the release fired in 93% of the batches of the releasing task (dose at
the 0.2 floor) while the P3 late-hop newborn diagonal stayed 10-23pp below B0:
releasing the bypass alone does not free the backbone.

The reason is a second, learned pin.  With the bypass released by m, the
anchor loss value is still || D_g(z_new) - z_old ||^2, and on the complement
the residual (z_old - 0.85 z_new) must be absorbed by the 0.15-weighted
distiller branch, i.e. D(z_new) ~ (z_old - 0.85 z_new)/0.15 ~ 6.7x the
residual.  The distiller's input Jacobian grows by the same factor, so the
anchor's backbone gradient

    dL/dz_new = 2 (D_g(z_new) - z_old) [ m (I - P_D) + J_D P_D ]

keeps an O(1) term 0.15 * J_D^T e even when m -> 0: the pin has moved from
the identity bypass into the learned map, and the large off-manifold distiller
outputs also distort the boundary transport that re-uses the same D family.

Mechanism
---------
After the task's own CE mastery has been established, open the *gate itself*
(the distiller's operating range) instead of only the bypass:

    l_ref  = mean CE of the task's first epoch (frozen after B batches)
    l_ema  = 0.95 l_ema + 0.05 l_b
    mu_b   = clamp(1 - l_ema / l_ref, 0, 1)
    D      = sum_b mu_b / B                          (mastery-integrated epochs)
    m(D)   = clamp((D - D0) / W, 0, 1) ** 2
    P_D^(m) = (1 - m) P_D + m I
    D_g^(m)(x) = x + (D(x) - x) P_D^(m)

Properties
----------
1. m == 0 while D <= D0 (D0 = 10 mastery-epochs): the parent routed transport
   object is used directly (bit-identical; a 10-epoch task can accumulate at
   most 9 mastery-epochs, so the 10ep screening regime is an exact no-op).
2. m = 1 for D >= D0 + W (W = 20): P_D^(1) = I and D_g^(1)(x) = D(x), the
   official free-MLP BiCyC distiller: the anchor's backbone gradient becomes
   J_D^T (D(z_new) - z_old), which vanishes as D fits, and the distiller
   absorbs the frame drift with O(1) weights instead of the backbone being
   pinned through a 0.15-gated branch.
3. The intervention is a single object change (the gate P_D of the new->old
   map); CE, loss_ac, APG routing, cycles, the boundary adapter A_g, the QMC
   state write, the prototypes and the deployed readout are untouched.  No
   task id, task count, protocol literal or future information is used: m is
   a function of the task's own observed CE trajectory only.

The module exposes ``flag_enabled`` so the mechanism switches on only through
the H6-AR ``H6InvariantConfig`` flag (disable in tests with GLIA_H6_MGO=0).
"""
from __future__ import annotations

import math
import os
from typing import Dict

import torch

ENV_FLAG = "GLIA_H6_MGO"
EMA_DECAY = 0.95
D_START = 10.0
D_RAMP = 20.0
_EPS = 1e-8


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the MGO flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_mastery_gated_distiller_gate", False))


def _init_state(owner) -> None:
    if not hasattr(owner, "_mgo_B"):
        owner._mgo_B = 1
    if not hasattr(owner, "_mgo_ema"):
        owner._mgo_ema = None
    if not hasattr(owner, "_mgo_ref_sum"):
        owner._mgo_ref_sum = 0.0
        owner._mgo_ref_n = 0
        owner._mgo_ref = None
        owner._mgo_D = 0.0
        owner._mgo_batches = 0
        owner._mgo_open_n = 0
        owner._mgo_m_sum = 0.0
        owner._mgo_m_last = 0.0
        owner._mgo_trace_delta_sum = 0.0
        owner._mgo_trace_delta_last = 0.0
        owner._mgo_bypass_dim = 0.0
        owner._mgo_reported = {}


def reset_task(owner, batches_per_epoch: int) -> None:
    """Reset the per-task mastery state (called at task start)."""
    owner._mgo_B = max(1, int(batches_per_epoch or 1))
    owner._mgo_ema = None
    owner._mgo_ref_sum = 0.0
    owner._mgo_ref_n = 0
    owner._mgo_ref = None
    owner._mgo_D = 0.0
    owner._mgo_batches = 0
    owner._mgo_open_n = 0
    owner._mgo_m_sum = 0.0
    owner._mgo_m_last = 0.0
    owner._mgo_trace_delta_sum = 0.0
    owner._mgo_trace_delta_last = 0.0
    owner._mgo_bypass_dim = 0.0
    owner._mgo_reported = {}


def open_fraction(D: float) -> float:
    """Quadratic mastery ramp of the gate opening in [0, 1]."""
    u = (float(D) - D_START) / D_RAMP
    if not math.isfinite(u) or u <= 0.0:
        return 0.0
    if u >= 1.0:
        return 1.0
    return float(u * u)


def bypass_dimension(P) -> float:
    """Effective identity-bypass dimension tr(I - P) = S - tr(P)."""
    if P is None:
        return 0.0
    try:
        Pf = P.detach().float()
        return max(0.0, float(Pf.shape[0]) - float(torch.diagonal(Pf).sum()))
    except Exception:
        return 0.0


def gate_trace_delta(P, m: float) -> float:
    """tr(P_D^(m)) - tr(P_D) = m * (S - tr(P_D)) = m * bypass_dim."""
    if P is None or m <= 0.0:
        return 0.0
    return float(m) * bypass_dimension(P)


def update(owner, base_loss, P_D=None) -> float:
    """Per-batch mastery update; returns the current gate opening m in [0,1]."""
    _init_state(owner)
    try:
        l = float(base_loss.detach()) if hasattr(base_loss, "detach") else float(base_loss)
    except Exception:
        l = 0.0
    if not math.isfinite(l) or l < 0.0:
        l = 0.0
    ema = owner._mgo_ema
    owner._mgo_ema = l if ema is None else (EMA_DECAY * float(ema) + (1.0 - EMA_DECAY) * l)
    B = max(1, int(owner._mgo_B))
    owner._mgo_batches += 1
    if owner._mgo_ref is None:
        # Reference = mean CE of the task's first epoch (B batches, frozen).
        owner._mgo_ref_sum += l
        owner._mgo_ref_n += 1
        if owner._mgo_ref_n >= B:
            owner._mgo_ref = max(float(owner._mgo_ref_sum) / float(owner._mgo_ref_n), _EPS)
        m = 0.0
    else:
        ref = float(owner._mgo_ref)
        mu = 1.0 - float(owner._mgo_ema) / max(ref, _EPS)
        mu = min(1.0, max(0.0, mu))
        owner._mgo_D += mu / float(B)
        m = open_fraction(owner._mgo_D)
    if P_D is not None:
        owner._mgo_bypass_dim = bypass_dimension(P_D)
        td = gate_trace_delta(P_D, m)
        owner._mgo_trace_delta_last = float(td)
        owner._mgo_trace_delta_sum += float(td)
    owner._mgo_m_sum += float(m)
    owner._mgo_m_last = float(m)
    if float(m) > 0.0:
        owner._mgo_open_n += 1
    return float(m)


class GateOpenedTransport(torch.nn.Module):
    """Routed transport with the distiller gate opened to P^(m) = (1-m)P + mI.

    Forward ``y = x + (net(x) - x) @ P_m``; at m = 0 this equals the parent
    routed transport, at m = 1 it equals the bare distiller ``net(x)``.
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


def open_gate_map(ctl, distiller: torch.nn.Module, m: float):
    """Build the gate-opened distiller map (parent wrapper when m == 0)."""
    if float(m) <= 1e-12 or getattr(ctl, "P_D", None) is None:
        return ctl.wrap(distiller, "D")
    return GateOpenedTransport(distiller, ctl.P_D, float(m))


def telemetry_delta(owner) -> Dict[str, float]:
    """Task-level summary of the gate opening since the previous emission."""
    _init_state(owner)
    calls = int(owner._mgo_batches)
    msum = float(owner._mgo_m_sum)
    opn = int(owner._mgo_open_n)
    tsum = float(owner._mgo_trace_delta_sum)
    prev = owner._mgo_reported or {}
    p_calls = int(prev.get("calls", 0))
    p_msum = float(prev.get("m_sum", 0.0))
    p_opn = int(prev.get("open_n", 0))
    p_tsum = float(prev.get("trace_sum", 0.0))
    dcalls = max(0, calls - p_calls)
    dmsum = max(0.0, msum - p_msum)
    dopn = max(0, opn - p_opn)
    dtsum = max(0.0, tsum - p_tsum)
    owner._mgo_reported = {"calls": calls, "m_sum": msum, "open_n": opn, "trace_sum": tsum}
    out = {
        "mgo_batches_delta": float(dcalls),
        "mgo_m_mean_delta": (dmsum / dcalls) if dcalls > 0 else 0.0,
        "mgo_m_last_delta": float(owner._mgo_m_last),
        "mgo_open_frac_delta": (dopn / dcalls) if dcalls > 0 else 0.0,
        "mgo_gate_trace_delta": float(dtsum / dcalls) if dcalls > 0 else 0.0,
        "mgo_gate_trace_last_delta": float(owner._mgo_trace_delta_last),
        "mgo_mastery_epochs_delta": float(owner._mgo_D),
        "mgo_ref_delta": float(owner._mgo_ref) if owner._mgo_ref is not None else 0.0,
    }
    return out


def telemetry_record(owner, task: int) -> Dict[str, float]:
    rec = {
        "event": "h6_c131_mgo",
        "phase": "task_end",
        "task": int(task),
        "mgo_active": 1,
        "mgo_batches": int(getattr(owner, "_mgo_batches", 0)),
        "mgo_mastery_epochs": float(getattr(owner, "_mgo_D", 0.0)),
        "mgo_bypass_dim": float(getattr(owner, "_mgo_bypass_dim", 0.0)),
    }
    rec.update(telemetry_delta(owner))
    return rec

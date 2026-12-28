# -*- coding: utf-8 -*-
"""C091 FSOR — full-support slow-Ca overlap reference for the D-router gate.

Scientific object
-----------------
``LEBTController.build()`` classifies each old-space spectral mode into

    core   = ca_old * (1 - ov_old)     # consolidated old memory NOT reused by the new task
    bridge = ca_old * ov_old           # consolidated old memory REUSED by the new task
    M_D    = floor_D + (1 - floor_D) * core + bridge_D * bridge

and the D-router mask ``P_D = U_old diag(M_D) U_old^T`` mixes the learned
distiller with the identity bypass: ``D_g(x) = x + (D(x) - x) P_D``.  The
intended semantics of ``M_D`` (see ``_overlap`` docstring) compare the incoming
task's energy share ``e_cur_old`` on a mode with the **old memory's energy
share (slow-Ca energy)** on that mode.

Source fact (base eb04bccd): with the discriminative-basis router wired in
(C002/C003 lineage), ``e_old`` returned by ``build_full_discriminative_basis``
is the *soft-spectral-mask truncated* profile

    energy = zeros(S); energy[:k_eff] = w; energy = energy / energy.sum()

with ``k_eff <= max_rank = 12`` (H6-AR: ``use_adaptive_rank``,
``min_rank=2``, ``max_rank=12``).  Hence ``e_old == 0`` on at least
``S - 12 = 52`` of the 64 modes.  ``_overlap`` clamps the reference with
``clamp_min(1e-12)``: on those modes ``log(e_ref) = log(1e-12) = -27.63`` while
``e_cur_old`` is a variance share summing to 1 (typical values 1e-3..1e-1,
log in [-6.9, -2.3]), so the sigmoid argument is >= 20 and

    ov_old = sigmoid((log e_cur - log 1e-12) / width)  ~= 1   (to machine precision)

on every mode outside the top-``k_eff`` discriminative support.  There
``core = ca_old * (1 - ov_old) ~= 0`` and ``bridge = ca_old * ov_old = ca_old``,
so the D-router mask collapses to ``M_D = floor_D + bridge_D * ca_old`` instead
of the core value ``floor_D + (1 - floor_D) * ca_old``.  Because
``bridge_D = 0.55 < 1 - floor_D = 0.85``, the learned-distiller weight is
systematically lowered on the bulk modes and the identity bypass pin
``1 - M_D`` is correspondingly stronger there.

The A-side already uses the full-support reference:
``ov_new = _overlap(e_cur_new, v_new / v_new.sum())`` where
``v_new = diag(U_new^T C_slow U_new)`` is the slow-Ca energy in the new basis.
In the pre-router legacy path ``e_old`` was ``lam / lam.sum()`` of the old
mean covariance, i.e. also a full-support slow-Ca energy share.  The
discriminative-basis wiring silently changed the support of the D-side
reference; FSOR restores the documented semantics by passing
``v_old / v_old.sum()`` (the slow-Ca energy share in the SAME ``U_old`` basis,
``v_old = diag(U_old^T C_slow U_old)``) as the reference for ``ov_old``.

Mechanism
---------
When ``H6InvariantConfig.use_full_support_overlap_ref`` is on (H6-AR only):

    ov_old  = _overlap(e_cur_old, v_old / v_old.sum(), width=self.ov_width)
    core    = ca_old * (1 - ov_old);  bridge = ca_old * ov_old
    M_D     = floor_D + (1 - floor_D) * core + bridge_D * bridge

Everything else (``ca_old``, ``M_A``, ``P_A``, ``W_cyc``, ``ca_energy``,
``C_slow``, ``U_old``/``U_new``, losses, APG, transport, readout) is
bit-identical to the parent.  The change is parameter-free, uses no task
index, class count or protocol literal, and reduces to the parent bit-for-bit
when the flag is off.

Expected decision effect: on the bulk modes (outside the top-``k_eff``
discriminative support) modes the new task does not reuse lose their
"bridge" mis-classification and become "core": ``M_D`` rises by
``(1 - floor_D - bridge_D) * ca_old = 0.30 * ca_old`` (0.30*ca_old > 0), so
``D_g`` puts more weight on the learned distiller ``D`` and less on the raw
identity pin.  The anchor then stops forcing new-task features onto the
previous frame on those modes, which is the channel that makes old-class
prototypes over-competitive for new-task queries (measured on the C074 parent
10ep evidence: cross-task absorption ``taw - tag`` exceeds B0 by +15.0pp on
P3 t19 and +14.4pp on P3 t8 while the candidate's within-task ``taw`` is
+12.0/+13.6 above B0).
"""
from __future__ import annotations

import os

import torch

ENV_FLAG = "GLIA_H6_C091"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the FSOR flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_full_support_overlap_ref", False))


@torch.no_grad()
def full_support_reference(v_old: torch.Tensor) -> torch.Tensor:
    """Full-support slow-Ca energy share ``v_old / sum(v_old)`` (clamped)."""
    v = v_old.detach().float().clamp_min(0.0)
    total = v.sum().clamp_min(1e-8)
    return v / total


@torch.no_grad()
def overlap(e_cur: torch.Tensor, e_ref: torch.Tensor, width: float = 1.0) -> torch.Tensor:
    """Exact copy of ``LEBTController._overlap`` for standalone checks.

    ``sigmoid((log e_cur - log e_ref) / width)`` with both arguments clamped at
    1e-12 exactly like the controller (this clamp is what saturates the
    truncated reference on zero-support modes).
    """
    return torch.sigmoid(
        (torch.log(e_cur.clamp_min(1e-12)) - torch.log(e_ref.clamp_min(1e-12)))
        / float(width))


@torch.no_grad()
def saturated_fraction(e_ref: torch.Tensor) -> float:
    """Fraction of modes whose reference entry is zero (clamped to 1e-12)."""
    e = e_ref.detach().float()
    if e.numel() == 0:
        return 0.0
    return float((e <= 1e-12).float().mean())


@torch.no_grad()
def d_router_stats(ca_old: torch.Tensor, ov_before: torch.Tensor,
                   ov_after: torch.Tensor, floor_d: float, bridge_d: float):
    """Core/bridge masses and M_D vectors before/after the reference swap."""
    ca = ca_old.detach().float()
    ob = ov_before.detach().float()
    oa = ov_after.detach().float()
    core_b = ca * (1.0 - ob)
    bridge_b = ca * ob
    core_a = ca * (1.0 - oa)
    bridge_a = ca * oa
    md_b = float(floor_d) + (1.0 - float(floor_d)) * core_b + float(bridge_d) * bridge_b
    md_a = float(floor_d) + (1.0 - float(floor_d)) * core_a + float(bridge_d) * bridge_a
    return {
        "core_mass_before": float(core_b.sum()),
        "core_mass_after": float(core_a.sum()),
        "bridge_mass_before": float(bridge_b.sum()),
        "bridge_mass_after": float(bridge_a.sum()),
        "md_mean_before": float(md_b.mean()),
        "md_mean_after": float(md_a.mean()),
        "md_delta_mean": float((md_a - md_b).mean()),
        "md_delta_max": float((md_a - md_b).max()),
    }


@torch.no_grad()
def fsor_telemetry(e_cur_old: torch.Tensor, e_old: torch.Tensor,
                   v_old: torch.Tensor, ca_old: torch.Tensor,
                   floor_d: float, bridge_d: float, ov_width: float):
    """Complete boundary record for the FSOR reference swap."""
    ref = full_support_reference(v_old)
    ov_b = overlap(e_cur_old, e_old, ov_width)
    ov_a = overlap(e_cur_old, ref, ov_width)
    st = d_router_stats(ca_old, ov_b, ov_a, floor_d, bridge_d)
    out = {
        "c091_fsor_active": 1.0,
        "c091_ov_ref_saturated_frac": saturated_fraction(e_old),
        "c091_ov_before_mean": float(ov_b.mean()),
        "c091_ov_after_mean": float(ov_a.mean()),
        "c091_ov_changed_frac": float(((ov_a - ov_b).abs() > 1e-6).float().mean()),
        "c091_core_mass_before": st["core_mass_before"],
        "c091_core_mass_after": st["core_mass_after"],
        "c091_bridge_mass_before": st["bridge_mass_before"],
        "c091_bridge_mass_after": st["bridge_mass_after"],
        "c091_md_mean_before": st["md_mean_before"],
        "c091_md_mean_after": st["md_mean_after"],
        "c091_md_delta_mean": st["md_delta_mean"],
        "c091_md_delta_max": st["md_delta_max"],
    }
    return out

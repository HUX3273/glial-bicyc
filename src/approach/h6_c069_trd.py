"""C069 TRD: affine-centroid-consistent transport write (Transport Residual Debiasing).

Why this object exists
----------------------
At every LEBT-active boundary the stored old-class Gaussians are pushed through
the refit adapter ``A_g`` (``bicyc_lebt._adapt_routed``): the Gaussian mean is
re-written as the cloud mean ``mu_new = mean(A_g(X_c))`` with
``X_c = mu_c + Z L_c^T`` the QMC-GC cloud.  The refit objective is composite
(bicyc_lebt.py:1339-1363): current-task pair MSE + ``alpha * loss_ac`` + the
weak ridge-affine support anchor ``h6_affine_support`` whose weight is
``n_centres / n_pairs`` (~0.01-0.04).  The affine teacher
``T_aff(x) = x W + b`` is the ONLY old-support extrapolation reference the
parent has, and it enters the loss with a tiny per-class squared weight rather
than as a centroid constraint.

Consequently the deployed map A_g can differ from the affine frame-drift
estimate T_aff on the stored class centres by a systematic translation
``delta = mean_c [A_g(mu_c) - T_aff(mu_c)]``.  That discrepancy is applied to
EVERY transported prototype and compounds additively along hops: after H
boundaries the constellation is displaced by ~sum_t delta_t.  The canonical
H6-AR readout (bicyc.Appr.eval via run_h6_reset.patch_eval_official) is an L2
normalised nearest-prototype rule: a rigid translation of the whole transported
constellation leaves within-task ordering almost intact (dtaw > 0) but shifts
the cross-task decision competition (dgap < 0), which is exactly the persistent
failure signature of the C015 lineage.

Mechanism (first-order, zero training-dynamics change)
------------------------------------------------------
After the boundary refit and before the state write, measure the centroid
discrepancy on the stored old-class centres under ``no_grad``

    delta = (1/C) sum_c [ A_g(mu_c) - (mu_c W + b) ]                (1)

and subtract it from every transported class mean in the write

    mu_c^{new} <- mean(A_g(X_c)) - delta.                           (2)

Covariances, masks, bases, losses, optimisers, the refit map and the readout
are untouched: TRD is a pure translation gauge fix of the state write.  When
the deployed map is already centroid-consistent with its affine teacher
(delta == 0, e.g. exact affine drift) the write is bit-identical to the parent.

Properties used in the Verification Contract
--------------------------------------------
(P1) Centroid gauge: mean_c mu_c^{new} + delta == mean_c mean(A_g(X_c)); the
     transported centroid follows the affine-extrapolated centroid.
(P2) Pure-translation drift: if z_new = z_old + t and A_g(x) = x + t exactly,
     the ridge affine teacher recovers t (up to the ridge term) and delta ~ 0.
(P3) Constant map offset error: if A_g = T_aff + e on the old support, then
     delta = e and (2) removes e exactly.
(P4) Additivity: per-boundary translations compose additively, so removing
     delta_t at hop t removes the linear-in-hops component of the drift.

Flag / isolation
----------------
``H6InvariantConfig.use_trd_transport_debias`` (default False; set True on the
H6-AR entry only in glia61/config.py).  Env override ``GLIA_H6_TRD=0`` disables
for ablation.  Flag off -> ``flag_enabled`` is False -> the parent execution
path is unchanged (no extra forward pass, no subtraction).

Telemetry
---------
One ``h6_c069_trd`` record per LEBT-active boundary is emitted through
``Appr._apg_emit`` (same channel as C067/C068 candidate records) with
activation counter ``trd_calls`` and effect counters ``trd_shift_norm``,
``trd_shift_rel``, ``trd_shift_cos_disp``, ``trd_resid_rms_rel``,
``trd_classes``.
"""
from __future__ import annotations

import os

import torch


EVENT = "h6_c069_trd"


def flag_enabled(cfg) -> bool:
    """True only when the H6-AR config carries the TRD flag (env can disable)."""
    if cfg is None:
        return False
    if os.environ.get("GLIA_H6_TRD", "").strip() == "0":
        return False
    return bool(getattr(cfg, "use_trd_transport_debias", False))


@torch.no_grad()
def centroid_shift(adapter_fn, old_means: torch.Tensor, weight: torch.Tensor,
                   bias: torch.Tensor):
    """Return (delta, per_class) for equation (1) of the module docstring.

    ``adapter_fn`` maps (C, S) old-frame class centres to new-frame centres
    (the deployed routed transport ``A_g``).  ``weight``/``bias`` are the ridge
    affine teacher fitted on current-task pairs by
    ``h6_affine_support.fit_ridge_affine``.  Everything is evaluated under
    ``no_grad`` and returned detached, float32, on the device of ``old_means``.
    """
    centres = old_means.detach().float()
    if centres.ndim != 2 or centres.shape[0] < 1:
        raise ValueError("old_means must be a non-empty two-dimensional tensor")
    w = weight.to(device=centres.device, dtype=centres.dtype)
    b = bias.to(device=centres.device, dtype=centres.dtype)
    if w.shape != (centres.shape[1], centres.shape[1]) or b.shape != (centres.shape[1],):
        raise ValueError("affine teacher dimensions do not match the class centres")
    mapped = adapter_fn(centres).detach().float()
    if not torch.isfinite(mapped).all():
        raise RuntimeError("non-finite transported class centres in TRD")
    teacher = centres @ w + b
    per_class = mapped - teacher
    delta = per_class.mean(dim=0).detach()
    return delta.detach(), per_class.detach()


def apply_debias(means_new: torch.Tensor, delta, enabled: bool = True) -> torch.Tensor:
    """Equation (2): subtract the centroid shift; identity when disabled."""
    if not enabled or delta is None:
        return means_new
    return means_new - delta.to(device=means_new.device, dtype=means_new.dtype)


class TRDTracker:
    """Cumulative per-run telemetry for the centroid-debiased transport write."""

    def __init__(self):
        self.boundaries = 0
        self.calls = 0
        self.classes_total = 0
        self.shift_norm_sum = 0.0
        self.shift_rel_sum = 0.0
        self.shift_cos_disp_sum = 0.0
        self.resid_rms_rel_sum = 0.0
        self.last = {}

    def on_boundary(self, record: dict) -> dict:
        self.boundaries += 1
        self.calls += 1
        self.classes_total += int(record.get("trd_classes", 0))
        self.shift_norm_sum += float(record.get("trd_shift_norm", 0.0))
        self.shift_rel_sum += float(record.get("trd_shift_rel", 0.0))
        self.shift_cos_disp_sum += float(record.get("trd_shift_cos_disp", 0.0))
        self.resid_rms_rel_sum += float(record.get("trd_resid_rms_rel", 0.0))
        self.last = dict(record)
        return record


@torch.no_grad()
def make_record(task: int, delta: torch.Tensor, per_class: torch.Tensor,
                old_means: torch.Tensor, mapped_old_means: torch.Tensor) -> dict:
    """Assemble one ``h6_c069_trd`` boundary telemetry record."""
    centres = old_means.detach().float()
    mapped = mapped_old_means.detach().float()
    d = delta.detach().float()
    shift_norm = float(d.norm())
    mean_norm = float(centres.norm(dim=1).mean().clamp_min(1e-12))
    teacher_scale = float(mapped.norm(dim=1).mean().clamp_min(1e-12))
    disp = (mapped - centres).mean(dim=0)
    disp_norm = float(disp.norm())
    if shift_norm > 1e-12 and disp_norm > 1e-12:
        cos_disp = float(torch.dot(d, disp) / (shift_norm * disp_norm))
    else:
        cos_disp = 0.0
    resid_rms = float(per_class.float().pow(2).sum(dim=1).mean().sqrt())
    return {
        "event": EVENT,
        "task": int(task),
        "trd_calls": 1,
        "trd_classes": int(centres.shape[0]),
        "trd_shift_norm": shift_norm,
        "trd_shift_rel": shift_norm / max(teacher_scale, 1e-12),
        "trd_shift_rel_mean_norm": shift_norm / max(mean_norm, 1e-12),
        "trd_shift_cos_disp": cos_disp,
        "trd_resid_rms": resid_rms,
        "trd_resid_rms_rel": resid_rms / max(mean_norm, 1e-12),
    }

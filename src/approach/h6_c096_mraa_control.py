# -*- coding: utf-8 -*-
"""C096 MRAA-CTRL — fixed-unit-cardinality ablation control for MRAA-CC.

Scientific object
-----------------
C095 (MRAA-CC) rescales the memory-referenced angular anchor (MRAA) loss by
``sqrt(n_old / n_ref)`` to counter the expected ``1/sqrt(C)`` decay of its
feature-gradient norm under weakly-correlated old-prototype contributions.
C096 is the paired ablation/control required by the manual research round: it
keeps the exact C094 MRAA objective with a **fixed unit cardinality multiplier**
(``scale == 1.0`` always), while instrumenting the same run-fixed reference
count ``C0``, the counterfactual ``sqrt(C / C0)`` multiplier, and the exact
analytical feature-gradient norm of the applied loss.

Thus C095 vs C096 isolates only the applied cardinality scaling; any difference
between the two candidates cannot come from a different base objective or a
different telemetry definition.  The term is added to routed KD on LEBT-active
tasks with fixed unit weight ``ANCHOR_WEIGHT = 1.0`` and only when the H6-AR
config flags are on; flag off is bit-identical to the parent.
"""
from __future__ import annotations

import os

import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_C096"
ANCHOR_WEIGHT = 1.0


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries both control flags and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return (bool(getattr(cfg, "use_mraa_anchor", False))
            and bool(getattr(cfg, "use_mraa_cardinality_control", False)))


def memory_referenced_anchor_control(
    z_new: torch.Tensor,
    z_old: torch.Tensor,
    old_means: torch.Tensor,
    normalize: bool,
    weight: float = ANCHOR_WEIGHT,
    reference_classes: int = None,
):
    """Two-sided cosine-profile anchor with fixed unit cardinality multiplier.

    ``z_new`` carries the gradient (shared feature tensor); ``z_old`` and
    ``old_means`` are detached targets.  Returns ``(loss, stats)`` where
    ``loss = weight * mean_{i,c} delta[i,c]^2`` (identical to C094; the applied
    cardinality multiplier is exactly 1.0).  ``reference_classes`` only drives
    the counterfactual diagnostic multiplier ``sqrt(n_old / reference_classes)``
    and the counterfactual gradient-norm telemetry; it never rescales ``loss``.
    """
    if z_new.ndim != 2 or z_old.ndim != 2 or old_means.ndim != 2:
        raise ValueError(
            "MRAA expects 2-D z_new, z_old and old_means, got %s %s %s"
            % (tuple(z_new.shape), tuple(z_old.shape), tuple(old_means.shape)))
    if z_new.shape != z_old.shape:
        raise ValueError(
            "MRAA z_new/z_old shape mismatch: %s vs %s"
            % (tuple(z_new.shape), tuple(z_old.shape)))
    if old_means.shape[1] != z_new.shape[1]:
        raise ValueError(
            "MRAA feature-dim mismatch: z_new %s vs old_means %s"
            % (tuple(z_new.shape), tuple(old_means.shape)))
    if old_means.shape[0] < 1 or z_new.shape[0] < 1:
        raise ValueError("MRAA needs at least one sample and one old class")

    target_old = z_old.detach().to(device=z_new.device, dtype=z_new.dtype)
    means = old_means.detach().to(device=z_new.device, dtype=z_new.dtype)
    if normalize:
        u_new = F.normalize(z_new, p=2, dim=-1, eps=1e-12)
        u_old = F.normalize(target_old, p=2, dim=-1, eps=1e-12)
        u_means = F.normalize(means, p=2, dim=-1, eps=1e-12)
    else:
        u_new = z_new
        u_old = target_old
        u_means = means

    s_new = u_new @ u_means.t()                 # [B, n_old]
    with torch.no_grad():
        s_old = u_old @ u_means.t()             # [B, n_old]
    diff = s_new - s_old
    loss_raw = diff.pow(2).mean()
    n_old = int(old_means.shape[0])
    n_ref = n_old if reference_classes is None else int(reference_classes)
    if n_ref < 1:
        raise ValueError("MRAA reference_classes must be positive")
    # Ablation control: the applied multiplier is fixed at exactly 1.0 (C094).
    fixed_scale = 1.0
    counterfactual_scale = (float(n_old) / float(n_ref)) ** 0.5
    effective_weight = float(weight) * fixed_scale
    loss = effective_weight * loss_raw
    # Exact analytical gradient of the APPLIED (fixed-scale) MRAA term with
    # respect to z_new.  Diagnostic-only telemetry: no extra autograd pass and
    # no graph retention.  The counterfactual gradient norm is the applied
    # gradient norm multiplied by the linear counterfactual scale.
    with torch.no_grad():
        batch_size = int(z_new.shape[0])
        class_count = n_old
        if normalize:
            z_norm = z_new.detach().norm(p=2, dim=-1, keepdim=True).clamp_min(1e-12)
            grad_u = (2.0 * effective_weight / float(batch_size * class_count)) * (
                diff.detach() @ u_means
                - (diff.detach() * s_new.detach()).sum(dim=1, keepdim=True) * u_new.detach())
            grad_z = grad_u / z_norm
        else:
            grad_z = (2.0 * effective_weight / float(batch_size * class_count)) * (
                diff.detach() @ u_means)
        per_sample_grad_norm = grad_z.norm(p=2, dim=-1)
        feature_grad_norm = grad_z.norm(p=2)
        stats = {
            "mraa_samples": batch_size,
            "mraa_classes": n_old,
            "mraa_reference_classes": n_ref,
            "mraa_cardinality_scale_fixed": float(fixed_scale),
            "mraa_counterfactual_scale": float(counterfactual_scale),
            "mraa_pairs": int(z_new.shape[0] * old_means.shape[0]),
            "mraa_loss": float(loss_raw.detach()),
            "mraa_effective_loss": float(loss.detach()),
            "mraa_feature_grad_norm": float(feature_grad_norm),
            "mraa_feature_grad_norm_per_sample": float(per_sample_grad_norm.mean()),
            "mraa_feature_grad_norm_counterfactual": float(
                feature_grad_norm) * float(counterfactual_scale),
            "mraa_absdiff_mean": float(diff.detach().abs().mean()),
            "mraa_absdiff_max": float(diff.detach().abs().max()),
        }
    return loss, stats

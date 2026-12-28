# -*- coding: utf-8 -*-
"""C094 MRAA — Memory-Referenced Angular Anchor.

Scientific object
-----------------
The canonical H6-AR readout (``bicyc.Appr.eval`` with TTFC) classifies a query
by the L2-normalised Mahalanobis distance to every stored class prototype::

    u = normalize(f(x)),  m_c = normalize(mu_c),
    d_c(u) = (u - m_c)^T P_c (u - m_c)

so the readout consumes the *angular* relation between a query feature and
every stored class mean, not raw feature coordinates.  During LEBT-active
backbone training the only stability force on the shared feature tensor is
the coordinate MSE anchor ``L_new2old = ||D_g(z_new) - z_old||^2`` passed
through the freshly re-initialised distiller ``D_g``.  That anchor pins raw
coordinates through an un-trained Jacobian and never references the stored
old-class memory whose geometry the readout actually evaluates.

MRAA adds a two-sided, memory-referenced angular anchor on the shared feature
tensor of the current batch::

    s_new[i, c] = cos(z_new[i], mu_c),    s_old[i, c] = cos(z_old[i], mu_c)
    L_MRAA      = (1 / (B * n_old)) sum_{i,c} (s_new[i, c] - s_old[i, c])^2

where ``z_old = old_model(images)`` and ``mu_c`` are the stored old-class
means (both already in the old frame at the start of the task) and both are
detached targets.  The term pulls the current model's feature-to-memory
similarity profile back to the pre-task profile on the current-task batch:
it preserves exactly the readout-relevant relation of features to stored old
prototypes and is invariant to a common positive rescaling of features (the
readout normalises). C095 adds a state-derived cardinality compensation
``sqrt(n_old / n_reference)`` to counter the expected 1/sqrt(C) feature-gradient
dilution under weakly-correlated prototype contributions. The reference count is
captured from the first active memory in the run; no task/protocol schedule or
tuned scalar is used. The term is added to routed KD with fixed unit weight
(``ANCHOR_WEIGHT = 1.0``) on LEBT-active tasks only, and only when the H6-AR
config flags are on; flag off is bit-identical to the parent.
"""
from __future__ import annotations

import os

import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_C094"
ANCHOR_WEIGHT = 1.0


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the MRAA flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_mraa_anchor", False))


def memory_referenced_anchor(
    z_new: torch.Tensor,
    z_old: torch.Tensor,
    old_means: torch.Tensor,
    normalize: bool,
    weight: float = ANCHOR_WEIGHT,
    reference_classes: int = None,
):
    """Two-sided cosine-profile anchor of ``z_new`` on the stored old means.

    ``z_new`` carries the gradient (shared feature tensor); ``z_old`` and
    ``old_means`` are detached targets.  Returns ``(loss, stats)`` where
    ``loss = weight * sqrt(n_old/reference_classes) * mean_{i,c} delta[i,c]^2``.
    With ``reference_classes=None`` the scale is exactly 1 (C094 behavior).
    ``stats`` distinguishes raw and effective loss and reports the multiplier.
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
    # The squared mean averages each class residual with 1/n_old.  Under
    # weakly-correlated prototype residuals, the feature-gradient norm then
    # decays approximately as 1/sqrt(n_old).  Compensate only the growth
    # relative to the first active memory size; no protocol/task schedule.
    cardinality_scale = (float(n_old) / float(n_ref)) ** 0.5
    effective_weight = float(weight) * cardinality_scale
    loss = effective_weight * loss_raw
    # Exact analytical gradient of the MRAA term with respect to z_new.
    # This is diagnostic-only telemetry: no extra autograd pass or graph
    # retention is introduced into the training step.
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
            "mraa_cardinality_scale": float(cardinality_scale),
            "mraa_pairs": int(z_new.shape[0] * old_means.shape[0]),
            "mraa_loss": float(loss_raw.detach()),
            "mraa_effective_loss": float(loss.detach()),
            "mraa_feature_grad_norm": float(feature_grad_norm),
            "mraa_feature_grad_norm_per_sample": float(per_sample_grad_norm.mean()),
            "mraa_absdiff_mean": float(diff.detach().abs().mean()),
            "mraa_absdiff_max": float(diff.detach().abs().max()),
        }
    return loss, stats

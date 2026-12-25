# -*- coding: utf-8 -*-
"""C047 — Affine-Frame-Quotient Feature Consistency (AFQC).

The frozen LEBT new-to-old distillation objective

    L_new2old = MSE(D_g(z_new), z_old)

penalises the raw coordinate difference between the current backbone features
``z_new`` and the frozen old-model features ``z_old`` on the same batch. A
large part of that difference is a global **affine frame motion**
``z_new ~ R(z_old)`` (rotation, anisotropic scaling, translation) that prototype
transport already reproduces (old prototypes are stored in the current frame
through ``A_g``) and that is readout-neutral on the L2-normalized geometry the
official evaluator consumes. The frozen objective therefore fights the frame
motion it needs and suppresses late-task feature deformation.

AFQC separates the two roles:

* ``L_d = MSE(D_g(z_new.detach()), z_old)`` trains the distiller parameters to
  invert the current features to the old coordinates. Its forward values and
  its ``theta_D`` gradients equal the parent objective bit-for-bit, and its
  gradient to the backbone features is exactly zero.
* ``L_aff = MSE(z_new, R(z_old).detach())`` anchors the backbone features to
  their **current-frame affine-transported old features** ``R(z_old)`` instead
  of the stale old-frame coordinates ``z_old``. Its gradient is
  ``(2/(B*S)) (z_new - R(z_old))``, i.e. exactly the non-affine residual of the
  boundary feature change. If ``z_new = z_old M + c`` for any linear frame
  motion ``M, c`` and the batch Gram is full-rank with a vanishing ridge, then
  ``R(z_old) = z_new`` and both the loss and its feature gradient are exactly
  zero.

The combined objective ``L_new2old_eff = L_d + L_aff`` is used on the parent
raw-Euclidean LEBT branch only. All computations are closed-form, scale-relative
and protocol-generic; no task index, protocol label or class count enters the
rule.
"""
from __future__ import annotations

import torch
import torch.nn.functional as F

DEFAULT_RIDGE_REL = 1e-2


def _validate_pair(z_old: torch.Tensor, z_new: torch.Tensor) -> None:
    if z_old.ndim != 2 or z_new.ndim != 2:
        raise ValueError("affine frame inputs must be two-dimensional [B,S] tensors")
    if z_old.shape != z_new.shape:
        raise ValueError(
            "affine frame inputs must share the same [B,S] shape, got %s and %s"
            % (tuple(z_old.shape), tuple(z_new.shape)))
    if z_old.shape[0] < 2 or z_old.shape[1] < 1:
        raise ValueError("affine frame inputs must have at least two rows and one column")
    if not torch.isfinite(z_old).all():
        raise RuntimeError("non-finite z_old passed to affine frame fit")
    if not torch.isfinite(z_new.detach()).all():
        raise RuntimeError("non-finite z_new passed to affine frame fit")


def fit_affine_frame_map(z_old: torch.Tensor, z_new: torch.Tensor,
                         ridge_rel: float = DEFAULT_RIDGE_REL):
    """Fit the ridge-affine frame map ``R(x) = x @ W + b`` from ``z_old -> z_new``.

    Returns ``(W, b)`` as detached float32 tensors. The ridge is scale-relative:
    ``lambda = ridge_rel * mean(diag(G))`` with ``G = X_o^T X_o / B``, so it is
    dimensionless and protocol-generic. ``ridge_rel = 0`` reproduces the exact
    least-squares affine solution on the batch subspace (used by the exact
    affine-invariance tests).
    """
    _validate_pair(z_old, z_new)
    x = z_old.detach().float()
    y = z_new.detach().float()
    b_size = x.shape[1]
    x_mean = x.mean(dim=0)
    y_mean = y.mean(dim=0)
    xc = x - x_mean
    yc = y - y_mean
    gram = (xc.transpose(0, 1) @ xc) / float(x.shape[0])
    cross = (xc.transpose(0, 1) @ yc) / float(x.shape[0])
    # Only the Gram term is symmetric; the cross term is generally not, and
    # symmetrising it would destroy the affine fit.
    gram = 0.5 * (gram + gram.transpose(0, 1))
    scale = torch.diagonal(gram).mean().clamp_min(torch.finfo(gram.dtype).eps)
    lam = float(ridge_rel) * float(scale)
    eye = torch.eye(b_size, dtype=gram.dtype, device=gram.device)
    weight = torch.linalg.solve(gram + lam * eye, cross)
    bias = y_mean - x_mean @ weight
    if not torch.isfinite(weight).all() or not torch.isfinite(bias).all():
        raise RuntimeError("non-finite affine frame map")
    return weight.detach(), bias.detach()


def affine_frame_feature_loss(z_new: torch.Tensor, z_old: torch.Tensor,
                              ridge_rel: float = DEFAULT_RIDGE_REL):
    """Return ``(L_aff, stats)`` for the affine-frame-quotient feature anchor.

    ``L_aff = MSE(z_new, R(z_old).detach())``; its backbone feature gradient is
    ``(2/(B*S)) (z_new - R(z_old).detach())``. ``stats`` carries
    ``affine_explained_ratio``, ``nonaffine_mse``, ``raw_mse`` and the RMS
    residual norm.
    """
    _validate_pair(z_old, z_new)
    weight, bias = fit_affine_frame_map(z_old, z_new, ridge_rel)
    target = (z_old.detach().float() @ weight.to(device=z_old.device)) \
        + bias.to(device=z_old.device)
    target = target.detach()
    loss = F.mse_loss(z_new.float(), target)
    raw_mse = F.mse_loss(z_new.detach().float(), z_old.detach().float())
    raw_mse_val = float(raw_mse.clamp_min(torch.finfo(raw_mse.dtype).tiny))
    nonaffine = float(loss.detach())
    stats = {
        "affine_explained_ratio": 1.0 - (nonaffine / raw_mse_val),
        "nonaffine_mse": nonaffine,
        "raw_mse": raw_mse_val,
        "residual_norm_mean": float(torch.sqrt(
            torch.tensor(nonaffine, dtype=torch.float64) * float(z_old.shape[1]))),
    }
    return loss, stats


def decomposed_new2old(D_g, z_new: torch.Tensor, z_old: torch.Tensor,
                       z_old_hat_detached: torch.Tensor = None,
                       ridge_rel: float = DEFAULT_RIDGE_REL):
    """Return ``(L_eff, L_d, L_aff, stats, d_mse)`` for the AFQC objective.

    ``D_g`` is the LEBT spectral map wrapping the distiller. ``z_new`` carries
    the backbone gradient path and is detached inside ``L_d``, so the distiller
    parameter trajectory is preserved and the feature gradient is exactly zero.
    ``z_old_hat_detached`` is accepted only for call-site convenience and unused
    by the math (the forward value of ``D_g(z_new.detach())`` is identical).
    """
    _validate_pair(z_old, z_new)
    z_new_det = z_new.detach()
    L_d = F.mse_loss(D_g(z_new_det), z_old)
    L_aff, stats = affine_frame_feature_loss(z_new, z_old, ridge_rel)
    L_eff = L_d + L_aff
    return L_eff, L_d, L_aff, stats, float(L_d.detach())

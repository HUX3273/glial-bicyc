"""Ridge-affine support anchors for H6 adapter fitting.

The teacher is fitted only from the current task's paired old/new features.
Its prediction on stored class centres supplies a low-variance target outside
the support of those paired observations.
"""
from __future__ import annotations

import math

import torch
import torch.nn.functional as F


def fit_ridge_affine(source: torch.Tensor, target: torch.Tensor):
    """Fit ``source @ weight + bias`` to target using a scale-aware ridge.

    The ridge is ``sqrt(machine epsilon)`` times the mean Gram diagonal. This
    keeps the solve stable when the current task does not excite every feature
    direction, while leaving well-observed directions close to least squares.
    Returned tensors are detached and remain on the input device.
    """
    x = torch.as_tensor(source).detach().float()
    y = torch.as_tensor(target, device=x.device).detach().float()
    if x.ndim != 2 or y.ndim != 2 or x.shape != y.shape:
        raise ValueError("source and target must have the same two-dimensional shape")
    if x.shape[0] < 2 or x.shape[1] < 1:
        raise ValueError("at least two paired feature rows are required")
    if not torch.isfinite(x).all() or not torch.isfinite(y).all():
        raise ValueError("paired features must be finite")

    x_mean = x.mean(dim=0)
    y_mean = y.mean(dim=0)
    xc = x - x_mean
    yc = y - y_mean
    gram = (xc.transpose(0, 1) @ xc) / float(x.shape[0])
    cross = (xc.transpose(0, 1) @ yc) / float(x.shape[0])
    scale = torch.diagonal(gram).mean().clamp_min(torch.finfo(gram.dtype).eps)
    ridge = torch.finfo(gram.dtype).eps ** 0.5 * scale
    eye = torch.eye(x.shape[1], dtype=gram.dtype, device=gram.device)
    weight = torch.linalg.solve(gram + ridge * eye, cross)
    bias = y_mean - x_mean @ weight
    if not torch.isfinite(weight).all() or not torch.isfinite(bias).all():
        raise RuntimeError("ridge-affine feature map is non-finite")
    return weight.detach(), bias.detach()


def support_anchor_loss(adapter, class_centres: torch.Tensor,
                        weight: torch.Tensor, bias: torch.Tensor) -> torch.Tensor:
    """Mean feature MSE between the adapter and its paired-data affine teacher."""
    centres = class_centres.detach()
    if centres.ndim != 2 or weight.shape != (centres.shape[1], centres.shape[1]):
        raise ValueError("class centres and affine weight dimensions do not match")
    if bias.shape != (centres.shape[1],):
        raise ValueError("affine bias dimension does not match class centres")
    teacher = centres @ weight.to(device=centres.device, dtype=centres.dtype)
    teacher = teacher + bias.to(device=centres.device, dtype=centres.dtype)
    return F.mse_loss(adapter(centres), teacher)


def support_observation_weight(n_centres: int, n_pairs: int) -> float:
    """Weight one anchor per stored class centre against paired training rows."""
    n_centres = int(n_centres)
    n_pairs = int(n_pairs)
    if n_centres < 0 or n_pairs < 1:
        raise ValueError("counts must have n_centres >= 0 and n_pairs >= 1")
    return float(n_centres) / float(n_pairs)


def affine_covariance_blend(mapped_covariance: torch.Tensor,
                            source_covariance: torch.Tensor,
                            weight: torch.Tensor,
                            support_weight: float) -> torch.Tensor:
    """Blend QMC transport covariance with the paired-data affine prediction.

    For row-vector features ``y = x @ weight + bias``, the affine covariance
    prediction is ``weight.T @ source_covariance @ weight``.  ``support_weight``
    is the stored-centre/current-pair count ratio; normalising it gives the
    convex weight for one affine support observation per old class centre.
    """
    mapped = torch.as_tensor(mapped_covariance)
    if mapped.ndim != 2 or mapped.shape[0] != mapped.shape[1]:
        raise ValueError("mapped covariance must be square")
    if not mapped.is_floating_point():
        raise ValueError("covariances must use a floating-point dtype")
    source = torch.as_tensor(source_covariance, device=mapped.device, dtype=mapped.dtype)
    affine_weight = torch.as_tensor(weight, device=mapped.device, dtype=mapped.dtype)
    if source.shape != mapped.shape or affine_weight.shape != mapped.shape:
        raise ValueError("source covariance and affine weight must match mapped covariance")
    if (not torch.isfinite(mapped).all() or not torch.isfinite(source).all()
            or not torch.isfinite(affine_weight).all()):
        raise ValueError("covariance blend inputs must be finite")
    ratio = float(support_weight)
    if not math.isfinite(ratio) or ratio < 0.0:
        raise ValueError("support_weight must be finite and non-negative")

    mapped = 0.5 * (mapped + mapped.transpose(0, 1))
    affine_covariance = affine_weight.transpose(0, 1) @ source @ affine_weight
    affine_covariance = 0.5 * (affine_covariance + affine_covariance.transpose(0, 1))
    alpha = ratio / (1.0 + ratio)
    blended = (1.0 - alpha) * mapped + alpha * affine_covariance
    return 0.5 * (blended + blended.transpose(0, 1))

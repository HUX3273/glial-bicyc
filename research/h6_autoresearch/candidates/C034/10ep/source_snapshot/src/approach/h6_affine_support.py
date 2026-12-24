"""Ridge-affine support anchors for H6 adapter fitting.

The teacher is fitted only from the current task's paired old/new features.
Its prediction on stored class centres supplies a low-variance target outside
the support of those paired observations.
"""
from __future__ import annotations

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

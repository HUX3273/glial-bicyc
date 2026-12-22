"""Ridge-affine support anchors for H6 adapter fitting.

The teacher is fitted only from the current task's paired old/new features.
Its prediction on stored class centres supplies a low-variance target outside
the support of those paired observations.
"""
from __future__ import annotations

import torch
import torch.nn.functional as F

from approach.pgq_state import safe_cholesky_pgq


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
                        weight: torch.Tensor, bias: torch.Tensor,
                        support_points: torch.Tensor | None = None) -> torch.Tensor:
    """Anchor class centres and optional Gaussian support to the affine teacher.

    Centre and support losses receive equal mass, so adding the support probes
    does not increase the overall strength of the observation-count-weighted
    anchor.
    """
    centres = class_centres.detach()
    if centres.ndim != 2 or weight.shape != (centres.shape[1], centres.shape[1]):
        raise ValueError("class centres and affine weight dimensions do not match")
    if bias.shape != (centres.shape[1],):
        raise ValueError("affine bias dimension does not match class centres")
    weight = weight.to(device=centres.device, dtype=centres.dtype)
    bias = bias.to(device=centres.device, dtype=centres.dtype)
    centre_teacher = centres @ weight + bias
    centre_loss = F.mse_loss(adapter(centres), centre_teacher)
    if support_points is None:
        return centre_loss
    support_points = support_points.detach().to(device=centres.device, dtype=centres.dtype)
    if (support_points.ndim != 3 or support_points.shape[0] != centres.shape[0]
            or support_points.shape[2] != centres.shape[1] or support_points.shape[1] < 1):
        raise ValueError("support points must have shape (centres, probes, features)")
    support_flat = support_points.reshape(-1, centres.shape[1])
    support_teacher = support_flat @ weight + bias
    support_loss = F.mse_loss(adapter(support_flat), support_teacher)
    return 0.5 * (centre_loss + support_loss)


def gaussian_support_probes(class_centres: torch.Tensor,
                            class_covariances: torch.Tensor,
                            standard_normal: torch.Tensor) -> torch.Tensor:
    """Build one antithetic probe pair per stored Gaussian class.

    ``standard_normal`` is a single run-seeded QMC row.  Applying each old
    Gaussian's Cholesky factor gives a covariance-aware direction, and the
    positive/negative pair cancels first-order directional bias.
    """
    centres = torch.as_tensor(class_centres).detach().float()
    covariances = torch.as_tensor(class_covariances, device=centres.device).detach().float()
    z = torch.as_tensor(standard_normal, device=centres.device).detach().float()
    if centres.ndim != 2 or centres.shape[0] < 1 or centres.shape[1] < 1:
        raise ValueError("class centres must be a non-empty two-dimensional tensor")
    if covariances.shape != (centres.shape[0], centres.shape[1], centres.shape[1]):
        raise ValueError("class covariances must have shape (centres, features, features)")
    if z.shape != (centres.shape[1],):
        raise ValueError("standard_normal must have one value per feature")
    if (not torch.isfinite(centres).all() or not torch.isfinite(covariances).all()
            or not torch.isfinite(z).all()):
        raise ValueError("Gaussian support inputs must be finite")

    probes = []
    for centre, covariance in zip(centres, covariances):
        factor, _, _ = safe_cholesky_pgq(covariance)
        delta = z @ factor.t()
        probes.append(torch.stack((centre + delta, centre - delta), dim=0))
    return torch.stack(probes, dim=0)


def support_observation_weight(n_centres: int, n_pairs: int) -> float:
    """Weight one anchor per stored class centre against paired training rows."""
    n_centres = int(n_centres)
    n_pairs = int(n_pairs)
    if n_centres < 0 or n_pairs < 1:
        raise ValueError("counts must have n_centres >= 0 and n_pairs >= 1")
    return float(n_centres) / float(n_pairs)

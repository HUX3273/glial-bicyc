"""Class-conditional support regularization for H6 feature transport.

The current-task pair loss identifies A on observed pairs, while A is also
applied to each stored old-class Gaussian. This module regularizes only the
variation of A's displacement within each old Gaussian. It uses the existing
QMC design and Gaussian sufficient statistics, with current labels used only
to count represented classes; it never uses images or label identities.
"""
from __future__ import annotations

import torch

from .pgq_state import safe_cholesky_pgq


def class_mass_weight(n_old: int, n_current: int) -> float:
    """Return the old-class share of the currently represented class mass."""
    n_old = max(0, int(n_old))
    n_current = max(0, int(n_current))
    total = n_old + n_current
    return float(n_old / total) if total else 0.0


def current_class_count(dataset) -> int:
    """Count distinct labels in the current-task dataset, without using IDs."""
    labels = getattr(dataset, "labels", None)
    if labels is None:
        raise ValueError("current-task dataset must expose labels")
    labels = torch.as_tensor(labels).reshape(-1)
    return int(torch.unique(labels).numel())


def pair_displacement_variance(x0: torch.Tensor, x1: torch.Tensor,
                               y0: torch.Tensor, y1: torch.Tensor,
                               eps: float = 1e-8) -> torch.Tensor:
    """Measure non-translation displacement over paired support points.

    If y = A(x) and A acts as a translation on a class support, then
    (y0 - x0) == (y1 - x1) and this dimensionless loss is zero. The
    denominator makes the quantity invariant to feature scale.
    """
    if x0.shape != x1.shape or x0.shape != y0.shape or x0.shape != y1.shape:
        raise ValueError("paired support inputs and outputs must have equal shapes")
    delta_difference = (y0 - x0) - (y1 - x1)
    input_difference = x0 - x1
    return delta_difference.square().mean() / input_difference.square().mean().clamp_min(eps)


class GaussianSupportPairStream:
    """Stream class-balanced pairs from old Gaussian QMC support.

    Each call maps two deterministic quadrature points for up to half the
    current batch size in old classes. Cursors advance over classes and over
    the existing QMC design, so training steps cover the stored support without
    materializing the full class-by-quadrature tensor.
    """

    def __init__(self, quadrature_state, means: torch.Tensor, covs: torch.Tensor):
        means = means.detach().float()
        covs = covs.detach().float().to(means.device)
        if means.ndim != 2 or covs.shape != (means.shape[0], means.shape[1], means.shape[1]):
            raise ValueError("old Gaussian means/covariances have incompatible shapes")
        if means.shape[0] == 0:
            raise ValueError("Gaussian support stream requires at least one old class")

        self.means = means
        self.standard = quadrature_state._Z_on(means.device).detach().float()
        if self.standard.ndim != 2 or self.standard.shape[1] != means.shape[1]:
            raise ValueError("quadrature design dimension does not match old Gaussian state")
        self.n_pairs = int(self.standard.shape[0]) // 2
        if self.n_pairs < 1:
            raise ValueError("quadrature design must contain at least two points")

        roots = [safe_cholesky_pgq(cov)[0].detach().float() for cov in covs]
        self.roots = torch.stack(roots, dim=0)
        self.class_cursor = 0
        self.pair_cursor = 0

    def loss(self, mapping, batch_size: int) -> torch.Tensor:
        """Return the within-class displacement-variance loss for this step."""
        n_classes = min(self.means.shape[0], max(1, int(batch_size) // 2))
        class_ids = (torch.arange(n_classes, device=self.means.device) + self.class_cursor)
        class_ids = class_ids.remainder(self.means.shape[0])

        q0 = self.pair_cursor
        q1 = q0 + self.n_pairs
        z0 = self.standard[q0].expand(n_classes, -1)
        z1 = self.standard[q1].expand(n_classes, -1)
        roots = self.roots[class_ids]
        x0 = self.means[class_ids] + torch.bmm(roots, z0.unsqueeze(-1)).squeeze(-1)
        x1 = self.means[class_ids] + torch.bmm(roots, z1.unsqueeze(-1)).squeeze(-1)
        y0 = mapping(x0)
        y1 = mapping(x1)

        self.class_cursor = (self.class_cursor + 1) % int(self.means.shape[0])
        self.pair_cursor = (self.pair_cursor + 1) % self.n_pairs
        return pair_displacement_variance(x0, x1, y0, y1)

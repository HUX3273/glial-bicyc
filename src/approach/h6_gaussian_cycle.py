"""Robust, class-balanced cycle constraints on stored Gaussian support."""
from __future__ import annotations

import torch


def has_gaussian_support(means: torch.Tensor, covs: torch.Tensor) -> bool:
    """Return whether the stored statistics contain at least one valid class."""
    if means.ndim != 2 or covs.ndim != 3:
        raise ValueError("Gaussian support stats must have shapes (C,S) and (C,S,S)")
    if covs.shape[0] != means.shape[0] or covs.shape[1:] != (means.shape[1], means.shape[1]):
        raise ValueError("Gaussian support covariances do not match means")
    return means.shape[0] > 0


def make_support_generator(seed: int, device) -> torch.Generator:
    """Create a private generator so support draws do not perturb training RNG."""
    generator = torch.Generator(device=device)
    generator.manual_seed(int(seed))
    return generator


def gaussian_support_cycle_loss(adapter, distiller, stats, generator,
                                projector=None) -> torch.Tensor:
    """Robustly estimate D(A(z)) = z over one draw from each stored Gaussian.

    Residuals are divided by each class's RMS feature scale, then passed through
    unit-threshold Huber loss. Near zero this is a scale-normalized quadratic;
    beyond one within-class RMS, its derivative is bounded. This prevents a
    poorly conditioned frozen inverse from dominating adapter updates.
    """
    means = stats["mu"]
    chol = stats["chol"]
    cov = stats["cov"]
    if not has_gaussian_support(means, cov):
        return means.new_zeros(())
    if chol.shape != cov.shape:
        raise ValueError("Gaussian support Cholesky factors do not match covariances")

    eps = torch.randn(means.shape, dtype=means.dtype, device=means.device,
                      generator=generator)
    support = means + torch.bmm(chol, eps.unsqueeze(-1)).squeeze(-1)
    mapped = adapter(support)
    recovered = distiller(mapped)
    if projector is not None:
        P = torch.as_tensor(projector, dtype=mapped.dtype, device=mapped.device)
        if P.shape != (mapped.shape[1], mapped.shape[1]):
            raise ValueError("LEBT projector must match the feature dimension")
        recovered = mapped + (recovered - mapped) @ P
    if recovered.shape != support.shape:
        raise ValueError("Gaussian support cycle changed feature shape")

    rms = torch.diagonal(cov, dim1=1, dim2=2).mean(dim=1).clamp_min(1e-8).sqrt()
    scaled = (recovered - support) / rms.unsqueeze(1)
    abs_scaled = scaled.abs()
    huber = torch.where(abs_scaled <= 1.0, 0.5 * scaled.square(), abs_scaled - 0.5)
    return huber.mean()

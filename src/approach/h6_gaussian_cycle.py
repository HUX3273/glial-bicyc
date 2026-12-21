"""Pointwise cycle support for exemplar-free Gaussian adapter fitting."""
from __future__ import annotations

import torch
import torch.nn.functional as F


def make_support_generator(seed: int, device) -> torch.Generator:
    """Create a private generator so support draws do not perturb training RNG."""
    generator = torch.Generator(device=device)
    generator.manual_seed(int(seed))
    return generator


def gaussian_support_cycle_loss(adapter, distiller, stats, generator,
                                projector=None) -> torch.Tensor:
    """Estimate D(A(z)) = z on one sample from each stored class Gaussian.

    The distiller's parameters are expected to be frozen by the caller. Its
    input Jacobian remains live so gradients update the adapter through D.
    When supplied, projector applies the same residual LEBT routing used by the
    H6 D path: v + (D(v) - v) P_D.
    """
    means = stats["mu"]
    chol = stats["chol"]
    if means.ndim != 2 or chol.ndim != 3:
        raise ValueError("Gaussian support stats must have shapes (C,S) and (C,S,S)")
    if chol.shape[0] != means.shape[0] or chol.shape[1:] != (means.shape[1], means.shape[1]):
        raise ValueError("Gaussian support Cholesky factors do not match means")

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
    return F.mse_loss(recovered, support)

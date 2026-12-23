"""C021: local-Jacobian Gaussian covariance transport for the real H6 A-map.

The QMC cloud still supplies the nonlinear mean pushforward.  Only its moment
closure for the covariance is replaced by a second-order delta-method closure
at the same stored class mean.  No task identity, protocol, images, or future
state is used; all Jacobians come from the already-trained boundary adapter.
"""
from __future__ import annotations

import torch


def jacobian_covariance(A_g, mean: torch.Tensor, cov: torch.Tensor):
    """Return ``J^T cov J`` for autograd's output-input Jacobian.

    ``torch.autograd.functional.jacobian`` returns ``J[o, i] = d A(x)_o / d x_i``.
    For the row-vector map ``y = x W + b``, it returns ``W``, so this evaluates
    exactly ``W cov W^T``.  The explicit autograd orientation avoids confusing
    this with a column-vector Jacobian convention.
    """
    if mean.ndim != 1 or cov.ndim != 2 or cov.shape != (mean.numel(), mean.numel()):
        raise ValueError("mean/covariance shapes are incompatible")
    # Statistics may arrive from a no_grad transport block; autograd's
    # functional Jacobian is evaluated in an explicit grad-enabled region.
    mu = mean.detach().float()
    sigma = cov.detach().to(device=mu.device, dtype=torch.float32)
    if not (torch.isfinite(mu).all() and torch.isfinite(sigma).all()):
        raise RuntimeError("non-finite Gaussian input to Jacobian transport")
    sigma = 0.5 * (sigma + sigma.t())

    def one(x):
        out = A_g(x.unsqueeze(0))
        if out.ndim != 2 or out.shape != (1, mu.numel()):
            raise RuntimeError("A_g must preserve the Gaussian feature dimension")
        return out.squeeze(0)

    # Do not wrap this in no_grad: the derivative is taken with respect to the
    # mean input, not with respect to any adapter parameter.
    with torch.enable_grad():
        mu = mu.requires_grad_(True)
        jac_output_input = torch.autograd.functional.jacobian(
            one, mu, create_graph=False, strict=True, vectorize=False)
    jac = jac_output_input.contiguous()
    if not torch.isfinite(jac).all():
        raise RuntimeError("non-finite local Jacobian")
    transported = jac.t() @ sigma @ jac
    transported = 0.5 * (transported + transported.t())
    if not torch.isfinite(transported).all():
        raise RuntimeError("non-finite Jacobian covariance")
    # The algebraic congruence is PSD.  Reject material numerical loss of PSD
    # rather than silently introducing an arbitrary eigenvalue correction.
    ev = torch.linalg.eigvalsh(transported)
    if float(ev.min()) < -1e-4 * max(float(ev.max()), 1.0):
        raise RuntimeError("Jacobian covariance lost positive semidefiniteness")
    diagnostics = {
        "jac_fro_norm": float(jac.norm()),
        "trace": float(torch.diagonal(transported).sum()),
    }
    return transported.to(dtype=cov.dtype), diagnostics


def covariance_transport_stats(transported: torch.Tensor, empirical: torch.Tensor):
    """Mechanism-specific effect and closure-discrepancy telemetry."""
    new = transported.detach().float()
    old = empirical.detach().to(device=new.device, dtype=torch.float32)
    if not (torch.isfinite(new).all() and torch.isfinite(old).all()):
        raise RuntimeError("non-finite covariance diagnostic")
    tr_new = float(torch.diagonal(new).sum())
    tr_old = float(torch.diagonal(old).sum())
    if tr_new <= 0.0 or tr_old <= 0.0:
        raise RuntimeError("non-positive transported covariance trace")
    shape_new = new / tr_new
    shape_old = old / tr_old
    return {
        "trace_ratio": tr_new / tr_old,
        "shape_l1": float((shape_new - shape_old).abs().sum()),
        "relative_fro": float((new - old).norm() / old.norm().clamp_min(1e-12)),
        "new_trace": tr_new,
        "empirical_trace": tr_old,
    }


class BoundaryAccumulator:
    """Numerical summaries for one existing pgq adapt diagnostic record."""

    def __init__(self):
        self.count = 0
        self.nonzero = 0
        self.trace_ratio_sum = 0.0
        self.shape_l1_sum = 0.0
        self.relative_fro_sum = 0.0
        self.new_trace_sum = 0.0
        self.empirical_trace_sum = 0.0

    def update(self, stats):
        self.count += 1
        self.nonzero += int(stats["shape_l1"] > 1e-8)
        self.trace_ratio_sum += stats["trace_ratio"]
        self.shape_l1_sum += stats["shape_l1"]
        self.relative_fro_sum += stats["relative_fro"]
        self.new_trace_sum += stats["new_trace"]
        self.empirical_trace_sum += stats["empirical_trace"]

    def as_dict(self):
        n = max(self.count, 1)
        return {
            "h6_jacobian_cov_count": self.count,
            "h6_jacobian_cov_nonzero": self.nonzero,
            "h6_jacobian_trace_ratio_mean": self.trace_ratio_sum / n,
            "h6_jacobian_shape_l1_mean": self.shape_l1_sum / n,
            "h6_jacobian_relative_fro_mean": self.relative_fro_sum / n,
            "h6_jacobian_new_trace_mean": self.new_trace_sum / n,
            "h6_jacobian_empirical_trace_mean": self.empirical_trace_sum / n,
        }

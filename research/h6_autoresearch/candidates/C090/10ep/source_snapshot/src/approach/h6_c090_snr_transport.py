"""C090 SPTR: support SNR-preserving boundary transport refit.

Scientific object
-----------------
At every task boundary the stored old-class Gaussians are transported through
the current-task adapter map ``A`` (``bicyc_lebt._adapt_routed`` after LEBT
onset and ``_adapt_unrouted_quadrature`` before onset).  The adapter is fit on
current-task image pairs ``(old_model(x), model(x))``; the stored old-class
support lies off that paired support.  A nonlinear MLP extrapolated to the old
Gaussians can stretch within-class directions much more than the class-mean
separations: C076's 200ep diagnostics measured within-class scatter growth
~13x against between-class scatter growth ~1.6x and an old-class
between/within SNR fall from 0.63 to 0.19.

The parent refit objective constrains neither the local covariance dilation nor
its ratio to the between-class scale.  SPTR adds one scale-free, one-sided
support SNR-preservation penalty to the refit loss:

    s_b(A)   = ||A(M) - mean_c A(M_c)||_F^2 / ||M - mean_c M_c||_F^2
    s_w,c(A) = mean_k ||A(mu_c + L_c eps_k) - A(mu_c)||^2 / ||L_c eps_k||^2
    r_c      = s_w,c(A) / s_b(A)                (s_b detached as the reference)
    L_SNR    = mean_c [ relu(log r_c) ]^2

where ``M`` are the stored old-class means and ``L_c L_c^T = Sigma_c + jitter I``
is the Cholesky factor of each stored old-class covariance.  The expectation is
estimated with deterministic antithetic Gaussian probes drawn from a local
fixed-seed generator (no global RNG consumption, no exemplar replay).  The
penalty is zero (value and gradient) whenever within-class covariance does not
dilate faster than the between-class scale, and its gradient only reduces
excess within-class dilation because ``s_b`` is detached.  The penalty is
weighted by the current-task feature second moment (per-coordinate variance)
so its strength is dimensionless relative to the refit MSE as feature norms
grow.  It is computed from stored Gaussians available at the boundary and
affects only the current boundary refit; no cross-batch cache or versioned
window state is introduced.
"""
from __future__ import annotations

import math
import os
from typing import Dict, Optional, Tuple

import torch
import torch.nn.functional as F

ENV_KILL = "GLIA_H6_C090_SNR_TRANSPORT"
LAMBDA_SNR = 0.5
PROBE_PAIRS = 4
MAX_CLASSES_PER_BATCH = 8
PROBE_SEED = 1993
JITTER_REL = 1e-4


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the flag and env allows it."""
    if str(os.environ.get(ENV_KILL, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_support_snr_transport_refit", False))


@torch.no_grad()
def probe_eps_bank(n_classes: int, dim: int, device) -> torch.Tensor:
    """Deterministic antithetic standard-normal probes [C, 2*P, S]."""
    n_classes = int(n_classes)
    dim = int(dim)
    if n_classes < 1 or dim < 1:
        raise ValueError("n_classes and dim must be positive")
    gen = torch.Generator()
    gen.manual_seed(PROBE_SEED)
    half = torch.randn((n_classes, PROBE_PAIRS, dim), generator=gen, dtype=torch.float32)
    bank = torch.cat([half, -half], dim=1)
    return bank.to(device=device, dtype=torch.float32)


def select_classes(n_classes: int, step: int, device) -> torch.Tensor:
    """Deterministic rotating subset of at most MAX_CLASSES_PER_BATCH classes."""
    n_classes = int(n_classes)
    k = max(1, min(MAX_CLASSES_PER_BATCH, n_classes))
    offset = (int(step) * MAX_CLASSES_PER_BATCH) % n_classes
    return ((torch.arange(k, device=device) + offset) % n_classes).long()


def snr_penalty(
    map_fn,
    old_means: torch.Tensor,
    old_covs: torch.Tensor,
    feature_var: torch.Tensor,
    class_indices: torch.Tensor,
    eps_bank: torch.Tensor,
    lambda_snr: float = LAMBDA_SNR,
) -> Tuple[Optional[torch.Tensor], Dict[str, float]]:
    """Return (penalty_loss, stats).  Returns (None, stats) on invalid input.

    ``map_fn`` is the boundary transport map (raw adapter or the P_A-routed
    ``A_g`` wrapper).  ``old_means`` [C,S] and ``old_covs`` [C,S,S] are the
    stored pre-boundary Gaussians.  ``feature_var`` is the detached
    per-coordinate second moment of the current-task target features.
    """
    stats: Dict[str, float] = {
        "valid": 0.0, "n_classes": 0.0, "s_b": 0.0, "s_w_mean": 0.0,
        "ratio_mean": 0.0, "ratio_max": 0.0, "pen": 0.0,
    }
    means = old_means.detach().float()
    covs = old_covs.detach().float()
    if means.ndim != 2 or covs.ndim != 3 or means.shape[0] < 2:
        return None, stats
    if covs.shape[0] < means.shape[0] or covs.shape[1:] != (means.shape[1], means.shape[1]):
        return None, stats
    if not (torch.isfinite(means).all() and torch.isfinite(covs).all()):
        return None, stats
    S = int(means.shape[1])
    C = int(means.shape[0])
    idx = class_indices.to(device=means.device, dtype=torch.long)
    if idx.numel() == 0 or int(idx.min()) < 0 or int(idx.max()) >= C:
        return None, stats

    mapped_means = map_fn(means)
    mc = means - means.mean(dim=0, keepdim=True)
    yc = mapped_means - mapped_means.mean(dim=0, keepdim=True)
    den_b = mc.pow(2).sum().clamp_min(1e-12)
    s_b = yc.pow(2).sum() / den_b
    if not bool(torch.isfinite(s_b).all()):
        return None, stats

    mu = means[idx]
    cov = covs[idx]
    cov = 0.5 * (cov + cov.transpose(1, 2))
    diag = torch.diagonal(cov, dim1=1, dim2=2)
    jitter = (JITTER_REL * diag.mean(dim=1, keepdim=True).clamp_min(1e-8) + 1e-8)
    eye = torch.eye(S, device=cov.device, dtype=cov.dtype).unsqueeze(0)
    try:
        chol = torch.linalg.cholesky(cov + jitter.unsqueeze(-1) * eye)
    except Exception:
        return None, stats

    eps = eps_bank[idx].to(device=means.device, dtype=torch.float32)
    src = torch.einsum("kps,kts->kpt", eps, chol)          # [k, 2P, S]
    K = int(src.shape[1])
    probes = (mu.unsqueeze(1) + src).reshape(-1, S)
    mapped_probes = map_fn(probes).reshape(idx.numel(), K, S)
    y0 = mapped_means[idx]
    delta = mapped_probes - y0.unsqueeze(1)
    # Per-probe ratio ||delta||^2 / ||src||^2 is exactly 1 for the identity map
    # and exactly c^2 for a global scale c (cancelled by s_b), so the estimator
    # has no finite-probe bias on the no-dilation null hypothesis.
    src_sq = src.pow(2).sum(dim=-1).clamp_min(1e-8)
    delta_sq = delta.pow(2).sum(dim=-1)
    s_w = (delta_sq / src_sq).mean(dim=1)                  # [k]
    s_b_ref = s_b.detach().clamp_min(1e-12)
    ratio = s_w / s_b_ref
    if not bool(torch.isfinite(ratio).all()):
        return None, stats
    log_r = torch.log(ratio.clamp_min(1e-12))
    pen_vec = F.relu(log_r).pow(2)
    pen = pen_vec.mean()
    if not bool(torch.isfinite(pen).all()):
        return None, stats
    loss = float(lambda_snr) * feature_var.detach().float() * pen
    stats.update({
        "valid": 1.0,
        "n_classes": float(idx.numel()),
        "s_b": float(s_b.detach()),
        "s_w_mean": float(s_w.detach().mean()),
        "ratio_mean": float(ratio.detach().mean()),
        "ratio_max": float(ratio.detach().max()),
        "pen": float(pen.detach()),
    })
    return loss, stats

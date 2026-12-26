"""C055 USIA: unit-sphere spectral isotropy anti-collapse for H6-AR.

Parent backbone anti-collapse (``approach.bicyc.loss_ac``) is a canonical-coordinate
Cholesky hinge on unnormalized features:

    loss_ac(F) = -(1/D) mean_k min(L_kk, beta),  L = chol(Cov(F) + 1e-6 I), beta = 1.0.

It is basis-order dependent, aims at an absolute variance floor beta=1 that mixes radial
feature-norm variance with tangent variance, has zero gradient once every L_kk >= beta, and
contains 1/L_kk Cholesky-backprop factors below beta (singular covariances can fail).

USIA replaces it on LEBT-active backbone steps with a dimensionless, rotation-equivariant
spectral isotropy penalty on the normalized feature covariance:

    r = sqrt(mean(F^2)).detach(),   Z = F / r,   S = Cov(Z),
    M = D * S / (tr(S) + eps),      L_USIA = -(gain / D) log det(I + M),  eps = 1e-6.

Properties: tr(M) <= D and mean eigenvalue tr(M)/D <= 1; phi(lambda) = -log(1+lambda) is
strictly convex, so under fixed trace the objective is minimized uniquely at equal eigenvalues
(isotropy) without increasing total trace beyond the normalized-RMS budget; orthogonal
rotations leave the value invariant; positive scaling leaves the value invariant and scales
the gradient by 1/c; dL/dM = -(gain/D)(I+M)^{-1} has eigenvalues in [-gain/D, 0] because I+M
has eigenvalues >= 1, so the gradient is bounded and finite for every PSD S (including zero /
constant / rank-1 features; no Cholesky).  The relative floor eps=1e-6 caps noise amplification
on constant features whose centered covariance is pure fp32 rounding (~1e-13).
"""
from __future__ import annotations

import torch


def usia_enabled(cfg, lebt_active) -> bool:
    """True iff USIA is requested on an H6 config and the LEBT path is live."""
    if cfg is None or not bool(lebt_active):
        return False
    return bool(getattr(cfg, "use_unit_sphere_spectral_ac", False))


def unit_sphere_spectral_ac(features: torch.Tensor, gain: float = 3.0,
                            eps: float = 1e-6) -> torch.Tensor:
    """Return ``-(gain / D) * log det(I + M)`` for ``M = D*S/tr(S)`` on RMS-scaled features."""
    if features.ndim != 2 or features.shape[1] < 1:
        raise ValueError(
            "unit_sphere_spectral_ac expects a 2-D [B, D] feature batch, got %s"
            % (tuple(features.shape),))
    x = features.float()
    if not bool(torch.isfinite(x).all()):
        raise FloatingPointError("unit_sphere_spectral_ac received non-finite features")
    if x.shape[0] < 2:
        return x.sum() * 0.0
    rms = x.detach().pow(2).mean().sqrt().clamp_min(1e-8)
    z = x / rms
    zc = z - z.mean(dim=0, keepdim=True)
    s = (zc.transpose(0, 1) @ zc) / float(x.shape[0] - 1)
    d = int(x.shape[1])
    tr = torch.diagonal(s).sum()
    m = s * (float(d) / (tr + eps))
    m = 0.5 * (m + m.transpose(0, 1))
    eye = torch.eye(d, device=m.device, dtype=m.dtype)
    sign, logdet = torch.linalg.slogdet(eye + m)
    if float(sign.detach()) <= 0.0 or not bool(torch.isfinite(logdet.detach())):
        raise FloatingPointError("unit_sphere_spectral_ac produced invalid logdet")
    return float(gain) * (-logdet / float(d))


@torch.no_grad()
def unit_sphere_spectral_stats(features: torch.Tensor, eps: float = 1e-6) -> dict:
    """Detached diagnostics of the USIA covariance spectrum."""
    x = features.detach().float()
    rms = x.pow(2).mean().sqrt().clamp_min(1e-8)
    z = x / rms
    zc = z - z.mean(dim=0, keepdim=True)
    d = int(x.shape[1])
    if x.shape[0] >= 2:
        s = (zc.transpose(0, 1) @ zc) / float(x.shape[0] - 1)
    else:
        s = torch.zeros((d, d), device=x.device, dtype=x.dtype)
    tr = torch.diagonal(s).sum()
    m = s * (float(d) / (tr + eps))
    m = 0.5 * (m + m.transpose(0, 1))
    ev = torch.linalg.eigvalsh(m)
    mean_ev = ev.mean().clamp_min(1e-12)
    return {
        "rms_scale": float(rms.item()),
        "trace_s": float(tr.item()),
        "trace_s_over_d": float(tr.item()) / float(d),
        "eig_min": float(ev.min().item()),
        "eig_max": float(ev.max().item()),
        "eig_cv": float((ev.std(unbiased=False) / mean_ev).item()),
    }


def backbone_ac_term(features: torch.Tensor, beta: float, cfg, lebt_active,
                     parent_loss_ac):
    """Select USIA or the exact parent ``loss_ac``; returns ``(ac, used_usia)``."""
    if usia_enabled(cfg, lebt_active):
        gain = float(getattr(cfg, "unit_sphere_ac_gain", 3.0))
        return unit_sphere_spectral_ac(features, gain=gain), True
    loss, _det = parent_loss_ac(features, beta)
    return loss, False

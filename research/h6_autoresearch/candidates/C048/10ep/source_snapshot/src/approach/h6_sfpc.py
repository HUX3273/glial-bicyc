# -*- coding: utf-8 -*-
"""C048 — Spherical Fréchet Prototype Closure (SFPC).

The canonical official readout (``bicyc.Appr.eval``) never consumes raw prototype
coordinates: it L2-normalizes both the features and the stored class means and
compares them on the unit sphere by the Mahalanobis quadratic form. H6,
however, stores the **Euclidean empirical mean** of the mapped quadrature cloud
``Y_i = A_g(X_c)`` (and, at birth, the Euclidean mean of the class features).
The single unit vector minimising the mean squared chordal distance

    f(m) = (1/N) * sum_i ||u_i - m||^2,    u_i = Y_i / ||Y_i||

subject to ``||m|| = 1`` is the spherical Fréchet mean direction

    m* = s / ||s||,    s = (1/N) * sum_i u_i

(a one-line Lagrange-multiplier optimum on the sphere), which differs from
``normalize(mean_i Y_i)`` whenever the mapped cloud has radial norm
heterogeneity. That heterogeneity is systematically produced by H6: ``loss_ac``
pushes the adapter output's Cholesky diagonal upward, the nonlinear boundary
MLP stretches the pushforward off its current-task support, and multi-hop
transport grows the stored covariance trace.

SFPC stores ``mu_new = m* * ||mean_i Y_i||``: the readout consumes exactly the
chordal-optimal direction while the stored prototype norm is preserved. The
mapped cloud is never modified, so ``samples_new``, ``cov_raw_new``,
``self.covs`` and ``self.covs_raw`` stay bit-identical to the parent, and the
mechanism is a per-point radial-scale invariant of the prototype direction:
for any positive ``r_i``, ``direction_SFPC(r_i Y_i) = direction_SFPC(Y_i)``.

All arithmetic is float32; the helper fails closed on non-finite input, bad
shapes and a degenerate (antipodal / completely dispersed) direction, in which
case it returns the parent Euclidean mean and records a fallback.
"""
from __future__ import annotations

import torch
import torch.nn.functional as F

DEGENERATE_RESULTANT = 1e-6
EPS = 1e-12


def _row_norms(y: torch.Tensor) -> torch.Tensor:
    return torch.linalg.vector_norm(y, dim=-1)


def _safe_normalize_rows(y: torch.Tensor) -> torch.Tensor:
    norms = _row_norms(y)
    return y / norms.clamp_min(EPS).unsqueeze(-1)


def spherical_barycenter_prototype(samples_new: torch.Tensor, eps: float = EPS):
    """Return ``(mu_new, meta)`` for the spherical Fréchet prototype closure.

    ``samples_new`` is the mapped quadrature cloud ``Y`` ([N, S]). ``mu_new``
    has the parent prototype norm ``||mean_i Y_i||`` and the spherical Fréchet
    mean direction ``normalize(mean_i normalize(Y_i))``, which is the exact
    minimiser of the mean squared chordal distance on the unit sphere. ``meta``
    reports the applied flag, fallback flag, angular correction (degrees) versus
    the parent direction, the radial coefficient of variation of ``||Y_i||`` and
    the mean resultant length ``||s||``.
    """
    if samples_new.ndim != 2:
        raise ValueError("spherical closure expects a two-dimensional [N,S] cloud")
    if samples_new.shape[0] < 2 or samples_new.shape[1] < 1:
        raise ValueError("spherical closure expects N >= 2 and S >= 1")
    y = samples_new.detach().float()
    if not torch.isfinite(y).all():
        raise RuntimeError("non-finite mapped cloud passed to spherical closure")
    norms = _row_norms(y)
    radial_mean = float(norms.mean())
    radial_std = float(norms.std())
    radial_cv = radial_std / max(radial_mean, EPS)
    y_unit = _safe_normalize_rows(y)
    s = y_unit.mean(dim=0)
    s_norm = float(torch.linalg.vector_norm(s))
    mu_euclid = y.mean(dim=0)
    mu_norm = float(torch.linalg.vector_norm(mu_euclid))
    if mu_norm <= eps:
        return mu_euclid, {
            "applied": 0,
            "fallback": 1,
            "mean_angle_deg": 0.0,
            "max_angle_deg": 0.0,
            "radial_cv": radial_cv,
            "mean_resultant_length": s_norm,
            "mean_norm_ratio": 1.0,
        }
    if s_norm <= DEGENERATE_RESULTANT:
        mu_dir = F.normalize(mu_euclid, dim=-1, eps=eps)
        fallback = 1
    else:
        mu_dir = s / torch.clamp(torch.as_tensor(s_norm, dtype=torch.float32,
                                                 device=y.device), min=EPS)
        fallback = 0
    mu_new = mu_dir * torch.clamp(torch.as_tensor(mu_norm, dtype=torch.float32,
                                                 device=y.device), min=eps)
    euclid_dir = F.normalize(mu_euclid, dim=-1, eps=eps)
    cos = float(torch.dot(mu_dir, euclid_dir))
    cos = max(-1.0, min(1.0, cos))
    angle_deg = float(torch.acos(torch.tensor(cos, dtype=torch.float64)) *
                      (180.0 / torch.pi))
    return mu_new, {
        "applied": 1,
        "fallback": fallback,
        "mean_angle_deg": angle_deg,
        "max_angle_deg": angle_deg,
        "radial_cv": radial_cv,
        "mean_resultant_length": s_norm,
        "mean_norm_ratio": 1.0,
    }

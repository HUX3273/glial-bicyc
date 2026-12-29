# -*- coding: utf-8 -*-
"""C112 TLGC — tangent-linear Gaussian closure for old-class moment transport.

Scientific object
-----------------
H6-AR keeps every stored old-class prototype as a Gaussian ``(mu_c, Sigma_c)``
in the current feature frame.  At each task boundary the boundary adapter
``A_g = ctl.wrap(adapter, 'A')`` (a residual MLP under the spectral mask P_A)
moves that memory.  The parent closure draws a deterministic QMC cloud
``X = mu_c + Z L_c^T``, maps ``Y = A_g(X)`` and writes the sample moments

    mu'_c    = mean(Y)
    Sigma'_c = cov(Y).

For a nonlinear map the moment-matched pushforward equals the first-order
tangent map plus curvature terms.  Writing ``A_g(x) = A_g(mu) + J (x - mu) +
r(x)`` around the class centre gives

    mean(Y)  = A_g(mu) + E[r(X)]
    cov(Y)   = J Sigma J^T + Cov(r(X)) + cross terms.

The curvature/dispersion terms are re-created at every hop, so along the
15-19 transport hops of P3 the Gaussian closure systematically adds a
non-negative dispersion term to the stored covariances and a Jensen drift to
the stored centres relative to the tangent flow.  The canonical readout
consumes the stored precision (built from the stored covariances) and the
normalised prototype directions (built from the stored centres), so a
compounding closure bias is a coherent long-horizon error source.

TLGC replaces the closure rule itself by the tangent-linear (extended-Kalman)
closure at the class centre:

    mu'_c    = A_g(mu_c)
    Sigma'_c = sym( J_c Sigma_c J_c^T ),   J_c = dA_g/dz |_{mu_c}.

This closure composes exactly for the first-order flow: the Jacobian of
``A_2 o A_1`` is ``J_2(A_1(mu)) J_1(mu)``, so the covariance carried through
the chain is the tangent congruence of the composed map with no per-hop
curvature dispersion and no Monte-Carlo moment noise.  The QMC pushforward
is still evaluated for telemetry (closure innovation) but no longer defines
the stored state.

No task index, protocol literal, label, future information or new parameter
enters.  With the flag off the parent is reproduced bit-for-bit: no Jacobian,
no autograd call and no change of any stored value.
"""
from __future__ import annotations

import math
import os
from typing import Dict, Optional, Tuple

import torch

ENV_FLAG = "GLIA_H6_C112"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the TLGC flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_tangent_linear_closure", False))


def _sym(mat: torch.Tensor) -> torch.Tensor:
    return 0.5 * (mat + mat.transpose(-1, -2))


@torch.no_grad()
def tangent_jacobian(map_fn, mu: torch.Tensor) -> torch.Tensor:
    """Exact Jacobian ``d map_fn / dz`` at ``mu`` as a ``[S, S]`` matrix.

    Row ``i`` is the gradient of output coordinate ``i`` with respect to the
    input vector, i.e. ``J[i, j] = d y_i / d z_j``.  The map is evaluated on a
    detached, grad-enabled copy of ``mu`` in float32; autograd.grad populates
    no parameter ``.grad`` field and leaves the adapter parameters untouched.
    """
    mu_d = mu.detach().to(dtype=torch.float32).reshape(-1)
    S = int(mu_d.numel())
    if S < 1:
        raise ValueError("tangent_jacobian requires a non-empty feature vector")
    with torch.enable_grad():
        x = mu_d.clone().requires_grad_(True)
        y = map_fn(x.unsqueeze(0)).reshape(-1)
        if int(y.numel()) != S:
            raise ValueError(
                f"transport map changed feature dimension: {S} -> {int(y.numel())}")
        rows = []
        for i in range(S):
            g = torch.autograd.grad(y[i], x, retain_graph=(i < S - 1),
                                    create_graph=False, only_inputs=True)[0]
            rows.append(g.detach().reshape(S))
    J = torch.stack(rows, dim=0)
    if not bool(torch.isfinite(J).all().item()):
        raise RuntimeError("C112 tangent_jacobian produced non-finite entries")
    return J


@torch.no_grad()
def tangent_linear_moments(map_fn, mu: torch.Tensor, cov: torch.Tensor
                           ) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """Tangent-linear Gaussian closure ``(A(mu), sym(J Sigma J^T), J)``."""
    mu_new = map_fn(mu.detach().to(dtype=torch.float32).unsqueeze(0)).reshape(-1)
    if not bool(torch.isfinite(mu_new).all().item()):
        raise RuntimeError("C112 tangent-linear mean is non-finite")
    J = tangent_jacobian(map_fn, mu)
    cov_s = _sym(cov.detach().to(dtype=torch.float32))
    cov_new = _sym(J @ cov_s @ J.t())
    if not bool(torch.isfinite(cov_new).all().item()):
        raise RuntimeError("C112 tangent-linear covariance is non-finite")
    return mu_new.detach(), cov_new.detach(), J.detach()


@torch.no_grad()
def closure_innovation(mu_tl: torch.Tensor, cov_tl: torch.Tensor,
                       mu_cloud: torch.Tensor, cov_cloud: torch.Tensor
                       ) -> Dict[str, float]:
    """Relative discrepancy between the tangent-linear and QMC cloud moments."""
    eps = 1e-12
    mu_tl_f = mu_tl.detach().float()
    mu_cl_f = mu_cloud.detach().float()
    cov_tl_f = _sym(cov_tl.detach().float())
    cov_cl_f = _sym(cov_cloud.detach().float())
    dm = float((mu_tl_f - mu_cl_f).norm() / max(float(mu_tl_f.norm()), eps))
    dc = float((cov_tl_f - cov_cl_f).norm() / max(float(cov_tl_f.norm()), eps))
    tr_tl = float(torch.diagonal(cov_tl_f).sum())
    tr_cl = float(torch.diagonal(cov_cl_f).sum())
    tr_ratio = tr_cl / max(tr_tl, eps)
    return {"mu_innov": dm, "cov_rel": dc, "trace_ratio": tr_ratio}


class TLGStats:
    """Per-boundary telemetry accumulator for the TLGC closure."""

    def __init__(self):
        self.classes = 0
        self.mu_sum = 0.0
        self.mu_max = 0.0
        self.cov_sum = 0.0
        self.cov_max = 0.0
        self.tr_sum = 0.0
        self.tr_max = 0.0
        self.tr_min = float("inf")

    def update(self, innov: Dict[str, float]) -> None:
        self.classes += 1
        self.mu_sum += float(innov["mu_innov"])
        self.mu_max = max(self.mu_max, float(innov["mu_innov"]))
        self.cov_sum += float(innov["cov_rel"])
        self.cov_max = max(self.cov_max, float(innov["cov_rel"]))
        self.tr_sum += float(innov["trace_ratio"])
        self.tr_max = max(self.tr_max, float(innov["trace_ratio"]))
        self.tr_min = min(self.tr_min, float(innov["trace_ratio"]))

    def record(self, task: int, epochs: int) -> Dict[str, float]:
        n = max(1, int(self.classes))
        tr_min = self.tr_min if self.classes > 0 else 0.0
        return {
            "event": "h6_c112_tlgc",
            "phase": "boundary_transport",
            "task": int(task),
            "c112_refit_epochs": int(epochs),
            "c112_classes": int(self.classes),
            "c112_mu_innov_mean": float(self.mu_sum / n),
            "c112_mu_innov_max": float(self.mu_max),
            "c112_cov_rel_mean": float(self.cov_sum / n),
            "c112_cov_rel_max": float(self.cov_max),
            "c112_trace_ratio_mean": float(self.tr_sum / n),
            "c112_trace_ratio_min": float(tr_min),
            "c112_trace_ratio_max": float(self.tr_max),
        }

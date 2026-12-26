# -*- coding: utf-8 -*-
"""C049 — Fisher-Metric Routing Profile (FMRP) for LEBT old-space routing.

The H6-AR configuration selects ``spectral_basis_mode == "whitened_centers_fisher"``.
In the active ``LEBTController.build`` path this label is passed to
``H6InvariantHooks.discriminative_old_basis`` without ``grad_z``, and
``build_full_discriminative_basis`` only enters an ``efm_grad`` branch when
``grad_z`` is present. The actual returned ``U_old`` on this active path is
therefore the Euclidean-orthonormal eigenbasis of the *unwhitened* between-class
scatter ``S_b = Mc^T Mc / C`` (rank chosen by its participation ratio), while
``whitened_centers_fisher_basis`` itself is not dispatched. The consolidation
strength ``ca_old`` is computed from ``v_old = diag(U_old^T C_slow U_old)``, the
raw within-class covariance energy.

FMRP keeps the actual returned ``U_old`` columns and the basis rank unchanged
and re-scores each actual column by discriminability in the within-class
whitened metric ``A = S_w + (reg_rel*tr(S_w)/D + eps)I``:

* For each actual returned orthonormal column ``u_j`` compute the Fisher
  Rayleigh quotient in the metric ``A``:

      r_j = (u_j^T S_b u_j) / (u_j^T A u_j),
      S_b = (1/C) sum_c (mu_c - mu_bar)(mu_c - mu_bar)^T.

  Evaluating on the actual returned columns (rather than trusting eigenvalue
  order after an SVD of a generalized eigenvector matrix) guarantees every
  weight belongs to its own column and is independent of which basis
  construction produced ``U_old``.
* Current-task energy in the same metric.  A raw projection ``q^T z`` corresponds
  to the unit whitened direction ``L^T q / ||L^T q||`` in coordinates ``y = L^{-1} z``
  (since ``z = L y``), so the current-task energy along mode ``j`` is

      g_j = Var(z^T u_j) / (u_j^T A u_j).

Both ``r_j / sum(r)`` and ``g_j / sum(g)`` are dimensionless and sum to one, so
``_overlap(g_norm, r_norm)`` compares like with like.  No task index, protocol
label or future information enters; all tensors are fp32 and state-free.
"""
from __future__ import annotations

import torch


DEFAULT_REG_REL = 0.05


def _validate_inputs(centres: torch.Tensor, covs: torch.Tensor, U: torch.Tensor) -> None:
    if centres.ndim != 2 or covs.ndim != 3 or U.ndim != 2:
        raise ValueError("FMRP expects centres [C,S], covs [C,S,S], U [S,D]")
    C, D = centres.shape
    if C < 2:
        raise ValueError("FMRP needs at least two class centres")
    if covs.shape[0] < C or covs.shape[1] != D or covs.shape[2] != D:
        raise ValueError(f"FMRP cov shape mismatch: {tuple(covs.shape)} vs C={C}, D={D}")
    if U.shape != (D, D):
        raise ValueError(f"FMRP basis must be square [D,D], got {tuple(U.shape)}")
    if not (torch.isfinite(centres).all() and torch.isfinite(covs).all()
            and torch.isfinite(U).all()):
        raise ValueError("FMRP input contains non-finite tensors")


@torch.no_grad()
def whitened_fisher_metric(covs: torch.Tensor, reg_rel: float = DEFAULT_REG_REL):
    """Return (A, L, trace_Sw) for A = S_w + (reg_rel*tr(S_w)/D + 1e-6)*I."""
    D = int(covs.shape[-1])
    Sw = 0.5 * (covs.detach().float().mean(0) + covs.detach().float().mean(0).transpose(0, 1))
    tr_sw = float(torch.diagonal(Sw).sum().clamp_min(1e-12).item())
    reg = float(reg_rel) * tr_sw / float(max(D, 1))
    eye = torch.eye(D, device=covs.device, dtype=torch.float32)
    A = 0.5 * (Sw + Sw.t()) + (reg + 1e-6) * eye
    L = None
    for i in range(6):
        try:
            L = torch.linalg.cholesky(A + (10.0 ** i) * 1e-6 * eye)
            break
        except Exception:
            L = None
    if L is None:
        raise RuntimeError("FMRP whitened Fisher metric is not positive definite")
    # Recover the matrix that actually admits L (include any extra jitter).
    L_eff = L @ L.t()
    A_eff = 0.5 * (L_eff + L_eff.t())
    return A_eff, L, tr_sw


@torch.no_grad()
def fisher_rayleigh_profile(centres: torch.Tensor, covs: torch.Tensor,
                            U: torch.Tensor, reg_rel: float = DEFAULT_REG_REL) -> dict:
    """Per-column Fisher Rayleigh quotients on the exact returned columns of U."""
    _validate_inputs(centres, covs, U)
    mu = centres.detach().float()
    C, D = mu.shape
    Ub = U.detach().float().to(device=mu.device)
    cov_sym = 0.5 * (covs.detach().float()[:C] + covs.detach().float()[:C].transpose(-1, -2))
    A, L, tr_sw = whitened_fisher_metric(cov_sym, reg_rel)
    Mc = mu - mu.mean(0, keepdim=True)
    Sb = (Mc.t() @ Mc) / float(C)
    num = (Mc @ Ub).pow(2).mean(0)
    den = (Ub * (A @ Ub)).sum(0).clamp_min(1e-12)
    raw = (num / den).clamp_min(0.0)
    total = raw.sum().clamp_min(1e-12)
    pnorm = raw / total
    orth_err = float((Ub.t() @ Ub - torch.eye(D, device=Ub.device)).abs().max().item())
    cond_est = float(den.max().item() / den.min().clamp_min(1e-12).item())
    top = torch.topk(raw, k=min(5, D)).values
    stats = {
        "fmrp_profile_sum": float(raw.sum().item()),
        "fmrp_profile_norm_sum": float(pnorm.sum().item()),
        "fmrp_profile_max": float(raw.max().item()),
        "fmrp_profile_min": float(raw.min().item()),
        "fmrp_profile_top5": [float(x) for x in top],
        "fmrp_orth_error": orth_err,
        "fmrp_den_spread": cond_est,
        "fmrp_Sw_trace": float(tr_sw),
        "fmrp_reg": float(reg_rel) * float(tr_sw) / float(max(D, 1)),
    }
    return {
        "profile_norm": pnorm,
        "profile": raw,
        "A": A,
        "L": L,
        "num": num,
        "den": den,
        "stats": stats,
    }


@torch.no_grad()
def whitened_current_profile(Z: torch.Tensor, U: torch.Tensor, A: torch.Tensor) -> dict:
    """Current-task variance per mode divided by the mode's A-metric norm."""
    if Z.ndim != 2 or Z.shape[1] != A.shape[0]:
        raise ValueError(f"FMRP current features shape mismatch: {tuple(Z.shape)}")
    if U.shape != (A.shape[0], A.shape[0]):
        raise ValueError(f"FMRP U shape mismatch: {tuple(U.shape)}")
    if not (torch.isfinite(Z).all() and torch.isfinite(U).all() and torch.isfinite(A).all()):
        raise ValueError("FMRP current-profile input contains non-finite tensors")
    Zf = Z.detach().float()
    Zc = Zf - Zf.mean(0, keepdim=True)
    Uf = U.detach().float().to(device=Zf.device)
    proj_var = ((Zc @ Uf) ** 2).mean(0)
    den = (Uf * (A.to(device=Uf.device) @ Uf)).sum(0).clamp_min(1e-12)
    e = (proj_var / den).clamp_min(0.0)
    en = e / e.sum().clamp_min(1e-12)
    return {"energy": e, "energy_norm": en, "proj_var": proj_var}

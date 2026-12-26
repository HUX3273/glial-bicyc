"""C058 OSCC: old-support cycle closure for the boundary-local A-map refit.

During backbone training the adapter ``A`` is trained jointly with the
new->old distiller ``D`` under the frozen weights ``lambda_bi`` (MSE on
current-task pairs) and ``lambda_cycle`` (cycle consistency
``A(stop(D(z_new))) ~ z_new``).  The boundary-local refit
(``bicyc_lebt.Appr._adapt_routed`` / ``_adapt_unrouted_quadrature``) keeps
only the current-task MSE (plus the small affine center anchor) and drops the
cycle term, leaving the map unconstrained on the stored old-class Gaussians
where it is actually applied.

This module supplies the deterministic old-support probe design, the
cycle-closure penalty ``||D_g(A_g(u)) - u||^2`` on probes drawn from the
stored old-class Gaussians, and the weight rule ``lambda_cycle / lambda_bi``
that mirrors the frozen joint objective's balance.  Pure functions only; the
caller owns the frozen distiller wrapper and the training loop.
"""
from __future__ import annotations

PROBE_SEED = 20261226
PROBE_PER_CLASS = 4
JITTER_REL = 1e-4


def support_cycle_enabled(cfg) -> bool:
    """True only when the H6 invariant config explicitly enables OSCC."""
    return bool(cfg is not None and getattr(cfg, "use_boundary_support_cycle", False))


def support_cycle_weight(lambda_cycle, lambda_bi) -> float:
    """Frozen joint-objective cycle:MSE balance ``lambda_cycle / lambda_bi``."""
    try:
        lb = float(lambda_bi)
        lc = float(lambda_cycle)
    except (TypeError, ValueError):
        return 0.0
    if not (lb == lb) or lb <= 0.0:  # NaN or non-positive
        return 0.0
    if not (lc == lc) or lc < 0.0:
        return 0.0
    return float(lc / lb)


def make_probe_design(n_per_class, S, dtype=None):
    """Deterministic antithetic standard-normal design (M, S), zero mean."""
    import torch
    m = int(n_per_class)
    s = int(S)
    if m <= 0 or s <= 0:
        raise ValueError(f"invalid probe design size M={m}, S={s}")
    dt = torch.float32 if dtype is None else dtype
    gen = torch.Generator(device="cpu").manual_seed(int(PROBE_SEED))
    half = (m + 1) // 2
    z = torch.randn(half, s, generator=gen, dtype=torch.float32)
    z = torch.cat([z, -z], dim=0)[:m]
    return z.to(dtype=dt)


def _safe_lower_cholesky(mats):
    """Batched lower Cholesky with per-matrix eigh clamp fallback."""
    import torch
    try:
        out = torch.linalg.cholesky(mats)
        if bool(torch.isfinite(out).all()):
            return out
    except RuntimeError:
        pass
    eye = torch.eye(mats.shape[-1], device=mats.device, dtype=mats.dtype)
    rows = []
    for c in range(int(mats.shape[0])):
        single = 0.5 * (mats[c] + mats[c].t())
        try:
            L = torch.linalg.cholesky(single)
            if not bool(torch.isfinite(L).all()):
                raise RuntimeError("non-finite cholesky")
        except RuntimeError:
            ev, vec = torch.linalg.eigh(single)
            ev = ev.clamp_min(1e-6)
            spd = (vec * ev.unsqueeze(0)) @ vec.t()
            L = torch.linalg.cholesky(0.5 * (spd + spd.t()) + 1e-8 * eye)
        rows.append(L)
    return torch.stack(rows, dim=0)


def build_support_probes(old_means, old_covs, n_per_class=PROBE_PER_CLASS,
                         jitter_rel=JITTER_REL):
    """Draw deterministic probes ``u_{c,l} = mu_c + z_l L_c`` from stored Gaussians.

    Returns ``(probes, meta)`` with ``probes`` of shape ``(C * M, S)`` detached
    on the stored-statistics device, or ``(None, None)`` for empty input.
    """
    import torch
    with torch.no_grad():
        means = torch.as_tensor(old_means).detach().float()
        covs = torch.as_tensor(old_covs).detach().float()
        if means.ndim != 2 or covs.ndim != 3:
            raise ValueError("old_means must be (C, S) and old_covs (C, S, S)")
        C, S = int(means.shape[0]), int(means.shape[1])
        if covs.shape[0] != C or covs.shape[1] != S or covs.shape[2] != S:
            raise ValueError("stored covariance shape does not match stored means")
        M = int(n_per_class)
        if C <= 0 or S <= 0 or M <= 0:
            return None, None
        if not bool(torch.isfinite(means).all() and torch.isfinite(covs).all()):
            raise ValueError("stored statistics must be finite")
        Z = make_probe_design(M, S).to(device=means.device)
        base = 0.5 * (covs + covs.transpose(1, 2))
        diag_mean = torch.diagonal(base, dim1=1, dim2=2).mean(dim=-1).clamp_min(1e-8)
        eye = torch.eye(S, device=means.device, dtype=torch.float32)
        jitter = float(jitter_rel) * diag_mean.view(C, 1, 1) + 1e-8
        L = _safe_lower_cholesky(base + jitter * eye)
        probes = means.unsqueeze(1) + torch.einsum(
            "ms,cst->cmt", Z, L.transpose(1, 2))
        probes = probes.reshape(C * M, S).detach()
        meta = {
            "n_classes": C,
            "n_per_class": M,
            "n_probes": C * M,
            "mean_within_var": float(diag_mean.mean().item()),
        }
        return probes, meta


def support_cycle_penalty(A_map, D_map, probes):
    """Mean squared old-support cycle residual ``||D_g(A_g(u)) - u||^2``.

    Gradients flow into ``A_map`` parameters and through ``D_map``'s input;
    ``D_map`` parameters are expected to be frozen by the caller.
    """
    mapped = A_map(probes)
    back = D_map(mapped)
    diff = back - probes
    loss = (diff * diff).mean()
    return loss, {"cycle_res": float(loss.detach().item())}


def support_cycle_residual(A_map, D_map, probes) -> float:
    """No-grad scalar cycle residual used for telemetry."""
    import torch
    with torch.no_grad():
        mapped = A_map(probes)
        back = D_map(mapped)
        return float(((back - probes) ** 2).mean().item())

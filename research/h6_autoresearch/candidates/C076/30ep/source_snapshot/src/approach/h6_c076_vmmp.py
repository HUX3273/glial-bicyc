# -*- coding: utf-8 -*-
"""C076 VMMP — view-matched two-component mixture prototypes.

H6-AR's ``create_distributions`` pools unflipped and flipped clean-view
features into one Gaussian per class.  VMMP keeps an auxiliary two-component
view state ``(mu_c^+, Sigma_c^+)`` / ``(mu_c^-, Sigma_c^-)``, transports both
components through each boundary A-map, and scores a query by matching each
of its two deterministic views to the corresponding component with the same
normalized Mahalanobis pipeline the canonical readout uses.

The helper is flag-gated by ``H6InvariantConfig.use_two_view_mixture_prototypes``
and ``GLIA_H6_VMMP=0``; when disabled the parent code path is untouched.
"""
from __future__ import annotations

import os

import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_VMMP"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the VMMP flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_two_view_mixture_prototypes", False))


@torch.no_grad()
def compute_view_moments(F0: torch.Tensor, F1: torch.Tensor, shrink_fn,
                         shrink: float = 0.0, diag: bool = False):
    """Per-view means/covariances for unflipped ``F0`` and flipped ``F1``.

    Returns ``(means [2,S], covs [2,S,S], covs_raw [2,S,S])`` where each view
    uses the same ``shrink_cov(cov_raw, shrink)`` processing as the parent
    newborn distribution write (and the optional ``diag`` strategy).
    """
    if F0.ndim != 2 or F1.ndim != 2 or F0.shape != F1.shape:
        raise ValueError(
            "compute_view_moments expects equal [n,S] tensors, got %s / %s" % (
                tuple(F0.shape), tuple(F1.shape)))
    if int(F0.shape[0]) < 2:
        raise ValueError("compute_view_moments requires n >= 2 samples per view")
    mu0 = F0.mean(dim=0)
    mu1 = F1.mean(dim=0)
    c0_raw = torch.cov(F0.T)
    c1_raw = torch.cov(F1.T)
    c0 = shrink_fn(c0_raw, shrink)
    c1 = shrink_fn(c1_raw, shrink)
    if diag:
        c0 = torch.diag(torch.diag(c0))
        c1 = torch.diag(torch.diag(c1))
    means = torch.stack([mu0, mu1], dim=0)
    covs = torch.stack([c0, c1], dim=0)
    covs_raw = torch.stack([c0_raw, c1_raw], dim=0)
    return means, covs, covs_raw


def append_view_state(existing_means, existing_covs, new_means, new_covs):
    """Append newborn view state ``[n_new,2,S]`` / ``[n_new,2,S,S]``."""
    if new_means.ndim != 3 or int(new_means.shape[1]) != 2:
        raise ValueError("new view means must be [n_new,2,S]")
    if new_covs.ndim != 4 or int(new_covs.shape[1]) != 2:
        raise ValueError("new view covs must be [n_new,2,S,S]")
    if existing_means is None or existing_covs is None or int(existing_means.shape[0]) == 0:
        return new_means.detach().clone(), new_covs.detach().clone()
    if existing_means.shape[1:] != new_means.shape[1:]:
        raise ValueError("existing/new view means shape mismatch")
    if existing_covs.shape[1:] != new_covs.shape[1:]:
        raise ValueError("existing/new view covs shape mismatch")
    return (torch.cat([existing_means, new_means], dim=0),
            torch.cat([existing_covs, new_covs], dim=0))


@torch.no_grad()
def snapshot_old_views(old_means: torch.Tensor, old_covs: torch.Tensor,
                       vm_means, vm_covs):
    """Return aligned old-class view state, duplicating pooled state if absent.

    The fallback keeps the ordering invariant and never modifies pooled state;
    fresh H6-AR runs always have the auxiliary state from task-0 birth.
    """
    n = int(old_means.shape[0])
    S = int(old_means.shape[1])
    if (vm_means is not None and vm_covs is not None
            and int(vm_means.shape[0]) >= n and int(vm_covs.shape[0]) >= n
            and tuple(vm_means.shape[1:]) == (2, S)
            and tuple(vm_covs.shape[1:]) == (2, S, S)):
        return vm_means[:n].detach().clone(), vm_covs[:n].detach().clone()
    return (old_means.unsqueeze(1).expand(-1, 2, -1).clone(),
            old_covs.unsqueeze(1).expand(-1, 2, -1, -1).clone())


@torch.no_grad()
def build_view_precisions(view_covs: torch.Tensor, shrink_fn, sym_fn,
                          norm_fn, normalize: bool):
    """Build per-view readout precisions with the exact parent pipeline.

    ``view_covs`` is ``[C,2,S,S]``.  Each matrix goes through
    ``sym(shrink_cov(Sigma, 3))``; if ``normalize`` the stack is passed through
    the parent ``norm_cov`` (correlation normalisation); finally inverted and
    reshaped back to ``[C,2,S,S]``.
    """
    if view_covs.ndim != 4 or int(view_covs.shape[1]) != 2:
        raise ValueError("view_covs must be [C,2,S,S]")
    C, V, S, _ = view_covs.shape
    flat = view_covs.reshape(C * V, S, S)
    processed = []
    for i in range(int(flat.shape[0])):
        processed.append(sym_fn(shrink_fn(flat[i], 3)))
    proc = torch.stack(processed, dim=0)
    if normalize:
        proc = norm_fn(proc)
    prec = torch.linalg.inv(proc)
    if not bool(torch.isfinite(prec).all()):
        raise RuntimeError("non-finite view precision in build_view_precisions")
    return prec.reshape(C, V, S, S)


@torch.no_grad()
def parent_single_view_dist(z: torch.Tensor, means: torch.Tensor,
                            precs: torch.Tensor, normalize: bool):
    """Exact parent single-view normalized/un-normalized Mahalanobis score."""
    if normalize:
        diff = (F.normalize(z, p=2, dim=-1).unsqueeze(1)
                - F.normalize(means, p=2, dim=-1).unsqueeze(0))
    else:
        diff = z.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ precs.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    return res.squeeze(2).squeeze(2)


@torch.no_grad()
def two_view_mixture_dist(z_pos: torch.Tensor, z_neg: torch.Tensor,
                          view_means: torch.Tensor, view_prec: torch.Tensor,
                          normalize: bool):
    """Matched-view mixture score and per-view distance matrices.

    View 0 (+) is the unflipped query/prototype, view 1 (-) the flipped one.
    Returns ``(0.5*(d_pos + d_neg), (d_pos, d_neg))``.
    """
    if view_means.ndim != 3 or int(view_means.shape[1]) != 2:
        raise ValueError("view_means must be [C,2,S]")
    if view_prec.ndim != 4 or int(view_prec.shape[1]) != 2:
        raise ValueError("view_prec must be [C,2,S,S]")
    m0 = view_means[:, 0, :]
    m1 = view_means[:, 1, :]
    p0 = view_prec[:, 0, :, :]
    p1 = view_prec[:, 1, :, :]
    d0 = parent_single_view_dist(z_pos, m0, p0, normalize)
    d1 = parent_single_view_dist(z_neg, m1, p1, normalize)
    return 0.5 * (d0 + d1), (d0, d1)


@torch.no_grad()
def view_shift_stats(view_means, normalize: bool = True):
    """Mean/max separation between the two stored view prototype directions."""
    out = {"vmmp_classes": 0, "vmmp_view_shift_mean": 0.0, "vmmp_view_shift_max": 0.0}
    if view_means is None:
        return out
    vm = torch.as_tensor(view_means, dtype=torch.float32)
    if vm.numel() == 0 or vm.ndim != 3 or int(vm.shape[1]) != 2:
        return out
    a = vm[:, 0, :]
    b = vm[:, 1, :]
    if normalize:
        a = F.normalize(a, p=2, dim=-1)
        b = F.normalize(b, p=2, dim=-1)
    shift = (b - a).norm(dim=-1)
    out.update({
        "vmmp_classes": int(vm.shape[0]),
        "vmmp_view_shift_mean": float(shift.mean()),
        "vmmp_view_shift_max": float(shift.max()),
    })
    return out


@torch.no_grad()
def decision_change_stats(ref_dist: torch.Tensor, new_dist: torch.Tensor):
    """Argmin changes between a reference and the VMMP score matrix."""
    out = {"changed": 0.0, "changed_frac": 0.0}
    if ref_dist is None or new_dist is None or ref_dist.numel() == 0:
        return out
    changed = float((torch.argmin(ref_dist, dim=1)
                     != torch.argmin(new_dist, dim=1)).float().sum())
    out["changed"] = changed
    out["changed_frac"] = float(changed / max(1, int(ref_dist.shape[0])))
    return out


@torch.no_grad()
def transport_view_moments(old_means: torch.Tensor, old_covs: torch.Tensor,
                           A_g, cloud_fn, shrink_fn, shrink: float = 0.0,
                           diag: bool = False):
    """Transport both view components of every old class through ``A_g``.

    ``cloud_fn(mu, cov)`` returns ``(X, meta)`` (the existing deterministic
    QMC-GC ``QuadratureState.cloud_from_gaussian`` contract) or a bare tensor
    ``X``.  No RNG is consumed here; all operations run under ``no_grad``.
    """
    if old_means.ndim != 3 or int(old_means.shape[1]) != 2:
        raise ValueError("old view means must be [C,2,S]")
    if old_covs.ndim != 4 or int(old_covs.shape[1]) != 2:
        raise ValueError("old view covs must be [C,2,S,S]")
    if old_means.shape[0] != old_covs.shape[0]:
        raise ValueError("view means/covs class-count mismatch")
    C = int(old_means.shape[0])
    new_means = torch.empty_like(old_means)
    new_covs = torch.empty_like(old_covs)
    for c in range(C):
        for s in range(2):
            out = cloud_fn(old_means[c, s], old_covs[c, s])
            X = out[0] if isinstance(out, tuple) else out
            Y = A_g(X)
            Y = Y.detach().float()
            if not bool(torch.isfinite(Y).all()):
                raise RuntimeError(
                    "non-finite mapped view cloud for class %d view %d" % (c, s))
            mu_new = Y.mean(dim=0)
            cov_raw_new = torch.cov(Y.t())
            cov_new = shrink_fn(cov_raw_new, shrink)
            if diag:
                cov_new = torch.diag(torch.diag(cov_new))
            new_means[c, s] = mu_new.to(dtype=old_means.dtype)
            new_covs[c, s] = cov_new.to(dtype=old_covs.dtype)
    return new_means, new_covs

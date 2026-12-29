# -*- coding: utf-8 -*-
"""C121 STVP - support-trust-region variable projection of the boundary refit.

C120 (VPL) replaced the last Linear layer of the boundary adapter by the exact
ridge least-squares solution on the current-task boundary pairs.  Its 30ep
telemetry shows the closure was applied at every boundary with a pair-MSE drop
of 96-99% and a last-layer weight norm growing 3-4x (6.5 -> 19.5 / 27.9), while
old-class retention collapsed (P0 d_F_last -4.39, coverage 3/10; P3 d_F_last
-1.68): an unconstrained 2049 x 64 linear solve on 2250/4500 pairs puts large
weights on low-variance hidden directions and moves the deployed transport map
far away on the stored old-class support, which is the support the map is
actually applied to at the boundary.

C121 keeps the variable-projection closure but makes it support-consistent:

  1. Routed objective.  The deployed map is A_W(x) = x + (W^T h~(x) - x) P
     (P = P_A, symmetric PD with eigenvalues in [floor_A, 1]).  The routed
     pair loss ||A_W(x) - y||^2 equals the ordinary least-squares loss with the
     routed target U* = x + (y - x) P^{-1}; the exact linear-block minimiser of
     the actual routed refit objective (pair MSE + the quadratic routed
     support-anchor term when present) is therefore

         W_LS = (HH + lam0 I)^{-1} HY*,   lam0 = ridge_rel * tr(HH) / d,

     with HH = (1/N) sum_i h~_i h~_i^T + (w_s/C) sum_c h~_c h~_c^T and the
     same weighting on HY* built from the routed targets.  (C120 solved the
     un-routed target Y and only guarded the un-routed MSE.)

  2. Deployment-support trust region.  Deterministic quadrature probes are
     drawn from the stored old-class Gaussians (means + Cholesky of the stored
     covariances, private generator, no images and no labels) and the change
     of the deployed map on that support is measured as

         D(W) = mean_m || A_W(x_m) - A_{W0}(x_m) ||^2.

     The closure is restricted to the proximal family

         W(nu) = (HH + lam0 I + nu I)^{-1} (HY* + nu W0)
               = W0 + V diag((e + lam0)/(e + lam0 + nu)) V^T (W_LS - W0)

     where (V, e) is the eigendecomposition of HH and W0 is the SGD endpoint.
     nu >= 0 is the smallest value such that

         D(W(nu)) <= tau^2 * E_tr,   E_tr = mean_m || A_{W0}(x_m) - x_m ||^2,

     with tau = 0.25 a fixed dimensionless trust radius (the closure may change
     the deployed map on old support by at most a quarter of the parent map's
     own transport displacement amplitude).  nu = 0 recovers the exact closure,
     nu -> infinity recovers the SGD endpoint; the spectral filter
     (e + lam0)/(e + lam0 + nu) removes the closure update from the low-variance
     hidden directions that carry the extrapolation error.

The closure is applied in place to the last Linear layer only if the actual
routed refit objective (pair MSE + support-anchor term) does not increase.
Everything else (trunk, SGD trajectory, epochs, LR/momentum, masks, QMC state
write, readout) is untouched; degenerate inputs fail closed.
"""
from __future__ import annotations

import math
import os

import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_STVP"
RIDGE_REL_DEFAULT = 1e-3
TRUST_REL_DEFAULT = 0.25
PROBE_PER_CLASS_DEFAULT = 8
PROBE_SEED = 1993
_EPS = 1e-12


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the STVP flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_support_trust_varpro", False))


def trust_rel(cfg) -> float:
    try:
        v = float(getattr(cfg, "varpro_trust_rel", TRUST_REL_DEFAULT))
    except Exception:
        v = TRUST_REL_DEFAULT
    if not math.isfinite(v) or v <= 0.0:
        v = TRUST_REL_DEFAULT
    return v


def last_linear(adapter):
    """Return ``(trunk, last_linear)`` or ``(None, None)`` if not applicable."""
    if not isinstance(adapter, torch.nn.Sequential) or len(adapter) < 2:
        return None, None
    last = adapter[-1]
    if not isinstance(last, torch.nn.Linear):
        return None, None
    return adapter[:-1], last


def _augment(h: torch.Tensor) -> torch.Tensor:
    ones = torch.ones(h.shape[0], 1, device=h.device, dtype=h.dtype)
    return torch.cat([h, ones], dim=1)


def _as_aug_weight(last) -> torch.Tensor:
    return torch.cat([
        last.weight.detach().double().t(),
        last.bias.detach().double().unsqueeze(0)], dim=0)


def _routed_inverse(P):
    if P is None:
        return None
    Pf = P.detach().float()
    Pf = 0.5 * (Pf + Pf.t())
    return torch.linalg.inv(Pf.double())


def _routed_targets(x: torch.Tensor, y: torch.Tensor, Pinv) -> torch.Tensor:
    xd = x.detach().double()
    if Pinv is None:
        return xd
    return xd + (y.detach().double() - xd) @ Pinv.to(xd.device)


@torch.no_grad()
def accumulate_objective_equations(trunk, pair_iter, centre_terms, Pinv, device):
    """Float64 normal equations of the routed refit objective.

    ``pair_iter`` yields ``(z_old, z_new)`` batches.  ``centre_terms`` is None
    or ``(centres, targets, weight)`` for the routed support-anchor term with
    per-centre weight ``weight / C``.  ``Pinv`` is ``P^{-1}`` or None.
    Returns raw sums and the routed targets' cross moments.
    """
    HHp = HYp = None
    HHc = HYc = None
    n_pairs = 0
    n_centres = 0
    hidden = out_dim = 0
    for z_old, z_new in pair_iter:
        x = z_old.detach().to(device=device, dtype=torch.float32)
        y = z_new.detach().to(device=device, dtype=torch.float32)
        h = trunk(x).float()
        ha = _augment(h).double()
        if HHp is None:
            hidden = int(h.shape[1])
            out_dim = int(y.shape[1])
            d = hidden + 1
            HHp = torch.zeros(d, d, dtype=torch.float64, device=device)
            HYp = torch.zeros(d, out_dim, dtype=torch.float64, device=device)
        u = _routed_targets(x, y, Pinv)
        HHp += ha.t() @ ha
        HYp += ha.t() @ u
        n_pairs += int(x.shape[0])
    if centre_terms is not None:
        centres, targets, _cw = centre_terms
        x = centres.detach().to(device=device, dtype=torch.float32)
        y = targets.detach().to(device=device, dtype=torch.float32)
        h = trunk(x).float()
        ha = _augment(h).double()
        if HHp is None:
            hidden = int(h.shape[1])
            out_dim = int(y.shape[1])
            d = hidden + 1
            HHp = torch.zeros(d, d, dtype=torch.float64, device=device)
            HYp = torch.zeros(d, out_dim, dtype=torch.float64, device=device)
        u = _routed_targets(x, y, Pinv)
        HHc = ha.t() @ ha
        HYc = ha.t() @ u
        n_centres = int(x.shape[0])
    return {"HHp": HHp, "HYp": HYp, "HHc": HHc, "HYc": HYc,
            "n_pairs": n_pairs, "n_centres": n_centres,
            "dim": (hidden + 1) if HHp is not None else 0,
            "hidden": hidden, "out": out_dim}


def combine_equations(acc, centre_weight=0.0):
    """Weighted sum of the pair and support-anchor normal equations."""
    n = max(1, int(acc["n_pairs"]))
    HH = acc["HHp"] / float(n)
    HY = acc["HYp"] / float(n)
    cw = float(centre_weight or 0.0)
    if acc["HHc"] is not None and cw > 0.0 and int(acc["n_centres"]) > 0:
        c = float(int(acc["n_centres"]))
        HH = HH + (cw / c) * acc["HHc"]
        HY = HY + (cw / c) * acc["HYc"]
    return HH, HY


def solve_ridge(HH, HY, ridge_rel: float = RIDGE_REL_DEFAULT):
    d = int(HH.shape[0])
    tr = float(torch.diagonal(HH).sum().detach())
    lam = float(ridge_rel) * max(tr / float(max(d, 1)), _EPS)
    A = HH + lam * torch.eye(d, dtype=HH.dtype, device=HH.device)
    try:
        W = torch.linalg.solve(A, HY)
    except Exception:
        W = torch.linalg.lstsq(A, HY).solution
    return W, lam


@torch.no_grad()
def routed_objective(trunk, W, pair_iter, centre_terms, P, w_supp):
    """Actual routed refit objective (pair MSE + support-anchor MSE)."""
    pair_mse = 0.0
    n = 0
    for z_old, z_new in pair_iter:
        x = z_old.detach().to(device=W.device, dtype=torch.float32)
        y = z_new.detach().to(device=W.device, dtype=torch.float32)
        h = trunk(x).float()
        out = (_augment(h).double() @ W).float()
        if P is None:
            A = out
        else:
            A = x + (out - x) @ P.float()
        pair_mse += float(((A - y) ** 2).sum())
        n += int(x.shape[0]) * int(y.shape[1])
    pair_mse = pair_mse / float(max(n, 1))
    anchor_mse = 0.0
    if centre_terms is not None:
        centres, targets, _cw = centre_terms
        x = centres.detach().to(device=W.device, dtype=torch.float32)
        y = targets.detach().to(device=W.device, dtype=torch.float32)
        h = trunk(x).float()
        out = (_augment(h).double() @ W).float()
        if P is None:
            A = out
        else:
            A = x + (out - x) @ P.float()
        anchor_mse = float(((A - y) ** 2).mean())
    obj = pair_mse + float(w_supp or 0.0) * anchor_mse
    return pair_mse, anchor_mse, obj


@torch.no_grad()
def build_support_probes(old_means, old_covs, n_probes=PROBE_PER_CLASS_DEFAULT,
                         jitter_rel=1e-4, seed=PROBE_SEED):
    """Deterministic zero-mean quadrature probes from stored old Gaussians.

    Uses only stored means/covariances (no images, no labels) and a private
    CPU generator seeded with a fixed constant (no task or protocol input).
    Returns ``(X, n_classes, n_per_class)`` with ``X`` float32 ``(M, S)``.
    """
    if old_means is None or old_covs is None:
        return None, 0, 0
    mu = old_means.detach().float().cpu()
    cov = old_covs.detach().float().cpu()
    if mu.ndim != 2 or mu.shape[0] < 1 or cov.ndim != 3 or cov.shape[0] != mu.shape[0]:
        return None, 0, 0
    C, S = int(mu.shape[0]), int(mu.shape[1])
    k = max(2, int(n_probes))
    g = torch.Generator(device="cpu")
    g.manual_seed(int(seed))
    u = torch.randn(k, S, generator=g, dtype=torch.float32)
    u = u - u.mean(dim=0, keepdim=True)
    eye = torch.eye(S, dtype=torch.float32)
    rows = []
    for c in range(C):
        cc = 0.5 * (cov[c] + cov[c].t())
        dg = torch.diagonal(cc).mean().clamp_min(1e-8)
        jit = float(jitter_rel) * float(dg) + 1e-8
        L = None
        for _ in range(8):
            try:
                L = torch.linalg.cholesky(cc + jit * eye)
                break
            except Exception:
                jit *= 10.0
                L = None
        if L is None:
            return None, 0, 0
        rows.append(mu[c].unsqueeze(0) + u @ L.t())
    X = torch.cat(rows, dim=0)
    if not bool(torch.isfinite(X).all()):
        return None, 0, 0
    return X, C, k


@torch.no_grad()
def support_geometry(trunk, W0, X, P, device):
    """Probe hidden features, parent transport energy and displacement map."""
    x = X.detach().to(device=device, dtype=torch.float32)
    h = trunk(x).float()
    Hp = _augment(h).double()
    out0 = Hp @ W0
    if P is None:
        A0 = out0
        Xd = x.double()
    else:
        Pf = P.detach().float().to(device)
        Pf = 0.5 * (Pf + Pf.t())
        A0 = x.double() + (out0 - x.double()) @ Pf.double()
        Xd = x.double()
    etr = float(((A0 - Xd) ** 2).sum(dim=1).mean())
    return Hp, max(etr, 0.0)


@torch.no_grad()
def trust_region_solve(HH, HY, W0, lam0, Hp, P, etr, tau_rel):
    """Smallest proximal weight nu whose support displacement <= tau^2 E_tr.

    Returns ``(W, info)`` with info = dict(nu, filter_rank, filter_dof,
    disp_rel, disp_rel_unconstrained, bound).
    """
    W_ls = torch.linalg.solve(
        HH + lam0 * torch.eye(HH.shape[0], dtype=HH.dtype, device=HH.device), HY)

    bound = (float(tau_rel) ** 2) * max(float(etr), 0.0)
    info = {"nu": 0.0, "filter_rank": int(HH.shape[0]), "filter_dof": float(HH.shape[0]),
            "disp_rel": 0.0, "disp_rel_unconstrained": 0.0, "bound": float(bound),
            "etr": float(etr)}
    if Hp is None or etr <= _EPS:
        return W_ls, info

    def _disp(W):
        dW = W - W0
        out = Hp @ dW
        if P is None:
            dA = out
        else:
            Pf = 0.5 * (P.detach().float() + P.detach().float().t()).to(W.device)
            dA = out @ Pf.double()
        return float((dA ** 2).sum(dim=1).mean())

    disp0 = _disp(W_ls)
    info["disp_rel_unconstrained"] = math.sqrt(max(disp0, 0.0) / float(etr))
    if disp0 <= bound:
        info["disp_rel"] = info["disp_rel_unconstrained"]
        return W_ls, info

    ev, V = torch.linalg.eigh(HH)
    ev = ev.clamp_min(0.0)
    G = V.t() @ (W_ls - W0)
    Q = Hp @ V
    if P is None:
        GP = G
    else:
        Pf = 0.5 * (P.detach().float() + P.detach().float().t()).to(W_ls.device)
        GP = G @ Pf.double()

    def _f(nu):
        return (ev + lam0) / (ev + lam0 + nu).clamp_min(_EPS)

    def _disp_nu(nu):
        f = _f(nu)
        dA = Q @ (f.unsqueeze(1) * GP)
        return float((dA ** 2).sum(dim=1).mean())

    scale = max(float(ev.max()), lam0, 1e-12)
    hi = scale
    for _ in range(80):
        if _disp_nu(hi) <= bound:
            break
        hi *= 4.0
    lo = 0.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if _disp_nu(mid) > bound:
            lo = mid
        else:
            hi = mid
    nu = float(hi)
    f = _f(nu)
    W = W0 + V @ (f.unsqueeze(1) * G)
    info["nu"] = nu
    info["filter_rank"] = int((f >= 0.5).sum().item())
    info["filter_dof"] = float(f.sum().item())
    info["disp_rel"] = math.sqrt(max(_disp_nu(nu), 0.0) / float(etr))
    return W, info


def apply_last_layer(last, W: torch.Tensor) -> None:
    with torch.no_grad():
        last.weight.data.copy_(W[:-1].t().to(device=last.weight.device,
                                            dtype=last.weight.dtype))
        last.bias.data.copy_(W[-1].to(device=last.bias.device,
                                      dtype=last.bias.dtype))


@torch.no_grad()
def support_trust_close_last_layer(adapter, old_model, model, trn_loader,
                                   old_means, old_covs, P, device,
                                   affine_teacher=None,
                                   tau_rel: float = TRUST_REL_DEFAULT,
                                   ridge_rel: float = RIDGE_REL_DEFAULT,
                                   n_probes: int = PROBE_PER_CLASS_DEFAULT) -> dict:
    """Support-trust-region variable projection of the refit output layer.

    Fail-closed: any structural/degenerate/non-finite condition leaves the
    adapter untouched and returns ``fallback = 1`` with a ``reason``.
    """
    st = {
        "applied": 0, "fallback": 1, "reason": "",
        "n_samples": 0, "n_centres": 0, "dim": 0, "hidden": 0, "out": 0,
        "probes": 0, "old_classes": 0,
        "ridge": 0.0, "nu": 0.0, "tau": float(tau_rel),
        "filter_rank": 0, "filter_dof": 0.0,
        "support_disp_rel": 0.0, "support_disp_rel_unconstrained": 0.0,
        "etr": 0.0,
        "pair_mse_before": 0.0, "pair_mse_after": 0.0, "pair_rel_improve": 0.0,
        "anchor_mse_before": 0.0, "anchor_mse_after": 0.0,
        "delta_w_norm": 0.0, "w_norm_before": 0.0, "w_norm_after": 0.0,
    }
    try:
        trunk, last = last_linear(adapter)
        if trunk is None:
            st["reason"] = "unsupported_arch"
            return st
        ds = trn_loader.dataset
        bs = int(getattr(trn_loader, "batch_size", 0) or 256)
        loader = torch.utils.data.DataLoader(
            ds, batch_size=max(1, bs), num_workers=0, shuffle=False, drop_last=False)

        def _pairs():
            for images, _ in loader:
                images = images.to(device, non_blocking=True)
                yield old_model(images).float(), model(images).float()

        centre_terms = None
        w_supp = 0.0
        if affine_teacher is not None and old_means is not None and old_means.numel() > 0:
            w_aff, b_aff, w_supp = affine_teacher
            centres = old_means.detach().float()
            targets = (centres @ w_aff.detach().float().to(centres.device)
                       + b_aff.detach().float().to(centres.device)).float()
            centre_terms = (centres, targets, float(w_supp))
        P_t = None if P is None else P.detach().float().to(device)
        if P_t is not None:
            P_t = 0.5 * (P_t + P_t.t())
        Pinv = _routed_inverse(P_t)

        acc = accumulate_objective_equations(trunk, _pairs(), centre_terms, Pinv, device)
        n = int(acc["n_pairs"])
        st["n_samples"] = n
        st["n_centres"] = int(acc["n_centres"])
        st["dim"] = int(acc["dim"])
        st["hidden"] = int(acc["hidden"])
        st["out"] = int(acc["out"])
        HH0, HY0 = acc["HHp"], acc["HYp"]
        if n < 2 or HH0 is None or HY0 is None:
            st["reason"] = "empty_or_missing"
            return st
        if not (bool(torch.isfinite(HH0).all()) and bool(torch.isfinite(HY0).all())):
            st["reason"] = "non_finite_stats"
            return st
        if acc["HHc"] is not None and not (bool(torch.isfinite(acc["HHc"]).all())
                                           and bool(torch.isfinite(acc["HYc"]).all())):
            st["reason"] = "non_finite_centre_stats"
            return st
        HH, HY = combine_equations(acc, centre_weight=w_supp)
        if not (bool(torch.isfinite(HH).all()) and bool(torch.isfinite(HY).all())):
            st["reason"] = "non_finite_objective_stats"
            return st
        d = int(HH.shape[0])
        lam0 = float(ridge_rel) * max(float(torch.diagonal(HH).sum()) / float(max(d, 1)), _EPS)
        st["ridge"] = lam0
        W0 = _as_aug_weight(last)

        pair_before, anchor_before, obj_before = routed_objective(
            trunk, W0, _pairs(), centre_terms, P_t, w_supp)
        if not (math.isfinite(pair_before) and math.isfinite(anchor_before)):
            st["reason"] = "non_finite_before"
            return st
        st["pair_mse_before"] = float(pair_before)
        st["anchor_mse_before"] = float(anchor_before)

        X_probe, n_cls, n_per = build_support_probes(old_means, old_covs, n_probes=n_probes)
        if X_probe is None:
            Hp = None
            etr = 0.0
        else:
            Hp, etr = support_geometry(trunk, W0, X_probe, P_t, device)
            st["probes"] = int(X_probe.shape[0])
            st["old_classes"] = int(n_cls)
            st["etr"] = float(etr)
        W_new, info = trust_region_solve(HH, HY, W0, lam0, Hp, P_t, etr, tau_rel)
        if not bool(torch.isfinite(W_new).all()):
            st["reason"] = "non_finite_solution"
            return st
        st["nu"] = float(info["nu"])
        st["filter_rank"] = int(info["filter_rank"])
        st["filter_dof"] = float(info["filter_dof"])
        st["support_disp_rel"] = float(info["disp_rel"])
        st["support_disp_rel_unconstrained"] = float(info["disp_rel_unconstrained"])

        pair_after, anchor_after, obj_after = routed_objective(
            trunk, W_new, _pairs(), centre_terms, P_t, w_supp)
        if not (math.isfinite(pair_after) and math.isfinite(anchor_after)):
            st["reason"] = "non_finite_after"
            return st
        st["pair_mse_after"] = float(pair_after)
        st["anchor_mse_after"] = float(anchor_after)
        st["pair_rel_improve"] = float((pair_before - pair_after) / max(pair_before, _EPS))
        st["delta_w_norm"] = float((W_new - W0).norm())
        st["w_norm_before"] = float(W0.norm())
        st["w_norm_after"] = float(W_new.norm())
        if not (obj_after <= obj_before + 1e-12 * max(1.0, obj_before)):
            st["reason"] = "non_monotone_rejected"
            return st
        apply_last_layer(last, W_new)
        st["applied"] = 1
        st["fallback"] = 0
        st["reason"] = "ok"
        return st
    except Exception as exc:                    # fail-closed to the parent adapter
        st["reason"] = f"exception:{type(exc).__name__}"
        return st


def telemetry_record(st: dict, task: int) -> dict:
    return {
        "event": "h6_c121_stvp",
        "phase": "boundary",
        "task": int(task),
        "stvp_active": 1,
        "stvp_applied": int(st.get("applied", 0)),
        "stvp_fallback": int(st.get("fallback", 1)),
        "stvp_reason": str(st.get("reason", "")),
        "stvp_samples": int(st.get("n_samples", 0)),
        "stvp_centres": int(st.get("n_centres", 0)),
        "stvp_dim": int(st.get("dim", 0)),
        "stvp_hidden": int(st.get("hidden", 0)),
        "stvp_probes": int(st.get("probes", 0)),
        "stvp_old_classes": int(st.get("old_classes", 0)),
        "stvp_ridge": float(st.get("ridge", 0.0)),
        "stvp_nu": float(st.get("nu", 0.0)),
        "stvp_tau": float(st.get("tau", TRUST_REL_DEFAULT)),
        "stvp_filter_rank": int(st.get("filter_rank", 0)),
        "stvp_filter_dof": float(st.get("filter_dof", 0.0)),
        "stvp_support_disp_rel": float(st.get("support_disp_rel", 0.0)),
        "stvp_support_disp_rel_unconstrained": float(st.get("support_disp_rel_unconstrained", 0.0)),
        "stvp_etr": float(st.get("etr", 0.0)),
        "stvp_pair_mse_before": float(st.get("pair_mse_before", 0.0)),
        "stvp_pair_mse_after": float(st.get("pair_mse_after", 0.0)),
        "stvp_pair_rel_improve": float(st.get("pair_rel_improve", 0.0)),
        "stvp_anchor_mse_before": float(st.get("anchor_mse_before", 0.0)),
        "stvp_anchor_mse_after": float(st.get("anchor_mse_after", 0.0)),
        "stvp_delta_w_norm": float(st.get("delta_w_norm", 0.0)),
        "stvp_w_norm_before": float(st.get("w_norm_before", 0.0)),
        "stvp_w_norm_after": float(st.get("w_norm_after", 0.0)),
    }

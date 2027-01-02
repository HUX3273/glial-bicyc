# -*- coding: utf-8 -*-
"""C122 AVP - alternating variable projection of the boundary transport refit.

C120 (VPL) closed the linear output layer of the boundary adapter by exact
ridge least squares on the current-task pairs.  At 30ep the closure was applied
at every boundary and reduced the pair MSE by 96-99%, but the last-layer weight
norm grew 3-4x (6.5 -> 19.5 / 27.9) and old-class retention collapsed
(P0 d_F_last -4.39, coverage 3/10; P3 d_F_last -1.68).  The closure asks the
linear block to absorb the whole residual left by the nonlinear trunk, which
at the fixed refit budget is still underfit (residual pair MSE after the exact
linear solve is 0.034, not 0); the large weights it needs on low-variance
hidden directions make the map extrapolate badly to the stored old-class
support it is applied to.

C122 changes the optimisation allocation across the two blocks instead of
constraining the linear solve:

  1. Routed objective.  The deployed map is A_W(x) = x + (W^T h~(x) - x) P
     with P = P_A symmetric positive definite.  The routed pair loss
     ||A_W(x) - y||^2 is an ordinary least-squares loss in W with the routed
     target U* = x + (y - x) P^{-1}; the exact linear-block minimiser of the
     routed refit objective (pair MSE + the quadratic routed support-anchor
     term when present) is the ridge solve

         W_LS = (HH + lam0 I)^{-1} HY*,   lam0 = ridge_rel * tr(HH) / d.

  2. Alternating block optimisation.  After the parent SGD refit:
         W_0 <- exact routed ridge solve given the SGD trunk;
         for r = 1..R:
             trunk <- K epochs of clipped SGD on the trunk parameters only,
                      with the last layer frozen at W_{r-1}, on the same
                      refit loss (routed pair MSE + support-anchor term +
                      alpha * loss_ac when present);
             W_r   <- exact routed ridge solve given the new trunk.
     Each linear solve is the exact minimiser of the quadratic part of the
     refit objective for the current trunk, and each trunk phase decreases
     the same objective with the linear block fixed, so the composition is a
     block-coordinate descent on the actual refit objective: the fit is moved
     into the nonlinear hidden features (smooth, SGD-regularised) instead of
     into a high-norm linear layer.

The final adapter is kept only if the routed refit objective does not exceed
the SGD endpoint's (monotone guard, otherwise the adapter is restored
bit-for-bit).  Trunk, pairs, losses, epochs of the parent refit, masks, QMC
state write and readout are otherwise untouched; degenerate inputs fail closed.
"""
from __future__ import annotations

import math
import os

import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_AVP"
RIDGE_REL_DEFAULT = 1e-3
ROUNDS_DEFAULT = 2
TRUNK_EPOCHS_DEFAULT = 1
TRUNK_SEED = 1993
_EPS = 1e-12


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the AVP flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_alternating_varpro", False))


def rounds_of(cfg) -> int:
    try:
        r = int(getattr(cfg, "varpro_alt_rounds", ROUNDS_DEFAULT))
    except Exception:
        r = ROUNDS_DEFAULT
    return max(1, min(r, 4))


def last_linear(adapter):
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
    return xd + (y.detach().double() - xd) @ Pinv


@torch.no_grad()
def accumulate_objective_equations(trunk, pair_iter, centre_terms, Pinv, device):
    """Float64 normal equations of the routed refit objective (raw sums)."""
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
    pair_mse = 0.0
    n = 0
    for z_old, z_new in pair_iter:
        x = z_old.detach().to(device=W.device, dtype=torch.float32)
        y = z_new.detach().to(device=W.device, dtype=torch.float32)
        h = trunk(x).float()
        out = (_augment(h).double() @ W).float()
        A = out if P is None else x + (out - x) @ P.float()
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
        A = out if P is None else x + (out - x) @ P.float()
        anchor_mse = float(((A - y) ** 2).mean())
    obj = pair_mse + float(w_supp or 0.0) * anchor_mse
    return pair_mse, anchor_mse, obj


def apply_last_layer(last, W: torch.Tensor) -> None:
    with torch.no_grad():
        last.weight.data.copy_(W[:-1].t().to(device=last.weight.device,
                                            dtype=last.weight.dtype))
        last.bias.data.copy_(W[-1].to(device=last.bias.device,
                                      dtype=last.bias.dtype))


def _trunk_epoch(adapter, trunk, last, old_model, model, loader, centre_terms,
                 P_t, w_supp, alpha, beta, device, lr, momentum,
                 weight_decay, clip, optim=None):
    """One epoch of clipped SGD on the trunk parameters only (last layer frozen)."""
    for p in last.parameters():
        p.requires_grad_(False)
    if optim is None:
        optim = torch.optim.SGD(trunk.parameters(), lr=lr, momentum=momentum,
                                weight_decay=weight_decay)
    steps = 0
    try:
        for images, _ in loader:
            images = images.to(device, non_blocking=True)
            with torch.no_grad():
                x = old_model(images).float()
                y = model(images).float()
            optim.zero_grad()
            out = adapter(x)
            A = out if P_t is None else x + (out - x) @ P_t
            loss = F.mse_loss(A, y)
            if centre_terms is not None:
                cx, cy, _cw = centre_terms
                cout = adapter(cx)
                cA = cout if P_t is None else cx + (cout - cx) @ P_t
                loss = loss + float(w_supp) * F.mse_loss(cA, cy)
            if float(alpha) > 0.0:
                from approach.bicyc import loss_ac
                ac, _ = loss_ac(A, beta)
                loss = loss + float(alpha) * ac
            loss.backward()
            torch.nn.utils.clip_grad_norm_(trunk.parameters(), float(clip))
            optim.step()
            steps += 1
    finally:
        for p in last.parameters():
            p.requires_grad_(True)
    return steps


def alternating_varpro_close(adapter, old_model, model, trn_loader,
                             old_means, old_covs, P, device,
                             affine_teacher=None,
                             rounds: int = ROUNDS_DEFAULT,
                             trunk_epochs: int = TRUNK_EPOCHS_DEFAULT,
                             ridge_rel: float = RIDGE_REL_DEFAULT,
                             lr: float = 0.01, momentum: float = 0.9,
                             weight_decay: float = 5e-4, clip: float = 1.0,
                             alpha: float = 0.0, beta: float = 1.0) -> dict:
    """Alternating variable projection of the boundary refit (fail-closed)."""
    st = {
        "applied": 0, "fallback": 1, "reason": "",
        "n_samples": 0, "n_centres": 0, "dim": 0, "hidden": 0, "out": 0,
        "rounds": int(rounds), "trunk_epochs": int(trunk_epochs),
        "trunk_steps": 0, "ridge": 0.0,
        "pair_mse_before": 0.0, "pair_mse_final": 0.0, "pair_rel_improve": 0.0,
        "anchor_mse_before": 0.0, "anchor_mse_after": 0.0,
        "w_norm_before": 0.0, "w_norm_final": 0.0, "w_norm_max": 0.0,
        "delta_w_norm": 0.0,
        "mse_s0": 0.0, "mse_t0": 0.0, "mse_s1": 0.0, "mse_t1": 0.0,
        "mse_s2": 0.0,
        "w_norm_s0": 0.0, "w_norm_s1": 0.0, "w_norm_s2": 0.0,
    }
    snapshot = None
    try:
        trunk, last = last_linear(adapter)
        if trunk is None:
            st["reason"] = "unsupported_arch"
            return st
        snapshot = {k: v.detach().clone() for k, v in adapter.state_dict().items()}
        ds = trn_loader.dataset
        bs = int(getattr(trn_loader, "batch_size", 0) or 256)
        eval_loader = torch.utils.data.DataLoader(
            ds, batch_size=max(1, bs), num_workers=0, shuffle=False, drop_last=False)
        g = torch.Generator()
        g.manual_seed(int(TRUNK_SEED))
        trunk_loader = torch.utils.data.DataLoader(
            ds, batch_size=max(1, bs), num_workers=0, shuffle=True, drop_last=False,
            generator=g)

        def _pairs():
            for images, _ in eval_loader:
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

        W0 = _as_aug_weight(last)
        pair_before, anchor_before, obj_before = routed_objective(
            trunk, W0, _pairs(), centre_terms, P_t, w_supp)
        if not (math.isfinite(pair_before) and math.isfinite(anchor_before)):
            st["reason"] = "non_finite_before"
            return st
        st["pair_mse_before"] = float(pair_before)
        st["anchor_mse_before"] = float(anchor_before)
        st["w_norm_before"] = float(W0.norm())
        st["w_norm_max"] = float(W0.norm())

        W_cur = W0
        obj_cur = obj_before
        lam_last = 0.0
        n = 0
        dim = 0
        hidden = 0
        out_dim = 0
        n_centres = 0
        optim = torch.optim.SGD(trunk.parameters(), lr=lr, momentum=momentum,
                                weight_decay=weight_decay)
        trace_mse = []
        trace_wn = []
        for r in range(int(rounds) + 1):
            acc = accumulate_objective_equations(trunk, _pairs(), centre_terms, Pinv, device)
            n = int(acc["n_pairs"])
            n_centres = int(acc["n_centres"])
            dim = int(acc["dim"])
            hidden = int(acc["hidden"])
            out_dim = int(acc["out"])
            if n < 2 or acc["HHp"] is None:
                st["reason"] = "empty_or_missing"
                if snapshot is not None:
                    adapter.load_state_dict(snapshot)
                return st
            HH, HY = combine_equations(acc, centre_weight=w_supp)
            if not (bool(torch.isfinite(HH).all()) and bool(torch.isfinite(HY).all())):
                st["reason"] = "non_finite_stats"
                if snapshot is not None:
                    adapter.load_state_dict(snapshot)
                return st
            W_new, lam_last = solve_ridge(HH, HY, ridge_rel=ridge_rel)
            if not bool(torch.isfinite(W_new).all()):
                st["reason"] = "non_finite_solution"
                if snapshot is not None:
                    adapter.load_state_dict(snapshot)
                return st
            p_new, a_new, o_new = routed_objective(
                trunk, W_new, _pairs(), centre_terms, P_t, w_supp)
            if math.isfinite(o_new) and o_new <= obj_cur + 1e-12 * max(1.0, obj_cur):
                W_cur = W_new
                obj_cur = o_new
            apply_last_layer(last, W_cur)
            trace_mse.append(float(p_new))
            trace_wn.append(float(W_cur.norm()))
            st["w_norm_max"] = max(st["w_norm_max"], float(W_cur.norm()))
            if r < int(rounds):
                steps = 0
                for _ep in range(int(trunk_epochs)):
                    steps += _trunk_epoch(
                        adapter, trunk, last, old_model, model, trunk_loader,
                        centre_terms, P_t, w_supp, alpha, beta, device, lr,
                        momentum, weight_decay, clip, optim=optim)
                st["trunk_steps"] = int(st["trunk_steps"]) + int(steps)
                p_tr, a_tr, o_tr = routed_objective(
                    trunk, W_cur, _pairs(), centre_terms, P_t, w_supp)
                if math.isfinite(o_tr):
                    obj_cur = o_tr
                    st["anchor_mse_after"] = float(a_tr)
                    st["mse_t%d" % r] = float(p_tr)

        # fill the trace fields (rounds <= 2 is the configured default)
        for idx, val in enumerate(trace_mse):
            key = "mse_s%d" % idx
            if key in st:
                st[key] = float(val)
        for idx, val in enumerate(trace_wn):
            key = "w_norm_s%d" % idx
            if key in st:
                st[key] = float(val)
        pair_final, anchor_final, obj_final = routed_objective(
            trunk, W_cur, _pairs(), centre_terms, P_t, w_supp)
        if not (math.isfinite(pair_final) and math.isfinite(anchor_final)):
            adapter.load_state_dict(snapshot)
            st["reason"] = "non_finite_final"
            return st
        st["n_samples"] = int(n)
        st["n_centres"] = int(n_centres)
        st["dim"] = int(dim)
        st["hidden"] = int(hidden)
        st["out"] = int(out_dim)
        st["ridge"] = float(lam_last)
        st["pair_mse_final"] = float(pair_final)
        st["anchor_mse_after"] = float(anchor_final)
        st["pair_rel_improve"] = float((pair_before - pair_final) / max(pair_before, _EPS))
        st["w_norm_final"] = float(W_cur.norm())
        st["delta_w_norm"] = float((W_cur - W0).norm())
        if not (obj_final <= obj_before + 1e-12 * max(1.0, obj_before)):
            adapter.load_state_dict(snapshot)
            st["reason"] = "non_monotone_rejected"
            return st
        st["applied"] = 1
        st["fallback"] = 0
        st["reason"] = "ok"
        return st
    except Exception as exc:                    # fail-closed to the parent adapter
        try:
            if snapshot is not None:
                adapter.load_state_dict(snapshot)
        except Exception:
            pass
        st["reason"] = f"exception:{type(exc).__name__}"
        return st


def telemetry_record(st: dict, task: int) -> dict:
    return {
        "event": "h6_c122_avp",
        "phase": "boundary",
        "task": int(task),
        "avp_active": 1,
        "avp_applied": int(st.get("applied", 0)),
        "avp_fallback": int(st.get("fallback", 1)),
        "avp_reason": str(st.get("reason", "")),
        "avp_samples": int(st.get("n_samples", 0)),
        "avp_centres": int(st.get("n_centres", 0)),
        "avp_dim": int(st.get("dim", 0)),
        "avp_hidden": int(st.get("hidden", 0)),
        "avp_rounds": int(st.get("rounds", 0)),
        "avp_trunk_epochs": int(st.get("trunk_epochs", 0)),
        "avp_trunk_steps": int(st.get("trunk_steps", 0)),
        "avp_ridge": float(st.get("ridge", 0.0)),
        "avp_pair_mse_before": float(st.get("pair_mse_before", 0.0)),
        "avp_pair_mse_final": float(st.get("pair_mse_final", 0.0)),
        "avp_pair_rel_improve": float(st.get("pair_rel_improve", 0.0)),
        "avp_anchor_mse_before": float(st.get("anchor_mse_before", 0.0)),
        "avp_anchor_mse_after": float(st.get("anchor_mse_after", 0.0)),
        "avp_w_norm_before": float(st.get("w_norm_before", 0.0)),
        "avp_w_norm_final": float(st.get("w_norm_final", 0.0)),
        "avp_w_norm_max": float(st.get("w_norm_max", 0.0)),
        "avp_delta_w_norm": float(st.get("delta_w_norm", 0.0)),
        "avp_mse_s0": float(st.get("mse_s0", 0.0)),
        "avp_mse_t0": float(st.get("mse_t0", 0.0)),
        "avp_mse_s1": float(st.get("mse_s1", 0.0)),
        "avp_mse_t1": float(st.get("mse_t1", 0.0)),
        "avp_mse_s2": float(st.get("mse_s2", 0.0)),
        "avp_w_norm_s0": float(st.get("w_norm_s0", 0.0)),
        "avp_w_norm_s1": float(st.get("w_norm_s1", 0.0)),
        "avp_w_norm_s2": float(st.get("w_norm_s2", 0.0)),
    }

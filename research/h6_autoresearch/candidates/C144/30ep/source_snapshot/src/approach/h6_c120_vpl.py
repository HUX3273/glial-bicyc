# -*- coding: utf-8 -*-
"""C120 VPL — Variable-Projection last-layer closure of the boundary refit.

The H6-AR boundary transport map A_g is a 64 -> 2048 -> 64 GELU MLP fitted at
every task boundary on the current-task pairs (z_old(x), z_new(x)) by
``nepochs // 2`` epochs of clipped SGD (45/95 steps at 10ep for P3/P0;
135/285 at 30ep; 900/1900 at 200ep).  C116 showed that adding a single extra
refit epoch (5 -> 6 at 10ep) shifted all six 10ep signed deltas upward while
its plateau rule never fired, i.e. the refit is *optimization-limited* at the
fixed step budget.

C120 attacks that limit with an exact linear solve instead of more steps.
The adapter is ``Sequential(Linear(S, H), GELU, Linear(H, S))``: its output
layer is linear in the hidden features ``h = trunk(z_old)``.  Given the hidden
features produced by the SGD-trained trunk, the pair-MSE

    R(W, b) = (1/N) sum_i || W h_i + b - y_i ||^2 + lam ||W||_F^2

is a convex quadratic whose exact minimizer is the ridge least-squares
(variable-projection) solution

    [HH + lam I] W_aug = HY,
    HH = sum_i [h_i;1][h_i;1]^T,  HY = sum_i [h_i;1] y_i^T.

We solve it in float64 from streamed normal equations (one deterministic pass
over the boundary training pairs), compare the pair-MSE before/after, and
apply the solution in place only if it does not increase the refit objective
(monotone guard; fail-closed to the parent adapter otherwise).  The ridge is
scale-free: ``lam = ridge_rel * trace(HH) / (H + 1)`` with ``ridge_rel = 1e-3``.

Nothing else changes: same pairs, same trunk, same epochs/LR/momentum, same
masking (P_A), same loss terms during the SGD refit (the closure only replaces
the final linear layer by its exact least-squares optimum for the pair term),
same state write, same readout.
"""
from __future__ import annotations

import math
import os

import torch

ENV_FLAG = "GLIA_H6_VPL"
RIDGE_REL_DEFAULT = 1e-3
_EPS = 1e-12


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the VPL flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_refit_last_layer_varpro", False))


def last_linear(adapter):
    """Return ``(trunk, last_linear)`` or ``(None, None)`` if not applicable."""
    if not isinstance(adapter, torch.nn.Sequential) or len(adapter) < 2:
        return None, None
    last = adapter[-1]
    if not isinstance(last, torch.nn.Linear):
        return None, None
    trunk = adapter[:-1]
    return trunk, last


def _augment(h: torch.Tensor) -> torch.Tensor:
    ones = torch.ones(h.shape[0], 1, device=h.device, dtype=h.dtype)
    return torch.cat([h, ones], dim=1)


@torch.no_grad()
def accumulate_normal_equations(trunk, last, pair_iter, device):
    """Stream float64 normal equations over ``(z_old, z_new)`` batches.

    Returns a dict with HH (d+1, d+1), HY (d+1, S), yy = sum ||y||^2,
    yp = sum <pred_old, y>, pp = sum ||pred_old||^2, n samples, dim = d+1,
    hidden = d, out = S.  ``pair_iter`` yields (z_old, z_new) float tensors.
    """
    HH = HY = None
    yy = yp = pp = 0.0
    n = 0
    hidden = out_dim = 0
    for z_old, z_new in pair_iter:
        z_old = z_old.detach().to(device=device, dtype=torch.float32)
        z_new = z_new.detach().to(device=device, dtype=torch.float32)
        h = trunk(z_old).float()
        ha = _augment(h).double()
        y64 = z_new.double()
        if HH is None:
            hidden = int(h.shape[1])
            out_dim = int(y64.shape[1])
            d = hidden + 1
            HH = torch.zeros(d, d, dtype=torch.float64, device=device)
            HY = torch.zeros(d, out_dim, dtype=torch.float64, device=device)
        HH += ha.t() @ ha
        HY += ha.t() @ y64
        pred = last(h).double()
        yy += float((y64 * y64).sum())
        yp += float((pred * y64).sum())
        pp += float((pred * pred).sum())
        n += int(z_old.shape[0])
    return {"HH": HH, "HY": HY, "yy": yy, "yp": yp, "pp": pp, "n": n,
            "hidden": hidden, "out": out_dim,
            "dim": (hidden + 1) if HH is not None else 0}


def solve_ridge_last_layer(HH, HY, ridge_rel: float = RIDGE_REL_DEFAULT):
    """Solve ``(HH + lam I) W = HY`` with scale-free ridge; returns (W, lam)."""
    d = int(HH.shape[0])
    tr = float(torch.diagonal(HH).sum())
    lam = float(ridge_rel) * max(tr / float(max(d, 1)), _EPS)
    A = HH + lam * torch.eye(d, dtype=HH.dtype, device=HH.device)
    try:
        W = torch.linalg.solve(A, HY)
    except Exception:
        W = torch.linalg.lstsq(A, HY).solution
    return W, lam


def mse_from_normal_equations(HH, HY, yy, W, n) -> float:
    quad = float((W * (HH @ W)).sum())
    cross = float((W * HY).sum())
    out = int(W.shape[1]) if W.ndim == 2 else 1
    denom = float(max(int(n), 1) * max(out, 1))
    return max(0.0, (quad - 2.0 * cross + float(yy)) / denom)


def mse_before(acc) -> float:
    out = int(acc.get("out", 0)) or 1
    denom = float(max(int(acc["n"]), 1) * max(out, 1))
    return max(0.0, (float(acc["pp"]) - 2.0 * float(acc["yp"]) + float(acc["yy"])) / denom)


def apply_last_layer(last, W: torch.Tensor) -> None:
    """Copy the augmented (d+1, S) solution into ``last`` (in place)."""
    with torch.no_grad():
        last.weight.data.copy_(W[:-1].t().to(device=last.weight.device,
                                            dtype=last.weight.dtype))
        last.bias.data.copy_(W[-1].to(device=last.bias.device,
                                      dtype=last.bias.dtype))


@torch.no_grad()
def varpro_close_last_layer(adapter, old_model, model, trn_loader, device,
                            ridge_rel: float = RIDGE_REL_DEFAULT) -> dict:
    """One closed-form variable-projection closure of the refit output layer.

    Fail-closed: any structural/degenerate/non-finite condition leaves the
    adapter untouched and returns ``fallback = 1`` with a ``reason``.
    """
    st = {
        "applied": 0, "fallback": 1, "reason": "",
        "n_samples": 0, "dim": 0, "hidden": 0, "out": 0,
        "ridge": 0.0, "mse_before": 0.0, "mse_after": 0.0,
        "rel_improve": 0.0, "delta_w_norm": 0.0,
        "w_norm_before": 0.0, "w_norm_after": 0.0,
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

        acc = accumulate_normal_equations(trunk, last, _pairs(), device)
        n = int(acc["n"])
        HH, HY = acc["HH"], acc["HY"]
        st["n_samples"] = n
        st["dim"] = int(acc["dim"])
        st["hidden"] = int(acc["hidden"])
        st["out"] = int(acc["out"])
        if n < 2 or HH is None or HY is None:
            st["reason"] = "empty_or_missing"
            return st
        if not (bool(torch.isfinite(HH).all()) and bool(torch.isfinite(HY).all())
                and math.isfinite(float(acc["yy"]))):
            st["reason"] = "non_finite_stats"
            return st
        W_new, lam = solve_ridge_last_layer(HH, HY, ridge_rel=ridge_rel)
        if not bool(torch.isfinite(W_new).all()):
            st["reason"] = "non_finite_solution"
            return st
        before = mse_before(acc)
        after = mse_from_normal_equations(HH, HY, acc["yy"], W_new, n)
        if not (math.isfinite(before) and math.isfinite(after)):
            st["reason"] = "non_finite_mse"
            return st
        W_old = torch.cat([
            last.weight.detach().double().t(),
            last.bias.detach().double().unsqueeze(0)], dim=0)
        st.update({
            "ridge": float(lam),
            "mse_before": float(before),
            "mse_after": float(after),
            "rel_improve": float((before - after) / max(before, _EPS)),
            "delta_w_norm": float((W_new - W_old).norm()),
            "w_norm_before": float(W_old.norm()),
            "w_norm_after": float(W_new.norm()),
        })
        if not (after <= before + 1e-12 * max(1.0, before)):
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
    rec = {
        "event": "h6_c120_vpl",
        "phase": "boundary",
        "task": int(task),
        "vpl_active": 1,
        "vpl_applied": int(st.get("applied", 0)),
        "vpl_fallback": int(st.get("fallback", 1)),
        "vpl_reason": str(st.get("reason", "")),
        "vpl_samples": int(st.get("n_samples", 0)),
        "vpl_dim": int(st.get("dim", 0)),
        "vpl_hidden": int(st.get("hidden", 0)),
        "vpl_ridge": float(st.get("ridge", 0.0)),
        "vpl_mse_before": float(st.get("mse_before", 0.0)),
        "vpl_mse_after": float(st.get("mse_after", 0.0)),
        "vpl_rel_improve": float(st.get("rel_improve", 0.0)),
        "vpl_delta_w_norm": float(st.get("delta_w_norm", 0.0)),
        "vpl_w_norm_before": float(st.get("w_norm_before", 0.0)),
        "vpl_w_norm_after": float(st.get("w_norm_after", 0.0)),
    }
    return rec

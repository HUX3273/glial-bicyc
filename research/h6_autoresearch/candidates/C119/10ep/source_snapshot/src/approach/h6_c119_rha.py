# -*- coding: utf-8 -*-
"""C119 RHA — Robust Huberized Anchor (scale-free bounded-influence anchor).

Parent backbone-reaching anchor in ``bicyc_lebt.Appr._distill_routed`` (default
MSE branch)::

    L_new2old = mean_i r_i,     r_i = mean_s (D_g(z_new_i)_s - z_old_i_s)^2

The feature gradient of this term is linear in the residual norm: a small
tail of large-residual samples dominates the batch anchor gradient.  Those
are exactly the samples whose new-model features deviate most from the
frozen old-model frame (the acquisition-conflict samples).  C119 replaces the
linear influence ``r -> r`` by a concave, monotone, scale-free surrogate whose
influence saturates at a batch-relative scale:

    s^2        = mean_i r_i                      (detached)
    rho(r)     = 2 * kappa * s^2 * (sqrt(1 + r / (kappa * s^2)) - 1)
    L_RHA      = mean_i rho(r_i)

with the fixed dimensionless shape constant ``kappa = 4`` (saturation at
``2 * RMS`` residual norm; not tuned on any protocol).

Mathematical properties (all checked in tests/test_h6_c119_rha.py):

* small-residual limit:  rho(r) = r + O(r^2 / (kappa s^2)), so samples with
  r << s^2 keep the parent MSE dose and gradient;
* influence:  d rho / d r = (1 + r / (kappa s^2))^{-1/2} in (0, 1]; the
  per-sample gradient norm is bounded by ``2 * sqrt(kappa) * s`` instead of
  growing linearly with ||e||;
* positive homogeneity:  rho(c r) = c * rho(r) for any c > 0 (degree 1 in r,
  degree 2 in residuals) -> same units and global scale as the parent MSE,
  so the frozen lambda_bi keeps its meaning;
* zero residual -> zero loss and zero gradient;
* kappa = 4 -> samples with r <= mean(r) keep gradient weight
  >= 1/sqrt(1 + 1/4) = 0.894 (bulk dose preserved within ~11%); only the
  heavy tail is capped.

The term acts only where the parent default anchor branch acts: the backbone
feature gradient of L_new2old.  No other loss, mask, state write, readout,
optimizer or hyper-parameter is changed.
"""
from __future__ import annotations

import math

import torch

ENV_FLAG = "GLIA_H6_RHA"
KAPPA_DEFAULT = 4.0
_EPS = 1e-12


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the RHA flag and env allows it."""
    if str(__import__("os").environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_robust_huber_anchor", False))


def huber_anchor_loss(res_sq: torch.Tensor, kappa: float = KAPPA_DEFAULT):
    """Return ``(loss, stats)`` for per-sample squared anchor residuals.

    ``res_sq`` is a 1-D tensor of per-sample mean squared residuals
    ``r_i = mean_s (D_g(z_new_i)_s - z_old_i_s)^2`` (>= 0).  The returned loss
    is the scalar mean of the concave surrogate; ``stats`` carries the
    telemetry fields.  Degenerate inputs (empty, non-finite) fail closed to
    the parent MSE value and set ``stats["fallback"] = 1``.
    """
    stats = {
        "samples": 0,
        "res_mean": 0.0,
        "scale": 0.0,
        "weight_mean": 0.0,
        "tail_frac": 0.0,
        "grad_tail_frac": 0.0,
        "res_max": 0.0,
        "fallback": 0,
    }
    if not torch.is_tensor(res_sq) or res_sq.numel() == 0:
        stats["fallback"] = 1
        if torch.is_tensor(res_sq) and res_sq.numel() > 0:
            return res_sq.mean(), stats
        return res_sq.sum() if torch.is_tensor(res_sq) else torch.zeros(()), stats
    r_det = res_sq.detach().float().reshape(-1)
    if not bool(torch.isfinite(r_det).all()) or not bool(torch.isfinite(res_sq).all()):
        stats["fallback"] = 1
        return res_sq.float().mean(), stats
    kappa = float(kappa)
    if not math.isfinite(kappa) or kappa <= 0.0:
        stats["fallback"] = 1
        return res_sq.float().mean(), stats
    n = int(r_det.numel())
    r_pos = r_det.clamp_min(0.0)
    s2 = r_pos.mean().detach()
    # Degenerate all-zero residual: rho(0) = 0 with zero gradient.
    if float(s2) <= _EPS:
        z = (res_sq.float() * 0.0).sum()
        stats.update({"samples": n, "res_mean": 0.0, "scale": 0.0,
                      "weight_mean": 0.0, "tail_frac": 0.0,
                      "grad_tail_frac": 0.0, "res_max": 0.0})
        return z, stats
    ks2 = kappa * s2                                   # detached scale
    r_grad = res_sq.float().reshape(-1).clamp_min(0.0)
    rho = 2.0 * ks2 * (torch.sqrt(1.0 + r_grad / ks2) - 1.0)
    loss = rho.mean()
    with torch.no_grad():
        w = torch.rsqrt(1.0 + r_pos / ks2)                # d rho / d r in (0, 1]
        tail = r_pos > ks2
        rsum = float(r_pos.sum().clamp_min(_EPS))
        gw = r_pos * w
        gw_sum = float(gw.sum().clamp_min(_EPS))
        stats.update({
            "samples": n,
            "res_mean": float(s2),
            "scale": float(s2),
            "weight_mean": float(w.mean()),
            "tail_frac": float(r_pos[tail].sum() / rsum) if bool(tail.any()) else 0.0,
            "grad_tail_frac": float(gw[tail].sum() / gw_sum) if bool(tail.any()) else 0.0,
            "res_max": float(r_pos.max()),
        })
    return loss, stats


class Stats:
    """Per-task accumulator of RHA telemetry (write-only, never a loss input)."""

    def __init__(self):
        self.reset(keep_total=False)

    def reset(self, keep_total: bool = True):
        total = getattr(self, "calls_total", 0) if keep_total else 0
        self.calls = 0
        self.samples = 0
        self.res_mean_sum = 0.0
        self.scale_sum = 0.0
        self.weight_sum = 0.0
        self.tail_sum = 0.0
        self.grad_tail_sum = 0.0
        self.res_max = 0.0
        self.fallbacks = 0
        self.calls_total = total

    def add(self, stats: dict):
        self.calls += 1
        self.calls_total = int(getattr(self, "calls_total", 0)) + 1
        self.samples += int(stats.get("samples", 0))
        self.res_mean_sum += float(stats.get("res_mean", 0.0))
        self.scale_sum += float(stats.get("scale", 0.0))
        self.weight_sum += float(stats.get("weight_mean", 0.0))
        self.tail_sum += float(stats.get("tail_frac", 0.0))
        self.grad_tail_sum += float(stats.get("grad_tail_frac", 0.0))
        self.res_max = max(self.res_max, float(stats.get("res_max", 0.0)))
        self.fallbacks += int(stats.get("fallback", 0))

    def record(self, task: int) -> dict:
        c = max(1, int(self.calls))
        rec = {
            "event": "h6_c119_rha",
            "phase": "task_end",
            "task": int(task),
            "rha_active": 1,
            "rha_calls": int(self.calls),
            "rha_calls_total": int(getattr(self, "calls_total", 0)),
            "rha_samples": int(self.samples),
            "rha_res_mean": float(self.res_mean_sum / c),
            "rha_scale_mean": float(self.scale_sum / c),
            "rha_weight_mean": float(self.weight_sum / c),
            "rha_tail_frac_mean": float(self.tail_sum / c),
            "rha_grad_tail_frac_mean": float(self.grad_tail_sum / c),
            "rha_res_max": float(self.res_max),
            "rha_fallback_calls": int(self.fallbacks),
            "rha_kappa": float(KAPPA_DEFAULT),
        }
        self.reset(keep_total=True)
        return rec

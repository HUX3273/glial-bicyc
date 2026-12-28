# -*- coding: utf-8 -*-
"""C102 WCA — whitened current-batch anchor for the backbone-reaching KD term.

H6-AR's only backbone-reaching KD term is the Euclidean coordinate MSE

    L_parent = mean_{b,s} ( D_g(z_new_b)_s - z_old_b,s )^2,

i.e. the paired residual is measured in the isotropic metric I on the 64-D
feature space.  ``z_old`` is the frozen old model's response on the current
task's (augmented) training batch, so its empirical covariance ``Sigma_o`` is
the second-moment geometry the current feature distribution actually resolves.
It is strongly anisotropic: the current task's between-class variation
dominates a few directions while the remaining directions have much smaller
variance, and the raw feature power grows 2-4x along P3 chains (C097/C100
diagnostics).  Coordinate MSE weights every anchor error component strictly by
its raw variance, so it spends the largest penalty exactly on the broad
(current-task) directions where the current CE needs to move, and the least on
the narrow directions the canonical readout's precision resolves most sharply.

WCA measures the *same* paired residual in the Mahalanobis metric of the
teacher batch distribution, built with the canonical readout's own covariance
preprocessing (shrinkage multiple 3, correlation normalisation) and
trace-normalised so the mean eigenvalue is 1:

    Sigma_o = (1/B) sum_b (z_old_b - mu_o)(z_old_b - mu_o)^T      (detached)
    M = Sigma_o + 3 * (tr Sigma_o / S) I + 1e-8 I
    C = diag(M)^{-1/2} M diag(M)^{-1/2}                            (correlation)
    P = S * C^{-1} / tr(C^{-1})                                    (tr P = S)
    r_b = D_g(z_new_b) - z_old_b
    L_WCA = (1/(B S)) sum_b r_b^T P r_b

Properties
----------
* P = P^T > 0 and tr(P) = S (mean eigenvalue 1): dose-calibrated.  When the
  teacher covariance is isotropic (C = I) P = I and L_WCA equals
  ``F.mse_loss(D_g(z_new), z_old)`` exactly.
* Shape invariance: Sigma_o -> k Sigma_o (k > 0) leaves P unchanged, and
  L_WCA remains homogeneous of degree 2 in feature scale exactly like the
  parent MSE (no scalar dose/gauge change relative to lambda_bi = 2.95).
* Pairing preserved: unlike a moment-matching functional this keeps the
  instance-wise paired residual; only the inner product (metric) changes.
* Gradient flows only through z_new (teacher statistics and z_old are
  detached): dL/dz_new = (2/(B S)) (D_g(z_new) - z_old) P.
* Fail-closed on shape/device/B<2/non-finite input; fp16/bf16 promoted to
  fp32 for the metric.

The module exposes ``flag_enabled`` (``H6InvariantConfig`` flag
``use_whitened_batch_anchor`` plus the ``GLIA_H6_WCA=0`` kill switch),
``whitened_anchor`` and ``WCAStats`` (per-task JSONL telemetry accumulator).
"""
from __future__ import annotations

import os
from typing import Dict, Tuple

import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_WCA"
# Canonical readout covariance shrinkage multiple used by bicyc.Appr.train_loop
# (shrink_cov(cov, 3)): reused here rather than introducing a new constant.
READOUT_SHRINK = 3.0
READOUT_EPS = 1e-8


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the WCA flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_whitened_batch_anchor", False))


def _sym(mat: torch.Tensor) -> torch.Tensor:
    return 0.5 * (mat + mat.transpose(-1, -2))


def whitened_anchor(
    z_hat: torch.Tensor,
    z_old: torch.Tensor,
    *,
    shrink: float = READOUT_SHRINK,
    eps: float = READOUT_EPS,
) -> Tuple[torch.Tensor, Dict[str, float]]:
    """Return ``(loss, stats)`` for the whitened current-batch anchor.

    ``z_hat`` ``[B, S]`` is differentiable (``D_g(z_new)``); ``z_old`` ``[B, S]``
    is the frozen teacher batch (detached here).
    """
    if z_hat.ndim != 2 or z_old.ndim != 2:
        raise ValueError("whitened_anchor expects [B, S] tensors")
    if z_hat.shape != z_old.shape:
        raise ValueError(
            "WCA anchor shape mismatch: %s vs %s" % (tuple(z_hat.shape), tuple(z_old.shape)))
    B, S = int(z_hat.shape[0]), int(z_hat.shape[1])
    if B < 2:
        raise ValueError("WCA anchor needs batch size >= 2 for a covariance")
    if int(S) < 1:
        raise ValueError("WCA anchor needs a positive feature dimension")
    if z_hat.device != z_old.device:
        raise ValueError("WCA anchor inputs must share a device")

    work_dtype = (torch.float32 if z_hat.dtype in (torch.float16, torch.bfloat16)
                  else z_hat.dtype)
    new = z_hat.to(work_dtype)
    old = z_old.detach().to(work_dtype)
    if not (torch.isfinite(new).all() and torch.isfinite(old).all()):
        raise FloatingPointError("non-finite WCA anchor input")

    eye = torch.eye(S, device=old.device, dtype=work_dtype)
    mu_o = old.mean(dim=0)
    xo = old - mu_o
    cov_o = _sym((xo.transpose(0, 1) @ xo) / float(B))
    tr_o = torch.trace(cov_o)
    if not bool(torch.isfinite(tr_o)):
        raise FloatingPointError("non-finite teacher batch covariance")
    diag_mean = tr_o / float(S)
    M = _sym(cov_o + float(shrink) * diag_mean.clamp_min(0.0) * eye) + float(eps) * eye
    diag = torch.diagonal(M)
    if not bool((diag > 0).all()):
        raise RuntimeError("WCA anchor: non-positive covariance diagonal")
    inv_sqrt = diag.clamp_min(1e-30).rsqrt()
    C = _sym(M * inv_sqrt[:, None] * inv_sqrt[None, :])
    try:
        P_raw = torch.linalg.inv(C)
    except Exception as exc:                     # fail closed, never silently skip
        raise RuntimeError("WCA anchor: teacher correlation precision failed") from exc
    P_raw = _sym(P_raw)
    tr_p = torch.trace(P_raw)
    if not bool(torch.isfinite(tr_p)) or float(tr_p) <= 0.0:
        raise RuntimeError("WCA anchor: invalid correlation precision trace")
    P = _sym(P_raw * (float(S) / tr_p))

    r = new - old
    quad = ((r @ P) * r).sum(dim=1)
    loss = quad.mean() / float(S)
    if not bool(torch.isfinite(loss)):
        raise FloatingPointError("non-finite WCA anchor loss")

    with torch.no_grad():
        parent_mse = F.mse_loss(new.detach(), old)
        ev_c = torch.linalg.eigvalsh(C.detach())
        ev_c = ev_c.clamp_min(1e-30)
        # P = (S / tr_p) * C^{-1}: eigenvalues are (S/tr_p)/ev_c
        p_scale = float(S) / float(tr_p)
        p_min = float(p_scale / float(ev_c.max()))
        p_max = float(p_scale / float(ev_c.min()))
        frob_dev = float((P.detach() - eye).norm() / (float(S) ** 0.5))
        stats = {
            "c102_wca_loss": float(loss.detach()),
            "c102_wca_parent_mse": float(parent_mse),
            "c102_wca_ratio": (float(loss.detach()) / float(parent_mse)) if float(parent_mse) > 0.0 else 0.0,
            "c102_wca_feature_power": float(diag_mean.detach()),
            "c102_wca_p_min": p_min,
            "c102_wca_p_max": p_max,
            "c102_wca_cond": p_max / max(p_min, 1e-30),
            "c102_wca_frob_dev": frob_dev,
        }
    return loss, stats


class WCAStats:
    """Per-task accumulator for WCA telemetry (emitted once at task end)."""

    _MEAN_KEYS = (
        "c102_wca_loss",
        "c102_wca_parent_mse",
        "c102_wca_ratio",
        "c102_wca_feature_power",
        "c102_wca_p_min",
        "c102_wca_p_max",
        "c102_wca_cond",
        "c102_wca_frob_dev",
    )
    _EXTREME_KEYS = (
        "c102_wca_p_min",
        "c102_wca_p_max",
        "c102_wca_cond",
    )

    def __init__(self):
        self.reset()

    def reset(self):
        self.batches = 0
        self.sums = {k: 0.0 for k in self._MEAN_KEYS}
        self.mins = {k: None for k in self._EXTREME_KEYS}
        self.maxs = {k: None for k in self._EXTREME_KEYS}

    def update(self, stats: Dict[str, float]) -> None:
        self.batches += 1
        for k in self._MEAN_KEYS:
            v = float(stats.get(k, 0.0))
            if v == v and abs(v) != float("inf"):
                self.sums[k] += v
                if k in self._EXTREME_KEYS:
                    self.mins[k] = v if self.mins[k] is None else min(self.mins[k], v)
                    self.maxs[k] = v if self.maxs[k] is None else max(self.maxs[k], v)

    def task_record(self, task: int) -> Dict[str, float]:
        n = max(int(self.batches), 1)
        rec: Dict[str, float] = {
            "event": "h6_c102_wca",
            "phase": "task_end",
            "task": int(task),
            "c102_wca_active": 1.0 if self.batches > 0 else 0.0,
            "c102_wca_batches": float(self.batches),
        }
        for k in self._MEAN_KEYS:
            rec[k + "_mean"] = float(self.sums[k]) / float(n)
        for k in self._EXTREME_KEYS:
            rec[k + "_min"] = float(self.mins[k]) if self.mins[k] is not None else 0.0
            rec[k + "_max"] = float(self.maxs[k]) if self.maxs[k] is not None else 0.0
        return rec

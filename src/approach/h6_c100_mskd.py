# -*- coding: utf-8 -*-
"""C100 MSKD — Moment-Sufficient Knowledge Distillation anchor.

Scientific object
-----------------
H6-AR's new->old distillation anchor is the instance-wise coordinate MSE

    L_parent = mean_{b,s} ( D_g(z_new_b)_s - z_old_b,s )^2,

which is the *only* KD term whose gradient reaches the shared backbone.
H6's memory, however, is moment-based (one Gaussian mean/covariance per
class) and the canonical readout is a quadratic form of L2-normalised
features.  The pointwise MSE is additionally tied to an arbitrary
sample-to-sample pairing: it spends backbone capacity matching idiosyncratic
instance coordinates of the frozen teacher on *new-task* images (an
out-of-domain teacher response), which is exactly the capacity the current
task's CE needs (acquisition), while its marginal value for preserving the
stored Gaussian geometry is limited.

C100 replaces the pairing statistic by the two-moment distributional
divergence between the batch empirical Gaussians of D_g(z_new) = D_g(z_new) and
Z_old = z_old: the squared 2-Wasserstein (Bures-Wasserstein) distance

    W2^2 = ||mu_new - mu_old||^2
           + Tr( Sigma_new + Sigma_old - 2 (Sigma_old^{1/2} Sigma_new Sigma_old^{1/2})^{1/2} )

divided by the feature dimension S so its units match the parent per-entry
MSE (mean squared feature distance) and its scale gauge is identical: under
z -> alpha z both L_parent and W2^2/S scale by alpha^2.

Properties:
  * W2^2/S >= 0 and == 0 iff the batch means and covariances coincide.
  * permutation invariant in the batch (no sample-pairing term).
  * no new coefficient, no task index, no protocol literal, no replay.
  * fail-closed on malformed/non-finite input; B < 2 raises.

The module exposes ``flag_enabled`` (H6-AR flag + ``GLIA_H6_MSKD=0`` kill
switch) and ``MomentAnchorStats`` for per-task JSONL telemetry.
"""
from __future__ import annotations

import os
from typing import Dict, Tuple

import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_MSKD"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the MSKD flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_moment_sufficient_anchor", False))


def _sym(mat: torch.Tensor) -> torch.Tensor:
    return 0.5 * (mat + mat.transpose(-1, -2))


def bures_wasserstein_anchor(
    z_hat: torch.Tensor,
    z_old: torch.Tensor,
    *,
    eps: float = 1e-6,
) -> Tuple[torch.Tensor, Dict[str, float]]:
    """Return ``(loss, stats)`` for the moment-sufficient KD anchor.

    ``z_hat`` ``[B, S]`` is differentiable (the D_g-mapped new-model batch);
    ``z_old`` ``[B, S]`` is the frozen teacher batch (detached here).
    The loss is the squared Bures-Wasserstein distance between the two batch
    empirical Gaussians divided by ``S``:

        loss = ||mu_new - mu_old||^2 / S
             + [tr(Sigma_new) + tr(Sigma_old)
                - 2 tr((Sigma_old^{1/2} Sigma_new Sigma_old^{1/2})^{1/2})] / S

    Identical to the parent per-entry MSE units and gauge-homogeneous of
    degree 2.  A scale-adaptive shared jitter keeps every matrix square root
    differentiable; the identity case (z_hat == z_old) still gives exactly 0
    because the same jitter is added to both covariances.
    """
    if z_hat.ndim != 2 or z_old.ndim != 2:
        raise ValueError("bures_wasserstein_anchor expects [B, S] tensors")
    if z_hat.shape != z_old.shape:
        raise ValueError(
            f"MSKD anchor shape mismatch: {tuple(z_hat.shape)} vs {tuple(z_old.shape)}")
    if int(z_hat.shape[0]) < 2:
        raise ValueError("MSKD anchor needs batch size >= 2 for a covariance")
    if z_hat.device != z_old.device:
        raise ValueError("MSKD anchor inputs must share a device")

    work_dtype = (torch.float32 if z_hat.dtype in (torch.float16, torch.bfloat16)
                  else z_hat.dtype)
    new = z_hat.to(work_dtype)
    old = z_old.detach().to(work_dtype)
    if not (torch.isfinite(new).all() and torch.isfinite(old).all()):
        raise FloatingPointError("non-finite MSKD anchor input")

    B, S = int(new.shape[0]), int(new.shape[1])
    mu_new = new.mean(dim=0)
    mu_old = old.mean(dim=0)
    mean_term = (mu_new - mu_old).pow(2).sum() / float(S)

    xn = new - mu_new
    xo = old - mu_old
    cov_n = _sym((xn.transpose(0, 1) @ xn) / float(B))
    cov_o = _sym((xo.transpose(0, 1) @ xo) / float(B))

    # Shared, scale-adaptive jitter for the PSD square roots.  The teacher
    # covariance is a constant; its eigendecomposition is detached.
    var_scale = 0.5 * (torch.trace(cov_n.detach()) + torch.trace(cov_o)) / float(S)
    jitter = float(eps) * float(torch.clamp(var_scale, min=1e-8).detach())
    eye = torch.eye(S, device=new.device, dtype=work_dtype)
    cov_n = cov_n + jitter * eye
    cov_o = cov_o + jitter * eye

    with torch.no_grad():
        evals_o, evecs_o = torch.linalg.eigh(cov_o)
        evals_o = evals_o.clamp_min(0.0)
        sqrt_o = (evecs_o * torch.sqrt(evals_o)) @ evecs_o.transpose(0, 1)
        sqrt_o = _sym(sqrt_o)

    mid = _sym(sqrt_o @ cov_n @ sqrt_o)
    evals_m, _ = torch.linalg.eigh(mid)
    trace_sqrt = torch.sqrt(evals_m.clamp_min(1e-12)).sum()

    tr_n = torch.trace(cov_n)
    tr_o = torch.trace(cov_o).detach()
    cov_cost = (tr_n + tr_o - 2.0 * trace_sqrt) / float(S)
    loss = mean_term + cov_cost

    with torch.no_grad():
        parent_mse = F.mse_loss(new.detach(), old)
        stats = {
            "c100_w2_total": float(loss.detach()),
            "c100_w2_mean_term": float(mean_term.detach()),
            "c100_w2_cov_term": float(cov_cost.detach()),
            "c100_parent_mse": float(parent_mse),
            "c100_pairing_excess": float(parent_mse) - float(loss.detach()),
            "c100_feature_power": float(var_scale.detach()),
            "c100_batches": 1.0,
        }
    return loss, stats


class MomentAnchorStats:
    """Per-task accumulator for MSKD telemetry (emitted once at task end)."""

    _SUM_KEYS = (
        "c100_w2_total",
        "c100_w2_mean_term",
        "c100_w2_cov_term",
        "c100_parent_mse",
        "c100_pairing_excess",
        "c100_feature_power",
    )

    def __init__(self):
        self.reset()

    def reset(self):
        self.batches = 0
        self.sums = {k: 0.0 for k in self._SUM_KEYS}

    def update(self, stats: Dict[str, float]) -> None:
        self.batches += 1
        for k in self._SUM_KEYS:
            v = float(stats.get(k, 0.0))
            if v == v and abs(v) != float("inf"):
                self.sums[k] += v

    def task_record(self, task: int) -> Dict[str, float]:
        n = max(int(self.batches), 1)
        rec = {
            "event": "h6_c100_mskd",
            "phase": "task_end",
            "task": int(task),
            "c100_mskd_active": 1.0 if self.batches > 0 else 0.0,
            "c100_mskd_batches": float(self.batches),
        }
        for k in self._SUM_KEYS:
            rec[k + "_mean"] = float(self.sums[k]) / float(n)
        if self.sums["c100_parent_mse"] > 0.0:
            rec["c100_w2_ratio_mean"] = float(
                self.sums["c100_w2_total"] / self.sums["c100_parent_mse"])
        else:
            rec["c100_w2_ratio_mean"] = 0.0
        return rec

# -*- coding: utf-8 -*-
"""C118 CSWR — old-support covariate-shift weighting of the boundary A-map refit.

Scientific object
-----------------
At every task boundary ``t > 0`` H6-AR fits the boundary transport map ``A_g``
by minimizing the empirical pair risk over the *current task's* paired features

    q_t:  (z_old(x_i), z_new(x_i)),  x_i ~ current task train distribution,

while the fitted map is then applied to the *stored old-class Gaussians*

    p_old(z) = (1/C) sum_c N(z; mu_c, Sigma_c),

which in general occupy a different region of the old feature space than the
current-task pairs (covariate shift / support extrapolation).  Unweighted MSE
on q_t therefore optimizes the map where it is trained, not where it is used.

Mechanism
---------
Reweight every boundary-refit pair by the bounded density-ratio responsibility

    w(z) = p_old(z) / (p_old(z) + q_t(z)) = sigmoid(log p_old(z) - log q_t(z)),

where ``p_old`` is the stored old-class Gaussian mixture (means/covs already in
the old frame, Cholesky precisions and log-determinants precomputed once per
boundary) and ``q_t`` is the batch Gaussian of ``z_old`` (mean and covariance
of the current minibatch, detached).  The refit pair loss becomes the
self-normalized weighted risk

    L_w(theta) = sum_i w_i ||A_theta(z_old,i) - z_new,i||^2 / sum_i w_i .

Since w(z) = p(z)/(p+q) is the likelihood ratio (up to the normalizer Z_r) of
the overlap/fidelity distribution r(z) = p(z) q(z) / (p(z)+q(z)) / Z_r with
respect to q, the self-normalized weighted risk is a consistent estimator of
E_r[loss]: it concentrates the map fit on the common support of old memory and
current-task pairs while keeping every weight in (0, 1) (finite variance, no
unbounded p/q explosion).  No labels, task index, protocol literal, replay
sample or new hyper-parameter enters; the weight depends only on stored
statistics and current-task old features.  Degenerate/non-finite weights fall
back to uniform weights (parent arithmetic) and are counted in telemetry.
"""
from __future__ import annotations

import math
import os
from typing import Dict, Optional, Tuple

import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_C118"
JITTER_REL = 1.0e-4
DIAG_EPS = 1.0e-8
FALLBACK_MIN_WEIGHT_MEAN = 1.0e-6
LOG_2PI = math.log(2.0 * math.pi)


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the C118 flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_old_support_weighted_refit", False))


def _precision_logdet(cov: torch.Tensor) -> Tuple[torch.Tensor, float, bool]:
    """Return ``(precision, logdet, ok)`` for a symmetric PSD matrix (float32)."""
    try:
        c = 0.5 * (cov.float() + cov.float().t())
        eye = torch.eye(c.shape[0], device=c.device, dtype=c.dtype)
        L = torch.linalg.cholesky(c + 1e-12 * eye)
        logdet = float(2.0 * torch.log(torch.diagonal(L)).sum().item())
        prec = torch.cholesky_inverse(L)
        prec = 0.5 * (prec + prec.t())
        if not bool(torch.isfinite(prec).all()) or not math.isfinite(logdet):
            raise RuntimeError("non-finite precision/logdet")
        return prec, logdet, True
    except Exception:
        try:
            vals, vecs = torch.linalg.eigh(0.5 * (cov.float() + cov.float().t()))
            vals = vals.clamp_min(1e-8)
            logdet = float(torch.log(vals).sum().item())
            prec = (vecs * (1.0 / vals)) @ vecs.t()
            prec = 0.5 * (prec + prec.t())
            if not bool(torch.isfinite(prec).all()) or not math.isfinite(logdet):
                return torch.zeros_like(cov, dtype=torch.float32), 0.0, False
            return prec, logdet, True
        except Exception:
            return torch.zeros_like(cov, dtype=torch.float32), 0.0, False


class OldSupportModel:
    """Stored old-class Gaussian mixture density in the boundary old frame."""

    def __init__(self, means: torch.Tensor, covs: torch.Tensor):
        m = means.detach().float()
        c = covs.detach().float()
        if m.ndim != 2 or c.ndim != 3 or c.shape[0] != m.shape[0] or c.shape[1:] != (m.shape[1], m.shape[1]):
            raise ValueError("old support model expects means (C,S) and covs (C,S,S)")
        if m.shape[0] < 1 or m.shape[1] < 1:
            raise ValueError("empty old support")
        if not bool(torch.isfinite(m).all()) or not bool(torch.isfinite(c).all()):
            raise ValueError("non-finite old support statistics")
        self.dim = int(m.shape[1])
        self.n_classes = int(m.shape[0])
        self.device = m.device
        eye = torch.eye(self.dim, device=m.device, dtype=torch.float32)
        cs = 0.5 * (c + c.transpose(1, 2))
        dg = torch.diagonal(cs, dim1=1, dim2=2).mean(dim=1).clamp_min(DIAG_EPS)
        reg = cs + (JITTER_REL * dg + DIAG_EPS)[:, None, None] * eye
        precs = []
        logdets = []
        for i in range(self.n_classes):
            prec, logdet, ok = _precision_logdet(reg[i])
            if not ok:
                raise RuntimeError(f"old class {i} covariance precision failed")
            precs.append(prec)
            logdets.append(logdet)
        self.means = m.to(device=m.device)
        self.prec = torch.stack(precs, dim=0)
        self.log_const = -0.5 * (self.dim * LOG_2PI + torch.tensor(
            logdets, dtype=torch.float32, device=m.device))

    def weights(self, z_old: torch.Tensor) -> Tuple[torch.Tensor, Dict[str, float]]:
        """Bounded old-support responsibilities w_i in (0,1) for a batch."""
        z = z_old.detach().float()
        B = int(z.shape[0]) if z.ndim == 2 else 0
        if B < 1 or z.shape[1] != self.dim:
            w = torch.ones(max(B, 1), device=z.device, dtype=torch.float32)
            return w, self._stats(w, 0.0, 0.0, True)
        try:
            means = self.means.to(device=z.device)
            prec = self.prec.to(device=z.device)
            log_const = self.log_const.to(device=z.device)
            diff = z.unsqueeze(1) - means.unsqueeze(0)                    # (B,C,S)
            proj = torch.einsum("bcs,cst->bct", diff, prec)              # (B,C,S)
            quad = (proj * diff).sum(-1).clamp_min(0.0)                  # (B,C)
            logp_c = log_const.unsqueeze(0) - 0.5 * quad
            log_p = torch.logsumexp(logp_c, dim=1) - math.log(self.n_classes)
            mq = z.mean(dim=0, keepdim=True)
            zc = z - mq
            covq = (zc.t() @ zc) / float(max(B - 1, 1))
            dq = torch.diagonal(covq).mean().clamp_min(DIAG_EPS)
            eye = torch.eye(self.dim, device=z.device, dtype=torch.float32)
            covq = 0.5 * (covq + covq.t()) + (JITTER_REL * dq + DIAG_EPS) * eye
            precq, logdetq, ok = _precision_logdet(covq)
            if not ok:
                raise RuntimeError("batch Gaussian precision failed")
            precq = precq.to(device=z.device)
            quadq = ((zc @ precq) * zc).sum(dim=1)
            log_q = -0.5 * (self.dim * LOG_2PI + logdetq + quadq)
            logit = log_p - log_q
            w = torch.sigmoid(logit)
            if not bool(torch.isfinite(w).all()) or float(w.sum().item()) <= FALLBACK_MIN_WEIGHT_MEAN * float(B):
                w = torch.ones(B, device=z.device, dtype=torch.float32)
                return w, self._stats(w, float((log_p - log_q).mean().item()), 0.0, True)
            return w, self._stats(w, float((log_p - log_q).mean().item()), 0.0, False)
        except Exception:
            w = torch.ones(B, device=z.device, dtype=torch.float32)
            return w, self._stats(w, 0.0, 0.0, True)

    @staticmethod
    def _stats(w: torch.Tensor, gap: float, unused: float, fallback: bool) -> Dict[str, float]:
        B = int(w.numel())
        wf = w.detach().float()
        s1 = float(wf.sum().item())
        s2 = float(wf.pow(2).sum().item())
        ess = (s1 * s1) / (float(B) * max(s2, 1e-12)) if B > 0 else 0.0
        return {
            "weight_mean": float(wf.mean().item()) if B > 0 else 0.0,
            "weight_max": float(wf.max().item()) if B > 0 else 0.0,
            "weight_ess_frac": float(ess),
            "logp_gap_mean": float(gap),
            "fallback": bool(fallback),
        }


def build_old_support_model(means, covs) -> Optional[OldSupportModel]:
    """Build the stored old-class mixture model, or None fail-closed."""
    try:
        return OldSupportModel(means, covs)
    except Exception:
        return None


def weighted_mse(pred: torch.Tensor, target: torch.Tensor, weights: torch.Tensor) -> torch.Tensor:
    """Self-normalized weighted mean squared error over batch rows."""
    if pred.shape != target.shape:
        raise ValueError("pred and target shapes must match")
    if pred.ndim != 2:
        raise ValueError("weighted_mse expects 2-D feature tensors")
    w = weights.to(device=pred.device, dtype=pred.dtype).reshape(-1)
    if int(w.numel()) != int(pred.shape[0]):
        return F.mse_loss(pred, target)
    per_row = (pred - target).pow(2).mean(dim=1)
    denom = w.sum().clamp_min(1e-12)
    return (w * per_row).sum() / denom


class WeightStatsAccumulator:
    """Per-boundary accumulation of weight telemetry across refit batches."""

    def __init__(self):
        self.batches = 0
        self.fallback_batches = 0
        self.logp_gap_sum = 0.0
        self.weight_mean_sum = 0.0
        self.weight_max = 0.0
        self.ess_sum = 0.0
        self.loss_sum = 0.0

    def update(self, stats: Dict[str, float], loss_value: float) -> None:
        self.batches += 1
        self.fallback_batches += int(bool(stats.get("fallback", False)))
        self.logp_gap_sum += float(stats.get("logp_gap_mean", 0.0))
        self.weight_mean_sum += float(stats.get("weight_mean", 0.0))
        self.weight_max = max(self.weight_max, float(stats.get("weight_max", 0.0)))
        self.ess_sum += float(stats.get("weight_ess_frac", 0.0))
        if math.isfinite(float(loss_value)):
            self.loss_sum += float(loss_value)

    def summary(self) -> Dict[str, float]:
        n = max(self.batches, 1)
        return {
            "c118_batches": int(self.batches),
            "c118_fallback_batches": int(self.fallback_batches),
            "c118_weight_mean": float(self.weight_mean_sum / n),
            "c118_weight_max": float(self.weight_max),
            "c118_weight_ess_frac": float(self.ess_sum / n),
            "c118_logp_gap_mean": float(self.logp_gap_sum / n),
            "c118_weighted_loss_mean": float(self.loss_sum / n),
        }


def telemetry_record(acc: WeightStatsAccumulator, task: int) -> Dict[str, float]:
    """Numeric telemetry record (event prefix ``h6_`` -> diag_counts)."""
    out = {
        "event": "h6_c118_cswr",
        "phase": "boundary_refit",
        "task": int(task),
        "c118_active": 1,
    }
    out.update(acc.summary())
    return out

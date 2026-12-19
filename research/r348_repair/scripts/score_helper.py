#!/usr/bin/env python3
"""R345 Stage-0 offline-only score helper. Mirrors the deployed H6 readout math.

No src/approach files are modified. Ground truth parity is checked against
bicyc.Appr.eval and bicyc_lebt.Appr._evaluate_raw_gate in run_stage0.py.
"""
from __future__ import annotations

import torch
import torch.nn.functional as F


def ca_gate_local(dists: torch.Tensor, ca_states: torch.Tensor, beta: float = 0.08):
    """Numerical copy of bicyc_lebt.ca_protect_gate (read-only)."""
    c_min, c_max = ca_states.min(), ca_states.max()
    span = (c_max - c_min) if float(c_max - c_min) > 1e-8 else None
    norm_ca = ((ca_states - c_min) / span) if span is not None else torch.zeros_like(ca_states)
    return (1.0 - beta * norm_ca).clamp(min=0.5, max=1.0).unsqueeze(0)


def official_scores(features, means, covs_inverted, normalize=True):
    """Official branch: score = -Mahalanobis distance, higher is better."""
    if normalize:
        diff = (F.normalize(features.unsqueeze(1), p=2, dim=-1)
                - F.normalize(means.unsqueeze(0), p=2, dim=-1))
    else:
        diff = features.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ covs_inverted.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    return -(res.squeeze(2).squeeze(2))


def lebt_scores(features, means, covs_inverted, ca_states, beta=0.08,
                hybrid_tasks=0, hybrid_weight=1.0, task_offset=None):
    """Active LEBT branch: raw Mahalanobis + class-wise Ca gate (+ optional hybrid)."""
    n_seen = int(means.shape[0])
    diff = features.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ covs_inverted.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    dist = res.squeeze(2).squeeze(2).clamp_min(0)
    gate = ca_gate_local(dist, ca_states[:n_seen].detach().float(), beta)
    scores = -(dist * gate)
    if int(hybrid_tasks) > 0 and task_offset is not None:
        offsets = list(task_offset)
        n_early = int(offsets[min(int(hybrid_tasks), len(offsets)) - 1])
        n_early = min(n_early, n_seen)
        if n_early > 0:
            feat_n = F.normalize(features, p=2, dim=-1)
            mean_n = F.normalize(means[:n_early], p=2, dim=-1)
            diff_n = feat_n.unsqueeze(1) - mean_n.unsqueeze(0)
            res_n = diff_n.unsqueeze(2) @ covs_inverted.unsqueeze(0)
            res_n = res_n @ diff_n.unsqueeze(3)
            dist_n = res_n.squeeze(2).squeeze(2).clamp_min(0)
            raw = (dist * gate)[:, :n_early]
            scores[:, :n_early] = -((1.0 - float(hybrid_weight)) * raw
                                    + float(hybrid_weight) * dist_n[:, :n_early])
    return scores


def shrink_cov_official(cov: torch.Tensor, alpha1: float = 3.0, alpha2: float = 0.0):
    """Exact official shrink_cov(cov, alpha1, alpha2) semantics."""
    cov = cov.float()
    d = cov.shape[0]
    I = torch.eye(d, device=cov.device, dtype=cov.dtype)
    diag_mean = torch.mean(torch.diagonal(cov))
    mask = I == 0.0
    off_diag_mean = torch.mean(cov[mask]) if bool(mask.any()) else torch.tensor(0.0, device=cov.device)
    return cov + alpha1 * diag_mean * I + alpha2 * off_diag_mean * (1.0 - I) + 1e-8 * I


def norm_cov_official(cov: torch.Tensor):
    """Exact official norm_cov: cov / (std_i * std_j)."""
    cov = cov.float()
    diag = torch.diagonal(cov)
    std = torch.sqrt(diag + 1e-12)
    return cov / (std[:, None] * std[None, :] + 1e-12)


def covs_to_inverted(covs: torch.Tensor, normalize: bool = True):
    """Official train_loop preprocessing: symmetrize -> shrink(3) -> norm -> inv."""
    out = []
    for cov in covs:
        c = 0.5 * (cov.float() + cov.float().t())
        c = shrink_cov_official(c, 3.0, 0.0)
        if normalize:
            c = norm_cov_official(c)
        out.append(torch.linalg.inv(c))
    return torch.stack(out, 0)


def centered_profile(scores: torch.Tensor, eps: float = 1e-6):
    """q(s) = H s / sqrt(mean||H s||^2 + eps)."""
    C = scores.shape[-1]
    H = torch.eye(C, device=scores.device, dtype=scores.dtype) - torch.ones(
        C, C, device=scores.device, dtype=scores.dtype) / C
    h = scores @ H
    scale = torch.sqrt((h * h).mean(dim=-1, keepdim=True) + eps)
    return h / scale

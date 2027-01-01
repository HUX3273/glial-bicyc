# -*- coding: utf-8 -*-
"""C139 EBPC — empirical-Bayes held-out correction of newborn prototype directions.

Scientific object
-----------------
At class birth ``bicyc.Appr.create_distributions`` writes each new class's
stored prototype as the two-view pooled mean of the current model's features
on the task's *training* split:

    mu_tr,c = (1 / n_tr) sum_{x in train_c} 0.5 (f(x) + f(flip x)) ,
    m_tr,c  = mu_tr,c / ||mu_tr,c|| .

The deployed readout (``bicyc.Appr.eval`` via ``patch_eval_official``) is a
normalised quadratic form whose 3x-mean-diagonal ridge makes it an almost
isotropic cosine nearest-prototype rule on the unit sphere: the prototype
*stored* for a class is m_tr,c, while the *queries* it must classify are
features of unseen images.  At long budgets the backbone memorises the
current task's training split (C074 200ep telemetry: train accuracy saturates
around 87% by epoch ~20 while the newborn diagonal stays 15-25 pp below B0),
so mu_tr,c is a *biased* estimate of the class's unseen-query mean direction.
The bias is measurable without test labels: the same model evaluated on the
task's held-out validation split (the ``val_loader`` already passed to
``create_distributions``; 10% of the training images, unseen by CE) gives an
unbiased but noisier mean direction m_val,c.

Mechanism
---------
Let Delta_c = m_val,c - m_tr,c and let the angular sampling noise of Delta_c
be, to first order in the within-class covariance Sigma_c (stored, n_tr
samples) around the class mean direction m_tr,c,

    perp_c  = tr(Sigma_c) - m_tr,c^T Sigma_c m_tr,c ,
    noise_c = perp_c / (n_val,c ||mu_tr,c||^2) + perp_c / (n_tr,c ||mu_tr,c||^2) ,

where n_val,c / n_tr,c are the numbers of two-view held-out / training
samples of the class.  Under the Gaussian observation model
Delta_c = b_c + eps_c, eps_c ~ (0, noise_c / d I), with a task-level prior
b_c ~ (0, tau^2 I) whose scale is estimated across the task's new classes by
the positive-part method of moments

    tau^2 = (1 / n_new) sum_k max(0, ||Delta_k||^2 - noise_k) ,

the empirical-Bayes posterior mean of the bias is (tau^2 / (tau^2 + noise_c))
Delta_c.  The corrected prototype direction is therefore

    w_c     = tau^2 / (tau^2 + noise_c)      (0 when tau^2 = 0)
    m*_c    = normalize( (1 - w_c) m_tr,c + w_c m_val,c )
    mu*_c   = m*_c ||mu_tr,c||               (norm preserved)

and only the stored *mean* row is replaced; the stored covariance (n_tr ~
1000 samples, low variance) and ``covs_raw`` stay untouched.  When the measured
angular gap is indistinguishable from the sampling noise (short budgets, no
memorisation) the positive-part estimator returns tau^2 = 0 and the mechanism
is an exact identity on the parent state; it is therefore self-dosing, with no
mastery gate, no tuned coefficient, no task index, no class count and no
protocol literal.

Properties
----------
1. PSD-free / pure direction geometry: m*_c is a unit vector in the span of
   the two directions; the prototype norm ||mu_tr,c|| is preserved exactly.
2. Exact identity when tau^2 = 0 or w_c = 0 (parent state bit-identical).
3. Scale-free: noise_c and ||Delta_c||^2 are both dimensionless (squared
   cosine / radian^2 units), invariant to a global rescaling of features.
4. Never uses labels beyond the task's own validation split (which is the
   algorithm's own held-out split), never uses future tasks, never touches the
   training path, the transport, the old rows or the readout code.

The module exposes ``flag_enabled`` so the mechanism switches on only through
the H6-AR ``H6InvariantConfig`` flag (disable in tests with GLIA_H6_EBPC=0).
"""
from __future__ import annotations

import math
import os
from typing import Dict

import torch

ENV_FLAG = "GLIA_H6_EBPC"
_EPS = 1e-12


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the EBPC flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_ebpc_newborn_prototype_correction", False))


@torch.no_grad()
def collect_val_two_view_means(model, val_loader, device, n_classes, class_offset, S):
    """Per-class sums/counts of two-view pooled features on the held-out split.

    Returns ``(sums [n_new, S] float64, counts [n_new] float64)``.  The
    ``val_loader`` batches are already transformed with the evaluation
    transform; each image contributes ``f(x)`` and ``f(flip x)``, the same
    two-view convention as ``create_distributions``.  Labels are global class
    indices; local index = label - class_offset.
    """
    n_classes = int(n_classes)
    S = int(S)
    sums = torch.zeros(n_classes, S, dtype=torch.float64)
    counts = torch.zeros(n_classes, dtype=torch.float64)
    if n_classes <= 0 or S <= 0:
        return sums, counts
    was_training = bool(getattr(model, "training", False))
    model.eval()
    try:
        for images, targets in val_loader:
            images = images.to(device, non_blocking=True)
            tgt = targets.detach().cpu().long().reshape(-1)
            local = tgt - int(class_offset)
            z_pos = model(images).detach().float().cpu()
            z_neg = model(torch.flip(images, dims=(3,))).detach().float().cpu()
            for z in (z_pos, z_neg):
                for k in range(n_classes):
                    sel = (local == k)
                    cnt = int(sel.sum())
                    if cnt > 0:
                        sums[k] += z[sel].double().sum(dim=0)
                        counts[k] += float(cnt)
    finally:
        model.train(was_training)
    return sums, counts


def _unit(v: torch.Tensor) -> torch.Tensor:
    return v / v.norm().clamp_min(_EPS)


@torch.no_grad()
def apply_ebpc(means, covs, n_old, n_new, val_sums, val_counts,
               n_train_per_class, task=0):
    """Replace the newborn prototype directions by their EB-corrected values.

    ``means`` / ``covs`` are the stored tables (modified in place for the
    newborn rows only).  Returns a telemetry dict with per-class and summary
    statistics.  Fail-closed: any non-finite / degenerate class keeps the
    parent row.
    """
    n_old = int(n_old)
    n_new = int(n_new)
    stats: Dict[str, float] = {
        "ebpc_active": 1,
        "ebpc_classes": float(max(0, n_new)),
        "ebpc_old_classes": float(max(0, n_old)),
        "ebpc_val_samples": float(val_counts.sum()) if val_counts is not None else 0.0,
        "ebpc_val_classes": 0.0,
        "ebpc_gap_sq_sum": 0.0,
        "ebpc_gap_sq_max": 0.0,
        "ebpc_noise_sum": 0.0,
        "ebpc_noise_max": 0.0,
        "ebpc_tau_sq": 0.0,
        "ebpc_w_sum": 0.0,
        "ebpc_w_mean": 0.0,
        "ebpc_w_max": 0.0,
        "ebpc_angle_move_max": 0.0,
        "ebpc_angle_move_mean": 0.0,
        "ebpc_cos_gain_sum": 0.0,
        "ebpc_applied": 0,
        "ebpc_updated_classes": 0,
        "ebpc_fallback_classes": 0,
    }
    if n_new <= 0 or means is None or means.shape[0] < n_old + n_new:
        stats["ebpc_active"] = 0
        return stats

    rows = []
    gaps = []
    noises = []
    for k in range(n_new):
        j = n_old + k
        mu_tr = means[j].detach().float()
        n2 = float((mu_tr * mu_tr).sum())
        cnt = float(val_counts[k]) if val_counts is not None else 0.0
        ok = bool(math.isfinite(n2) and n2 > _EPS and cnt > 0.0
                  and bool(torch.isfinite(mu_tr).all()))
        if not ok:
            rows.append(None)
            gaps.append(0.0)
            noises.append(float("inf"))
            stats["ebpc_fallback_classes"] += 1
            continue
        m_tr = _unit(mu_tr)
        mu_val = (val_sums[k].detach().float() / cnt)
        if not bool(torch.isfinite(mu_val).all()) or float(mu_val.norm()) <= _EPS:
            rows.append(None)
            gaps.append(0.0)
            noises.append(float("inf"))
            stats["ebpc_fallback_classes"] += 1
            continue
        m_val = _unit(mu_val)
        delta = m_val - m_tr
        gap = float((delta * delta).sum())
        Sigma = covs[j].detach().float() if covs is not None else None
        if Sigma is not None:
            Sigma = 0.5 * (Sigma + Sigma.t())
            tr = float(torch.diagonal(Sigma).sum())
            q = float(m_tr @ (Sigma @ m_tr))
            perp = max(tr - q, 0.0)
        else:
            perp = 0.0
        n_tr = max(float(n_train_per_class), 1.0)
        noise = perp / (cnt * n2) + perp / (n_tr * n2)
        if not math.isfinite(noise) or noise < 0.0:
            rows.append(None)
            gaps.append(0.0)
            noises.append(float("inf"))
            stats["ebpc_fallback_classes"] += 1
            continue
        rows.append({"j": j, "m_tr": m_tr, "m_val": m_val, "mu_tr": mu_tr,
                     "gap": gap, "noise": noise, "n2": n2})
        gaps.append(gap)
        noises.append(noise)
        stats["ebpc_val_classes"] += 1.0
        stats["ebpc_gap_sq_sum"] += gap
        stats["ebpc_gap_sq_max"] = max(stats["ebpc_gap_sq_max"], gap)
        stats["ebpc_noise_sum"] += noise
        stats["ebpc_noise_max"] = max(stats["ebpc_noise_max"], noise)

    n_valid = int(stats["ebpc_val_classes"])
    if n_valid <= 0:
        return stats
    tau_sq = sum(max(0.0, g - nz) for g, nz in zip(gaps, noises)) / float(max(n_new, 1))
    stats["ebpc_tau_sq"] = float(tau_sq)

    n_upd = 0
    moves = []
    for k, row in enumerate(rows):
        if row is None:
            continue
        noise = row["noise"]
        if tau_sq > 0.0 and math.isfinite(noise):
            w = float(tau_sq / (tau_sq + noise))
        else:
            w = 0.0
        w = min(1.0, max(0.0, w))
        stats["ebpc_w_sum"] += w
        stats["ebpc_w_max"] = max(stats["ebpc_w_max"], w)
        if w <= 0.0:
            continue
        mixed = (1.0 - w) * row["m_tr"] + w * row["m_val"]
        nrm = float(mixed.norm())
        if not math.isfinite(nrm) or nrm <= _EPS:
            continue
        m_star = mixed / nrm
        cos_move = float((m_star * row["m_tr"]).sum().clamp(-1.0, 1.0))
        ang = float(math.acos(max(-1.0, min(1.0, cos_move))))
        cos_gain = float((m_star * row["m_val"]).sum().clamp(-1.0, 1.0)
                         - (row["m_tr"] * row["m_val"]).sum().clamp(-1.0, 1.0))
        mu_new = m_star * float(math.sqrt(max(row["n2"], _EPS)))
        means[row["j"]] = mu_new.to(device=means.device, dtype=means.dtype)
        moves.append(ang)
        stats["ebpc_cos_gain_sum"] += cos_gain
        n_upd += 1

    stats["ebpc_updated_classes"] = float(n_upd)
    stats["ebpc_applied"] = 1 if n_upd > 0 else 0
    if n_valid > 0:
        stats["ebpc_w_mean"] = float(stats["ebpc_w_sum"] / float(n_valid))
    if moves:
        stats["ebpc_angle_move_max"] = float(max(moves))
        stats["ebpc_angle_move_mean"] = float(sum(moves) / float(len(moves)))
    return stats


def telemetry_record(stats: Dict[str, float], task: int) -> dict:
    rec = {"event": "h6_c139_ebpc", "phase": "birth", "task": int(task)}
    rec.update({k: float(v) for k, v in stats.items()})
    return rec

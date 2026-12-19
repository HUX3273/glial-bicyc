#!/usr/bin/env python3
"""R348 repaired DSP offline math contract.

This module is the single source of truth for the corrected measurements.
It is intentionally free of any training/optimizer side effects. All
primitives are unit-tested by test_dsp_math.py before the boundary audit runs.

Fixes relative to R347:
  A. per-parameter gradient tensors are kept with exact matching shapes;
     flattening happens only for reporting, with an exact unflatten round trip.
  B. every evaluation of J_U(theta) recomputes the student transported
     moments/precision from F_fit under the *current* theta (no stale precision).
  C. true generating-class top-1 is computed by carrying the source class
     index through query generation; old-block win rate is a separate field.
  D. gamma_q is computed in the normalized centered-profile coordinate system.
  E. raw_centered_score_rms and normalized_profile_rms are reported separately.
"""
from __future__ import annotations

import torch
import torch.nn.functional as F

from score_helper import centered_profile, covs_to_inverted, official_scores, lebt_scores


# --------------------------------------------------------------------------- #
# A. gradient flatten / unflatten helpers (exact round trip)                  #
# --------------------------------------------------------------------------- #
def flatten_grads(grads):
    """Flatten a sequence of gradient tensors into one 1-D vector (reporting only)."""
    return torch.cat([g.reshape(-1) for g in grads]) if grads else torch.empty(0)


def unflatten_like(flat, templates):
    """Rebuild the exact per-parameter gradient list from a flat vector."""
    out, pos = [], 0
    for t in templates:
        n = t.numel()
        out.append(flat[pos:pos + n].reshape_as(t))
        pos += n
    assert pos == flat.numel(), (pos, flat.numel())
    return out


def per_param_step(params, grads, eps, unit_norm=True):
    """p_new = p - eps * g_p / ||g|| (matching shapes), no optimizer.step.

    Returns the list of updated tensors; the caller applies them under no_grad.
    """
    gn = float(flatten_grads(grads).norm()) if unit_norm else 1.0
    denom = max(gn, 1e-12)
    return [p.detach() - (eps / denom) * g.detach() for p, g in zip(params, grads)]


# --------------------------------------------------------------------------- #
# B. wrapped A adapter (exact LEBTSpectralTransport formula)                  #
# --------------------------------------------------------------------------- #
class WrappedA(torch.nn.Module):
    """x + (net(x) - x) @ P_A, with net from the saved bare adapter state."""

    def __init__(self, tensors, S=64, trainable=True, width=32):
        super().__init__()
        net = torch.nn.Sequential(
            torch.nn.Linear(S, width * S), torch.nn.GELU(), torch.nn.Linear(width * S, S))
        with torch.no_grad():
            for k, v in tensors.items():
                if k.startswith("adapter_state."):
                    parts = k.split(".")[1:]
                    mod = net[int(parts[0])]
                    getattr(mod, parts[1]).copy_(v.float().reshape_as(getattr(mod, parts[1])))
        self.net = net
        P = tensors.get("P_A", torch.eye(S)).float()
        self.register_buffer("P", P)
        if not trainable:
            for p in self.parameters():
                p.requires_grad_(False)

    def forward(self, x):
        return x + (self.net(x) - x) @ self.P


def adapter_param_tensors(A):
    """Return a fresh clone of each trainable parameter tensor (for state restore)."""
    return [p.detach().clone() for p in A.parameters() if p.requires_grad]


def set_adapter_params(A, tensors):
    with torch.no_grad():
        for p, t in zip((p for p in A.parameters() if p.requires_grad), tensors):
            p.copy_(t)


# --------------------------------------------------------------------------- #
# score path (exact deployed readout, from R345 helper)                       #
# --------------------------------------------------------------------------- #
def scores_for(meta, X, means, invs, ca):
    if (not bool(meta.get("lebt_active"))) or str(meta.get("lebt_scope")) == "train":
        return official_scores(X, means, invs, normalize=bool(meta.get("is_normalization")))
    return lebt_scores(X, means, invs, ca, float(meta.get("beta_asg_prot", 0.08)),
                       int(meta.get("hybrid_tasks", 0)), float(meta.get("hybrid_weight", 1.0)))


def student_state(A, F_fit, new_means, new_invs, is_normalization):
    """M_+(theta), R_+(theta): old-class moments from A_theta(F_fit), new fixed.

    F_fit: (C_old, K_fit, S). Returns (means_S, invs_S) with seen-class order.
    """
    C_old, K_fit, S = F_fit.shape
    Y = A(F_fit.reshape(-1, S)).reshape(C_old, K_fit, S)
    mu = Y.mean(1)
    covs = torch.stack([torch.cov(Y[c].t()) for c in range(C_old)])
    invs = covs_to_inverted(covs, normalize=is_normalization)
    means_S = torch.cat([mu, new_means], 0)
    invs_S = torch.cat([invs, new_invs], 0)
    return means_S, invs_S, mu, invs


def dsp_objective(A, U, q_teacher, means_S, invs_S, ca, meta):
    """J_U(theta) with F_fit-derived moments already computed for this theta.

    U: (C_old, K_u, S) query points in OLD space.
    q_teacher: (C_old, K_u, C) frozen normalized teacher profile.
    Returns per-coordinate mean squared profile error in q units.
    """
    C_old, K_u, S = U.shape
    Y_u = A(U.reshape(-1, S)).reshape(C_old, K_u, S)
    s_plus = scores_for(meta, Y_u.reshape(-1, S), means_S, invs_S, ca).reshape(C_old, K_u, -1)
    q_s = centered_profile(s_plus)
    C = q_s.shape[-1]
    d = q_s - q_teacher
    return (d * d).sum(-1).mean() / float(C)


# --------------------------------------------------------------------------- #
# C/D/E. correct per-boundary metrics                                         #
# --------------------------------------------------------------------------- #
def profile_metrics(s_student, s_teacher, gen_class, old_n, eps=1e-6):
    """Fully corrected metric bundle.

    s_student, s_teacher: (N, C) raw deployed scores (same class order).
    gen_class: (N,) integer generating-class index for each query.
    old_n: number of old classes (first old_n columns).
    """
    q_s = centered_profile(s_student)
    q_t = centered_profile(s_teacher)
    C = s_student.shape[-1]
    # E. two distinct RMS quantities
    raw_rms = torch.sqrt((s_teacher - s_teacher.mean(-1, keepdim=True)).pow(2).mean(-1))
    # normalized profile RMS per query: ||q||_2 / sqrt(C) == 1 by construction
    norm_rms = torch.sqrt((q_t * q_t).sum(-1) / float(C))
    # C. TRUE generating-class top-1 (not old-block membership)
    pred_t = s_teacher.argmax(-1)
    pred_s = s_student.argmax(-1)
    teacher_gc_top1 = float((pred_t == gen_class).float().mean())
    student_gc_top1 = float((pred_s == gen_class).float().mean())
    old_block_win_t = float((pred_t < old_n).float().mean())
    old_block_win_s = float((pred_s < old_n).float().mean())
    old_to_new_takeover = float((pred_s >= old_n).float().mean())
    agreement = float((pred_t == pred_s).float().mean())
    # D. gamma_q in the SAME normalized profile coordinate system
    qt_sorted = torch.topk(q_t, 2, dim=-1).values
    gamma_q = (qt_sorted[:, 0] - qt_sorted[:, 1]).abs()
    max_coord_err = (q_s - q_t).abs().max(-1).values
    frac_gamma_q = float((max_coord_err < gamma_q / 2).float().mean())
    # old raw-margin diagnostic, explicitly named (NOT the theorem condition)
    st_sorted = torch.topk(s_teacher, 2, dim=-1).values
    gamma_raw = (st_sorted[:, 0] - st_sorted[:, 1]).abs()
    frac_gamma_raw_diag = float((max_coord_err < gamma_raw / 2).float().mean())
    # profile MSE (per-coordinate)
    d = q_s - q_t
    profile_mse = float((d * d).sum(-1).mean() / float(C))
    # pairwise sign agreement in q space
    idx = torch.linspace(0, d.shape[0] - 1, steps=min(48, d.shape[0])).long()
    sg_t = torch.sign(q_t[idx].unsqueeze(-1) - q_t[idx].unsqueeze(-2))
    sg_s = torch.sign(q_s[idx].unsqueeze(-1) - q_s[idx].unsqueeze(-2))
    mask = sg_t != 0
    sign_agree = float((sg_t[mask] == sg_s[mask]).float().mean())
    return {
        "profile_mse": profile_mse,
        "raw_centered_score_rms": float(raw_rms.mean()),
        "normalized_profile_rms": float(norm_rms.mean()),
        "norm_rms_dev": float((norm_rms - 1.0).abs().max()),
        "teacher_gc_top1": teacher_gc_top1,
        "student_gc_top1": student_gc_top1,
        "old_block_win_teacher": old_block_win_t,
        "old_block_win_student": old_block_win_s,
        "old_to_new_takeover": old_to_new_takeover,
        "top1_agreement": agreement,
        "gamma_q_half_frac": frac_gamma_q,
        "gamma_raw_half_diag_frac": frac_gamma_raw_diag,
        "sign_agreement": sign_agree,
        "max_coord_error": float(max_coord_err.max()),
    }


def class_bootstrap_delta(per_class_a, per_class_b, n_boot=400, seed=0):
    """Paired class-level bootstrap of mean(a-b); returns (mean, lo, hi, frac_pos)."""
    a = torch.as_tensor(per_class_a, dtype=torch.float64)
    b = torch.as_tensor(per_class_b, dtype=torch.float64)
    g = torch.Generator().manual_seed(int(seed))
    C = a.numel()
    diffs = []
    for _ in range(n_boot):
        idx = torch.randint(0, C, (C,), generator=g)
        diffs.append(float((a[idx] - b[idx]).mean()))
    diffs = torch.tensor(diffs)
    return {
        "mean": float((a - b).mean()),
        "lo": float(torch.quantile(diffs, 0.025)),
        "hi": float(torch.quantile(diffs, 0.975)),
        "frac_positive": float((diffs > 0).float().mean()),
    }


# --------------------------------------------------------------------------- #
# F. report summaries generated from saved CSV rows                           #
# --------------------------------------------------------------------------- #
def directional_summary(grad_rows, col="held_direction_delta"):
    """Recompute directional sign counts from rows, never hard-coded in prose."""
    vals = [float(r[col]) for r in grad_rows if r.get(col) is not None
            and not (isinstance(r[col], float) and r[col] != r[col])]
    return {
        "n": len(vals),
        "n_negative": sum(1 for v in vals if v < 0),
        "n_positive": sum(1 for v in vals if v > 0),
        "n_zero": sum(1 for v in vals if v == 0),
        "mean": float(sum(vals) / len(vals)) if vals else None,
        "median": float(sorted(vals)[len(vals) // 2]) if vals else None,
    }

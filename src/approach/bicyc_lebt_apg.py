"""LEBT x APG functional-channel fusion (R1-S3).

This module is a *new* sibling plugin.  It does not modify either parent
implementation (``bicyc_lebt`` or ``bicyc_apg``).

Functional definition
---------------------
The audit of the real code shows that LEBT does not own a separate optimizer
step.  Its ``P_A/P_D`` routers act on the A/D adapters and on the bidirectional
distillation loss; only the terms that depend on the new-task feature
``z_new`` inject gradient into the backbone.  APG's ``route_gradient`` acts at
the same 64-D feature tensor.  Since backward is linear, the two channels can
be separated *at the feature tensor* without inventing a new parameter group:

    transport-aware (C3)
        features_cls = P(features)      # CE + anti-collapse: plastic channel
        features_kd  = features         # LEBT A/D + prototype transport: untouched
        => g_backbone = P^T g_plastic + g_transport

    naive (C5)
        features_cls = P(features)
        features_kd  = P(features)
        => g_backbone = P^T (g_plastic + g_transport)

``P`` is APG's activity-geometry operator.  This is the real-code realisation
of ``Delta theta_fused = P_APG Delta theta_plastic + Delta theta_transport``;
it is not a claim that LEBT has an independent parameter update.

The APG base modes are reused verbatim: ``plastic`` -> transport-aware and
``all`` -> naive.  Isotropic / shuffled controls are also available through
the same class for C4 diagnostics.
"""
from __future__ import annotations

import copy
import math
import os
import random

import numpy as np
import torch

from approach.bicyc_lebt import Appr as LEBTAppr
from approach.bicyc_apg import Appr as APGAppr, _FUSION_MODES
from approach.ar_policy import apply_policy


_FUSION_TO_BASE = {
    "lebt_apg_transport_aware": "plastic",
    "lebt_apg_naive": "all",
}

def fit_h6_teacher_alignment(source_features, target_features):
    """Fit a no-label similarity-Procrustes map from EMA-teacher to old-student space.

    Row-vector convention: aligned = scale * (source - source_mean) @ rotation
                          + target_mean.
    The map is orthogonal up to one global scale, so it cannot arbitrarily shear
    the teacher's pairwise geometry; the fitted scale is recorded explicitly.
    """
    x = torch.as_tensor(source_features, dtype=torch.float64)
    y = torch.as_tensor(target_features, dtype=torch.float64)
    if x.ndim != 2 or y.ndim != 2 or x.shape != y.shape or x.shape[0] < 2:
        raise ValueError("teacher alignment expects matching [N,D] features with N>=2")
    if not torch.isfinite(x).all() or not torch.isfinite(y).all():
        raise ValueError("teacher alignment features must be finite")
    xm = x.mean(0)
    ym = y.mean(0)
    xc = x - xm
    yc = y - ym
    cross = xc.t().matmul(yc)
    u, singular, vh = torch.linalg.svd(cross, full_matrices=False)
    rotation = u.matmul(vh)
    denom = xc.square().sum().clamp_min(1e-18)
    scale = singular.sum() / denom
    if not torch.isfinite(scale) or float(scale) <= 0:
        raise RuntimeError("teacher alignment produced an invalid similarity scale")
    aligned = scale * xc.matmul(rotation) + ym
    rel_rmse = (aligned - y).square().mean().sqrt() / y.square().mean().sqrt().clamp_min(1e-12)
    orth_error = torch.linalg.norm(rotation.t().matmul(rotation) - torch.eye(
        rotation.shape[0], dtype=rotation.dtype))
    return {
        "rotation": rotation.float().contiguous(),
        "source_mean": xm.float().contiguous(),
        "target_mean": ym.float().contiguous(),
        "scale": float(scale),
        "relative_rmse": float(rel_rmse),
        "orthogonality_error": float(orth_error),
        "samples": int(x.shape[0]),
    }


def apply_h6_teacher_alignment(features, alignment):
    """Map EMA-teacher row features into the previous-student coordinate frame."""
    R = alignment["rotation"].to(device=features.device, dtype=features.dtype)
    xm = alignment["source_mean"].to(device=features.device, dtype=features.dtype)
    ym = alignment["target_mean"].to(device=features.device, dtype=features.dtype)
    return float(alignment["scale"]) * (features - xm).matmul(R) + ym


def build_h6_teacher_ema_decay(num_tasks):
    """Normalize historical-teacher decay to the full task horizon.

    The teacher starts as the task-0 model at task 1. It is updated once
    before each later task, so T-2 EMA updates occur by the final task.
    Choosing rho=exp(-1/(T-2)) gives the task-0 checkpoint the same final
    coefficient exp(-1) for any protocol length T>=3.
    """
    total = int(num_tasks)
    if total < 2:
        raise ValueError("num_tasks must be >= 2")
    if total == 2:
        return 0.0
    return math.exp(-1.0 / float(total - 2))


def update_h6_teacher_ema_state(teacher, source, decay):
    """In-place EMA of a model state, copying discrete buffers from source."""
    if not (0.0 <= float(decay) < 1.0):
        raise ValueError("teacher EMA decay must be in [0, 1)")
    teacher_state = teacher.state_dict()
    source_state = source.state_dict()
    if teacher_state.keys() != source_state.keys():
        raise RuntimeError("H6-TEMA teacher/source state keys differ")
    with torch.no_grad():
        for key, target in teacher_state.items():
            incoming = source_state[key]
            if target.shape != incoming.shape or target.dtype != incoming.dtype:
                raise RuntimeError(f"H6-TEMA state mismatch at {key}")
            if target.is_floating_point() or target.is_complex():
                target.mul_(float(decay)).add_(incoming, alpha=1.0 - float(decay))
            else:
                target.copy_(incoming)
    return teacher



def build_observed_task_offsets(task_offset_prefix, incoming_classes):
    """Complete the live ``task_offset`` prefix with the current task boundary.

    BiCyc appends a task's end boundary inside ``train_loop``, after
    ``pre_train_process`` has run.  At task ``t`` the live prefix therefore has
    ``t + 1`` entries, not ``t + 2``.  H6-RAS needs the current incoming class
    count to close the last interval; it must not assume future tasks.
    """
    prefix = [int(x) for x in task_offset_prefix]
    if not prefix or prefix[0] != 0:
        raise ValueError("task_offset prefix must start at zero")
    if any(b <= a for a, b in zip(prefix[:-1], prefix[1:])):
        raise ValueError("task_offset prefix must be strictly increasing")
    incoming = int(incoming_classes)
    if incoming <= 0:
        raise ValueError("incoming_classes must be positive")
    return prefix + [prefix[-1] + incoming]


def build_h6_retention_scales(
    task_offsets, base_scales=None, reference_ratio=5.0, alpha=0.35,
    max_scale=1.5,
):
    """Scale H6's existing per-task L_bi budget with the old/new class ratio.

    The reference ratio 5.0 is the structural ratio at H6's original T10
    LEBT onset (50 old classes / 10 incoming classes). Tasks at or below
    that ratio retain the exact H6 multiplier. Above it, the existing
    bidirectional-distillation budget is smoothly increased as
    1 + alpha * log((old_classes/new_classes) / reference_ratio).

    This changes only the multiplier on H6's existing L_bi term. It adds
    no loss, parameters, replay, controller, or task-specific learned state.
    """
    offsets = [int(x) for x in task_offsets]
    if len(offsets) < 2 or offsets[0] != 0:
        raise ValueError("task_offsets must start at zero and contain at least one task")
    if any(b <= a for a, b in zip(offsets[:-1], offsets[1:])):
        raise ValueError("task_offsets must be strictly increasing")
    if not (math.isfinite(reference_ratio) and reference_ratio > 0):
        raise ValueError("reference_ratio must be finite and positive")
    if not (math.isfinite(alpha) and alpha >= 0):
        raise ValueError("alpha must be finite and nonnegative")
    if not (math.isfinite(max_scale) and max_scale >= 1):
        raise ValueError("max_scale must be finite and >= 1")
    n_tasks = len(offsets) - 1
    base = [1.0] * n_tasks if base_scales is None else [float(x) for x in base_scales]
    if len(base) != n_tasks:
        raise ValueError(f"base_scales length {len(base)} != number of tasks {n_tasks}")
    if any(not math.isfinite(x) or x < 0 for x in base):
        raise ValueError("base_scales must be finite and nonnegative")

    scales, records = [], []
    for task, (start, end, base_value) in enumerate(zip(offsets[:-1], offsets[1:], base)):
        old_classes = int(start)
        new_classes = int(end - start)
        ratio = float(old_classes) / float(new_classes)
        relative = max(1.0, ratio / float(reference_ratio))
        structural_gain = min(float(max_scale), 1.0 + float(alpha) * math.log(relative))
        final_scale = float(base_value) * structural_gain
        scales.append(final_scale)
        records.append({
            "task": int(task),
            "old_classes": old_classes,
            "new_classes": new_classes,
            "old_new_ratio": ratio,
            "base_scale": float(base_value),
            "structural_gain": structural_gain,
            "final_scale": final_scale,
        })
    return scales, records


def resolve_h6_early_apg_start_task(base_start_task, requested_start_task=""):
    """Resolve the one registered H6-EAPG boundary override.

    Empty preserves frozen H6 (6 for T10, 12 for T20); candidate value 1
    activates the existing APG gradient route at the first old-task update.
    No other boundary is accepted, preventing this helper from becoming a sweep.
    """
    base = int(base_start_task)
    requested = str(requested_start_task).strip()
    if not requested:
        return base
    if requested != "1":
        raise ValueError("H6-EAPG only permits an APG start task of 1")
    return 1


def build_h6_early_kd_scales(
    base_scales, lambda_bi, target_lambda_bi, lebt_start_task,
):
    """Anchor only pre-LEBT incremental KD to the official B0 coefficient.

    Task 0 has no old teacher and is left untouched. For tasks 1..LEBT_START-1,
    the existing BiCyc bidirectional KD coefficient is raised from H6's
    lambda_bi to the frozen B0 lambda_bi=5.0. From LEBT_START onward, all
    original H6 per-task scales are preserved.
    """
    base = [float(x) for x in base_scales]
    lam = float(lambda_bi)
    target = float(target_lambda_bi)
    start = int(lebt_start_task)
    if not base or any(not math.isfinite(x) or x < 0.0 for x in base):
        raise ValueError("base_scales must be nonempty, finite and nonnegative")
    if not (math.isfinite(lam) and lam > 0.0):
        raise ValueError("lambda_bi must be finite and positive")
    if not (math.isfinite(target) and target > 0.0):
        raise ValueError("target_lambda_bi must be finite and positive")
    if start < 1 or start > len(base):
        raise ValueError("lebt_start_task must be within the task-scale list")
    ratio = target / lam
    scales, records = [], []
    for task, value in enumerate(base):
        active = 1 <= task < start
        multiplier = ratio if active else 1.0
        scale = value * multiplier
        scales.append(scale)
        records.append({
            "task": int(task),
            "active": bool(active),
            "base_scale": float(value),
            "multiplier": float(multiplier),
            "final_scale": float(scale),
            "base_lambda_bi": lam,
            "effective_lambda_bi": lam * scale,
            "target_lambda_bi": target if active else lam * value,
            "reason": "pre_lebt_old_teacher_window" if active else "frozen_h6",
        })
    return scales, records


def build_h6_projection_budget(
    old_class_count, incoming_class_count, reference_ratio=6.0,
    base_rank=16, base_strength=0.5, feature_dim=64,
):
    """Widen the existing old-class projector while preserving its trace budget.

    H6's reference operating point is the canonical T10 APG onset:
    60 old classes / 10 incoming classes = 6.  The old projector is
    P_old = I - lambda * Q Q^T.  Its total suppression budget is
    trace(I - P_old) = lambda * rank(Q).  The schedule increases rank
    linearly with the observed old/new ratio and lowers lambda inversely,
    keeping that total budget fixed instead of globally increasing protection.
    """
    old_n = int(old_class_count)
    new_n = int(incoming_class_count)
    rank0 = int(base_rank)
    dim = int(feature_dim)
    strength0 = float(base_strength)
    ref = float(reference_ratio)
    if old_n < 0 or new_n <= 0:
        raise ValueError("old_class_count must be >=0 and incoming_class_count >0")
    if rank0 <= 0 or dim <= 0 or rank0 > dim:
        raise ValueError("base_rank must be in [1, feature_dim]")
    if not (math.isfinite(strength0) and 0.0 < strength0 <= 1.0):
        raise ValueError("base_strength must be finite and in (0,1]")
    if not (math.isfinite(ref) and ref > 0.0):
        raise ValueError("reference_ratio must be finite and positive")

    ratio = float(old_n) / float(new_n)
    relative_ratio = ratio / ref
    raw_rank = int(math.floor(float(rank0) * relative_ratio + 0.5))
    requested_rank = max(rank0, raw_rank)
    available_rank = min(dim, max(1, old_n - 1))
    scheduled_rank = min(requested_rank, available_rank)
    base_budget = strength0 * float(rank0)
    scheduled_strength = min(1.0, base_budget / float(scheduled_rank))
    effective_budget = scheduled_strength * float(scheduled_rank)
    record = {
        "old_classes": old_n,
        "incoming_classes": new_n,
        "old_new_ratio": ratio,
        "reference_ratio": ref,
        "relative_ratio": relative_ratio,
        "base_rank": rank0,
        "requested_rank": requested_rank,
        "scheduled_rank": scheduled_rank,
        "available_rank": available_rank,
        "base_strength": strength0,
        "scheduled_strength": scheduled_strength,
        "base_trace_budget": base_budget,
        "scheduled_trace_budget": effective_budget,
        "trace_budget_error": effective_budget - base_budget,
        "feature_dim": dim,
    }
    return scheduled_rank, scheduled_strength, record


def build_task_conditioned_projection(
    old_means, new_means, task_offsets, feature_dim,
    task_k=8, temperature=0.1, total_rank_strength=0.75,
):
    """Build a task-conditioned old-class projector using actual task offsets.

    The old implementation assumed exactly 10 classes per task.  This version
    follows the task partition recorded by BiCyc itself.  The projection budget
    is rank-normalized: for equal-sized tasks it is algebraically identical to
    the legacy mean-one allocation; for unequal task sizes it preserves the
    total projected-rank budget instead of rewarding tasks merely for having
    more classes.
    """
    import torch

    old = torch.as_tensor(old_means).detach().float().cpu()
    new = torch.as_tensor(new_means).detach().float().cpu()
    offsets = [int(x) for x in task_offsets]
    if old.ndim != 2 or new.ndim != 2 or old.shape[1] != int(feature_dim) or new.shape[1] != int(feature_dim):
        raise ValueError("old_means/new_means must be [classes, feature_dim]")
    if len(offsets) < 2 or offsets[0] != 0 or offsets[-1] != int(old.shape[0]):
        raise ValueError("task_offsets must cover old_means and end at len(old_means)")
    if any(b <= a for a, b in zip(offsets[:-1], offsets[1:])):
        raise ValueError("task_offsets must be strictly increasing")
    if int(task_k) <= 0 or float(temperature) <= 0 or float(total_rank_strength) < 0:
        raise ValueError("task_k and temperature must be positive; strength must be nonnegative")
    if len(offsets) < 3:
        return None, [], [], []

    old_n = torch.nn.functional.normalize(old, p=2, dim=1)
    new_n = torch.nn.functional.normalize(new, p=2, dim=1)
    similarity = new_n @ old_n.t()

    records = []
    for task_id, (start, end) in enumerate(zip(offsets[:-1], offsets[1:])):
        n_cls = end - start
        if n_cls < 2:
            continue
        centered = old[start:end] - old[start:end].mean(0, keepdim=True)
        try:
            _, _, vh = torch.linalg.svd(centered, full_matrices=False)
        except Exception:
            continue
        # Centering removes one degree of freedom; do not include a null
        # singular direction when a task has only a few classes (e.g. T=20).
        rank = min(int(task_k), n_cls - 1, int(vh.shape[0]), int(feature_dim))
        if rank < 1:
            continue
        q = vh[:rank].t().contiguous()
        risk = float(similarity[:, start:end].max().item())
        records.append({
            "task": int(task_id), "start": int(start), "end": int(end),
            "rank": int(rank), "risk": risk, "basis": q,
        })

    if len(records) < 2:
        return None, [], [], []

    risks = torch.tensor([r["risk"] for r in records], dtype=torch.float32)
    weights = torch.softmax(risks / float(temperature), dim=0)
    total_rank = sum(r["rank"] for r in records)
    lambdas = []
    P = torch.eye(int(feature_dim), dtype=torch.float32)
    for rec, weight in zip(records, weights):
        # Equal-rank tasks reduce exactly to base * n_tasks * softmax(risk).
        lam = float(total_rank_strength) * float(weight) * float(total_rank) / float(rec["rank"])
        lam = min(1.0, max(0.0, lam))
        rec["lambda"] = lam
        lambdas.append(lam)
        q = rec["basis"]
        P = P - lam * (q @ q.t())

    P = 0.5 * (P + P.t())
    eig, vec = torch.linalg.eigh(P)
    P = (vec * eig.clamp(0.0, 1.0)) @ vec.t()
    return P.contiguous(), [r["basis"] for r in records], lambdas, records


class Appr(LEBTAppr, APGAppr):
    """Official BiCyC + LEBT transport + APG plastic-channel routing."""

    def __init__(self, *args, apg_mode: str = "lebt_apg_transport_aware", **kwargs):
        if os.environ.get("GLIA_FSCCL61_ARM", "").strip():
            from approach.glia61.config import apply_policy61
            apply_policy61()
        elif os.environ.get("GLIA_FSCCL61_PURE_BASE", "0") == "1":
            # Audit-only: pure H6_eff without instantiating a controller.
            from approach.glia61.config import apply_policy61
            apply_policy61()
        else:
            apply_policy()
        raw = str(apg_mode).lower()
        if raw in _FUSION_TO_BASE:
            base_mode = _FUSION_TO_BASE[raw]
            self.fusion_arm = raw
        else:
            base_mode = raw
            self.fusion_arm = {
                "off": "lebt_apg_off",
                "plastic": "lebt_apg_plastic",
                "all": "lebt_apg_all",
                "shuffled": "lebt_apg_shuffled",
                "isotropic": "lebt_apg_isotropic",
            }.get(raw, raw)

        super().__init__(*args, apg_mode=base_mode, **kwargs)
        # H6-TEMA-v1b: preserve old_model for prototype-coordinate transport.
        # The EMA teacher is separate and is consumed only by the KD feature path.
        if os.environ.get("GLIA_H6_TEACHER_EMA", "0").strip() == "1":
            raise RuntimeError("H6-TEMA v1 is retired; use the separated H6-TEMA1B profile")
        self.h6_teacher_ema_enabled = (
            os.environ.get("GLIA_H6_TEACHER_EMA_V1B", "0").strip() == "1"
        )
        self.h6_teacher_num_tasks = int(kwargs.get("num_tasks", 0) or 0)
        self.h6_teacher_ema_decay = (
            build_h6_teacher_ema_decay(self.h6_teacher_num_tasks)
            if self.h6_teacher_ema_enabled else 0.0
        )
        self.kd_teacher = None
        self._h6_teacher_ema_last_task = -1
        self._h6_teacher_ema_records = []
        self._h6_teacher_alignment = None
        self._h6_teacher_alignment_records = []
        # H6-EAPG: preserve the frozen H6 profile/hash while activating the
        # existing APG route from the first incremental task.  Only the
        # plastic feature-gradient route changes; transport/KD is untouched.
        _early_apg_start = os.environ.get("GLIA_H6_EARLY_APG_START_TASK", "").strip()
        self.h6_early_apg_start_task = (
            int(_early_apg_start) if _early_apg_start else -1
        )
        self.apg_start_task = resolve_h6_early_apg_start_task(
            self.apg_start_task, _early_apg_start
        )
        self.h6_early_kd_schedule = os.environ.get(
            "GLIA_H6_EARLY_KD_SCHEDULE", "off"
        ).strip().lower()
        self.h6_early_kd_target = float(os.environ.get(
            "GLIA_H6_EARLY_KD_TARGET", "5.0"
        ))
        self._h6_early_kd_base_scales = list(self.lebt_lambda_task_scales)
        self._h6_early_kd_records = []
        self._h6_early_kd_applied = False
        if self.h6_early_kd_schedule not in ("off", "pre_lebt_b0_anchor_v1"):
            raise ValueError(
                f"unknown GLIA_H6_EARLY_KD_SCHEDULE={self.h6_early_kd_schedule!r}"
            )
        if self.h6_early_kd_schedule == "pre_lebt_b0_anchor_v1":
            if not self._h6_early_kd_base_scales:
                raise ValueError("H6-EWK requires the frozen per-task H6 scale list")
            _, self._h6_early_kd_records = build_h6_early_kd_scales(
                self._h6_early_kd_base_scales,
                lambda_bi=float(self.lambda_bi),
                target_lambda_bi=self.h6_early_kd_target,
                lebt_start_task=int(self.lebt_start_task),
            )
            # Keep the constructor-visible H6 profile unchanged. The current
            # task's scale is installed only at its own pre_train_process hook.
            self._h6_early_kd_applied = True
        self.h6_retention_schedule = os.environ.get("GLIA_H6_RETENTION_SCHEDULE", "off").strip().lower()
        self.h6_retention_reference_ratio = float(os.environ.get("GLIA_H6_RETENTION_REFERENCE_RATIO", "5.0"))
        self.h6_retention_alpha = float(os.environ.get("GLIA_H6_RETENTION_ALPHA", "0.35"))
        self.h6_retention_max_scale = float(os.environ.get("GLIA_H6_RETENTION_MAX_SCALE", "1.5"))
        self._h6_retention_schedule_applied = False
        self._h6_retention_base_scales = list(self.lebt_lambda_task_scales)
        self._h6_retention_schedule_records = []
        if self.h6_retention_schedule not in ("off", "old_new_log_v1"):
            raise ValueError(f"unknown GLIA_H6_RETENTION_SCHEDULE={self.h6_retention_schedule!r}")

        if raw in _FUSION_TO_BASE and not self.lebt_mode:
            raise RuntimeError(
                f"{raw} requires GLIA_VAR=lebt; got "
                f"{os.environ.get('GLIA_VAR', 'base')!r}"
            )

        # R1-S4 search knobs, all default-off.
        #   GLIA_APG_BLEND:  P_eff = (1-b) I + b P_APG
        #   GLIA_APG_OLD_PROJ / _MIX:  mix APG with an old-class
        #       between-class projection  I - lambda Q Q^T
        self.apg_blend = float(os.environ.get("GLIA_APG_BLEND", "1.0"))
        self.apg_old_proj = float(os.environ.get("GLIA_APG_OLD_PROJ", "0.0"))
        self.apg_old_mix = float(os.environ.get("GLIA_APG_OLD_MIX", "0.5"))
        self.apg_old_k = int(os.environ.get("GLIA_APG_OLD_K", "16"))
        self.h6_projection_budget_schedule = os.environ.get(
            "GLIA_APG_OLD_BUDGET_SCHEDULE", "off"
        ).strip().lower()
        self.h6_projection_budget_reference_ratio = float(os.environ.get(
            "GLIA_APG_OLD_BUDGET_REFERENCE_RATIO", "6.0"
        ))
        self._h6_projection_budget_base_rank = int(self.apg_old_k)
        self._h6_projection_budget_base_strength = float(self.apg_old_proj)
        self._h6_projection_budget_records = []
        if self.h6_projection_budget_schedule not in ("off", "ratio_trace_v1"):
            raise ValueError(
                f"unknown GLIA_APG_OLD_BUDGET_SCHEDULE={self.h6_projection_budget_schedule!r}"
            )
        if self.h6_projection_budget_schedule == "ratio_trace_v1":
            if self._h6_projection_budget_base_strength <= 0.0:
                raise ValueError("H6-RPB requires GLIA_APG_OLD_PROJ > 0")
            if not (math.isfinite(self.h6_projection_budget_reference_ratio)
                    and self.h6_projection_budget_reference_ratio > 0.0):
                raise ValueError("H6-RPB reference ratio must be finite and positive")
        # TCTC (R1-S6): task-conditioned old-class projection.  Instead of one
        # global Q built from all 100 old means, keep a small between-class basis
        # per old task and reallocate the projection budget to the tasks whose
        # stored class means are closest to the incoming task's class means.
        # Risk is computed from training data of the incoming task and stored
        # old means only: no test labels and no future-forgetting information.
        self.task_proj = float(os.environ.get("GLIA_APG_TASK_PROJ", "0") or 0)
        self.task_k = int(os.environ.get("GLIA_APG_TASK_K", "8") or 8)
        self.task_temp = float(os.environ.get("GLIA_APG_TASK_TEMP", "0.1") or 0.1)
        self.task_mix = float(os.environ.get("GLIA_APG_TASK_MIX", "0.5") or 0.5)
        self.task_proj_base = float(os.environ.get("GLIA_APG_TASK_BASE", "0.75") or 0.75)
        self._task_q = []
        self._task_lambda = []
        self._task_risk = []
        self._task_p = None
        if not (0.0 <= self.apg_blend <= 1.0):
            raise ValueError(f"GLIA_APG_BLEND must be in [0,1], got {self.apg_blend}")
        if not (0.0 <= self.apg_old_proj <= 1.0):
            raise ValueError(f"GLIA_APG_OLD_PROJ must be in [0,1], got {self.apg_old_proj}")
        if not (0.0 <= self.apg_old_mix <= 1.0):
            raise ValueError(f"GLIA_APG_OLD_MIX must be in [0,1], got {self.apg_old_mix}")
        self._apg_old_q = None
        # FSCCL-20: optional bounded state-conditioned controller.  When the
        # env var is unset the H6 path is unchanged.
        self._glia = None
        self._glia_action = None
        _arm61 = os.environ.get("GLIA_FSCCL61_ARM", "").strip()
        _arm = os.environ.get("GLIA_FSCCL_ARM", "").strip()
        if _arm61 and _arm:
            raise ValueError(
                "FSCCL-61 forbids GLIA_FSCCL_ARM/glia20 and "
                f"GLIA_FSCCL61_ARM in the same run: {_arm!r} vs {_arm61!r}")
        if _arm and not _arm61:
            from approach.glia20.controller import GliaController
            self._glia = GliaController(
                _arm,
                seed=int(os.environ.get("GLIA_FSCCL_SEED", "0") or 0),
                log_path=os.environ.get("GLIA_FSCCL_LOG", ""),
                lr=float(os.environ.get("GLIA_FSCCL_LR", "0.02") or 0.02),
                eps=float(os.environ.get("GLIA_FSCCL_EPS", "0.35") or 0.35),
            )

    @torch.no_grad()
    def _h6_prepare_kd_teacher(self, t, trn_loader):
        """Update the separate EMA teacher and align it to old_model's feature frame.

        old_model remains the exact previous-task student snapshot. Calibration
        uses only unlabeled images from the current task's training dataset.
        """
        if not self.h6_teacher_ema_enabled or int(t) <= 0:
            return
        task = int(t)
        if self._h6_teacher_ema_last_task == task:
            return
        if self.old_model is None:
            raise RuntimeError("H6-TEMA1B requires the previous-student old_model")
        old_model_ref = self.old_model
        if task == 1:
            self.kd_teacher = copy.deepcopy(self.old_model).eval()
            for parameter in self.kd_teacher.parameters():
                parameter.requires_grad_(False)
            update_kind = "initialize_from_task0"
            source_task = 0
        else:
            if self.kd_teacher is None or self._h6_teacher_ema_last_task != task - 1:
                raise RuntimeError(
                    f"H6-TEMA1B teacher history discontinuity before task {task}: "
                    f"last={self._h6_teacher_ema_last_task}"
                )
            update_h6_teacher_ema_state(
                self.kd_teacher, self.old_model, float(self.h6_teacher_ema_decay)
            )
            self.kd_teacher.eval()
            update_kind = "ema_update"
            source_task = task - 1

        if self.old_model is not old_model_ref:
            raise RuntimeError("H6-TEMA1B replaced old_model during teacher update")
        if self.kd_teacher is self.old_model:
            raise RuntimeError("H6-TEMA1B kd_teacher aliases old_model")
        if task == 1:
            dim = int(self.S)
            self._h6_teacher_alignment = {
                "rotation": torch.eye(dim),
                "source_mean": torch.zeros(dim),
                "target_mean": torch.zeros(dim),
                "scale": 1.0,
                "relative_rmse": 0.0,
                "orthogonality_error": 0.0,
                "samples": 0,
                "identity": True,
            }
        else:
            dataset = trn_loader.dataset
            n_total = int(len(dataset))
            n_calib = min(1024, n_total)
            if n_calib < 2:
                raise RuntimeError("H6-TEMA1B needs at least two calibration images")
            indices = torch.linspace(0, n_total - 1, steps=n_calib).round().long().tolist()
            calibration_set = torch.utils.data.Subset(dataset, indices)
            calibration_loader = torch.utils.data.DataLoader(
                calibration_set, batch_size=128, shuffle=False, num_workers=0,
                drop_last=False,
            )
            src_features, tgt_features = [], []
            self.kd_teacher.eval()
            self.old_model.eval()
            for images, _unused_labels in calibration_loader:
                images = images.to(self.device, non_blocking=True)
                z_src = self.kd_teacher(images)
                z_tgt = self.old_model(images)
                src_features.append(z_src.detach().float().cpu())
                tgt_features.append(z_tgt.detach().float().cpu())
            alignment = fit_h6_teacher_alignment(
                torch.cat(src_features, dim=0), torch.cat(tgt_features, dim=0)
            )
            alignment["identity"] = False
            self._h6_teacher_alignment = alignment

        if self.old_model is not old_model_ref:
            raise RuntimeError("H6-TEMA1B changed old_model during alignment")
        self._h6_teacher_ema_last_task = task
        self._h6_teacher_ema_records.append({
            "task": task,
            "source_task": source_task,
            "update": update_kind,
            "decay": float(self.h6_teacher_ema_decay),
            "old_model_preserved": True,
            "teacher_separate_object": self.kd_teacher is not self.old_model,
            "task0_weight": (
                1.0 if task == 1
                else float(self.h6_teacher_ema_decay ** (task - 1))
            ),
        })
        self._h6_teacher_alignment_records.append({
            "task": task,
            "identity": bool(self._h6_teacher_alignment["identity"]),
            "samples": int(self._h6_teacher_alignment["samples"]),
            "scale": float(self._h6_teacher_alignment["scale"]),
            "relative_rmse": float(self._h6_teacher_alignment["relative_rmse"]),
            "orthogonality_error": float(self._h6_teacher_alignment["orthogonality_error"]),
            "old_model_preserved": self.old_model is old_model_ref,
        })

    @torch.no_grad()
    def _h6_get_kd_features(self, images):
        """Return historical-teacher features aligned to old_model coordinates."""
        if not self.h6_teacher_ema_enabled:
            return self.old_model(images)
        if self.kd_teacher is None or self._h6_teacher_alignment is None:
            raise RuntimeError("H6-TEMA1B KD teacher/alignment was not prepared before training")
        raw = self.kd_teacher(images)
        return apply_h6_teacher_alignment(raw, self._h6_teacher_alignment)

    def train_backbone(self, t, trn_loader, val_loader, num_classes_in_t):
        old_model_ref = self.old_model
        self._h6_prepare_kd_teacher(t, trn_loader)
        if self.old_model is not old_model_ref:
            raise RuntimeError("H6-TEMA1B must not replace the previous-student old_model")
        return super().train_backbone(t, trn_loader, val_loader, num_classes_in_t)

    def distill_bidirectional(
        self, t, base_loss, features, distiller, adapter, images
    ):
        _lebt_router_ready = bool(
            self.lebt_active and getattr(getattr(self, "_lebt", None), "P_A", None) is not None
        )
        if (not self.h6_teacher_ema_enabled or int(t) <= 0 or _lebt_router_ready):
            return super().distill_bidirectional(
                t, base_loss, features, distiller, adapter, images
            )

        # Exact BiCyc bidirectional objective for pre-LEBT tasks, with only
        # z_old's source replaced by the aligned historical KD teacher.
        old_lam = float(self.lambda_bi)
        budget = 1.0
        if self.lebt_lambda_task_scales:
            budget *= float(self.lebt_lambda_task_scales[int(t)])
        budget *= self._bh.scale
        if budget != 1.0:
            self.lambda_bi = old_lam * budget
        try:
            with torch.no_grad():
                z_old = self._h6_get_kd_features(images)
            z_new = features
            z_old_hat = distiller(z_new)
            z_new_hat = adapter(z_old)
            L_new2old = torch.nn.functional.mse_loss(z_old_hat, z_old)
            L_old2new = torch.nn.functional.mse_loss(z_new_hat, z_new.detach())
            L_cycle_new = torch.nn.functional.mse_loss(
                adapter(z_old_hat.detach()), z_new.detach()
            )
            L_cycle_old = torch.nn.functional.mse_loss(
                distiller(z_new_hat.detach()), z_old.detach()
            )
            L_pair = torch.zeros((), device=self.device)
            if self.pair_preserve and self.lambda_pair > 0:
                L_pair = self._pairwise_geom_loss(z_new.detach(), z_new_hat) \
                       + self._pairwise_geom_loss(z_old.detach(), z_old_hat)
            kd = self.lambda_bi * (L_new2old + L_old2new) \
               + self.lambda_cycle * (L_cycle_new + L_cycle_old) \
               + self.lambda_pair * L_pair
            return base_loss + kd, kd
        finally:
            self.lambda_bi = old_lam

    def pre_train_process(self, t, trn_loader):
        """Rebuild LEBT/APG state, then snapshot the old-class subspace."""
        super().pre_train_process(t, trn_loader)
        if self.h6_early_kd_schedule == "pre_lebt_b0_anchor_v1":
            records = list(self._h6_early_kd_records)
            if len(records) != len(self.lebt_lambda_task_scales) or int(t) >= len(records):
                raise RuntimeError("H6-EWK schedule/task count mismatch")
            rec = dict(records[int(t)])
            rec["task"] = int(t)
            self.lebt_lambda_task_scales[int(t)] = float(rec["final_scale"])
            rec["runtime_scale"] = float(self.lebt_lambda_task_scales[int(t)])
            if abs(rec["runtime_scale"] - float(rec["final_scale"])) > 1e-10:
                raise RuntimeError(f"H6-EWK runtime scale mismatch at task {t}")
            self._h6_early_kd_records[int(t)] = rec
            run_dir = os.environ.get("GLIA_FSCCL61_RUN_DIR", "").strip()
            if run_dir:
                import json
                os.makedirs(run_dir, exist_ok=True)
                with open(os.path.join(run_dir, "h6_early_kd_schedule.json"), "w", encoding="utf-8") as fh:
                    json.dump({
                        "schedule": self.h6_early_kd_schedule,
                        "target_lambda_bi": self.h6_early_kd_target,
                        "base_lambda_bi": float(self.lambda_bi),
                        "lebt_start_task": int(self.lebt_start_task),
                        "complete": int(t) == len(records) - 1,
                        "records": self._h6_early_kd_records[: int(t) + 1],
                    }, fh, indent=2, sort_keys=True)
                    fh.write("\n")
        if self.h6_retention_schedule == "old_new_log_v1":
            prefix = [int(x) for x in list(self.task_offset)]
            if len(prefix) != int(t) + 1:
                raise RuntimeError(
                    f"H6-RAS expected task_offset prefix of length {int(t) + 1}; got {prefix}"
                )
            incoming = len(np.unique(trn_loader.dataset.labels))
            offsets = build_observed_task_offsets(prefix, incoming)
            base_scales = list(self._h6_retention_base_scales)
            if not base_scales:
                base_scales = [1.0] * (len(self.classes_in_tasks) if self.classes_in_tasks else int(t) + 1)
            if len(base_scales) < int(t) + 1:
                raise RuntimeError("H6-RAS base task-scale list is shorter than the observed task prefix")
            prefix_scales, prefix_records = build_h6_retention_scales(
                offsets,
                base_scales=base_scales[: int(t) + 1],
                reference_ratio=self.h6_retention_reference_ratio,
                alpha=self.h6_retention_alpha,
                max_scale=self.h6_retention_max_scale,
            )
            self.lebt_lambda_task_scales[int(t)] = float(prefix_scales[-1])
            self._h6_retention_schedule_records.append(prefix_records[-1])
            self._h6_retention_schedule_applied = True
            run_dir = os.environ.get("GLIA_FSCCL61_RUN_DIR", "").strip()
            if run_dir:
                import json
                os.makedirs(run_dir, exist_ok=True)
                with open(os.path.join(run_dir, "h6_retention_schedule.json"), "w", encoding="utf-8") as fh:
                    json.dump({
                        "schedule": self.h6_retention_schedule,
                        "reference_ratio": self.h6_retention_reference_ratio,
                        "alpha": self.h6_retention_alpha,
                        "max_scale": self.h6_retention_max_scale,
                        "task_offsets_observed": offsets,
                        "complete": int(t) == len(base_scales) - 1,
                        "records": self._h6_retention_schedule_records,
                    }, fh, indent=2, sort_keys=True)
                    fh.write("\n")
        if getattr(self, "_glia", None) is not None:
            self._glia.on_task_boundary()
        if getattr(self, "_glia40", None) is not None:
            self._glia40.on_task_boundary(self, task_for_log_only=int(t))
        projection_record = None
        if self.h6_projection_budget_schedule == "ratio_trace_v1":
            prefix = [int(x) for x in list(self.task_offset)]
            if len(prefix) != int(t) + 1:
                raise RuntimeError(
                    f"H6-RPB expected task_offset prefix of length {int(t) + 1}; got {prefix}"
                )
            incoming = len(np.unique(trn_loader.dataset.labels))
            offsets = build_observed_task_offsets(prefix, incoming)
            old_n = int(prefix[-1])
            old_means = getattr(self, "means", None)
            if old_means is None or int(old_means.shape[0]) != old_n:
                raise RuntimeError(
                    f"H6-RPB old means count {None if old_means is None else int(old_means.shape[0])} "
                    f"does not match task_offset old-class count {old_n}"
                )
            active = int(t) >= int(self.apg_start_task)
            if active:
                rank, strength, projection_record = build_h6_projection_budget(
                    old_n,
                    incoming,
                    reference_ratio=self.h6_projection_budget_reference_ratio,
                    base_rank=self._h6_projection_budget_base_rank,
                    base_strength=self._h6_projection_budget_base_strength,
                    feature_dim=int(self.S),
                )
                self.apg_old_k = int(rank)
                self.apg_old_proj = float(strength)
            else:
                self.apg_old_k = int(self._h6_projection_budget_base_rank)
                self.apg_old_proj = float(self._h6_projection_budget_base_strength)
                projection_record = {
                    "old_classes": old_n,
                    "incoming_classes": int(incoming),
                    "old_new_ratio": float(old_n) / float(incoming),
                    "reference_ratio": float(self.h6_projection_budget_reference_ratio),
                    "relative_ratio": None,
                    "base_rank": int(self._h6_projection_budget_base_rank),
                    "requested_rank": int(self._h6_projection_budget_base_rank),
                    "scheduled_rank": int(self._h6_projection_budget_base_rank),
                    "available_rank": min(int(self.S), max(1, old_n - 1)),
                    "base_strength": float(self._h6_projection_budget_base_strength),
                    "scheduled_strength": float(self._h6_projection_budget_base_strength),
                    "base_trace_budget": float(
                        self._h6_projection_budget_base_rank
                        * self._h6_projection_budget_base_strength
                    ),
                    "scheduled_trace_budget": float(
                        self._h6_projection_budget_base_rank
                        * self._h6_projection_budget_base_strength
                    ),
                    "trace_budget_error": 0.0,
                    "feature_dim": int(self.S),
                }
            projection_record.update({
                "task": int(t),
                "apg_start_task": int(self.apg_start_task),
                "apg_active": bool(active),
            })
            self._h6_projection_budget_records.append(projection_record)

        self._apg_old_q = self._build_old_class_basis()
        if projection_record is not None:
            basis_rank = (
                int(self._apg_old_q.shape[1])
                if self._apg_old_q is not None else 0
            )
            projection_record["basis_rank"] = basis_rank
            projection_record["effective_trace_budget"] = (
                float(self.apg_old_proj) * float(basis_rank)
            )
            projection_record["trace_budget_realized_error"] = (
                float(projection_record["effective_trace_budget"])
                - float(projection_record["base_trace_budget"])
            )
            run_dir = os.environ.get("GLIA_FSCCL61_RUN_DIR", "").strip()
            if run_dir:
                import json
                os.makedirs(run_dir, exist_ok=True)
                n_tasks = len(self.lebt_lambda_task_scales) if self.lebt_lambda_task_scales else int(t) + 1
                with open(os.path.join(run_dir, "h6_projection_budget_schedule.json"),
                          "w", encoding="utf-8") as fh:
                    json.dump({
                        "schedule": self.h6_projection_budget_schedule,
                        "reference_ratio": self.h6_projection_budget_reference_ratio,
                        "base_rank": self._h6_projection_budget_base_rank,
                        "base_strength": self._h6_projection_budget_base_strength,
                        "base_trace_budget": (
                            self._h6_projection_budget_base_rank
                            * self._h6_projection_budget_base_strength
                        ),
                        "apg_start_task": int(self.apg_start_task),
                        "feature_dim": int(self.S),
                        "complete": len(self._h6_projection_budget_records) == n_tasks,
                        "records": self._h6_projection_budget_records,
                    }, fh, indent=2, sort_keys=True)
                    fh.write("\n")
        if self.task_proj > 0.0:
            self._build_task_conditioned_basis(t, trn_loader)

    def post_train_process(self, t, trn_loader):
        super().post_train_process(t, trn_loader)
        if getattr(self, "_glia40", None) is not None:
            flush = getattr(self._glia40, "flush_identity", None)
            if flush is not None:
                flush()

    @torch.no_grad()
    def _build_task_conditioned_basis(self, t, trn_loader):
        """Replace fixed 10-class grouping with BiCyc's actual task partition."""
        import torch
        self._task_q, self._task_lambda, self._task_risk = [], [], []
        self._task_records = []
        self._task_p = None
        means = getattr(self, "means", None)
        if means is None or means.shape[0] < 4:
            return

        old_n = int(means.shape[0])
        offsets = [int(x) for x in list(self.task_offset)[: int(t) + 1]]
        if len(offsets) < 3 or offsets[-1] != old_n:
            return

        # Collect the same deterministic 512-example training-only probe used
        # by the original path. Preserve the caller's train/eval state.
        module_modes = [(module, bool(module.training)) for module in self.model.modules()]
        zs, ys = [], []
        # The probe must not perturb the paired training trajectory. Restore
        # every RNG stream and explicit DataLoader generator after sampling.
        py_rng = random.getstate()
        np_rng = np.random.get_state()
        torch_rng = torch.get_rng_state()
        cuda_rng = torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None
        loader_generators = []
        sampler = getattr(trn_loader, "sampler", None)
        batch_sampler = getattr(trn_loader, "batch_sampler", None)
        nested_sampler = getattr(batch_sampler, "sampler", None)
        for obj in (trn_loader, sampler, batch_sampler, nested_sampler):
            generator = getattr(obj, "generator", None) if obj is not None else None
            if generator is not None and all(generator is not g for g, _ in loader_generators):
                loader_generators.append((generator, generator.get_state()))
        self.model.eval()
        try:
            for images, target in trn_loader:
                z = self.model(images.to(self.device))
                zs.append(z.detach().float().cpu())
                ys.append(target.detach().cpu())
                if sum(x.shape[0] for x in zs) >= 512:
                    break
        finally:
            for module, mode in module_modes:
                module.training = mode
            random.setstate(py_rng)
            np.random.set_state(np_rng)
            torch.set_rng_state(torch_rng)
            if cuda_rng is not None:
                torch.cuda.set_rng_state_all(cuda_rng)
            for generator, state in loader_generators:
                generator.set_state(state)
        if not zs:
            return

        z = torch.cat(zs, 0)[:512]
        y = torch.cat(ys, 0)[:512]
        new_means = []
        for cls in torch.unique(y).tolist():
            selected = (y == int(cls))
            if int(selected.sum()) >= 2:
                new_means.append(z[selected].mean(0))
        if len(new_means) < 2:
            return

        P, bases, lambdas, records = build_task_conditioned_projection(
            means[:old_n], torch.stack(new_means, 0), offsets,
            feature_dim=int(self.S), task_k=int(self.task_k),
            temperature=float(self.task_temp),
            total_rank_strength=float(self.task_proj_base),
        )
        if P is None:
            return
        self._task_p = P.numpy()
        self._task_q = list(bases)
        self._task_lambda = list(lambdas)
        self._task_risk = [float(r["risk"]) for r in records]
        self._task_records = [
            {k: v for k, v in r.items() if k != "basis"} for r in records
        ]

    def _current_operator(self) -> np.ndarray:
        P = super()._current_operator()
        if self.fusion_arm != "lebt_apg_transport_aware":
            return P
        dim = P.shape[0]
        blend = (float(self._glia_action.get("apg_blend", self.apg_blend))
                 if getattr(self, "_glia_action", None) else self.apg_blend)
        if blend < 1.0:
            P = (1.0 - blend) * np.eye(dim) + blend * P

        has_global = self.apg_old_proj > 0.0 and self._apg_old_q is not None
        has_task = self.task_proj > 0.0 and self._task_p is not None
        if has_global:
            Q = self._apg_old_q
            P_global = np.eye(dim) - self.apg_old_proj * (Q @ Q.T)
        else:
            P_global = np.eye(dim)

        # H6-TCR: task-conditioned projection replaces part of the global
        # old-class projector; it does not add a new loss/controller.
        if has_task:
            P_old = ((1.0 - self.task_mix) * P_global + self.task_mix * self._task_p
                     if has_global else self._task_p)
            P = (1.0 - self.apg_old_mix) * P + self.apg_old_mix * P_old
        elif has_global:
            P = (1.0 - self.apg_old_mix) * P + self.apg_old_mix * P_global
        return P

    def _build_old_class_basis(self):
        """Top old-class between-class directions in the 64-D feature space."""
        if self.apg_old_proj <= 0.0:
            return None
        means = getattr(self, "means", None)
        if means is None or means.shape[0] < 2:
            return None
        M = means.detach().float().cpu().numpy()
        M = M - M.mean(axis=0, keepdims=True)
        # Economy SVD: rows are class means, columns are feature coordinates.
        _, _, vt = np.linalg.svd(M, full_matrices=False)
        k = max(1, min(int(self.apg_old_k), vt.shape[0], int(self.S)))
        return np.ascontiguousarray(vt[:k].T)

    def _apg_emit(self, record: dict):
        rec = dict(record)
        rec["mode"] = self.fusion_arm
        rec["apg_base_mode"] = self.apg_mode
        super()._apg_emit(rec)

    def adapt_distributions(self, t, trn_loader, val_loader):
        # C5 diagnostic: the naive arm also applies the *same* P to the adapter
        # transport update.  C3/C4 deliberately do not set this attribute, so
        # their adapter path remains the original LEBT path bit-for-bit.
        if self.fusion_arm == "lebt_apg_naive" and self.lebt_mode:
            self._lebt.apg_adapter_operator = self._current_operator()
        old_n = int(self.task_offset[int(t)])
        old_mu = (self.means[:old_n].detach().clone() if old_n > 0 else None)
        old_cov = (self.covs[:old_n].detach().clone() if old_n > 0 else None)
        out = super().adapt_distributions(t, trn_loader, val_loader)
        if getattr(self, "_glia40", None) is not None and old_mu is not None:
            after_mu = self.means[:old_n].detach()
            after_cov = self.covs[:old_n].detach()
            self._glia40.on_adaptation(old_mu, old_cov, after_mu, after_cov)
        return out

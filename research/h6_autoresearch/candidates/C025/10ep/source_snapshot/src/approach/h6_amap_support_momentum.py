"""C025: support-geometry-weighted SGD momentum transport for the H6 A-map.

Only SGD momentum buffers cross an adaptation boundary, and only through the
old-class support projector already installed by C015.  This is a different
mathematical object from C005 (unconditional carry) and C020 (scalar
alignment-gated carry):

- C005 transported the full terminal SGD velocity with no geometric weighting;
  it was active but failed 30ep P0 coverage at 4/10.
- C020 scaled the same full velocity by one scalar cosine with the first
  current-pair gradient; it was active but failed the v3_strict 10ep coverage
  gate on both protocols.

C025 instead transports the *support-released component* of the terminal
velocity.  C015 already installs a per-direction historical-support confidence
``c_j = b_j / (b_j + w_j)`` on the orthonormal old-class basis columns ``q_j``.
Its complement ``S_c = I - Q diag(c) Q^T`` is a PSD contraction that is near
identity on directions whose old-class support is weak and near zero on
well-protected old directions.  The boundary transport therefore keeps the
momentum components that are harmless to well-supported old classes and
discards the components that would drag protected old-class Gaussians.

Formally, if ``v`` is the flattened terminal SGD momentum of the A-map MLP,
the carried state is

    v_carried = S_c v,        S_c = I - Q diag(c) Q^T.

``S_c`` is symmetric PSD with spectrum in ``[0, 1]``, so the transport is a
contraction: ``||v_carried|| <= ||v||``.  It uses only statistics that the
model already stores at the boundary (old-class means, covariances and the
C014/C015 support basis), with no task index, protocol label, future
information, replay, held-out data or new hyperparameter.  The support basis
and confidence are exactly the ones already computed by C015's
``_install_apg_support_prior``; the operator is built once per boundary in
``pre_train_process`` and applied to the A-map optimizer state at the start
of ``_adapt_routed`` and to the warm-started adapter optimizer inside
``train_backbone`` when the previous boundary left a saved state.

Fail-closed: if the support projector is unavailable, non-finite or has the
wrong dimension, no momentum is installed and the run continues exactly as
C015 would.  Every boundary emits a serialized ``h6_c025_support_momentum``
record through ``_apg_emit`` so official apg_s0.jsonl contains the mechanism
activation and effect counters.
"""
from __future__ import annotations

import math
from typing import Optional

import numpy as np
import torch


def support_projector(basis: np.ndarray, confidence: np.ndarray) -> np.ndarray:
    """Return ``S_c = I - Q diag(c) Q^T`` as a float64 matrix.

    ``basis`` is ``(S, k)`` with orthonormal columns and ``confidence`` is a
    length-``k`` vector in ``[0, 1]``.  The operator is symmetric PSD with
    eigenvalues in ``[0, 1]``.  Malformed inputs raise ``ValueError`` so the
    caller can fail closed rather than installing a wrong-shaped operator.
    """
    q = np.asarray(basis, dtype=np.float64)
    c = np.asarray(confidence, dtype=np.float64).reshape(-1)
    if q.ndim != 2 or q.shape[1] == 0:
        raise ValueError("support basis must be a non-empty (S,k) matrix")
    if c.shape[0] != q.shape[1]:
        raise ValueError(
            f"confidence length {c.shape[0]} does not match basis rank {q.shape[1]}")
    if not (np.isfinite(q).all() and np.isfinite(c).all()):
        raise ValueError("non-finite support basis or confidence")
    c = np.clip(c, 0.0, 1.0)
    dim = int(q.shape[0])
    eye = np.eye(dim, dtype=np.float64)
    s = eye - (q * c[None, :]) @ q.T
    s = 0.5 * (s + s.T)
    if not np.isfinite(s).all():
        raise ValueError("support projector is non-finite")
    return s


def capture_momentum(optimizer) -> dict:
    """Capture finite SGD momentum buffers on CPU, preserving parameter layout.

    Returns a layout-checked snapshot dict.  Buffers that are absent or
    non-finite are stored as ``None`` so the next boundary skips exactly those
    tensors instead of failing.
    """
    groups = []
    count = 0
    norm_sq = 0.0
    for group in optimizer.param_groups:
        entries = []
        for param in group["params"]:
            buf = optimizer.state.get(param, {}).get("momentum_buffer")
            if not torch.is_tensor(buf) or not bool(torch.isfinite(buf).all()):
                entries.append(None)
                continue
            value = buf.detach().to(device="cpu", dtype=torch.float32).clone()
            entries.append({"shape": tuple(param.shape), "value": value})
            count += 1
            norm_sq += float(value.pow(2).sum())
        groups.append(entries)
    return {
        "groups": groups,
        "buffers": int(count),
        "momentum_norm": float(norm_sq ** 0.5),
    }


def _transport_param(value: torch.Tensor, operator: torch.Tensor) -> Optional[torch.Tensor]:
    """Apply the feature-space support operator to one momentum tensor.

    The A-map MLP is ``Linear(S, m*S) -> GELU -> Linear(m*S, S)`` with
    ``S = operator.shape[0]``.  PyTorch Linear stores weight as
    ``(out_features, in_features)`` and computes ``y = x W^T + b``.

    - First-layer weight ``(m*S, S)``: the feature dimension is the *input*
      (columns).  The support operator acts on the A-map input, so the
      transported momentum is ``W @ S_c^T`` (right-multiply).
    - Second-layer weight ``(S, m*S)``: the feature dimension is the *output*
      (rows).  The transported momentum is ``S_c @ W`` (left-multiply).
    - Second-layer bias ``(S,)``: output features, ``S_c @ b``.
    - Any other shape (e.g. first-layer bias of size ``m*S``) does not live in
      the 64-D feature space and is left untransformed (skipped).

    Returns ``None`` when the tensor has no feature-space dimension so the
    caller can skip installing it rather than guessing.
    """
    dim = int(operator.shape[0])
    op = operator.to(dtype=value.dtype)
    if value.ndim == 2 and int(value.shape[-1]) == dim and int(value.shape[0]) != dim:
        # First-layer weight (m*S, S): right-multiply on the input features.
        return value @ op.T
    if value.ndim == 2 and int(value.shape[0]) == dim and int(value.shape[-1]) != dim:
        # Second-layer weight (S, m*S): left-multiply on the output features.
        return op @ value
    if value.ndim == 1 and int(value.shape[0]) == dim:
        # Second-layer bias (S,).
        return op @ value
    if value.ndim == 2 and int(value.shape[0]) == dim and int(value.shape[-1]) == dim:
        # Square fallback: treat as output-feature map.
        return op @ value
    return None


def transport_momentum(saved_state: Optional[dict], optimizer, operator: np.ndarray) -> dict:
    """Install ``S_c v`` into a fresh optimizer's momentum buffers.

    ``saved_state`` comes from :func:`capture_momentum` at the previous
    boundary.  ``operator`` is the ``(S,S)`` support projector from
    :func:`support_projector`.  Only parameters that live in the 64-D feature
    space are transformed; parameters outside it (e.g. the hidden-layer bias)
    are skipped and reported in ``skipped_buffers``.

    The transport is a contraction and never increases the momentum norm.
    Returns a telemetry dict suitable for JSON serialization.  Any structural
    mismatch results in ``installed=0`` with a reason string; no exception is
    raised so a defective transport cannot crash training.
    """
    record = {
        "previous_available": 0,
        "installed": 0,
        "installed_buffers": 0,
        "skipped_buffers": 0,
        "reason": "not_executed",
        "saved_norm": 0.0,
        "transported_norm": 0.0,
        "contraction_ratio": 0.0,
        "operator_dim": int(operator.shape[0]) if isinstance(operator, np.ndarray) else 0,
    }
    if saved_state is None:
        record["reason"] = "no_previous_boundary"
        return record
    if not isinstance(saved_state, dict) or not isinstance(saved_state.get("groups"), list):
        record["reason"] = "malformed_previous_state"
        return record
    record["previous_available"] = 1
    op_t = torch.as_tensor(operator, dtype=torch.float32)
    if op_t.ndim != 2 or op_t.shape[0] != op_t.shape[1] or not bool(torch.isfinite(op_t).all()):
        record["reason"] = "invalid_operator"
        return record
    groups = saved_state["groups"]
    if len(groups) != len(optimizer.param_groups):
        record["reason"] = "param_group_mismatch"
        return record

    saved_norm_sq = 0.0
    transported_norm_sq = 0.0
    installed = 0
    skipped = 0
    for entries, group in zip(groups, optimizer.param_groups):
        if not isinstance(entries, list) or len(entries) != len(group["params"]):
            record["reason"] = "param_layout_mismatch"
            return record
        for entry, param in zip(entries, group["params"]):
            if entry is None:
                continue
            if not isinstance(entry, dict) or tuple(entry.get("shape", ())) != tuple(param.shape):
                record["reason"] = "param_shape_mismatch"
                return record
            value = entry.get("value")
            if not torch.is_tensor(value) or tuple(value.shape) != tuple(param.shape):
                record["reason"] = "param_value_mismatch"
                return record
            if not bool(torch.isfinite(value).all()):
                record["reason"] = "nonfinite_previous_momentum"
                return record
            transported = _transport_param(value.float(), op_t)
            if transported is None:
                skipped += 1
                continue
            if not bool(torch.isfinite(transported).all()):
                record["reason"] = "nonfinite_transport"
                return record
            saved_norm_sq += float(value.float().pow(2).sum())
            transported_norm_sq += float(transported.pow(2).sum())
            optimizer.state[param]["momentum_buffer"] = transported.to(
                device=param.device, dtype=param.dtype)
            installed += 1
    record["skipped_buffers"] = int(skipped)
    if installed == 0:
        record["reason"] = "no_compatible_buffers"
        return record
    saved_norm = saved_norm_sq ** 0.5
    transported_norm = transported_norm_sq ** 0.5
    record.update({
        "installed": 1,
        "installed_buffers": int(installed),
        "reason": "ok",
        "saved_norm": float(saved_norm),
        "transported_norm": float(transported_norm),
        "contraction_ratio": float(transported_norm / (saved_norm + 1e-12)),
    })
    if not all(math.isfinite(float(v)) for k, v in record.items() if isinstance(v, float)):
        record["installed"] = 0
        record["reason"] = "nonfinite_telemetry"
    return record

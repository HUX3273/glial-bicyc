"""C068 IWO: Identity-structured Warm-start Operator.

Every LEBT-active task builds two fresh companion MLPs at task onset
(``distiller`` and ``adapter`` in ``bicyc_apg.Appr.train_backbone``), each
``nn.Sequential(Linear(S, m*S), GELU(), Linear(m*S, S))`` with ``m = 32``,
initialized with PyTorch's default Kaiming-uniform random weights. The routed
anchor ``L_new2old = ||D_g(z_new) - z_old||^2`` therefore starts each task from
a **random projection**: its initial gradient through the shared feature tensor
is a random quadratic form injected during the first epochs of every task.

IWO replaces the default random initialization with a deterministic
identity-structured warm start: the first Linear weight is set to
block-replication (hidden block ``i`` receives ``x_i``) and the second Linear
weight to block-mean (output ``i`` averages the ``m`` hidden units of block
``i``), with zero biases. For every input ``z`` the warm-started operator then
computes exactly ``GELU(z)`` — a fixed, structure-preserving, deterministic map
instead of a random projection, so the initial anchor gradient is aligned with
the identity geometry and no random quadratic form remains. The operators then
train from this deterministic start exactly as before.

The warm start is applied only to the training-side fresh companion operators.
The boundary adapter warm-start and the deep-copied
``distiller_module``/``adapter_module`` are untouched.

Flag: ``use_identity_warm_start_operator`` in H6InvariantConfig, enabled on the
H6-AR variant only. Flag off -> the exact default random initialization.

Telemetry (candidate-specific, survives evidence sync via ``_apg_emit``):
``h6_c068_iwo`` records with event, task, iwo_calls, iwo_skipped,
iwo_identity_deviation_mean, iwo_identity_deviation_max.
"""
from __future__ import annotations

import torch
import torch.nn as nn


def _as_seq3(mlp):
    """Validate the companion MLP is Sequential[Linear, GELU, Linear] with
    matching dimensions (S -> m*S -> S).  Returns (lin1, gelu, lin2, S, m) or
    None on mismatch."""
    if not isinstance(mlp, nn.Sequential) or len(mlp) != 3:
        return None
    lin1, mid, lin2 = mlp[0], mlp[1], mlp[2]
    if not (isinstance(lin1, nn.Linear) and isinstance(mid, nn.GELU)
            and isinstance(lin2, nn.Linear)):
        return None
    if lin1.out_features != lin2.in_features:
        return None
    if lin1.in_features <= 0 or lin1.out_features % lin1.in_features != 0:
        return None
    m = lin1.out_features // lin1.in_features
    if m <= 0:
        return None
    return lin1, mid, lin2, lin1.in_features, m


def warm_start_mlp(mlp, multiplier=None) -> bool:
    """Set block-replication first layer and block-mean second layer so the
    fresh operator's forward equals ``GELU(z)`` deterministically.

    No-op (returns False) on structure mismatch or multiplier mismatch; the
    operator then keeps its default initialization.
    """
    parsed = _as_seq3(mlp)
    if parsed is None:
        return False
    lin1, _gelu, lin2, S, m = parsed
    if multiplier is not None and int(multiplier) != m:
        return False
    with torch.no_grad():
        # Block-replication: hidden index j (block i = j // m) receives x_i.
        lin1.weight.zero_()
        for i in range(S):
            lin1.weight[i * m:(i + 1) * m, i] = 1.0
        lin1.bias.zero_()
        # Block-mean: output i averages the m hidden units of block i.
        lin2.weight.zero_()
        for i in range(S):
            lin2.weight[i, i * m:(i + 1) * m] = 1.0 / float(m)
        lin2.bias.zero_()
    return True


def identity_deviation(mlp, probe) -> float:
    """Deterministic observable: ``mean ||D(probe) - probe||`` under no_grad.

    Returns NaN on a broken module.
    """
    try:
        with torch.no_grad():
            d = mlp(probe.float())
            return float((d - probe.float()).norm(dim=-1).mean())
    except Exception:
        return float("nan")


class IWOTracker:
    """Per-task accumulation of the IWO mechanism activation telemetry."""

    def __init__(self, enabled: bool = False):
        self.enabled = bool(enabled)
        self.calls = 0
        self.skipped = 0
        self._dev_sum = 0.0
        self._dev_max = 0.0
        self._dev_n = 0

    def on_warm_start(self, ok: bool, deviation: float):
        self.calls += 1
        if not ok:
            self.skipped += 1
            return
        if deviation is None or not (deviation == deviation):  # NaN guard
            return
        self._dev_sum += float(deviation)
        self._dev_max = max(self._dev_max, float(deviation))
        self._dev_n += 1

    @property
    def deviation_mean(self) -> float:
        if self._dev_n == 0:
            return 0.0
        return self._dev_sum / float(self._dev_n)

    def record(self, appr, t):
        if not self.enabled:
            return None
        rec = {
            "event": "h6_c068_iwo",
            "task": int(t),
            "iwo_calls": int(self.calls),
            "iwo_skipped": int(self.skipped),
            "iwo_identity_deviation_mean": self.deviation_mean,
            "iwo_identity_deviation_max": float(self._dev_max),
        }
        emit = getattr(appr, "_apg_emit", None)
        if callable(emit):
            try:
                emit(rec)
            except Exception:  # telemetry must never break training
                return rec
        return rec

    def reset_task(self):
        self.calls = 0
        self.skipped = 0
        self._dev_sum = 0.0
        self._dev_max = 0.0
        self._dev_n = 0

"""FSCCL-40 state, memory, functional signatures and dose accounting.

This module is deliberately separate from ``glia20``.  The glia20 controller
rebuilt its state during ``act`` with ``feature_mean=None`` and reset its
observer at every task boundary; FSCCL-40 uses one time-aligned observation
per batch, preserves slow state across tasks, and never receives a task id,
task position, epoch index or future-task feature.
"""
from __future__ import annotations

import json
import math
import os
from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, List, Optional, Sequence, Tuple

import numpy as np

CENTER = np.array([0.6864, 0.25, 1.0], dtype=np.float64)

STATE_NAMES = [
    "loss", "kd", "acc", "grad_norm", "update_norm", "param_norm",
    "feat_norm", "feat_drift", "proto_cos", "proto_dist", "p_fro", "p_trace",
    "loss_fast_trend", "loss_slow_trend", "acc_fast_trend", "acc_slow_trend",
    "update_efficiency", "grad_conflict_cos", "grad_conflict_proj",
    "g_new_norm", "g_old_norm", "old_margin", "old_margin_delta",
    "proto_relation_cos", "proto_relation_dist", "layer_conflict_mean",
    "layer_conflict_max", "layer_conflict_var", "prev_distill_dev",
    "prev_blend_dev", "prev_lr_dev", "acquisition_ema",
]
STATE_DIM = len(STATE_NAMES)


def _finite(x, default: float = 0.0) -> float:
    try:
        v = float(x)
        return v if math.isfinite(v) else float(default)
    except Exception:
        return float(default)


def _clip(x: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return float(max(lo, min(hi, _finite(x))))


@dataclass
class Transition40:
    state: np.ndarray
    action: np.ndarray
    reward: float
    next_state: np.ndarray
    outcome: np.ndarray = field(default_factory=lambda: np.zeros(4, dtype=np.float64))
    arm: str = ""
    info: dict = field(default_factory=dict)


class DoseBalancer:
    """Keep the long-run control dose equal to the fixed-center dose.

    The balancer subtracts a slow estimate of the policy's requested mean
    deviation.  This preserves within-state variation while forcing the
    long-run mean back to the fixed center; a hard cumulative clip would
    collapse every direct-control arm to the same two actions.
    """

    def __init__(self, center: np.ndarray = CENTER, reservoir: float = 0.02):
        self.center = np.asarray(center, dtype=np.float64).copy()
        self.cum = np.zeros(3, dtype=np.float64)
        self.n = 0
        self.sum_abs = np.zeros(3, dtype=np.float64)
        self.sum_sq = np.zeros(3, dtype=np.float64)
        self.records: List[np.ndarray] = []
        self.reservoir = float(reservoir)
        self.mean_dev = np.zeros(3, dtype=np.float64)
        self.alpha = 0.02
        self.max_dev = 0.35

    def balance(self, action: Dict[str, float]) -> Dict[str, float]:
        a = np.array([
            _finite(action.get("distill_mult", self.center[0])),
            _finite(action.get("apg_blend", self.center[1])),
            _finite(action.get("lr_mult", self.center[2])),
        ], dtype=np.float64)
        dev = a - self.center
        # Slow mean subtraction: a state-dependent policy can move freely
        # inside a window, but its long-run requested mean cannot add budget.
        self.mean_dev = (1.0 - self.alpha) * self.mean_dev + self.alpha * dev
        out_dev = np.clip(dev - self.mean_dev, -self.max_dev, self.max_dev)
        out = self.center + out_dev
        out = np.array([
            float(np.clip(out[0], 0.10, 1.50)),
            float(np.clip(out[1], 0.00, 1.00)),
            float(np.clip(out[2], 0.50, 1.50)),
        ])
        actual_dev = out - self.center
        self.cum += actual_dev
        self.n += 1
        self.sum_abs += np.abs(actual_dev)
        self.sum_sq += actual_dev ** 2
        self.records.append(out.copy())
        if len(self.records) > 512:
            self.records = self.records[-512:]
        result = {
            "distill_mult": float(out[0]),
            "apg_blend": float(out[1]),
            "lr_mult": float(out[2]),
        }
        # Per-layer allocation is a separate, mean-one-normalised channel;
        # it must not be silently dropped by the scalar dose balancer.
        scales = action.get("layer_scales")
        if scales is not None:
            try:
                sc = np.asarray(scales, dtype=np.float64).reshape(-1)
                if sc.size == 4 and np.all(np.isfinite(sc)):
                    sc = np.clip(sc, 0.50, 1.50)
                    sc = sc / max(float(sc.mean()), 1e-8)
                    result["layer_scales"] = [float(x) for x in sc]
            except Exception:
                pass
        return result

    def record_applied_action(self, action: Dict[str, float]) -> None:
        """Record already-applied scalar actions without rebalancing them.

        Exact state-shuffled replay uses this for diagnostics. In particular,
        it must not update ``mean_dev``: that EMA is an order-dependent action
        transform and would change the replayed multiset on the next step.
        """
        a = np.array([
            float(action.get("distill_mult", self.center[0])),
            float(action.get("apg_blend", self.center[1])),
            float(action.get("lr_mult", self.center[2])),
        ], dtype=np.float64)
        if not np.all(np.isfinite(a)):
            raise ValueError("record_applied_action received non-finite values")
        actual_dev = a - self.center
        self.cum += actual_dev
        self.n += 1
        self.sum_abs += np.abs(actual_dev)
        self.sum_sq += actual_dev ** 2
        self.records.append(a.copy())
        if len(self.records) > 512:
            self.records = self.records[-512:]

    def stats(self) -> Dict[str, object]:
        n = max(self.n, 1)
        arr = np.asarray(self.records, dtype=np.float64) if self.records else np.zeros((1, 3))
        return {
            "n": int(self.n),
            "mean": (self.cum / n).tolist(),
            "mean_abs": (self.sum_abs / n).tolist(),
            "std": np.sqrt(np.maximum(self.sum_sq / n - (self.cum / n) ** 2, 0.0)).tolist(),
            "last_mean": arr.mean(0).tolist() if len(arr) else [0, 0, 0],
        }


class StateObserver:
    """One observation per batch, with slow state preserved across tasks."""

    def __init__(self, fast_alpha: float = 0.35, slow_alpha: float = 0.03):
        self.fast_alpha = float(fast_alpha)
        self.slow_alpha = float(slow_alpha)
        self.reset()

    def reset(self) -> None:
        self.fast: Optional[np.ndarray] = None
        self.slow: Optional[np.ndarray] = None
        self.prev_fast: Optional[np.ndarray] = None
        self.prev_slow: Optional[np.ndarray] = None
        self.prev_loss: Optional[float] = None
        self.prev_acc: Optional[float] = None
        self.prev_margin: Optional[float] = None
        self.prev_feat: Optional[np.ndarray] = None
        self.acq_ema = 0.0
        self.ret_ema = 0.0
        self.last_vector = np.zeros(STATE_DIM, dtype=np.float64)
        self.last_components = np.zeros(5, dtype=np.float64)
        self.last_raw: Dict[str, float] = {}
        self.n = 0

    def on_task_boundary(self) -> None:
        """Keep the slow functional state; re-seed the fast trace from it."""
        if self.slow is not None:
            self.fast = self.slow.copy()
            self.prev_fast = self.slow.copy()
        # The long-horizon state is deliberately not cleared.
        self.prev_loss = None
        self.prev_acc = None
        self.prev_margin = None
        # Feature geometry is coordinate-dependent; the previous batch vector
        # is not a valid same-frame drift reference after a prototype transport.
        self.prev_feat = None

    def build(self, raw: Dict[str, float]) -> np.ndarray:
        loss = _finite(raw.get("loss"))
        kd = _finite(raw.get("kd"))
        acc = _finite(raw.get("acc"))
        grad_norm = _finite(raw.get("grad_norm"))
        update_norm = _finite(raw.get("update_norm"))
        param_norm = _finite(raw.get("param_norm"))
        feat_norm = _finite(raw.get("feat_norm"))
        proto_cos = _finite(raw.get("proto_cos"))
        proto_dist = _finite(raw.get("proto_dist"))
        old_margin = _finite(raw.get("old_margin"))
        relation_cos = _finite(raw.get("proto_relation_cos"))
        relation_dist = _finite(raw.get("proto_relation_dist"))
        g_cos = _finite(raw.get("grad_conflict_cos"))
        g_proj = _finite(raw.get("grad_conflict_proj"))
        g_new_norm = _finite(raw.get("g_new_norm"))
        g_old_norm = _finite(raw.get("g_old_norm"))
        layer_cos = _finite(raw.get("layer_conflict_mean"))
        layer_max = _finite(raw.get("layer_conflict_max"))
        layer_var = _finite(raw.get("layer_conflict_var"))
        update_eff = update_norm / max(grad_norm, 1e-6)

        base = np.array([
            _clip(loss / 5.0, 0.0, 1.5),
            _clip(kd / 5.0, 0.0, 1.5),
            _clip(acc, 0.0, 1.0),
            _clip(grad_norm / 10.0, 0.0, 2.0),
            _clip(update_norm, 0.0, 2.0),
            _clip(param_norm / 100.0, 0.0, 2.0),
            _clip(feat_norm / 10.0, 0.0, 2.0),
            _clip(raw.get("feat_drift", 0.0) / 2.0, 0.0, 2.0),
            _clip(proto_cos, -1.0, 1.0),
            _clip(proto_dist / 5.0, 0.0, 2.0),
            _clip(raw.get("p_fro", 0.0) / 8.0, 0.0, 2.0),
            _clip(raw.get("p_trace", 0.0) / 64.0, 0.0, 2.0),
            _clip(g_cos, -1.0, 1.0),
            _clip(g_proj, 0.0, 1.0),
            _clip(g_new_norm / 10.0, 0.0, 2.0),
            _clip(g_old_norm / 10.0, 0.0, 2.0),
            _clip(old_margin / 5.0, 0.0, 2.0),
            _clip(relation_cos, -1.0, 1.0),
            _clip(relation_dist / 5.0, 0.0, 2.0),
            _clip(layer_cos, -1.0, 1.0),
            _clip(layer_max, -1.0, 1.0),
            _clip(layer_var, 0.0, 2.0),
            _clip(update_eff / 2.0, 0.0, 2.0),
        ], dtype=np.float64)
        if self.fast is None:
            self.fast = base.copy()
            self.slow = base.copy()
            self.prev_fast = base.copy()
            self.prev_slow = base.copy()
        else:
            self.prev_fast = self.fast.copy()
            self.prev_slow = self.slow.copy()
            self.fast = (1.0 - self.fast_alpha) * self.fast + self.fast_alpha * base
            self.slow = (1.0 - self.slow_alpha) * self.slow + self.slow_alpha * base

        loss_fast = 0.0 if self.prev_loss is None else (self.prev_loss - loss) / 2.0
        acc_fast = 0.0 if self.prev_acc is None else (acc - self.prev_acc) * 5.0
        margin_delta = 0.0 if self.prev_margin is None else (old_margin - self.prev_margin) / 5.0
        loss_slow = 0.0 if self.prev_slow is None else float(self.slow[0] - self.prev_slow[0])
        acc_slow = 0.0 if self.prev_slow is None else float(self.slow[2] - self.prev_slow[2])
        prev_action_dev = np.zeros(3, dtype=np.float64)
        if self.n > 0:
            prev_action_dev = np.array([
                _clip((raw.get("prev_distill", CENTER[0]) - CENTER[0]) / 0.4),
                _clip((raw.get("prev_blend", CENTER[1]) - CENTER[1]) / 0.4),
                _clip((raw.get("prev_lr", CENTER[2]) - CENTER[2]) / 0.5),
            ])
        vec = np.array([
            base[0], base[1], base[2], base[3], base[4], base[5], base[6], base[7],
            base[8], base[9], base[10], base[11],
            _clip(loss_fast), _clip(loss_slow), _clip(acc_fast), _clip(acc_slow),
            base[22], base[12], base[13], base[14], base[15], base[16], _clip(margin_delta),
            base[17], base[18], base[19], base[20], base[21],
            prev_action_dev[0], prev_action_dev[1], prev_action_dev[2],
            _clip(self.acq_ema),
        ], dtype=np.float64)
        self.prev_loss, self.prev_acc, self.prev_margin = loss, acc, old_margin
        self.last_vector = vec
        self.last_raw = {k: _finite(v) for k, v in raw.items()}
        self.n += 1
        return vec.copy()

    def outcome(self, raw: Dict[str, float], action: Dict[str, float],
                center: np.ndarray = CENTER) -> Tuple[float, np.ndarray]:
        loss = _finite(raw.get("loss"))
        acc = _finite(raw.get("acc"))
        margin = _finite(raw.get("old_margin"))
        prev_loss = _finite(raw.get("loss_ema_before"))
        prev_acc = _finite(raw.get("acc_ema_before"))
        prev_margin = _finite(raw.get("margin_before"))
        acq = 4.0 * (acc - prev_acc) + 0.5 * (prev_loss - loss)
        ret = 1.5 * (margin - prev_margin) / max(abs(prev_margin) + 1.0, 1.0)
        eff = _finite(raw.get("update_norm")) / max(_finite(raw.get("grad_norm")), 1e-6)
        reg = sum((_finite(action.get(k, center[i])) - center[i]) ** 2 for i, k in enumerate(
            ("distill_mult", "apg_blend", "lr_mult")))
        total = _clip(acq + ret - 0.02 * reg, -1.0, 1.0)
        self.acq_ema = 0.9 * self.acq_ema + 0.1 * _clip(acq, -1.0, 1.0)
        self.ret_ema = 0.9 * self.ret_ema + 0.1 * _clip(ret, -1.0, 1.0)
        comps = np.array([_clip(acq), _clip(ret), _clip(eff), _clip(reg), total], dtype=np.float64)
        self.last_components = comps
        return float(total), comps


class FunctionalSignature:
    """Old-class prototype/margin memory; no old images are stored or replayed."""

    def __init__(self):
        self.means: Optional[np.ndarray] = None
        self.covs: Optional[np.ndarray] = None
        self.labels: Optional[np.ndarray] = None
        self.margin_base: float = 0.0
        self.transport_W: Optional[np.ndarray] = None
        self.transport_b: Optional[np.ndarray] = None
        self.before: Optional[np.ndarray] = None

    def capture(self, means, covs=None, labels=None) -> None:
        try:
            if hasattr(means, "detach"):
                means = means.detach().cpu().numpy()
            m = np.asarray(means, dtype=np.float64)
        except Exception:
            return
        if m.ndim != 2 or m.shape[0] == 0:
            self.means, self.covs, self.labels = None, None, None
            return
        self.means = m.copy()
        try:
            if covs is not None and hasattr(covs, "detach"):
                covs = covs.detach().cpu().numpy()
            self.covs = np.asarray(covs, dtype=np.float64).copy() if covs is not None else None
        except Exception:
            self.covs = None
        self.labels = np.arange(m.shape[0], dtype=np.int64) if labels is None else np.asarray(labels)
        self.before = self.means.copy()
        self.margin_base = self.margin(None)

    def margin(self, current_means: Optional[np.ndarray] = None) -> float:
        if self.means is None or self.means.shape[0] == 0:
            return 0.0
        m = self.means
        if current_means is not None:
            c = np.asarray(current_means, dtype=np.float64)
            if c.ndim == 2 and c.shape[0] > 0:
                d = np.linalg.norm(m[:, None, :] - c[None, :, :], axis=2)
                return float(np.min(d, axis=1).mean())
        d = np.linalg.norm(m[:, None, :] - m[None, :, :], axis=2)
        if d.shape[0] < 2:
            return float(d.mean())
        np.fill_diagonal(d, np.inf)
        return float(np.min(d, axis=1).mean())

    def relation(self, feature_mean: Optional[np.ndarray]) -> Tuple[float, float]:
        if self.means is None or feature_mean is None:
            return 0.0, 0.0
        m = self.means
        f = np.asarray(feature_mean, dtype=np.float64)
        denom = np.linalg.norm(m, axis=1) * max(float(np.linalg.norm(f)), 1e-8)
        cos = (m @ f) / np.maximum(denom, 1e-8)
        return float(np.max(cos)), float(np.min(np.linalg.norm(m - f, axis=1)))

    def transport(self, before: Optional[np.ndarray], after: Optional[np.ndarray]) -> None:
        """Low-rank/ridge transport of the stored signatures into the new frame."""
        if before is None or after is None:
            return
        if hasattr(before, "detach"):
            before = before.detach().cpu().numpy()
        if hasattr(after, "detach"):
            after = after.detach().cpu().numpy()
        a = np.asarray(before, dtype=np.float64)
        b = np.asarray(after, dtype=np.float64)
        if a.shape != b.shape or a.ndim != 2 or a.shape[0] < 3:
            return
        X = np.concatenate([a, np.ones((a.shape[0], 1))], axis=1)
        lam = 1e-2
        W = np.linalg.solve(X.T @ X + lam * np.eye(X.shape[1]), X.T @ b)
        self.transport_W = W[:-1]
        self.transport_b = W[-1]
        self.means = a @ self.transport_W + self.transport_b
        self.before = a.copy()


    def transport_from(self, before, after) -> None:
        """Map stored signatures using the H6 before->after prototype pairs."""
        if self.means is None or before is None or after is None:
            return
        if hasattr(before, "detach"):
            before = before.detach().cpu().numpy()
        if hasattr(after, "detach"):
            after = after.detach().cpu().numpy()
        a = np.asarray(before, dtype=np.float64)
        b = np.asarray(after, dtype=np.float64)
        if a.shape != b.shape or a.ndim != 2 or a.shape[0] < 3:
            return
        X = np.concatenate([a, np.ones((a.shape[0], 1))], axis=1)
        lam = 1e-2
        W = np.linalg.solve(X.T @ X + lam * np.eye(X.shape[1]), X.T @ b)
        self.means = self.means @ W[:-1] + W[-1]
        self.before = self.means.copy()
        self.transport_W, self.transport_b = W[:-1], W[-1]


class Memory40:
    """Fast/slow transition memory; fast decays at boundaries, slow persists."""

    def __init__(self, capacity: int = 512, fast_capacity: int = 32):
        self.capacity = int(capacity)
        self.fast: Deque[Transition40] = deque(maxlen=int(fast_capacity))
        self.slow: List[Transition40] = []

    def add(self, tr: Transition40) -> None:
        self.fast.append(tr)
        self.slow.append(tr)
        if len(self.slow) > self.capacity:
            self.slow = self.slow[-self.capacity:]

    def clear_fast(self) -> None:
        self.fast.clear()

    def retrieve(self, state: np.ndarray, k: int = 4) -> List[Transition40]:
        if not self.slow:
            return []
        s = np.asarray(state, dtype=np.float64)
        dist = np.array([float(np.linalg.norm(s - tr.state)) for tr in self.slow])
        idx = np.argsort(dist)[:max(1, int(k))]
        return [self.slow[int(i)] for i in idx]

    def stable_retrieve(self, state: np.ndarray, k: int = 4) -> List[Transition40]:
        hits = [tr for tr in self.slow if tr.info.get("stable", False)]
        if not hits:
            return self.retrieve(state, k)
        s = np.asarray(state, dtype=np.float64)
        hits.sort(key=lambda tr: float(np.linalg.norm(s - tr.state)))
        return hits[:max(1, int(k))]


class SignalLogger:
    def __init__(self, path: str = ""):
        self.path = str(path or "")
        self.fh = None
        if self.path:
            parent = os.path.dirname(os.path.abspath(self.path))
            if parent:
                os.makedirs(parent, exist_ok=True)
            self.fh = open(self.path, "w", encoding="utf-8", buffering=1)

    def log(self, rec: dict) -> None:
        if self.fh is None:
            return
        try:
            self.fh.write(json.dumps(rec, ensure_ascii=False, default=float) + "\n")
        except Exception:
            pass

    def close(self) -> None:
        if self.fh is not None:
            self.fh.close()
            self.fh = None

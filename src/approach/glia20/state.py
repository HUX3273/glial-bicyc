"""State and memory primitives for the FSCCL-20 mechanism search.

No task index, task position, epoch index, or task-count feature is allowed in
the vector returned by ``StateBuilder.vector``.  The controller may receive
``t``/``epoch`` from the H6 hook for logging and for task-boundary reset only;
those values never enter the policy state.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Deque, List, Optional

import numpy as np


STATE_DIM = 18


@dataclass
class RawState:
    loss: float = 0.0
    kd: float = 0.0
    acc: float = 0.0
    grad_norm: float = 0.0
    update_norm: float = 0.0
    param_norm: float = 0.0
    feat_norm: float = 0.0
    feat_drift: float = 0.0
    proto_cos: float = 0.0
    proto_dist: float = 0.0
    p_fro: float = 0.0
    p_trace: float = 0.0
    loss_ema: float = 0.0
    acc_ema: float = 0.0
    loss_trend: float = 0.0
    acc_trend: float = 0.0
    prev_distill: float = 0.0
    prev_blend: float = 0.0
    prev_lr: float = 0.0
    reward_ema: float = 0.0


@dataclass
class Transition:
    state: np.ndarray
    action: np.ndarray
    reward: float
    next_state: np.ndarray
    arm: str = ""
    info: dict = field(default_factory=dict)


class StateBuilder:
    """Convert H6 tensors/metrics into a bounded, task-agnostic vector."""

    def __init__(self, alpha_loss: float = 0.05, alpha_acc: float = 0.10,
                 alpha_proto: float = 0.10):
        self.alpha_loss = float(alpha_loss)
        self.alpha_acc = float(alpha_acc)
        self.alpha_proto = float(alpha_proto)
        self.reset()

    def reset(self) -> None:
        self.loss_ema: Optional[float] = None
        self.acc_ema: Optional[float] = None
        self.proto_cos_ema: Optional[float] = None
        self.prev_loss: Optional[float] = None
        self.prev_acc: Optional[float] = None
        self.prev_feat: Optional[np.ndarray] = None
        self.prev_action = np.array([0.6864, 0.25, 1.0], dtype=np.float64)
        self.reward_ema = 0.0
        self.last_raw: Optional[RawState] = None
        self.last_vector = np.zeros(STATE_DIM, dtype=np.float64)

    @staticmethod
    def _clip(x: float, lo: float = -1.0, hi: float = 1.0) -> float:
        return float(max(lo, min(hi, x)))

    def _proto_stats(self, feature_mean: Optional[np.ndarray],
                     means) -> tuple[float, float]:
        if feature_mean is None or means is None:
            return 0.0, 0.0
        try:
            m = means.detach().float().cpu().numpy()
        except Exception:
            try:
                m = np.asarray(means, dtype=np.float64)
            except Exception:
                return 0.0, 0.0
        if m.ndim != 2 or m.shape[0] == 0 or m.shape[1] != feature_mean.shape[0]:
            return 0.0, 0.0
        denom = (np.linalg.norm(m, axis=1) * max(float(np.linalg.norm(feature_mean)), 1e-8))
        cos = m @ feature_mean / np.maximum(denom, 1e-8)
        return float(np.max(cos)), float(np.min(np.linalg.norm(m - feature_mean, axis=1)))

    def build(self, *, loss: float, kd: float, acc: float, grad_norm: float,
              update_norm: float, param_norm: float, feature_mean: Optional[np.ndarray],
              p_fro: float, p_trace: float, means=None, action: Optional[dict] = None,
              logits=None, targets=None) -> np.ndarray:
        loss = float(loss)
        acc = float(acc)
        if self.loss_ema is None:
            self.loss_ema = loss
        else:
            self.loss_ema = (1 - self.alpha_loss) * self.loss_ema + self.alpha_loss * loss
        if self.acc_ema is None:
            self.acc_ema = acc
        else:
            self.acc_ema = (1 - self.alpha_acc) * self.acc_ema + self.alpha_acc * acc

        proto_cos, proto_dist = self._proto_stats(feature_mean, means)
        if self.proto_cos_ema is None:
            self.proto_cos_ema = proto_cos
        else:
            self.proto_cos_ema = ((1 - self.alpha_proto) * self.proto_cos_ema
                                  + self.alpha_proto * proto_cos)

        if feature_mean is None or self.prev_feat is None:
            feat_drift = 0.0
            feat_norm = 0.0 if feature_mean is None else float(np.linalg.norm(feature_mean))
        else:
            denom = max(float(np.linalg.norm(self.prev_feat)), 1e-8)
            feat_drift = float(np.linalg.norm(feature_mean - self.prev_feat) / denom)
            feat_norm = float(np.linalg.norm(feature_mean))
        if feature_mean is not None:
            self.prev_feat = feature_mean.astype(np.float64, copy=True)

        loss_trend = 0.0 if self.prev_loss is None else float(self.prev_loss - loss)
        acc_trend = 0.0 if self.prev_acc is None else float(acc - self.prev_acc)
        self.prev_loss, self.prev_acc = loss, acc

        a = action or {}
        prev_distill = float(a.get("distill_mult", self.prev_action[0]))
        prev_blend = float(a.get("apg_blend", self.prev_action[1]))
        prev_lr = float(a.get("lr_mult", self.prev_action[2]))
        self.prev_action = np.array([prev_distill, prev_blend, prev_lr], dtype=np.float64)

        raw = RawState(
            loss=loss, kd=float(kd), acc=acc, grad_norm=float(grad_norm),
            update_norm=float(update_norm), param_norm=float(param_norm),
            feat_norm=feat_norm, feat_drift=feat_drift,
            proto_cos=proto_cos, proto_dist=proto_dist,
            p_fro=float(p_fro), p_trace=float(p_trace),
            loss_ema=float(self.loss_ema), acc_ema=float(self.acc_ema),
            loss_trend=loss_trend, acc_trend=acc_trend,
            prev_distill=prev_distill, prev_blend=prev_blend, prev_lr=prev_lr,
            reward_ema=float(self.reward_ema),
        )
        self.last_raw = raw
        self.last_vector = np.array([
            self._clip(loss / 5.0, 0.0, 1.5),
            self._clip(kd / 5.0, 0.0, 1.5),
            self._clip(acc, 0.0, 1.0),
            self._clip(grad_norm / 10.0, 0.0, 1.5),
            self._clip(update_norm / 1.0, 0.0, 1.5),
            self._clip(param_norm / 100.0, 0.0, 1.5),
            self._clip(feat_norm / 10.0, 0.0, 1.5),
            self._clip(feat_drift / 2.0, 0.0, 1.5),
            self._clip(proto_cos, -1.0, 1.0),
            self._clip(proto_dist / 5.0, 0.0, 1.5),
            self._clip(p_fro / 8.0, 0.0, 1.5),
            self._clip(p_trace / 64.0, 0.0, 1.5),
            self._clip(loss_trend / 2.0, -1.0, 1.0),
            self._clip(acc_trend * 5.0, -1.0, 1.0),
            self._clip((prev_distill - 0.6864) / 0.4, -1.0, 1.0),
            self._clip((prev_blend - 0.25) / 0.4, -1.0, 1.0),
            self._clip((prev_lr - 1.0) / 0.5, -1.0, 1.0),
            self._clip(self.reward_ema, -1.0, 1.0),
        ], dtype=np.float64)
        return self.last_vector.copy()

    def reward(self, *, loss: float, acc: float, proto_cos: float,
               action: Optional[dict] = None) -> float:
        """Bounded online reward: acquisition progress minus old-geometry drift."""
        if self.loss_ema is None:
            return 0.0
        loss_gain = float(self.loss_ema - float(loss))
        acc_gain = float(acc - (self.acc_ema if self.acc_ema is not None else acc))
        proto_pen = max(0.0, float(proto_cos) - (self.proto_cos_ema
                                                 if self.proto_cos_ema is not None else float(proto_cos)))
        a = action or {}
        reg = 0.0
        for k, c in (("distill_mult", 0.6864), ("apg_blend", 0.25), ("lr_mult", 1.0)):
            reg += (float(a.get(k, c)) - c) ** 2
        r = 4.0 * acc_gain + 0.5 * loss_gain - 2.0 * proto_pen - 0.02 * reg
        r = self._clip(r, -1.0, 1.0)
        self.reward_ema = 0.9 * self.reward_ema + 0.1 * r
        return r

    def observe_reward(self, r: float) -> None:
        self.reward_ema = 0.9 * self.reward_ema + 0.1 * float(r)


class Memory:
    """Small transition memory with fast/slow queues and kNN retrieval."""

    def __init__(self, capacity: int = 256, fast_capacity: int = 32):
        self.capacity = int(capacity)
        self.fast: Deque[Transition] = deque(maxlen=int(fast_capacity))
        self.slow: List[Transition] = []
        self._slow_max = int(capacity)

    def add(self, tr: Transition) -> None:
        self.fast.append(tr)
        self.slow.append(tr)
        if len(self.slow) > self._slow_max:
            self.slow = self.slow[-self._slow_max:]

    def clear_fast(self) -> None:
        self.fast.clear()

    def retrieve(self, state: np.ndarray, k: int = 4) -> List[Transition]:
        if not self.slow:
            return []
        s = np.asarray(state, dtype=np.float64)
        dists = [float(np.linalg.norm(s - tr.state)) for tr in self.slow]
        idx = np.argsort(dists)[:max(1, int(k))]
        return [self.slow[int(i)] for i in idx]

    def mean_reward(self, window: int = 32) -> float:
        vals = [tr.reward for tr in list(self.fast)[-int(window):]]
        return float(np.mean(vals)) if vals else 0.0

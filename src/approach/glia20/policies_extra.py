"""Additional FSCCL-20 arms.

These are deliberately separate from ``policies.py`` so that every arm has an
independent code path.  They share only the bounded action container and the
transition record.  Several arms are low-dimensional proxies for mechanisms
that need richer H6 hooks (e.g. layerwise state); those proxies are labelled in
the class docstring and are not presented as full implementations.
"""
from __future__ import annotations

from collections import deque
from typing import Dict, List, Optional

import numpy as np

from .state import STATE_DIM, Memory, Transition

CENTER = np.array([0.6864, 0.25, 1.0], dtype=np.float64)


def _clip(a: Dict[str, float]) -> Dict[str, float]:
    return {
        "distill_mult": float(np.clip(a.get("distill_mult", CENTER[0]), 0.10, 1.50)),
        "apg_blend": float(np.clip(a.get("apg_blend", CENTER[1]), 0.0, 1.0)),
        "lr_mult": float(np.clip(a.get("lr_mult", CENTER[2]), 0.50, 1.50)),
    }


def _vec(a: Dict[str, float]) -> np.ndarray:
    return np.array([a["distill_mult"], a["apg_blend"], a["lr_mult"]], dtype=np.float64)


def _residual(W: np.ndarray, b: np.ndarray, s: np.ndarray, eps: float) -> np.ndarray:
    return CENTER + float(eps) * np.tanh(W @ s + b)


class _Actor:
    def __init__(self, seed: int, lr: float, eps: float, dim: int = STATE_DIM):
        self.rng = np.random.RandomState(int(seed))
        self.lr = float(lr)
        self.eps = float(eps)
        self.W = np.zeros((3, dim), dtype=np.float64)
        self.b = np.zeros(3, dtype=np.float64)
        self.baseline = 0.0

    def action(self, s: np.ndarray) -> np.ndarray:
        a = _residual(self.W, self.b, s, self.eps)
        # Break the zero-residual symmetry: without exploration the REINFORCE
        # gradient (a - CENTER) is identically zero.
        if self.rng.rand() < 0.08:
            a = a + 0.15 * self.eps * self.rng.randn(3)
        return a

    def reinforce(self, s: np.ndarray, a: np.ndarray, reward: float) -> None:
        self.baseline = 0.95 * self.baseline + 0.05 * float(reward)
        adv = float(reward) - self.baseline
        delta = adv * (a - CENTER)
        self.W += self.lr * np.outer(delta, s)
        self.b += self.lr * delta
        self.W = np.clip(self.W, -2.0, 2.0)
        self.b = np.clip(self.b, -2.0, 2.0)


class R01SelfImitation:
    """R01 proxy: state-conditioned imitation of high-advantage own actions.

    True H6 behaviour cloning needs an H6 teacher pass.  This arm instead keeps
    a buffer of actions that produced above-baseline reward and distils the
    state->action map toward them, plus a small REINFORCE term.
    """
    name = "R01"

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.35, **kw):
        self.actor = _Actor(seed, lr, eps)
        self.buffer: List[tuple] = []
        self.last_s: Optional[np.ndarray] = None
        self.last_a: Optional[np.ndarray] = None
        self.memory = Memory()

    def act(self, s: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(s, dtype=np.float64).copy()
        a = self.actor.action(self.last_s)
        self.last_a = a.copy()
        return _clip({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition) -> None:
        self.memory.add(tr)
        if self.last_s is None or self.last_a is None:
            return
        if float(tr.reward) > self.actor.baseline:
            self.buffer.append((self.last_s.copy(), self.last_a.copy()))
            self.buffer = self.buffer[-64:]
        self.actor.reinforce(self.last_s, self.last_a, tr.reward)
        # Behaviour-cloning step on the best recent actions.
        for s, a in self.buffer[-8:]:
            pred = self.actor.action(s)
            err = a - pred
            self.actor.W += self.actor.lr * np.outer(err, s)
            self.actor.b += self.actor.lr * err
        self.actor.W = np.clip(self.actor.W, -2.0, 2.0)

    def on_task_boundary(self) -> None:
        self.memory.clear_fast()


class R03Recurrent:
    """R03: GRU-like recurrent state learner over the training trajectory."""
    name = "R03"

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.35, **kw):
        self.rng = np.random.RandomState(int(seed))
        self.lr = float(lr)
        self.eps = float(eps)
        self.H = 8
        self.Wx = self.rng.randn(self.H, STATE_DIM) * 0.05
        self.Wh = self.rng.randn(self.H, self.H) * 0.05
        self.Wa = np.zeros((3, self.H))
        self.ba = np.zeros(3)
        self.h = np.zeros(self.H)
        self.baseline = 0.0
        self.last_s: Optional[np.ndarray] = None
        self.last_h: Optional[np.ndarray] = None
        self.last_a: Optional[np.ndarray] = None
        self.memory = Memory()

    def act(self, s: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(s, dtype=np.float64).copy()
        self.h = np.tanh(self.Wx @ self.last_s + self.Wh @ self.h)
        self.last_h = self.h.copy()
        a = CENTER + self.eps * np.tanh(self.Wa @ self.h + self.ba)
        if self.rng.rand() < 0.08:
            a = a + 0.15 * self.eps * self.rng.randn(3)
        self.last_a = a.copy()
        return _clip({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition) -> None:
        self.memory.add(tr)
        if self.last_h is None or self.last_a is None:
            return
        self.baseline = 0.95 * self.baseline + 0.05 * float(tr.reward)
        adv = float(tr.reward) - self.baseline
        delta = adv * (self.last_a - CENTER)
        self.Wa += self.lr * np.outer(delta, self.last_h)
        self.ba += self.lr * delta
        # Eligibility-style recurrent update.
        self.Wx += 0.1 * self.lr * np.outer(delta.mean() * self.last_h, self.last_s)
        self.Wa = np.clip(self.Wa, -2.0, 2.0)
        self.Wx = np.clip(self.Wx, -2.0, 2.0)

    def on_task_boundary(self) -> None:
        self.h[:] = 0.0
        self.memory.clear_fast()


class R04FastSlow:
    """R04: fast and slow functional memories with different learning rates."""
    name = "R04"

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.35, **kw):
        self.fast = _Actor(seed, lr * 4.0, eps)
        self.slow = _Actor(seed + 11, lr * 0.5, eps)
        self.memory = Memory()
        self.last_s: Optional[np.ndarray] = None
        self.last_a: Optional[np.ndarray] = None

    def act(self, s: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(s, dtype=np.float64).copy()
        a = 0.5 * (self.fast.action(self.last_s) + self.slow.action(self.last_s))
        self.last_a = a.copy()
        return _clip({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition) -> None:
        self.memory.add(tr)
        if self.last_s is None or self.last_a is None:
            return
        self.fast.reinforce(self.last_s, self.last_a, tr.reward)
        self.slow.reinforce(self.last_s, self.last_a, tr.reward)

    def on_task_boundary(self) -> None:
        self.memory.clear_fast()


class R05Retrieval:
    """R05: retrieve state prototypes and reuse their effective actions."""
    name = "R05"

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.35, **kw):
        self.rng = np.random.RandomState(int(seed))
        self.eps = float(eps)
        self.memory = Memory(capacity=512)
        self.last_s: Optional[np.ndarray] = None
        self.last_a: Optional[np.ndarray] = None

    def act(self, s: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(s, dtype=np.float64).copy()
        if self.rng.rand() < 0.10 or not self.memory.slow:
            # Random bounded probe, not a fixed center action; otherwise the
            # retrieval memory only ever stores the center.
            a = CENTER + self.eps * self.rng.uniform(-0.6, 0.6, size=3)
        else:
            hits = self.memory.retrieve(self.last_s, k=5)
            weights = np.array([max(0.0, 1.0 + tr.reward) for tr in hits])
            if weights.sum() <= 0:
                weights = np.ones_like(weights)
            actions = np.array([tr.action for tr in hits])
            a = (weights[:, None] * actions).sum(0) / weights.sum()
        self.last_a = a.copy()
        return _clip({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition) -> None:
        self.memory.add(tr)

    def on_task_boundary(self) -> None:
        self.memory.clear_fast()


class R07DelayedCredit:
    """R07: delayed credit assignment over a short window of transitions."""
    name = "R07"

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.35, delay: int = 8,
                 gamma: float = 0.9, **kw):
        self.actor = _Actor(seed, lr, eps)
        self.delay = int(delay)
        self.gamma = float(gamma)
        self.queue: deque = deque(maxlen=int(delay) + 1)
        self.memory = Memory()

    def act(self, s: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(s, dtype=np.float64).copy()
        a = self.actor.action(self.last_s)
        self.last_a = a.copy()
        return _clip({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition) -> None:
        self.memory.add(tr)
        self.queue.append(tr)
        if len(self.queue) <= self.delay:
            return
        old = self.queue[0]
        # Discounted return over the delay window, assigned to the oldest action.
        ret = 0.0
        for k, item in enumerate(self.queue):
            ret += (self.gamma ** k) * float(item.reward)
        self.actor.reinforce(old.state, old.action, ret)

    def on_task_boundary(self) -> None:
        self.queue.clear()
        self.memory.clear_fast()


class R10OptimizerResidual:
    """R10 proxy: low-dimensional residual on the optimizer step size."""
    name = "R10"

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.35, **kw):
        self.rng = np.random.RandomState(int(seed))
        self.lr = float(lr)
        self.eps = float(eps)
        self.w = np.zeros(STATE_DIM)
        self.b = 0.0
        self.baseline = 0.0
        self.last_s: Optional[np.ndarray] = None
        self.last_a: Optional[np.ndarray] = None
        self.memory = Memory()

    def act(self, s: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(s, dtype=np.float64).copy()
        z = float(np.tanh(self.w @ self.last_s + self.b))
        lr = 1.0 + self.eps * z
        if self.rng.rand() < 0.08:
            lr += 0.15 * self.eps * self.rng.randn()
        a = np.array([CENTER[0], CENTER[1], lr])
        self.last_a = a.copy()
        return _clip({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition) -> None:
        self.memory.add(tr)
        if self.last_s is None or self.last_a is None:
            return
        self.baseline = 0.95 * self.baseline + 0.05 * float(tr.reward)
        adv = float(tr.reward) - self.baseline
        self.w += self.lr * adv * (self.last_a[2] - 1.0) * self.last_s
        self.b += self.lr * adv * (self.last_a[2] - 1.0)
        self.w = np.clip(self.w, -2.0, 2.0)

    def on_task_boundary(self) -> None:
        self.memory.clear_fast()


class R12Layerwise:
    """R12 proxy: layerwise state mask controlling only the shared LR.

    The current H6 hook exposes one LR multiplier, not per-layer multipliers;
    this arm therefore tests a layer-sensitive state subspace with a shared
    action and is explicitly not a full layerwise controller.
    """
    name = "R12"

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.35, **kw):
        self.eps = float(eps)
        self.rng = np.random.RandomState(int(seed))
        self.lr = float(lr)
        self.actor = _Actor(seed, lr, eps)
        self.mask = np.zeros(STATE_DIM)
        self.mask[[3, 4, 5, 10, 11, 12]] = 1.0
        self.memory = Memory()

    def act(self, s: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(s, dtype=np.float64) * self.mask
        a = CENTER.copy()
        a[2] = 1.0 + self.eps * float(np.tanh(self.actor.W[2] @ self.last_s + self.actor.b[2]))
        if self.rng.rand() < 0.08:
            a[2] += 0.15 * self.eps * self.rng.randn()
        self.last_a = a.copy()
        return _clip({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition) -> None:
        self.memory.add(tr)
        if getattr(self, "last_s", None) is None or self.last_a is None:
            return
        self.actor.reinforce(self.last_s, self.last_a, tr.reward)

    def on_task_boundary(self) -> None:
        self.memory.clear_fast()


class R13OptimizerMemory:
    """R13: condition on optimizer-history proxies (grad/update/param ratios)."""
    name = "R13"

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.35, **kw):
        self.eps = float(eps)
        self.rng = np.random.RandomState(int(seed))
        self.lr = float(lr)
        self.actor = _Actor(seed, lr, eps)
        self.mask = np.zeros(STATE_DIM)
        self.mask[[3, 4, 5, 12, 13, 17]] = 1.0
        self.memory = Memory()

    def act(self, s: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(s, dtype=np.float64) * self.mask
        a = CENTER.copy()
        a[2] = 1.0 + self.eps * float(np.tanh(self.actor.W[2] @ self.last_s + self.actor.b[2]))
        if self.rng.rand() < 0.08:
            a[2] += 0.15 * self.eps * self.rng.randn()
        self.last_a = a.copy()
        return _clip({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition) -> None:
        self.memory.add(tr)
        if getattr(self, "last_s", None) is None or self.last_a is None:
            return
        self.actor.reinforce(self.last_s, self.last_a, tr.reward)

    def on_task_boundary(self) -> None:
        self.memory.clear_fast()


class R15DriftPredictor:
    """R15: learn to predict prototype drift and act to reduce it."""
    name = "R15"

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.35, **kw):
        self.rng = np.random.RandomState(int(seed))
        self.lr = float(lr)
        self.eps = float(eps)
        self.wa = np.zeros(STATE_DIM)
        self.ba = 0.0
        self.wp = np.zeros(STATE_DIM)
        self.bp = 0.0
        self.baseline = 0.0
        self.last_s: Optional[np.ndarray] = None
        self.last_a: Optional[np.ndarray] = None
        self.memory = Memory()

    def act(self, s: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(s, dtype=np.float64).copy()
        z = float(np.tanh(self.wa @ self.last_s + self.ba))
        # If predicted drift is high, reduce the learning-rate residual.
        drift = max(0.0, float(self.wp @ self.last_s + self.bp))
        lr = 1.0 + self.eps * z / (1.0 + 4.0 * drift)
        if self.rng.rand() < 0.08:
            lr += 0.15 * self.eps * self.rng.randn()
        a = np.array([CENTER[0], CENTER[1], lr])
        self.last_a = a.copy()
        return _clip({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition) -> None:
        self.memory.add(tr)
        if self.last_s is None or self.last_a is None:
            return
        target = float(tr.info.get("proto_cos", 0.0))
        pred = float(self.wp @ self.last_s + self.bp)
        self.wp += self.lr * (target - pred) * self.last_s
        self.bp += self.lr * (target - pred)
        self.baseline = 0.95 * self.baseline + 0.05 * float(tr.reward)
        adv = float(tr.reward) - self.baseline
        self.wa += self.lr * adv * (self.last_a[2] - 1.0) * self.last_s
        self.ba += self.lr * adv * (self.last_a[2] - 1.0)
        self.wp = np.clip(self.wp, -2.0, 2.0)
        self.wa = np.clip(self.wa, -2.0, 2.0)

    def on_task_boundary(self) -> None:
        self.memory.clear_fast()


class R18TransferMemory:
    """R18: retrieve prior state->action->outcome relations and transfer them."""
    name = "R18"

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.35, **kw):
        self.rng = np.random.RandomState(int(seed))
        self.eps = float(eps)
        self.memory = Memory(capacity=512)
        self.last_s: Optional[np.ndarray] = None
        self.last_a: Optional[np.ndarray] = None

    def act(self, s: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(s, dtype=np.float64).copy()
        if self.rng.rand() < 0.12 or not self.memory.slow:
            a = CENTER + self.eps * self.rng.uniform(-0.6, 0.6, size=3)
        else:
            hits = self.memory.retrieve(self.last_s, k=6)
            gains = np.array([tr.reward for tr in hits])
            w = np.exp(2.0 * (gains - gains.max()))
            w = w / max(w.sum(), 1e-8)
            a = sum(wi * tr.action for wi, tr in zip(w, hits))
        self.last_a = a.copy()
        return _clip({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition) -> None:
        self.memory.add(tr)

    def on_task_boundary(self) -> None:
        self.memory.clear_fast()


class R19Eligibility:
    """R19: eligibility trace over state-action pairs with delayed reward."""
    name = "R19"

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.35,
                 lam: float = 0.9, **kw):
        self.actor = _Actor(seed, lr, eps)
        self.lam = float(lam)
        self.trace_W = np.zeros_like(self.actor.W)
        self.trace_b = np.zeros_like(self.actor.b)
        self.memory = Memory()

    def act(self, s: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(s, dtype=np.float64).copy()
        a = self.actor.action(self.last_s)
        self.last_a = a.copy()
        return _clip({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition) -> None:
        self.memory.add(tr)
        if getattr(self, "last_s", None) is None or self.last_a is None:
            return
        delta = float(tr.reward) - self.actor.baseline
        self.actor.baseline = 0.95 * self.actor.baseline + 0.05 * float(tr.reward)
        self.trace_W = self.lam * self.trace_W + np.outer(self.last_a - CENTER, self.last_s)
        self.trace_b = self.lam * self.trace_b + (self.last_a - CENTER)
        self.actor.W += self.actor.lr * delta * self.trace_W
        self.actor.b += self.actor.lr * delta * self.trace_b
        self.actor.W = np.clip(self.actor.W, -2.0, 2.0)
        self.actor.b = np.clip(self.actor.b, -2.0, 2.0)

    def on_task_boundary(self) -> None:
        self.trace_W[:] = 0.0
        self.trace_b[:] = 0.0
        self.memory.clear_fast()


EXTRA_POLICIES = {
    "R01": R01SelfImitation,
    "R03": R03Recurrent,
    "R04": R04FastSlow,
    "R05": R05Retrieval,
    "R07": R07DelayedCredit,
    "R10": R10OptimizerResidual,
    "R12": R12Layerwise,
    "R13": R13OptimizerMemory,
    "R15": R15DriftPredictor,
    "R18": R18TransferMemory,
    "R19": R19Eligibility,
}

"""FSCCL-20 policy arms.

Each class is an independent computational hypothesis.  Shared code only
provides bounded action containers and small online learners; no failing arm is
silently stacked into another arm.
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np

from .state import STATE_DIM, Memory, Transition

CENTER = np.array([0.6864, 0.25, 1.0], dtype=np.float64)
DISTILL_LEVELS = np.array([0.3390, 0.5000, 0.6864, 0.9000, 1.0339], dtype=np.float64)


def _clip_action(a: Dict[str, float]) -> Dict[str, float]:
    return {
        "distill_mult": float(np.clip(a.get("distill_mult", CENTER[0]), 0.10, 1.50)),
        "apg_blend": float(np.clip(a.get("apg_blend", CENTER[1]), 0.0, 1.0)),
        "lr_mult": float(np.clip(a.get("lr_mult", CENTER[2]), 0.50, 1.50)),
    }


def _as_vec(a: Dict[str, float]) -> np.ndarray:
    return np.array([a["distill_mult"], a["apg_blend"], a["lr_mult"]], dtype=np.float64)


class BasePolicy:
    name = "base"

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.35):
        self.rng = np.random.RandomState(int(seed))
        self.lr = float(lr)
        self.eps = float(eps)
        self.memory = Memory()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        return _clip_action({})

    def observe(self, tr: Transition) -> None:
        self.memory.add(tr)

    def on_task_boundary(self) -> None:
        self.memory.clear_fast()


class R02ResidualH6(BasePolicy):
    """R02: zero-initialized bounded residual on top of a task-agnostic H6 center."""
    name = "R02"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.W = np.zeros((3, STATE_DIM), dtype=np.float64)
        self.b = np.zeros(3, dtype=np.float64)
        self.baseline = 0.0
        self.last_state: Optional[np.ndarray] = None
        self.last_action: Optional[np.ndarray] = None

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_state = np.asarray(state, dtype=np.float64).copy()
        raw = self.W @ state + self.b
        a = CENTER + self.eps * np.tanh(raw)
        # Zero-initialized residual needs a small exploratory perturbation,
        # otherwise (a - CENTER) is exactly zero and REINFORCE cannot move W.
        if self.rng.rand() < 0.08:
            a = a + 0.15 * self.eps * self.rng.randn(3)
        self.last_action = a.copy()
        return _clip_action({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition) -> None:
        super().observe(tr)
        if self.last_state is None or self.last_action is None:
            return
        self.baseline = 0.95 * self.baseline + 0.05 * float(tr.reward)
        adv = float(tr.reward) - self.baseline
        delta = adv * (self.last_action - CENTER)
        self.W += self.lr * np.outer(delta, self.last_state)
        self.b += self.lr * delta
        self.W = np.clip(self.W, -2.0, 2.0)
        self.b = np.clip(self.b, -2.0, 2.0)


class _DiscreteQBase(BasePolicy):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.n = len(DISTILL_LEVELS)
        self.W = np.zeros((self.n, STATE_DIM), dtype=np.float64)
        self.b = np.zeros(self.n, dtype=np.float64)
        self.counts = np.ones(self.n, dtype=np.float64)
        self.last_idx: Optional[int] = None
        self.last_state: Optional[np.ndarray] = None

    def _q(self, s: np.ndarray) -> np.ndarray:
        return self.W @ s + self.b

    def _choose(self, s: np.ndarray, epsilon: float) -> int:
        if self.rng.rand() < epsilon:
            return int(self.rng.randint(self.n))
        return int(np.argmax(self._q(s)))

    def _action(self, idx: int) -> Dict[str, float]:
        return _clip_action({"distill_mult": float(DISTILL_LEVELS[idx]),
                             "apg_blend": CENTER[1], "lr_mult": 1.0})


class R06ConsequencePredictor(_DiscreteQBase):
    """R06: predict immediate consequence of each candidate update action."""
    name = "R06"

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_state = np.asarray(state, dtype=np.float64).copy()
        idx = self._choose(self.last_state, epsilon=0.10)
        self.last_idx = idx
        return self._action(idx)

    def observe(self, tr: Transition) -> None:
        super().observe(tr)
        if self.last_state is None or self.last_idx is None:
            return
        pred = float(self._q(self.last_state)[self.last_idx])
        err = float(tr.reward) - pred
        self.W[self.last_idx] += self.lr * err * self.last_state
        self.b[self.last_idx] += self.lr * err
        self.W = np.clip(self.W, -3.0, 3.0)
        self.b = np.clip(self.b, -3.0, 3.0)


class R08CounterfactualCritic(_DiscreteQBase):
    """R08: one-step action-value critic with a counterfactual max backup."""
    name = "R08"

    def __init__(self, gamma: float = 0.95, **kw):
        super().__init__(**kw)
        self.gamma = float(gamma)

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_state = np.asarray(state, dtype=np.float64).copy()
        idx = self._choose(self.last_state, epsilon=0.15)
        self.last_idx = idx
        return self._action(idx)

    def observe(self, tr: Transition) -> None:
        super().observe(tr)
        if self.last_state is None or self.last_idx is None:
            return
        q = self._q(self.last_state)
        target = float(tr.reward) + self.gamma * float(np.max(self._q(tr.next_state)))
        err = target - float(q[self.last_idx])
        self.W[self.last_idx] += self.lr * err * self.last_state
        self.b[self.last_idx] += self.lr * err
        self.W = np.clip(self.W, -3.0, 3.0)
        self.b = np.clip(self.b, -3.0, 3.0)


class R09ContextualBandit(_DiscreteQBase):
    """R09: UCB contextual bandit over bounded H6 update magnitudes."""
    name = "R09"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.total = 1.0

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_state = np.asarray(state, dtype=np.float64).copy()
        q = self._q(self.last_state)
        ucb = q + 0.35 * np.sqrt(np.log(self.total + 1.0) / self.counts)
        idx = int(np.argmax(ucb))
        self.last_idx = idx
        self.counts[idx] += 1.0
        self.total += 1.0
        return self._action(idx)

    def observe(self, tr: Transition) -> None:
        super().observe(tr)
        if self.last_state is None or self.last_idx is None:
            return
        pred = float(self._q(self.last_state)[self.last_idx])
        err = float(tr.reward) - pred
        self.W[self.last_idx] += self.lr * err * self.last_state
        self.b[self.last_idx] += self.lr * err


class _MaskedResidual(R02ResidualH6):
    """A residual actor restricted to a mechanism-specific state subspace."""
    mask: tuple = tuple(range(STATE_DIM))

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.zeros_like(state)
        s[list(self.mask)] = state[list(self.mask)]
        self.last_state = s
        raw = self.W @ s + self.b
        a = CENTER + self.eps * np.tanh(raw)
        self.last_action = a.copy()
        return _clip_action({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})


class R11GradientRelation(_MaskedResidual):
    name = "R11"
    mask = (3, 4, 12, 13, 14, 15)


class R14PrototypeRelation(_MaskedResidual):
    name = "R14"
    mask = (7, 8, 9, 15, 16, 17)


class R16GradientArbitration(_MaskedResidual):
    name = "R16"
    mask = (0, 1, 3, 4, 12, 13)

    def act(self, state: np.ndarray) -> Dict[str, float]:
        out = super().act(state)
        # Arbitration changes distillation budget, not the APG geometry.
        out["apg_blend"] = CENTER[1]
        return _clip_action(out)


class R17SubspaceControl(_MaskedResidual):
    name = "R17"
    mask = (10, 11, 3, 4, 12, 13)

    def act(self, state: np.ndarray) -> Dict[str, float]:
        out = super().act(state)
        # Subspace arm controls only the APG blend; distillation stays centered.
        out["distill_mult"] = CENTER[0]
        return _clip_action(out)


class R20Unified(BasePolicy):
    """R20: full candidate, but built from independently testable sub-policies.

    This arm is intentionally not enabled until R02/R06/R08 have evidence.
    """
    name = "R20"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.actor = R02ResidualH6(seed=kw.get("seed", 0), lr=kw.get("lr", 0.02),
                                   eps=kw.get("eps", 0.35))
        self.critic = R08CounterfactualCritic(seed=kw.get("seed", 0) + 17,
                                              lr=kw.get("lr", 0.02),
                                              eps=kw.get("eps", 0.35))

    def act(self, state: np.ndarray) -> Dict[str, float]:
        a = self.actor.act(state)
        b = self.critic.act(state)
        return _clip_action({
            "distill_mult": 0.5 * (a["distill_mult"] + b["distill_mult"]),
            "apg_blend": a["apg_blend"],
            "lr_mult": a["lr_mult"],
        })

    def observe(self, tr: Transition) -> None:
        super().observe(tr)
        self.actor.observe(tr)
        self.critic.observe(tr)


class R00Fixed(BasePolicy):
    """Causal control: same bounded action path as a dynamic arm, but fixed.

    This is not one of the 20 hypotheses.  It is the `fixed-action` control
    required to separate a mechanism effect from merely enabling the early
    bounded control path.
    """
    name = "R00"

    def act(self, state: np.ndarray) -> Dict[str, float]:
        return _clip_action({"distill_mult": CENTER[0],
                             "apg_blend": CENTER[1], "lr_mult": CENTER[2]})


POLICIES = {
    "R00": R00Fixed,
    "R02": R02ResidualH6,
    "R06": R06ConsequencePredictor,
    "R08": R08CounterfactualCritic,
    "R09": R09ContextualBandit,
    "R11": R11GradientRelation,
    "R14": R14PrototypeRelation,
    "R16": R16GradientArbitration,
    "R17": R17SubspaceControl,
    "R20": R20Unified,
}


def build_policy(arm: str, seed: int = 0, lr: float = 0.02, eps: float = 0.35) -> BasePolicy:
    key = str(arm).upper()
    if key not in POLICIES:
        try:
            from .policies_extra import EXTRA_POLICIES
            POLICIES.update(EXTRA_POLICIES)
        except Exception:
            pass
    if key not in POLICIES:
        raise KeyError(
            f"FSCCL arm {arm!r} is registered as a hypothesis but not implemented "
            f"yet; implemented: {sorted(POLICIES)}"
        )
    return POLICIES[key](seed=seed, lr=lr, eps=eps)

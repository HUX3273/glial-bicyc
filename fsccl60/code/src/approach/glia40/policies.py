"""FSCCL-40 policies R21-R40 plus fixed and state-shuffled controls.

Every mechanism is a separate class.  Shared utilities only implement bounded
actions, online linear prediction, dose-neutral candidate scoring and small
memory retrieval; no failing arm is silently stacked into another arm.
"""
from __future__ import annotations

import math
import os
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from .state import CENTER, STATE_DIM, Memory40, Transition40

DISTILL_LEVELS = np.array([0.3390, 0.5000, 0.6864, 0.9000, 1.0339], dtype=np.float64)
LR_LEVELS = np.array([0.75, 0.875, 1.0, 1.125, 1.25], dtype=np.float64)
BLEND_LEVELS = np.array([0.0, 0.125, 0.25, 0.375, 0.50], dtype=np.float64)


def _finite(x, default: float = 0.0) -> float:
    try:
        v = float(x)
        return v if math.isfinite(v) else float(default)
    except Exception:
        return float(default)


def _bounded(a: Dict[str, float]) -> Dict[str, float]:
    out = {
        "distill_mult": float(np.clip(_finite(a.get("distill_mult", CENTER[0])), 0.10, 1.50)),
        "apg_blend": float(np.clip(_finite(a.get("apg_blend", CENTER[1])), 0.0, 1.0)),
        "lr_mult": float(np.clip(_finite(a.get("lr_mult", CENTER[2])), 0.50, 1.50)),
    }
    scales = a.get("layer_scales")
    if scales is not None:
        try:
            s = np.asarray(scales, dtype=np.float64).reshape(-1)
            if s.size == 4 and np.all(np.isfinite(s)):
                s = np.clip(s, 0.50, 1.50)
                s = s / max(float(s.mean()), 1e-8)
                out["layer_scales"] = [float(x) for x in s]
        except Exception:
            pass
    return out


def _vec(a: Dict[str, float]) -> np.ndarray:
    return np.array([a["distill_mult"], a["apg_blend"], a["lr_mult"]], dtype=np.float64)


def _center_vec() -> np.ndarray:
    return CENTER.copy()


class RLS:
    """Recursive least squares with a forgetting factor (small, stable)."""

    def __init__(self, n_in: int, n_out: int = 1, lam: float = 0.995, alpha: float = 1.0):
        self.n_in = int(n_in)
        self.n_out = int(n_out)
        self.lam = float(lam)
        self.A = np.eye(self.n_in + 1, dtype=np.float64) / max(float(alpha), 1e-6)
        self.theta = np.zeros((self.n_in + 1, self.n_out), dtype=np.float64)
        self.count = 0

    def _x(self, x: np.ndarray) -> np.ndarray:
        return np.concatenate([np.asarray(x, dtype=np.float64).reshape(-1), [1.0]])

    def predict(self, x: np.ndarray) -> np.ndarray:
        return (self._x(x) @ self.theta).reshape(-1)

    def update(self, x: np.ndarray, y: np.ndarray) -> None:
        xx = self._x(x)
        yv = np.asarray(y, dtype=np.float64).reshape(self.n_out)
        denom = self.lam + float(xx @ self.A @ xx)
        K = (self.A @ xx) / max(denom, 1e-12)
        err = yv - xx @ self.theta
        self.theta += np.outer(K, err)
        self.A = (self.A - np.outer(K, xx) @ self.A) / self.lam
        self.A = 0.5 * (self.A + self.A.T)
        # Bound the inverse covariance to keep a single bad batch from
        # permanently saturating the local model.
        tr = float(np.trace(self.A))
        if not math.isfinite(tr) or tr > 1e6:
            self.A = np.eye(self.n_in + 1, dtype=np.float64)
            self.theta *= 0.5
        self.count += 1


class BasePolicy40:
    name = "base"
    needs_grad = False
    weighted_distill = False
    layer_action = False

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.35):
        self.rng = np.random.RandomState(int(seed))
        self.lr = float(lr)
        self.eps = float(eps)
        self.memory = Memory40()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        return _bounded({"distill_mult": CENTER[0], "apg_blend": CENTER[1], "lr_mult": CENTER[2]})

    def observe(self, tr: Transition40) -> None:
        self.memory.add(tr)

    def on_task_boundary(self) -> None:
        self.memory.clear_fast()


class R00Fixed(BasePolicy40):
    name = "R00"
    def act(self, state: np.ndarray) -> Dict[str, float]:
        return _bounded({"distill_mult": CENTER[0], "apg_blend": CENTER[1], "lr_mult": CENTER[2]})


class R00Shuffled(BasePolicy40):
    """State-independent action bank with the same bounded control coordinates.

    The bank is generated once per seed and replayed in a fixed random order.
    It is a negative control for state-action correspondence, not a second
    dynamic mechanism.  The dose balancer applies the same long-run budget as
    R00Fixed.
    """
    name = "R00S"

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.12, **kw):
        super().__init__(seed=seed, lr=lr, eps=eps)
        bank_path = os.environ.get("GLIA_FSCCL40_SHUFFLE_BANK", "").strip()
        bank = None
        if bank_path and os.path.exists(bank_path):
            try:
                arr = np.load(bank_path)
                bank = np.asarray(arr, dtype=np.float64).reshape(-1, 3)
            except Exception:
                bank = None
        if bank is None or bank.shape[0] < 8:
            n = 512
            bank = CENTER[None, :] + float(eps) * self.rng.randn(n, 3)
            bank[:, 0] = np.clip(bank[:, 0], 0.10, 1.50)
            bank[:, 1] = np.clip(bank[:, 1], 0.0, 1.0)
            bank[:, 2] = np.clip(bank[:, 2], 0.50, 1.50)
            bank = bank - bank.mean(0, keepdims=True) + CENTER[None, :]
        self.bank = np.asarray(bank, dtype=np.float64)
        self.order = self.rng.permutation(self.bank.shape[0])
        self.pos = 0
        self.last_action = CENTER.copy()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        idx = int(self.order[self.pos % self.order.shape[0]])
        self.pos += 1
        a = self.bank[idx]
        self.last_action = a.copy()
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})


class _LinearActor:
    def __init__(self, seed: int, lr: float, eps: float, dim: int = STATE_DIM,
                 mask: Optional[Sequence[int]] = None):
        self.rng = np.random.RandomState(int(seed))
        self.lr = float(lr)
        self.eps = float(eps)
        self.dim = int(dim)
        self.mask = np.ones(self.dim, dtype=np.float64)
        if mask is not None:
            self.mask[:] = 0.0
            self.mask[list(mask)] = 1.0
        self.W = np.zeros((3, self.dim), dtype=np.float64)
        self.b = np.zeros(3, dtype=np.float64)
        self.baseline = 0.0

    def action(self, state: np.ndarray) -> np.ndarray:
        s = np.asarray(state, dtype=np.float64).reshape(-1)[:self.dim] * self.mask
        raw = self.W @ s + self.b
        a = CENTER + self.eps * np.tanh(raw)
        if self.rng.rand() < 0.08:
            a = a + 0.15 * self.eps * self.rng.randn(3)
        return a

    def reinforce(self, state: np.ndarray, action: np.ndarray, reward: float,
                  lr_scale: float = 1.0) -> None:
        s = np.asarray(state, dtype=np.float64).reshape(-1)[:self.dim] * self.mask
        self.baseline = 0.95 * self.baseline + 0.05 * float(reward)
        adv = float(reward) - self.baseline
        delta = adv * (np.asarray(action) - CENTER)
        self.W += self.lr * float(lr_scale) * np.outer(delta, s)
        self.b += self.lr * float(lr_scale) * delta
        self.W = np.clip(self.W, -2.0, 2.0)
        self.b = np.clip(self.b, -2.0, 2.0)


class R21MultiTimescale(BasePolicy40):
    """R21: act on short/long state-trajectory differences, not level alone."""
    name = "R21"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.actor = _LinearActor(self.rng.randint(1 << 30), self.lr, self.eps,
                                  mask=(3, 4, 6, 7, 12, 13, 14, 15, 16))
        self.last_s = None
        self.last_a = None

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(state, dtype=np.float64).copy()
        trend = np.zeros(STATE_DIM)
        trend[12:16] = self.last_s[12:16]
        trend[16] = self.last_s[16]
        self.last_a = self.actor.action(trend)
        return _bounded({"distill_mult": self.last_a[0], "apg_blend": self.last_a[1],
                         "lr_mult": self.last_a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_s is not None and self.last_a is not None:
            self.actor.reinforce(self.last_s, self.last_a, tr.reward)


class R22ChangePoint(BasePolicy40):
    """R22: online CUSUM change-point detector; no epoch/task index."""
    name = "R22"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.actor = _LinearActor(self.rng.randint(1 << 30), self.lr, self.eps)
        self.cusum_pos = 0.0
        self.cusum_neg = 0.0
        self.threshold = 0.55
        self.change = 0.0
        self.last_s = None
        self.last_a = None

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(state, dtype=np.float64).copy()
        # CUSUM on loss improvement and gradient conflict, both scale-free.
        signal = 0.6 * float(self.last_s[12]) - 0.4 * float(self.last_s[17])
        self.cusum_pos = max(0.0, self.cusum_pos + signal - 0.05)
        self.cusum_neg = max(0.0, self.cusum_neg - signal - 0.05)
        self.change = 1.0 if max(self.cusum_pos, self.cusum_neg) > self.threshold else 0.0
        if self.change:
            self.cusum_pos = self.cusum_neg = 0.0
        a = self.actor.action(self.last_s)
        if self.change:
            # Re-estimate rather than continue a stale local policy.
            a = CENTER + 1.5 * (a - CENTER)
        self.last_a = a.copy()
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_s is not None and self.last_a is not None:
            self.actor.reinforce(self.last_s, self.last_a, tr.reward,
                                 lr_scale=1.5 if self.change else 1.0)


class R23LatentRegime(BasePolicy40):
    """R23: online latent computational regimes with soft posterior actions."""
    name = "R23"

    def __init__(self, n_regimes: int = 4, **kw):
        super().__init__(**kw)
        self.k = int(n_regimes)
        self.centroids = self.rng.randn(self.k, STATE_DIM) * 0.1
        self.actors = [_LinearActor(self.rng.randint(1 << 30), self.lr, self.eps)
                       for _ in range(self.k)]
        self.counts = np.ones(self.k)
        self.last_s = None
        self.last_a = None
        self.last_post = np.ones(self.k) / self.k

    def _posterior(self, s: np.ndarray) -> np.ndarray:
        d = np.sum((self.centroids - s[None, :]) ** 2, axis=1)
        z = -d / 0.25
        z -= z.max()
        p = np.exp(z)
        return p / max(p.sum(), 1e-8)

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(state, dtype=np.float64).copy()
        self.last_post = self._posterior(self.last_s)
        acts = np.stack([a.action(self.last_s) for a in self.actors], axis=0)
        a = (self.last_post[:, None] * acts).sum(0)
        self.last_a = a.copy()
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_s is None or self.last_a is None:
            return
        j = int(np.argmax(self.last_post))
        self.centroids[j] += 0.02 * (self.last_s - self.centroids[j])
        self.counts[j] += 1.0
        for i, actor in enumerate(self.actors):
            actor.reinforce(self.last_s, self.last_a, tr.reward,
                            lr_scale=float(self.last_post[i]))

    def on_task_boundary(self) -> None:
        super().on_task_boundary()
        # Regime prototypes are functional state, not task position; retain.


class R24UncertaintySafe(BasePolicy40):
    """R24: ensemble disagreement gates adaptation; unknown states fall back."""
    name = "R24"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.actors = [
            _LinearActor(self.rng.randint(1 << 30), self.lr, self.eps,
                         mask=(0, 3, 4, 8, 9, 12, 13, 16)),
            _LinearActor(self.rng.randint(1 << 30), self.lr * 1.3, self.eps,
                         mask=(3, 4, 6, 7, 17, 18, 19, 20)),
            _LinearActor(self.rng.randint(1 << 30), self.lr * 0.7, self.eps,
                         mask=(8, 9, 21, 22, 23, 24, 25, 26, 27)),
        ]
        self.last_s = None
        self.last_acts = None
        self.last_a = None
        self.uncertainty = 0.0

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(state, dtype=np.float64).copy()
        acts = np.stack([a.action(self.last_s) for a in self.actors], axis=0)
        self.last_acts = acts
        mean = acts.mean(0)
        self.uncertainty = float(np.linalg.norm(acts - mean[None, :], axis=1).mean())
        if self.uncertainty > 0.12:
            mean = CENTER.copy()
        self.last_a = mean.copy()
        return _bounded({"distill_mult": mean[0], "apg_blend": mean[1], "lr_mult": mean[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_s is None or self.last_a is None:
            return
        for actor in self.actors:
            actor.reinforce(self.last_s, self.last_a, tr.reward)


class R25ConsequenceMetric(BasePolicy40):
    """R25: state similarity is learned from action consequences, not raw distance."""
    name = "R25"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.metric = np.ones(STATE_DIM, dtype=np.float64)
        self.last_s = None
        self.last_a = None
        self.rng_action = True
        self.memory = Memory40(capacity=512)
        self.last_hits: List[Transition40] = []

    def _dist(self, a: np.ndarray, b: np.ndarray) -> float:
        d = (np.asarray(a) - np.asarray(b)) ** 2 * self.metric
        return float(np.sqrt(np.sum(d) + 1e-8))

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(state, dtype=np.float64).copy()
        if not self.memory.slow or self.rng.rand() < 0.10:
            a = CENTER + self.eps * self.rng.uniform(-0.6, 0.6, size=3)
            self.last_hits = []
        else:
            ranked = sorted(self.memory.slow, key=lambda tr: self._dist(self.last_s, tr.state))[:5]
            self.last_hits = ranked
            w = np.array([max(0.0, 1.0 + float(tr.reward)) for tr in ranked])
            if w.sum() <= 0:
                w = np.ones_like(w)
            acts = np.stack([tr.action for tr in ranked], axis=0)
            a = (w[:, None] * acts).sum(0) / w.sum()
        self.last_a = a.copy()
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_s is None or self.last_hits:
            # Consequence-aware metric: if two states led to different outcomes,
            # increase the metric along their difference; if similar, relax it.
            for old in self.last_hits[-3:]:
                diff = self.last_s - old.state
                gain = float(tr.reward - old.reward)
                self.metric += 0.01 * gain * (diff ** 2)
            self.metric = np.clip(self.metric, 0.05, 20.0)


class R26ActionEffect(BasePolicy40):
    """R26: recursive least-squares local action-effect model over three outcomes."""
    name = "R26"
    needs_grad = False

    def __init__(self, **kw):
        super().__init__(**kw)
        self.model = RLS(STATE_DIM + 3, n_out=3, lam=0.995)
        self.last_s = None
        self.last_a = None
        self.last_x = None

    def _candidates(self) -> List[np.ndarray]:
        out = [CENTER.copy()]
        for d in (0.10, 0.20, 0.30):
            for i in range(3):
                for sign in (-1.0, 1.0):
                    a = CENTER.copy()
                    if i == 0:
                        a[0] += sign * d
                    elif i == 1:
                        a[1] += sign * d * 0.8
                    else:
                        a[2] += sign * d * 0.8
                    out.append(a)
        return out

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(state, dtype=np.float64).copy()
        cands = self._candidates()
        if self.rng.rand() < 0.12:
            best = cands[self.rng.randint(len(cands))]
            self.last_a = best.copy()
            return _bounded({"distill_mult": best[0], "apg_blend": best[1],
                             "lr_mult": best[2]})
        best = None
        best_score = -1e9
        for a in cands:
            x = np.concatenate([self.last_s, a - CENTER])
            pred = self.model.predict(x)
            # predicted acquisition + retention - regularisation risk
            score = float(pred[0] + 0.8 * pred[1] - 0.25 * abs(pred[2]))
            if score > best_score:
                best_score, best = score, a
        self.last_a = best.copy()
        return _bounded({"distill_mult": best[0], "apg_blend": best[1], "lr_mult": best[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_s is None or self.last_a is None:
            return
        x = np.concatenate([self.last_s, self.last_a - CENTER])
        y = np.array([tr.outcome[0], tr.outcome[1], tr.outcome[3]], dtype=np.float64)
        self.model.update(x, y)


class R27SymmetricProbe(BasePolicy40):
    """R27: dose-matched symmetric ± micro-probes estimate local causal effects."""
    name = "R27"

    def __init__(self, probe: float = 0.10, **kw):
        super().__init__(**kw)
        self.probe = float(probe)
        self.effect = np.zeros(3, dtype=np.float64)
        self.cycle = 0
        self.pending: Optional[Tuple[int, int, float]] = None
        self.last_s = None
        self.last_a = None

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(state, dtype=np.float64).copy()
        # Each dimension is probed as an adjacent +,- pair.  The pair mean is
        # centred and the pair difference estimates the local causal effect.
        dim = (self.cycle // 2) % 3
        sign = 1.0 if self.cycle % 2 == 0 else -1.0
        a = CENTER + 0.12 * np.tanh(self.effect)
        a[dim] += sign * self.probe * (0.5 if dim == 1 else 1.0)
        self.last_cycle = (dim, int(sign))
        self.cycle += 1
        self.last_a = a.copy()
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_a is None or not hasattr(self, "last_cycle"):
            return
        dim, sign = self.last_cycle
        val = float(tr.outcome[4])
        if self.pending is None:
            self.pending = (dim, sign, val)
            return
        p_dim, p_sign, p_val = self.pending
        if p_dim == dim and p_sign != sign:
            # +probe outcome minus -probe outcome, in the direction of +.
            diff = (val - p_val) if sign > 0 else (p_val - val)
            self.effect[dim] = 0.9 * self.effect[dim] + 0.1 * 0.5 * diff
            self.pending = None
        else:
            self.pending = (dim, sign, val)


class R28Eligibility(BasePolicy40):
    """R28: multi-step eligibility trace for delayed credit."""
    name = "R28"

    def __init__(self, lam: float = 0.9, **kw):
        super().__init__(**kw)
        self.actor = _LinearActor(self.rng.randint(1 << 30), self.lr, self.eps)
        self.lam = float(lam)
        self.trace_W = np.zeros_like(self.actor.W)
        self.trace_b = np.zeros_like(self.actor.b)
        self.last_s = None
        self.last_a = None

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(state, dtype=np.float64).copy()
        self.last_a = self.actor.action(self.last_s)
        return _bounded({"distill_mult": self.last_a[0], "apg_blend": self.last_a[1],
                         "lr_mult": self.last_a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_s is None or self.last_a is None:
            return
        delta = float(tr.reward) - self.actor.baseline
        self.actor.baseline = 0.95 * self.actor.baseline + 0.05 * float(tr.reward)
        self.trace_W = self.lam * self.trace_W + np.outer(self.last_a - CENTER, self.last_s)
        self.trace_b = self.lam * self.trace_b + (self.last_a - CENTER)
        self.actor.W += self.lr * delta * self.trace_W
        self.actor.b += self.lr * delta * self.trace_b
        self.actor.W = np.clip(self.actor.W, -2.0, 2.0)
        self.actor.b = np.clip(self.actor.b, -2.0, 2.0)


class R29DistributionalCritic(BasePolicy40):
    """R29: mean/variance action-effect critic; risk-sensitive bounded choice."""
    name = "R29"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.mean = RLS(STATE_DIM + 3, n_out=1, lam=0.99)
        self.var = np.ones(3) * 0.05
        self.last_s = None
        self.last_a = None
        self.last_pred = 0.0

    def _candidates(self) -> List[np.ndarray]:
        out = [CENTER.copy()]
        for i in range(3):
            for d in (-0.25, -0.12, 0.12, 0.25):
                a = CENTER.copy()
                a[i] += d * (0.8 if i else 1.0)
                out.append(a)
        return out

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(state, dtype=np.float64).copy()
        cands = self._candidates()
        if self.rng.rand() < 0.12:
            best = cands[self.rng.randint(len(cands))]
            self.last_a = best.copy()
            return _bounded({"distill_mult": best[0], "apg_blend": best[1],
                             "lr_mult": best[2]})
        best, best_score = None, -1e9
        for a in cands:
            x = np.concatenate([self.last_s, a - CENTER])
            m = float(self.mean.predict(x)[0])
            risk = float(np.mean(self.var * (a - CENTER) ** 2))
            score = m - 0.8 * math.sqrt(max(risk, 1e-8))
            if score > best_score:
                best_score, best = score, a
        self.last_a = best.copy()
        self.last_pred = best_score
        return _bounded({"distill_mult": best[0], "apg_blend": best[1], "lr_mult": best[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_s is None or self.last_a is None:
            return
        x = np.concatenate([self.last_s, self.last_a - CENTER])
        err = float(tr.reward) - self.last_pred
        self.mean.update(x, np.array([float(tr.reward)]))
        dev = (self.last_a - CENTER) ** 2
        self.var = 0.98 * self.var + 0.02 * (err ** 2) * (dev / max(float(dev.sum()), 1e-8))
        self.var = np.clip(self.var, 1e-4, 1.0)


class R30TwoObjective(BasePolicy40):
    """R30: separate acquisition/retention critics with Pareto action choice."""
    name = "R30"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.acq = RLS(STATE_DIM + 3, n_out=1, lam=0.995)
        self.ret = RLS(STATE_DIM + 3, n_out=1, lam=0.995)
        self.last_s = None
        self.last_a = None
        self.last_pred = np.zeros(2)

    def _candidates(self) -> List[np.ndarray]:
        out = [CENTER.copy()]
        for i in range(3):
            for d in (-0.30, -0.15, 0.15, 0.30):
                a = CENTER.copy()
                a[i] += d * (0.8 if i else 1.0)
                out.append(a)
        return out

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(state, dtype=np.float64).copy()
        cands = self._candidates()
        if self.rng.rand() < 0.12:
            best = cands[self.rng.randint(len(cands))]
            self.last_a = best.copy()
            return _bounded({"distill_mult": best[0], "apg_blend": best[1],
                             "lr_mult": best[2]})
        preds = []
        for a in cands:
            x = np.concatenate([self.last_s, a - CENTER])
            preds.append((float(self.acq.predict(x)[0]), float(self.ret.predict(x)[0]), a))
        # Pareto filter, then maximise the worst normalised objective.
        front = []
        for i, (ai, ri, a) in enumerate(preds):
            dominated = any((aj >= ai and rj >= ri and (aj > ai or rj > ri))
                            for j, (aj, rj, _) in enumerate(preds) if j != i)
            if not dominated:
                front.append((ai, ri, a))
        if not front:
            front = preds
        amin = min(x[0] for x in front)
        amax = max(x[0] for x in front)
        rmin = min(x[1] for x in front)
        rmax = max(x[1] for x in front)
        best, best_score = front[0][2], -1e9
        for ai, ri, a in front:
            na = (ai - amin) / max(amax - amin, 1e-8)
            nr = (ri - rmin) / max(rmax - rmin, 1e-8)
            score = min(na, nr)
            if score > best_score:
                best_score, best = score, a
                self.last_pred = np.array([ai, ri])
        self.last_a = best.copy()
        return _bounded({"distill_mult": best[0], "apg_blend": best[1], "lr_mult": best[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_s is None or self.last_a is None:
            return
        x = np.concatenate([self.last_s, self.last_a - CENTER])
        self.acq.update(x, np.array([tr.outcome[0]]))
        self.ret.update(x, np.array([tr.outcome[1]]))


class R31GradientConflict(BasePolicy40):
    """R31: APG blend conditioned on real g_new/g_old geometry."""
    name = "R31"
    needs_grad = True

    def __init__(self, **kw):
        super().__init__(**kw)
        self.actor = _LinearActor(self.rng.randint(1 << 30), self.lr, self.eps,
                                  mask=(3, 4, 12, 13, 16, 17, 18, 19, 20))
        self.last_s = None
        self.last_a = None

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(state, dtype=np.float64).copy()
        raw = self.actor.action(self.last_s)
        a = CENTER.copy()
        a[1] = float(np.clip(0.25 + (raw[1] - 0.25), 0.0, 0.50))
        self.last_a = a.copy()
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_s is not None and self.last_a is not None:
            self.actor.reinforce(self.last_s, self.last_a, tr.reward)


class R32UpdateEfficiency(BasePolicy40):
    """R32: distinguish large-but-ineffective gradients from effective updates."""
    name = "R32"
    needs_grad = True

    def __init__(self, **kw):
        super().__init__(**kw)
        self.actor = _LinearActor(self.rng.randint(1 << 30), self.lr, self.eps,
                                  mask=(3, 4, 5, 12, 13, 16))
        self.last_s = None
        self.last_a = None

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(state, dtype=np.float64).copy()
        raw = self.actor.action(self.last_s)
        a = raw.copy()
        # Ineffective update: lower LR; high efficiency but low loss progress:
        # increase distillation slightly.
        eff = float(self.last_s[16])
        if eff < 0.15:
            a[2] = min(a[2], 1.0)
        if eff > 0.65 and float(self.last_s[12]) < 0.02:
            a[0] = max(a[0], 0.6864)
        self.last_a = a.copy()
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_s is not None and self.last_a is not None:
            self.actor.reinforce(self.last_s, self.last_a, tr.reward)


class R33LayerwiseConflict(BasePolicy40):
    """R33: real per-layer gradient-conflict state and per-layer LR allocation."""
    name = "R33"
    needs_grad = True
    layer_action = True

    def __init__(self, **kw):
        super().__init__(**kw)
        self.W = np.zeros((4, STATE_DIM), dtype=np.float64)
        self.b = np.zeros(4, dtype=np.float64)
        self.last_s = None
        self.last_scales = np.ones(4)
        self.last_a = None

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(state, dtype=np.float64).copy()
        s = self.last_s
        # Four layer scores from the real layer-conflict block and the global
        # conflict/update-efficiency state.
        feats = np.array([
            s[25] + 0.3 * s[17],
            s[26] + 0.3 * s[18],
            s[27] + 0.2 * s[16],
            0.5 * (s[25] + s[27]) - 0.2 * s[17],
        ], dtype=np.float64)
        raw = np.tanh(self.W @ s + self.b) + feats
        scales = np.exp(np.clip(raw, -0.7, 0.7))
        scales = scales / max(float(scales.mean()), 1e-8)
        scales = np.clip(scales, 0.50, 1.50)
        scales = scales / max(float(scales.mean()), 1e-8)
        self.last_scales = scales.copy()
        a = CENTER.copy()
        a[1] = float(np.clip(0.25 + 0.15 * math.tanh(float(self.last_s[17])), 0.0, 0.50))
        self.last_a = np.concatenate([a, scales])
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2],
                         "layer_scales": scales.tolist()})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_s is None or self.last_a is None:
            return
        # Reinforce the global blend and the mean layer allocation, not each
        # layer independently (the four layers are one action).
        a3 = self.last_a[:3]
        self.b += self.lr * float(tr.reward) * 0.05
        self.W += self.lr * 0.05 * np.outer(np.ones(4), self.last_s) * float(tr.reward)
        self.W = np.clip(self.W, -1.0, 1.0)
        self.b = np.clip(self.b, -1.0, 1.0)


class R34OptimizerHysteresis(BasePolicy40):
    """R34: keep the previous action until a sustained structural change."""
    name = "R34"
    needs_grad = True

    def __init__(self, **kw):
        super().__init__(**kw)
        self.actor = _LinearActor(self.rng.randint(1 << 30), self.lr, self.eps)
        self.last_s = None
        self.last_a = None
        self.last_anchor = CENTER.copy()
        self.hyst = 0.08

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(state, dtype=np.float64).copy()
        desired = self.actor.action(self.last_s)
        change = float(np.linalg.norm(self.last_s[12:16]))
        if self.last_a is not None and change < self.hyst:
            a = 0.85 * self.last_anchor + 0.15 * desired
        else:
            a = desired
            self.last_anchor = desired.copy()
        self.last_a = a.copy()
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_s is not None and self.last_a is not None:
            self.actor.reinforce(self.last_s, self.last_a, tr.reward)


class R35WeightedDistill(BasePolicy40):
    """R35: sample-level distillation weights, mean weight fixed to one."""
    name = "R35"
    weighted_distill = True

    def __init__(self, **kw):
        super().__init__(**kw)
        self.actor = _LinearActor(self.rng.randint(1 << 30), self.lr, self.eps,
                                  mask=(8, 9, 10, 11, 12, 13, 21, 22, 23, 24))
        self.last_s = None
        self.last_a = None

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(state, dtype=np.float64).copy()
        raw = self.actor.action(self.last_s)
        a = CENTER.copy()
        # Distillation is the only sample-weighted channel; APG/LR stay at
        # the fixed center so the total budget is comparable.
        a[0] = raw[0]
        self.last_a = a.copy()
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_s is not None and self.last_a is not None:
            self.actor.reinforce(self.last_s, self.last_a, tr.reward)


class R36PrototypeRelation(BasePolicy40):
    """R36: relation structure between current batch and old prototypes."""
    name = "R36"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.actor = _LinearActor(self.rng.randint(1 << 30), self.lr, self.eps,
                                  mask=(8, 9, 10, 11, 21, 22, 23, 24))
        self.last_s = None
        self.last_a = None

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(state, dtype=np.float64).copy()
        raw = self.actor.action(self.last_s)
        a = CENTER.copy()
        a[0] = raw[0]
        # If the batch is close to an old prototype, raise distillation.
        if float(self.last_s[23]) > 0.65 or float(self.last_s[24]) < 0.35:
            a[0] = max(a[0], 0.6864 + 0.15)
        self.last_a = a.copy()
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_s is not None and self.last_a is not None:
            self.actor.reinforce(self.last_s, self.last_a, tr.reward)


class R37MarginSentinel(BasePolicy40):
    """R37: old-prototype margin sentinel, proportional-integral control."""
    name = "R37"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.integral = 0.0
        self.last_margin = 0.0
        self.last_a = None

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64)
        margin = float(s[21])
        delta = float(s[22])
        self.integral = 0.9 * self.integral + (margin - 1.0)
        # Margin drop -> more distillation, lower LR; margin recovery -> relax.
        d = 0.6864 + 0.18 * max(0.0, 1.0 - margin) + 0.08 * max(0.0, -delta) + 0.01 * self.integral
        lr = 1.0 - 0.10 * max(0.0, 1.0 - margin)
        a = np.array([np.clip(d, 0.10, 1.50), 0.25, np.clip(lr, 0.50, 1.50)])
        self.last_a = a.copy()
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)


class R38TransportedSignature(BasePolicy40):
    """R38: use transported prototype signatures instead of stale coordinates."""
    name = "R38"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.last_a = None
        self.offset = 0.0

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64)
        margin = float(s[21])
        delta = float(s[22])
        # The controller supplies a transported signature margin through the
        # same state channel; the action uses its change rather than absolute
        # feature coordinates.
        d = 0.6864 + 0.16 * max(0.0, 1.0 - margin) + 0.10 * max(0.0, -delta)
        lr = 1.0 - 0.08 * max(0.0, 1.0 - margin)
        a = np.array([np.clip(d, 0.10, 1.50), 0.25, np.clip(lr, 0.50, 1.50)])
        self.last_a = a.copy()
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)


class R39ConditionalRelation(BasePolicy40):
    """R39: store only repeated/stable state-action-outcome relations."""
    name = "R39"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.last_s = None
        self.last_a = None
        self.run_mean = 0.0
        self.run_var = 1.0
        self.n = 0

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(state, dtype=np.float64).copy()
        hits = self.memory.stable_retrieve(self.last_s, k=5)
        if not hits:
            a = CENTER + self.eps * self.rng.uniform(-0.4, 0.4, size=3)
        else:
            # Match both state and candidate action: prefer actions whose
            # outcome was high and whose state is close.
            scores = []
            for tr in hits:
                dist = float(np.linalg.norm(self.last_s - tr.state))
                scores.append(float(tr.reward) - 0.15 * dist)
            scores = np.array(scores)
            w = np.exp(2.0 * (scores - scores.max()))
            w = w / max(w.sum(), 1e-8)
            acts = np.stack([tr.action for tr in hits], axis=0)
            a = (w[:, None] * acts).sum(0)
        self.last_a = a.copy()
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        self.n += 1
        self.run_mean = 0.98 * self.run_mean + 0.02 * float(tr.reward)
        self.run_var = 0.98 * self.run_var + 0.02 * (float(tr.reward) - self.run_mean) ** 2
        stable = bool(self.n > 8 and self.run_var < 0.08)
        tr.info["stable"] = stable
        self.memory.add(tr)


class R40PredictiveArbitration(BasePolicy40):
    """R40: integrated candidate; every component can be ablated independently."""
    name = "R40"
    needs_grad = True
    weighted_distill = True

    def __init__(self, **kw):
        super().__init__(**kw)
        self.regime = R23LatentRegime(seed=self.rng.randint(1 << 30), lr=self.lr, eps=self.eps)
        self.effect = R26ActionEffect(seed=self.rng.randint(1 << 30), lr=self.lr, eps=self.eps)
        self.relation = R39ConditionalRelation(seed=self.rng.randint(1 << 30), lr=self.lr, eps=self.eps)
        self.last_s = None
        self.last_a = None
        self.ablate = set(x.strip() for x in os.environ.get("GLIA_FSCCL40_ABLATE", "").split(",") if x.strip())

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_s = np.asarray(state, dtype=np.float64).copy()
        parts = []
        weights = []
        if "regime" not in self.ablate:
            parts.append(_vec(self.regime.act(self.last_s))); weights.append(0.30)
        if "effect" not in self.ablate:
            parts.append(_vec(self.effect.act(self.last_s))); weights.append(0.35)
        if "memory" not in self.ablate:
            parts.append(_vec(self.relation.act(self.last_s))); weights.append(0.20)
        if "sentinel" not in self.ablate:
            m = float(self.last_s[21])
            d = 0.6864 + 0.16 * max(0.0, 1.0 - m)
            parts.append(np.array([d, 0.25, 1.0])); weights.append(0.15)
        if not parts:
            a = CENTER.copy()
        else:
            w = np.asarray(weights) / sum(weights)
            a = np.sum(np.stack(parts, 0) * w[:, None], axis=0)
        self.last_a = a.copy()
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if "regime" not in self.ablate:
            self.regime.observe(tr)
        if "effect" not in self.ablate:
            self.effect.observe(tr)
        if "memory" not in self.ablate:
            self.relation.observe(tr)

    def on_task_boundary(self) -> None:
        super().on_task_boundary()
        self.regime.on_task_boundary()
        self.effect.on_task_boundary()
        self.relation.on_task_boundary()


POLICIES40 = {
    "R00": R00Fixed,
    "R00S": R00Shuffled,
    "R21": R21MultiTimescale,
    "R22": R22ChangePoint,
    "R23": R23LatentRegime,
    "R24": R24UncertaintySafe,
    "R25": R25ConsequenceMetric,
    "R26": R26ActionEffect,
    "R27": R27SymmetricProbe,
    "R28": R28Eligibility,
    "R29": R29DistributionalCritic,
    "R30": R30TwoObjective,
    "R31": R31GradientConflict,
    "R32": R32UpdateEfficiency,
    "R33": R33LayerwiseConflict,
    "R34": R34OptimizerHysteresis,
    "R35": R35WeightedDistill,
    "R36": R36PrototypeRelation,
    "R37": R37MarginSentinel,
    "R38": R38TransportedSignature,
    "R39": R39ConditionalRelation,
    "R40": R40PredictiveArbitration,
}


def build_policy40(arm: str, seed: int = 0, lr: float = 0.02, eps: float = 0.35) -> BasePolicy40:
    key = str(arm).upper()
    if key not in POLICIES40:
        raise KeyError(f"unknown FSCCL-40 arm {arm!r}; known: {sorted(POLICIES40)}")
    return POLICIES40[key](seed=seed, lr=lr, eps=eps)

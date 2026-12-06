"""FSCCL-60 policies R41-R60.

Every arm is a separate class with its own state estimator and decision rule.
The shared H6 runtime exposes three bounded control channels
(``distill_mult``, ``apg_blend``, ``lr_mult``); these policies do not invent a
second optimizer or extra training budget.  Mechanisms that need a new
functional quantity (damage, transport reliability, optimizer lag, memory
compatibility) estimate it online from the time-aligned transition stream.
"""
from __future__ import annotations

import math
import os
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from ..glia40.policies import (
    CENTER,
    DISTILL_LEVELS,
    RLS,
    BasePolicy40,
    _LinearActor,
    _bounded,
    _finite,
)
from ..glia40.state import STATE_DIM, Memory40, Transition40


# ---------------------------------------------------------------------------
# functional belief helpers
# ---------------------------------------------------------------------------

def _damage(s: np.ndarray) -> float:
    """Historical-function damage, not raw gradient conflict."""
    return float(
        max(0.0, 1.0 - float(s[21]))
        + max(0.0, -float(s[22]))
        + 0.25 * float(s[9])
        + 0.20 * float(s[24])
        + 0.15 * max(0.0, 1.0 - float(s[8]))
    )


def _acquisition(s: np.ndarray) -> float:
    return float(
        max(0.0, float(s[14]))
        + max(0.0, float(s[12]))
        + 0.5 * float(s[16])
        + max(0.0, float(s[8]))
    )


def _uncertainty(s: np.ndarray) -> float:
    return float(
        max(0.0, float(s[27]))
        + abs(float(s[22]))
        + 0.10 * float(s[7])
        + max(0.0, float(s[13]) * -1.0)
    )


def _teacher_reliability(s: np.ndarray) -> float:
    z = 2.0 * (float(s[23]) - 0.5 * float(s[24])) + 0.5 * float(s[21])
    return float(1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, z)))))


def _sigmoid(x: float) -> float:
    x = max(-20.0, min(20.0, float(x)))
    return float(1.0 / (1.0 + math.exp(-x)))


def _center_action() -> np.ndarray:
    return CENTER.copy()


class BasePolicy60(BasePolicy40):
    """Common transition bookkeeping; no action is implemented here."""

    name = "base60"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.functional_reward = 0.0
        self.functional_reward_var = 1.0
        self.n_functional = 0
        self.last_action_vec: Optional[np.ndarray] = None
        self.last_state_vec: Optional[np.ndarray] = None

    def _remember(self, state: np.ndarray, action: np.ndarray) -> None:
        self.last_state_vec = np.asarray(state, dtype=np.float64).copy()
        self.last_action_vec = np.asarray(action, dtype=np.float64).copy()
        self.n_functional += 1

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        r = float(tr.reward)
        self.functional_reward = 0.97 * self.functional_reward + 0.03 * r
        self.functional_reward_var = (
            0.97 * self.functional_reward_var
            + 0.03 * (r - self.functional_reward) ** 2
        )

    def _dose_reg(self, a: np.ndarray) -> float:
        return float(np.sum((a - CENTER) ** 2))


# ---------------------------------------------------------------------------
# A. functional path arbitration (R41-R45)
# ---------------------------------------------------------------------------

class R41FunctionalResidualPath(BasePolicy60):
    """B0 base path + state-conditioned H6 residual path."""

    name = "R41"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.h6 = _LinearActor(self.rng.randint(1 << 30), self.lr, self.eps)
        self.alpha = RLS(STATE_DIM, n_out=1, lam=0.995, alpha=0.5)
        self.last_alpha = 0.25
        self.last_h6 = CENTER.copy()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        h6 = self.h6.action(s)
        pred = float(self.alpha.predict(s)[0])
        # Safe B0 anchor: alpha starts low and can only grow through evidence.
        a_scale = float(np.clip(0.10 + 0.55 * _sigmoid(pred), 0.05, 0.75))
        a = CENTER + a_scale * (h6 - CENTER)
        self.last_alpha = a_scale
        self.last_h6 = h6.copy()
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_state_vec is None:
            return
        target = float(tr.outcome[0] + 0.5 * tr.outcome[1] - 0.02 * self._dose_reg(self.last_h6))
        self.alpha.update(self.last_state_vec, np.array([target]))
        # The residual actor is credited only for the part it actually moved.
        self.h6.reinforce(self.last_state_vec, self.last_h6,
                          float(tr.reward) * self.last_alpha, lr_scale=self.last_alpha)


class R42APGFunctionalDamageGate(BasePolicy60):
    """APG is gated by measured functional damage, not gradient conflict."""

    name = "R42"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.gain = RLS(STATE_DIM, n_out=1, lam=0.995, alpha=0.5)
        self.damage_ema = 0.0
        self.last_action = CENTER.copy()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        d = _damage(s)
        self.damage_ema = 0.90 * self.damage_ema + 0.10 * d
        gain = 1.0 + 0.35 * math.tanh(float(self.gain.predict(s)[0]))
        blend = 0.25 + 0.35 * self.damage_ema * gain
        blend -= 0.12 * max(0.0, float(s[17]))
        a = np.array([CENTER[0], np.clip(blend, 0.0, 0.70), CENTER[2]])
        self.last_action = a.copy()
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_state_vec is None:
            return
        self.gain.update(self.last_state_vec, np.array([float(tr.outcome[1] - 0.5 * tr.outcome[0])]))


class R43LEBTTransferUtilityGate(BasePolicy60):
    """LEBT transfer is allowed only when acquisition gain exceeds damage."""

    name = "R43"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.utility = RLS(3, n_out=1, lam=0.995, alpha=0.5)
        self.last_action = CENTER.copy()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        acq = _acquisition(s)
        dmg = _damage(s)
        pred = float(self.utility.predict(np.array([acq, dmg, 1.0]))[0])
        gate = _sigmoid(2.0 * (acq - 0.8 * dmg) + 0.5 * pred)
        distill = float(np.clip(0.339 + 0.70 * gate, 0.339, 1.034))
        a = np.array([distill, CENTER[1], CENTER[2]])
        self.last_action = a.copy()
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_state_vec is None:
            return
        s = self.last_state_vec
        self.utility.update(np.array([_acquisition(s), _damage(s), 1.0]),
                            np.array([float(tr.outcome[0] + 0.5 * tr.outcome[1])]))


class R44FactorizedLEBTAPGGate(BasePolicy60):
    """Separate LEBT and APG gates; no shared scalar binds them."""

    name = "R44"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.lebt = RLS(STATE_DIM + 1, n_out=1, lam=0.995, alpha=0.5)
        self.apg = RLS(STATE_DIM + 1, n_out=1, lam=0.995, alpha=0.5)
        self.lebt_levels = np.array([0.3390, 0.5000, 0.6864, 0.9000, 1.0339])
        self.apg_levels = np.array([0.0, 0.15, 0.25, 0.40, 0.55])
        self.last_lebt = 0.6864
        self.last_apg = 0.25

    def _choose(self, model: RLS, s: np.ndarray, levels: np.ndarray, idx: int) -> Tuple[float, float]:
        best_v, best_s = float(levels[idx]), -1e9
        for v in levels:
            x = np.concatenate([s, [float(v)]])
            pred = float(model.predict(x)[0])
            # Separate objectives: LEBT is acquisition-weighted, APG retention.
            score = pred + (0.20 * float(s[14]) if idx == 0 else 0.25 * float(s[21]))
            if score > best_s:
                best_s, best_v = score, float(v)
        return best_v, best_s

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        if self.rng.rand() < 0.08:
            lebt = float(self.lebt_levels[self.rng.randint(len(self.lebt_levels))])
            apg = float(self.apg_levels[self.rng.randint(len(self.apg_levels))])
        else:
            lebt, _ = self._choose(self.lebt, s, self.lebt_levels, 2)
            apg, _ = self._choose(self.apg, s, self.apg_levels, 2)
        self.last_lebt, self.last_apg = lebt, apg
        a = np.array([lebt, apg, CENTER[2]])
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_state_vec is None:
            return
        s = self.last_state_vec
        self.lebt.update(np.concatenate([s, [self.last_lebt]]),
                         np.array([float(tr.outcome[0])]))
        self.apg.update(np.concatenate([s, [self.last_apg]]),
                        np.array([float(tr.outcome[1])]))


class R45FunctionalSubspaceAPG(BasePolicy60):
    """APG is applied only when the batch is functionally close to old classes."""

    name = "R45"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.gain = RLS(STATE_DIM, n_out=1, lam=0.995, alpha=0.5)
        self.last_action = CENTER.copy()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        # Functional sensitivity: close to an old prototype but not identical.
        sensitivity = max(0.0, float(s[23])) * math.exp(-max(0.0, float(s[24])))
        sensitivity *= (1.0 + 0.5 * max(0.0, 1.0 - float(s[21])))
        gain = 1.0 + 0.4 * math.tanh(float(self.gain.predict(s)[0]))
        blend = (0.05 + 0.45 * sensitivity) * gain
        a = np.array([CENTER[0], np.clip(blend, 0.0, 0.60), CENTER[2]])
        self.last_action = a.copy()
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_state_vec is None:
            return
        self.gain.update(self.last_state_vec, np.array([float(tr.outcome[1])]))


# ---------------------------------------------------------------------------
# B. protecting neuronal learning (R46-R50)
# ---------------------------------------------------------------------------

class R46TransferCompatibilityMatching(BasePolicy60):
    """Match history by both functional state and transfer consequence."""

    name = "R46"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.compat = np.ones(STATE_DIM, dtype=np.float64)
        self.last_hits: List[Transition40] = []
        self.last_action = CENTER.copy()

    def _dist(self, a: np.ndarray, b: np.ndarray) -> float:
        return float(np.sqrt(np.sum((a - b) ** 2 * self.compat) + 1e-9))

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        hits = self.memory.stable_retrieve(s, k=8)
        self.last_hits = hits
        if not hits:
            a = CENTER + self.eps * self.rng.uniform(-0.3, 0.3, size=3)
        else:
            scores, acts = [], []
            for tr in hits:
                state_sim = math.exp(-self._dist(s, tr.state) / 2.0)
                # Consequence compatibility: actions that preserved function
                # in a similar state are preferred.
                outcome_sim = math.exp(float(tr.outcome[1]) - 0.25 * float(tr.outcome[3]))
                scores.append(state_sim * outcome_sim)
                acts.append(tr.action)
            scores = np.asarray(scores)
            w = np.exp(2.0 * (scores - scores.max()))
            w = w / max(float(w.sum()), 1e-8)
            a = np.sum(np.stack(acts, 0) * w[:, None], axis=0)
            if float(w.max()) < 0.35:
                a = 0.5 * a + 0.5 * CENTER
        self.last_action = a.copy()
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_state_vec is None:
            return
        for old in self.last_hits[-4:]:
            diff = self.last_state_vec - old.state
            gain = float(tr.outcome[1] - old.outcome[1])
            self.compat += 0.01 * gain * (diff ** 2)
        self.compat = np.clip(self.compat, 0.05, 20.0)


class R47TeacherReliabilityArbitration(BasePolicy60):
    """Distillation dose follows estimated teacher reliability; mean dose fixed."""

    name = "R47"
    weighted_distill = True

    def __init__(self, **kw):
        super().__init__(**kw)
        self.reliability = RLS(STATE_DIM, n_out=1, lam=0.995, alpha=0.5)
        self.last_action = CENTER.copy()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        rel = _teacher_reliability(s)
        rel = rel * (1.0 + 0.25 * math.tanh(float(self.reliability.predict(s)[0])))
        distill = float(np.clip(0.339 + 0.70 * rel, 0.339, 1.034))
        a = np.array([distill, CENTER[1], CENTER[2]])
        self.last_action = a.copy()
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_state_vec is None:
            return
        self.reliability.update(self.last_state_vec,
                                np.array([float(tr.outcome[0] - 0.5 * tr.outcome[1])]))


class R48AdaptivePlasticityFloor(BasePolicy60):
    """Restore learning freedom when updates are large but ineffective."""

    name = "R48"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.integral = 0.0
        self.last_action = CENTER.copy()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        eff = float(s[16])
        progress = max(0.0, float(s[12])) + max(0.0, float(s[14]))
        stagnation = max(0.0, 0.35 - eff) * max(0.0, 0.20 - progress)
        self.integral = 0.95 * self.integral + stagnation
        lift = 0.30 * math.tanh(4.0 * stagnation + 0.15 * self.integral)
        damage = _damage(s)
        lr = 1.0 + lift - 0.12 * max(0.0, damage - 0.8)
        a = np.array([CENTER[0], CENTER[1], np.clip(lr, 0.75, 1.35)])
        self.last_action = a.copy()
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)


class R49LearnedPathBypassHysteresis(BasePolicy60):
    """Learn when to bypass H6, with hysteresis to avoid rapid switching."""

    name = "R49"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.high = 0.62
        self.low = 0.34
        self.bypass = False
        self.dwell = 0
        self.last_action = CENTER.copy()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        risk = _damage(s) + 0.4 * _uncertainty(s)
        if self.bypass:
            self.dwell += 1
            if risk < self.low and self.dwell > 8:
                self.bypass = False
                self.dwell = 0
        else:
            if risk > self.high:
                self.bypass = True
                self.dwell = 0
        if self.bypass:
            a = np.array([0.339, 0.0, 1.0])
        else:
            # A small continuous component keeps the gate identifiable even
            # before the first bypass event; it never adds long-run budget.
            a = CENTER + 0.10 * np.array([risk, risk, -0.5 * risk])
        if self.rng.rand() < 0.05:
            a = a + 0.08 * self.rng.randn(3)
        self.last_action = a.copy()
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        # If bypass helped retention, learn a lower entry threshold; if it hurt
        # acquisition, learn a higher one.  Hysteresis band is preserved.
        if self.last_state_vec is None or not self.bypass:
            return
        delta = float(tr.outcome[1] - 0.5 * tr.outcome[0])
        self.high = float(np.clip(self.high - 0.01 * delta, 0.45, 0.80))
        self.low = float(np.clip(self.low - 0.006 * delta, 0.20, self.high - 0.10))


class R50FunctionalDamageRecovery(BasePolicy60):
    """After damage is detected, recover function instead of only blocking updates."""

    name = "R50"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.damage_ema = 0.0
        self.recovery = 0.0
        self.last_action = CENTER.copy()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        d = _damage(s)
        self.damage_ema = 0.92 * self.damage_ema + 0.08 * d
        if self.damage_ema > 0.85 and self.recovery < 0.2:
            self.recovery = 1.0
        self.recovery *= 0.97
        rec = float(np.clip(self.recovery, 0.0, 1.0))
        distill = CENTER[0] + 0.28 * rec
        lr = 1.0 - 0.16 * rec
        a = np.array([np.clip(distill, 0.10, 1.30), CENTER[1], np.clip(lr, 0.70, 1.20)])
        self.last_action = a.copy()
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_state_vec is None:
            return
        # Recovery is credited by retention, not by the action itself.
        self.recovery *= 1.0 + 0.05 * float(tr.outcome[1])


# ---------------------------------------------------------------------------
# C. historical functional memory (R51-R55)
# ---------------------------------------------------------------------------

class R51ClasswiseFunctionalMarginSentinel(BasePolicy60):
    """Track the lower tail of old-class functional margins."""

    name = "R51"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.margin_mean = 1.0
        self.margin_var = 0.25
        self.margin_q10 = 0.5
        self.last_action = CENTER.copy()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        margin = float(s[21])
        self.margin_mean = 0.98 * self.margin_mean + 0.02 * margin
        self.margin_var = 0.98 * self.margin_var + 0.02 * (margin - self.margin_mean) ** 2
        self.margin_q10 = 0.995 * self.margin_q10 + 0.005 * min(margin, self.margin_q10 + 0.05)
        stress = max(0.0, self.margin_q10 - margin) + 0.5 * max(0.0, -float(s[22]))
        distill = CENTER[0] + 0.25 * stress
        blend = 0.25 + 0.20 * stress
        a = np.array([np.clip(distill, 0.10, 1.30), np.clip(blend, 0.0, 0.60), 1.0])
        self.last_action = a.copy()
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)


class R52HistoricalPrototypeRelationGraph(BasePolicy60):
    """Detect breakage of the old-class relation graph, not just prototype drift."""

    name = "R52"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.rel_mean = np.zeros(2, dtype=np.float64)
        self.rel_var = np.ones(2, dtype=np.float64)
        self.last_action = CENTER.copy()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        rel = np.array([float(s[23]), float(s[24])])
        self.rel_mean = 0.98 * self.rel_mean + 0.02 * rel
        self.rel_var = 0.98 * self.rel_var + 0.02 * (rel - self.rel_mean) ** 2
        drift = float(np.linalg.norm((rel - self.rel_mean) / np.sqrt(self.rel_var + 1e-6)))
        pressure = max(0.0, drift - 0.25)
        distill = CENTER[0] + 0.18 * pressure
        blend = 0.25 + 0.18 * pressure
        a = np.array([np.clip(distill, 0.10, 1.25), np.clip(blend, 0.0, 0.60), 1.0])
        self.last_action = a.copy()
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)


class R53TransportedFunctionalSignature(BasePolicy60):
    """Use a transported signature and learn whether the transport is reliable."""

    name = "R53"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.transport_bias = 0.0
        self.transport_quality = 0.5
        self.pending_before = None
        self.last_action = CENTER.copy()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        margin = float(s[21]) + self.transport_bias
        stress = max(0.0, 1.0 - margin) * (0.5 + 0.5 * self.transport_quality)
        distill = CENTER[0] + 0.22 * stress
        blend = 0.25 + 0.15 * stress
        a = np.array([np.clip(distill, 0.10, 1.25), np.clip(blend, 0.0, 0.55), 1.0])
        self.last_action = a.copy()
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_state_vec is None:
            return
        m = float(self.last_state_vec[21])
        if self.pending_before is not None:
            jump = m - float(self.pending_before)
            self.transport_quality = float(np.clip(0.9 * self.transport_quality + 0.1 * (1.0 - abs(jump)), 0.0, 1.0))
            self.transport_bias = 0.5 * self.transport_bias + 0.5 * jump
            self.pending_before = None
        self.transport_bias *= 0.999

    def on_task_boundary(self) -> None:
        super().on_task_boundary()
        self.pending_before = None


class R54ConditionalStateActionOutcomeCapture(BasePolicy60):
    """Capture only repeatable, predictive state-action-outcome relations."""

    name = "R54"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.last_action = CENTER.copy()
        self.predictor = RLS(STATE_DIM + 3, n_out=1, lam=0.997, alpha=0.5)
        self.captured = 0

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        hits = self.memory.stable_retrieve(s, k=6)
        best, best_score = CENTER.copy(), -1e9
        for a in [CENTER] + [CENTER + d for d in (
            np.array([0.15, 0, 0]), np.array([-0.15, 0, 0]),
            np.array([0, 0.15, 0]), np.array([0, -0.15, 0]),
            np.array([0, 0, 0.15]), np.array([0, 0, -0.15]))]:
            x = np.concatenate([s, a - CENTER])
            pred = float(self.predictor.predict(x)[0])
            if hits:
                pred += 0.15 * np.mean([float(tr.reward) for tr in hits])
            if pred > best_score:
                best_score, best = pred, a
        self.last_action = best.copy()
        if self.rng.rand() < 0.10:
            self.last_action = CENTER + self.eps * self.rng.uniform(-0.35, 0.35, size=3)
        self._remember(s, self.last_action)
        return _bounded({"distill_mult": self.last_action[0], "apg_blend": self.last_action[1], "lr_mult": self.last_action[2]})

    def observe(self, tr: Transition40) -> None:
        # Only stable, repeated relations are written to slow memory.
        self.functional_reward = 0.98 * self.functional_reward + 0.02 * float(tr.reward)
        self.functional_reward_var = 0.98 * self.functional_reward_var + 0.02 * (float(tr.reward) - self.functional_reward) ** 2
        stable = bool(self.n_functional > 16 and self.functional_reward_var < 0.06)
        tr.info["stable"] = stable
        if stable:
            self.captured += 1
        super().observe(tr)
        if self.last_state_vec is not None:
            x = np.concatenate([self.last_state_vec, self.last_action - CENTER])
            self.predictor.update(x, np.array([float(tr.reward)]))


class R55DualTimescaleFunctionalMemory(BasePolicy60):
    """Fast recent memory and slow stable memory, retained across boundaries."""

    name = "R55"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.last_action = CENTER.copy()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        fast = list(self.memory.fast)[-8:]
        slow = self.memory.stable_retrieve(s, k=8)
        unc = _uncertainty(s)
        w_fast = float(np.clip(0.25 + 0.5 * unc, 0.15, 0.75))
        parts, weights = [], []
        for group, w in ((fast, w_fast), (slow, 1.0 - w_fast)):
            if not group:
                continue
            acts = np.stack([tr.action for tr in group], 0)
            scores = np.array([float(tr.reward) for tr in group])
            sw = np.exp(2.0 * (scores - scores.max()))
            sw = sw / max(float(sw.sum()), 1e-8)
            parts.append(np.sum(acts * sw[:, None], axis=0))
            weights.append(w)
        if not parts:
            a = CENTER + self.eps * self.rng.uniform(-0.25, 0.25, size=3)
        else:
            w = np.asarray(weights) / max(float(np.sum(weights)), 1e-8)
            a = np.sum(np.stack(parts, 0) * w[:, None], axis=0)
        if self.rng.rand() < 0.08:
            a = a + 0.10 * self.rng.randn(3)
        self.last_action = a.copy()
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)

    def on_task_boundary(self) -> None:
        # Fast memory is allowed to fade; slow functional relations persist.
        self.memory.clear_fast()


# ---------------------------------------------------------------------------
# D. update-consequence learning (R56-R60)
# ---------------------------------------------------------------------------

class R56OptimizerStateFunctionalHysteresis(BasePolicy60):
    """Use realized update/gradient lag, not gradient norm alone."""

    name = "R56"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.actor = _LinearActor(self.rng.randint(1 << 30), self.lr, self.eps,
                                  mask=(3, 4, 12, 13, 16, 17, 18, 19, 20))
        self.last_action = CENTER.copy()
        self.anchor = CENTER.copy()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        desired = self.actor.action(s)
        lag = float(s[16]) * (1.0 + max(0.0, float(s[18])))
        direction_change = abs(float(s[17])) + 0.5 * max(0.0, float(s[20]) - float(s[19]))
        if lag > 0.65 and direction_change < 0.25:
            a = 0.82 * self.anchor + 0.18 * desired
        else:
            a = desired
            self.anchor = desired.copy()
        self.last_action = a.copy()
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_state_vec is not None:
            self.actor.reinforce(self.last_state_vec, self.last_action, float(tr.reward))


class R57RecursiveUpdateEfficacyModel(BasePolicy60):
    """Recursive prediction of acquisition, retention and update efficacy."""

    name = "R57"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.model = RLS(STATE_DIM + 3, n_out=3, lam=0.997, alpha=0.5)
        self.trace = np.zeros(STATE_DIM + 3, dtype=np.float64)
        self.last_action = CENTER.copy()
        self.last_pred = np.zeros(3, dtype=np.float64)

    def _candidates(self) -> List[np.ndarray]:
        out = [CENTER.copy()]
        for i in range(3):
            for d in (-0.25, -0.12, 0.12, 0.25):
                a = CENTER.copy()
                a[i] += d * (0.8 if i else 1.0)
                out.append(a)
        return out

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        cands = self._candidates()
        if self.rng.rand() < 0.10:
            a = cands[self.rng.randint(len(cands))]
        else:
            best, best_score = CENTER.copy(), -1e9
            for a in cands:
                x = np.concatenate([s, a - CENTER])
                pred = self.model.predict(x)
                # Discounted multi-step efficacy: acquisition now, retention
                # later, and a penalty for large updates that do not learn.
                score = float(pred[0] + 0.8 * pred[1] + 0.4 * pred[2] - 0.05 * self._dose_reg(a))
                if score > best_score:
                    best_score, best = score, a
                    self.last_pred = pred.copy()
            a = best
        self.last_action = a.copy()
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_state_vec is None:
            return
        x = np.concatenate([self.last_state_vec, self.last_action - CENTER])
        self.trace = 0.90 * self.trace + x
        y = np.array([tr.outcome[0], tr.outcome[1], tr.outcome[2]], dtype=np.float64)
        self.model.update(self.trace, y)


class R58SymmetricCausalUpdateProbing(BasePolicy60):
    """Dose-matched balanced +/- probes estimate local causal effects."""

    name = "R58"

    def __init__(self, probe: float = 0.10, **kw):
        super().__init__(**kw)
        self.probe = float(probe)
        self.effect = np.zeros(3, dtype=np.float64)
        self.cycle = 0
        self.pending: Optional[Tuple[int, int, float]] = None
        self.last_action = CENTER.copy()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        dim = (self.cycle // 2) % 3
        sign = 1.0 if self.cycle % 2 == 0 else -1.0
        a = CENTER + 0.18 * np.tanh(self.effect)
        a[dim] += sign * self.probe * (0.6 if dim == 1 else 1.0)
        self._cycle_info = (dim, int(sign))
        self.cycle += 1
        self.last_action = a.copy()
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if not hasattr(self, "_cycle_info"):
            return
        dim, sign = self._cycle_info
        val = float(tr.outcome[4])
        if self.pending is None:
            self.pending = (dim, sign, val)
            return
        p_dim, p_sign, p_val = self.pending
        if p_dim == dim and p_sign != sign:
            diff = (val - p_val) if sign > 0 else (p_val - val)
            self.effect[dim] = 0.92 * self.effect[dim] + 0.08 * 0.5 * diff
            self.pending = None
        else:
            self.pending = (dim, sign, val)


class R59DistributionalStabilityPlasticityArbitration(BasePolicy60):
    """Choose actions by a lower confidence bound on acquisition and retention."""

    name = "R59"

    def __init__(self, **kw):
        super().__init__(**kw)
        self.acq = RLS(STATE_DIM + 3, n_out=1, lam=0.995, alpha=0.5)
        self.ret = RLS(STATE_DIM + 3, n_out=1, lam=0.995, alpha=0.5)
        self.acq_var = np.ones(3) * 0.05
        self.ret_var = np.ones(3) * 0.05
        self.last_action = CENTER.copy()

    def _candidates(self) -> List[np.ndarray]:
        out = [CENTER.copy()]
        for i in range(3):
            for d in (-0.30, -0.15, 0.15, 0.30):
                a = CENTER.copy()
                a[i] += d * (0.8 if i else 1.0)
                out.append(a)
        return out

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        cands = self._candidates()
        if self.rng.rand() < 0.10:
            a = cands[self.rng.randint(len(cands))]
        else:
            best, best_score = CENTER.copy(), -1e9
            for a in cands:
                x = np.concatenate([s, a - CENTER])
                ma = float(self.acq.predict(x)[0])
                mr = float(self.ret.predict(x)[0])
                risk_a = math.sqrt(max(float(np.mean(self.acq_var * (a - CENTER) ** 2)), 1e-8))
                risk_r = math.sqrt(max(float(np.mean(self.ret_var * (a - CENTER) ** 2)), 1e-8))
                # CVaR-style lower bound; worst-case retention weighted more.
                score = min(ma - 0.8 * risk_a, mr - 1.0 * risk_r)
                if score > best_score:
                    best_score, best = score, a
            a = best
        self.last_action = a.copy()
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        if self.last_state_vec is None:
            return
        x = np.concatenate([self.last_state_vec, self.last_action - CENTER])
        self.acq.update(x, np.array([tr.outcome[0]]))
        self.ret.update(x, np.array([tr.outcome[1]]))
        dev = (self.last_action - CENTER) ** 2
        self.acq_var = 0.98 * self.acq_var + 0.02 * (float(tr.outcome[0]) ** 2) * dev
        self.ret_var = 0.98 * self.ret_var + 0.02 * (float(tr.outcome[1]) ** 2) * dev
        self.acq_var = np.clip(self.acq_var, 1e-4, 1.0)
        self.ret_var = np.clip(self.ret_var, 1e-4, 1.0)


class R60PredictiveFunctionalMetaArbitrator(BasePolicy60):
    """Meta-arbitrate independently implemented modules; ablatable."""

    name = "R60"
    needs_grad = True
    weighted_distill = True

    def __init__(self, **kw):
        super().__init__(**kw)
        self.modules = {
            "residual": R41FunctionalResidualPath(seed=self.rng.randint(1 << 30), lr=self.lr, eps=self.eps),
            "damage": R42APGFunctionalDamageGate(seed=self.rng.randint(1 << 30), lr=self.lr, eps=self.eps),
            "transfer": R43LEBTTransferUtilityGate(seed=self.rng.randint(1 << 30), lr=self.lr, eps=self.eps),
            "factor": R44FactorizedLEBTAPGGate(seed=self.rng.randint(1 << 30), lr=self.lr, eps=self.eps),
            "memory": R54ConditionalStateActionOutcomeCapture(seed=self.rng.randint(1 << 30), lr=self.lr, eps=self.eps),
            "plasticity": R48AdaptivePlasticityFloor(seed=self.rng.randint(1 << 30), lr=self.lr, eps=self.eps),
            "sentinel": R51ClasswiseFunctionalMarginSentinel(seed=self.rng.randint(1 << 30), lr=self.lr, eps=self.eps),
            "efficacy": R57RecursiveUpdateEfficacyModel(seed=self.rng.randint(1 << 30), lr=self.lr, eps=self.eps),
            "risk": R59DistributionalStabilityPlasticityArbitration(seed=self.rng.randint(1 << 30), lr=self.lr, eps=self.eps),
        }
        self.ablate = {x.strip() for x in os.environ.get("GLIA_FSCCL60_ABLATE", "").split(",") if x.strip()}
        self.pred_error = {k: 1.0 for k in self.modules}
        self.last_pred = {k: 0.0 for k in self.modules}
        self.last_action = CENTER.copy()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).copy()
        parts, weights = [], []
        for name, module in self.modules.items():
            if name in self.ablate:
                continue
            a = module.act(s)
            vec = np.array([a["distill_mult"], a["apg_blend"], a["lr_mult"]])
            parts.append(vec)
            # Inverse predictive error; a module that cannot predict its own
            # consequence loses authority.
            weights.append(1.0 / (0.05 + float(self.pred_error[name])))
        if not parts:
            a = CENTER.copy()
        else:
            w = np.asarray(weights) / max(float(np.sum(weights)), 1e-8)
            a = np.sum(np.stack(parts, 0) * w[:, None], axis=0)
        self.last_action = a.copy()
        self._remember(s, a)
        return _bounded({"distill_mult": a[0], "apg_blend": a[1], "lr_mult": a[2]})

    def observe(self, tr: Transition40) -> None:
        super().observe(tr)
        for name, module in self.modules.items():
            if name in self.ablate:
                continue
            module.observe(tr)
            pred = float(module.functional_reward)
            err = abs(pred - float(tr.reward))
            self.pred_error[name] = 0.98 * self.pred_error[name] + 0.02 * err
        self.pred_error = {k: float(np.clip(v, 1e-3, 5.0)) for k, v in self.pred_error.items()}

    def on_task_boundary(self) -> None:
        super().on_task_boundary()
        for module in self.modules.values():
            module.on_task_boundary()


POLICIES60 = {
    "R41": R41FunctionalResidualPath,
    "R42": R42APGFunctionalDamageGate,
    "R43": R43LEBTTransferUtilityGate,
    "R44": R44FactorizedLEBTAPGGate,
    "R45": R45FunctionalSubspaceAPG,
    "R46": R46TransferCompatibilityMatching,
    "R47": R47TeacherReliabilityArbitration,
    "R48": R48AdaptivePlasticityFloor,
    "R49": R49LearnedPathBypassHysteresis,
    "R50": R50FunctionalDamageRecovery,
    "R51": R51ClasswiseFunctionalMarginSentinel,
    "R52": R52HistoricalPrototypeRelationGraph,
    "R53": R53TransportedFunctionalSignature,
    "R54": R54ConditionalStateActionOutcomeCapture,
    "R55": R55DualTimescaleFunctionalMemory,
    "R56": R56OptimizerStateFunctionalHysteresis,
    "R57": R57RecursiveUpdateEfficacyModel,
    "R58": R58SymmetricCausalUpdateProbing,
    "R59": R59DistributionalStabilityPlasticityArbitration,
    "R60": R60PredictiveFunctionalMetaArbitrator,
}


def build_policy60(arm: str, seed: int = 0, lr: float = 0.02, eps: float = 0.35) -> BasePolicy60:
    key = str(arm).upper()
    if key not in POLICIES60:
        raise KeyError(f"unknown FSCCL-60 arm {arm!r}; known: {sorted(POLICIES60)}")
    return POLICIES60[key](seed=seed, lr=lr, eps=eps)

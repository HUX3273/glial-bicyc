"""Shared interface and bounded action utilities for independent M learners."""
from __future__ import annotations
import numpy as np
from .base import clip_action
from .action_schema import project_layer_scales
from .policies import BasePolicy61


class MechanismPrerequisiteError(RuntimeError):
    pass


class IndependentMechanism61(BasePolicy61):
    mechanism_id = "M00"
    needs_grad = False

    def __init__(self, seed=0, lr=0.02, eps=0.0):
        super().__init__(seed=seed, lr=lr, eps=eps)
        self.step_count = 0
        self.exploration_scale = float(np.clip(abs(float(eps)) * 0.05, 0.005, 0.03))
        self.state_count = 0
        self.state_mean = np.zeros(32, dtype=np.float64)
        self.state_m2 = np.zeros(32, dtype=np.float64)
        self.last_action_full = np.asarray(
            [1.0, 0.10, 1.0, 1.0, 1.0, 1.0, 1.0], dtype=np.float64)
        self.last_prediction = None
        self.last_hooks = []

    def normalize_state(self, state):
        x = np.asarray(state, dtype=np.float64).reshape(-1)
        if x.size != 32 or not np.all(np.isfinite(x)):
            raise ValueError("%s requires finite 32D state" % self.mechanism_id)
        # StateObserver already emits a bounded, semantically scaled vector.
        # Keep this coordinate fixed over the entire stream: online z-scoring
        # would move old memory prototypes whenever the running variance changes.
        return np.clip(x, -5.0, 5.0)

    def _update_state_stats(self, x):
        x = np.asarray(x, dtype=np.float64).reshape(32)
        self.state_count += 1
        d = x - self.state_mean
        self.state_mean += d / float(self.state_count)
        self.state_m2 += d * (x - self.state_mean)

    def action_from_signal(self, signal, use_layers=False):
        u = np.asarray(signal, dtype=np.float64).reshape(-1)
        if u.size < (7 if use_layers else 3) or not np.all(np.isfinite(u)):
            raise ValueError("%s produced invalid action utility" % self.mechanism_id)
        a = clip_action({
            "distill_mult": 1.0 + 0.30 * np.tanh(float(u[0])),
            "apg_blend": 0.10 + 0.25 * np.tanh(float(u[1])),
            "lr_mult": 1.0 + 0.20 * np.tanh(float(u[2])),
        })
        if use_layers:
            a["layer_scales"] = project_layer_scales(1.0 + 0.30 * np.tanh(u[3:7]))
        self.last_action_full = np.asarray([
            a["distill_mult"], a["apg_blend"], a["lr_mult"],
            *a.get("layer_scales", [1.0] * 4)], dtype=np.float64)
        return a

    def action_from_full(self, vector):
        v = np.asarray(vector, dtype=np.float64).reshape(7)
        a = clip_action({"distill_mult": v[0], "apg_blend": v[1], "lr_mult": v[2]})
        a["layer_scales"] = project_layer_scales(v[3:7])
        self.last_action_full = np.asarray([
            a["distill_mult"], a["apg_blend"], a["lr_mult"], *a["layer_scales"]],
            dtype=np.float64)
        return a

    def observe(self, tr):
        super().observe(tr)
        self.step_count += 1
        self._update_state_stats(tr.state)
        self._update_state_stats(tr.next_state)

    def on_task_boundary(self):
        # Functional memory and delayed traces persist across task changes.
        return None

    @staticmethod
    def outcome(tr):
        y = np.asarray(tr.outcome, dtype=np.float64).reshape(5)
        if not np.all(np.isfinite(y)):
            raise ValueError("non-finite Transition61 outcome proxy")
        return y

    @staticmethod
    def action_delta(tr):
        a = np.asarray(tr.action, dtype=np.float64).reshape(7)
        return a - np.asarray([1.0, 0.10, 1.0, 1.0, 1.0, 1.0, 1.0])

    def recent(self, n=64):
        return list(self.memory.slow)[-int(n):]

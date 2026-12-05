"""Online controller that maps H6 training state to bounded control actions."""
from __future__ import annotations

import json
import math
import os
from typing import Dict, Optional

import numpy as np

from .policies import BasePolicy, build_policy
from .state import STATE_DIM, StateBuilder, Transition


def _safe_float(x, default: float = 0.0) -> float:
    try:
        v = float(x)
        return v if math.isfinite(v) else default
    except Exception:
        return default


class GliaController:
    def __init__(self, arm: str, seed: int = 0, log_path: str = "",
                 lr: float = 0.02, eps: float = 0.35):
        self.arm = str(arm).upper()
        self.policy: BasePolicy = build_policy(self.arm, seed=seed, lr=lr, eps=eps)
        self.builder = StateBuilder()
        self.log_path = str(log_path or "").strip()
        self.log_fh = None
        self.metrics: Dict[str, float] = {}
        self.last_state: Optional[np.ndarray] = None
        self.last_action: Optional[np.ndarray] = None
        self.n_act = 0
        self.n_observe = 0
        if self.log_path:
            parent = os.path.dirname(os.path.abspath(self.log_path))
            if parent:
                os.makedirs(parent, exist_ok=True)
            self.log_fh = open(self.log_path, "w", encoding="utf-8", buffering=1)
            self._log({"event": "start", "arm": self.arm})

    def _log(self, rec: dict) -> None:
        if self.log_fh is None:
            return
        try:
            self.log_fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except Exception:
            pass

    def on_task_boundary(self) -> None:
        self.policy.on_task_boundary()
        self.builder.reset()
        self.metrics = {}
        self.last_state = None
        self.last_action = None
        self._log({"event": "task_boundary", "arm": self.arm})

    @staticmethod
    def _grad_norm(appr, param_groups) -> float:
        m = getattr(appr, "_apg_group_metrics", None)
        if m:
            v = m.get("all", {}).get("grad_norm_preclip")
            if v is not None:
                return float(v)
        sq = 0.0
        for group in param_groups:
            for p in group.get("params", []):
                if p.grad is not None:
                    sq += float(p.grad.detach().pow(2).sum())
        return float(sq ** 0.5)

    @staticmethod
    def _update_norm(appr) -> float:
        m = getattr(appr, "_apg_group_metrics", None)
        if m:
            v = m.get("all", {}).get("update_norm")
            if v is not None:
                return float(v)
        return 0.0

    @staticmethod
    def _param_norm(appr) -> float:
        sq = 0.0
        for p in appr.model.parameters():
            sq += float(p.detach().pow(2).sum())
        return float(sq ** 0.5)

    @staticmethod
    def _feature_mean(features) -> Optional[np.ndarray]:
        if features is None:
            return None
        try:
            return features.detach().float().mean(0).cpu().numpy().astype(np.float64)
        except Exception:
            return None

    @staticmethod
    def _batch_acc(logits, targets) -> float:
        if logits is None or targets is None:
            return 0.0
        try:
            return float((logits.detach().argmax(1) == targets).float().mean())
        except Exception:
            return 0.0

    def act(self, appr, P_np: np.ndarray) -> Dict[str, float]:
        m = self.metrics
        p = np.asarray(P_np, dtype=np.float64) if P_np is not None else np.eye(64)
        dim = int(p.shape[0]) if p.ndim == 2 else 64
        s = self.builder.build(
            loss=m.get("loss", 0.0), kd=m.get("kd", 0.0), acc=m.get("acc", 0.0),
            grad_norm=m.get("grad_norm", 0.0), update_norm=m.get("update_norm", 0.0),
            param_norm=m.get("param_norm", 0.0), feature_mean=None,
            p_fro=float(np.linalg.norm(p, ord="fro")) if p.ndim == 2 else 0.0,
            p_trace=float(np.trace(p)) if p.ndim == 2 else 0.0,
            means=getattr(appr, "means", None), action=None,
        )
        action = self.policy.act(s)
        self.last_state = s.copy()
        self.last_action = np.array(
            [action["distill_mult"], action["apg_blend"], action["lr_mult"]],
            dtype=np.float64,
        )
        self.n_act += 1
        return action

    def observe(self, appr, *, loss, kd, logits, targets, features,
                P_np: np.ndarray, param_groups) -> None:
        fmean = self._feature_mean(features)
        means = getattr(appr, "means", None)
        proto_cos, proto_dist = self.builder._proto_stats(fmean, means)
        acc = self._batch_acc(logits, targets)
        reward = self.builder.reward(loss=loss, acc=acc, proto_cos=proto_cos,
                                     action=(None if self.last_action is None else {
                                         "distill_mult": float(self.last_action[0]),
                                         "apg_blend": float(self.last_action[1]),
                                         "lr_mult": float(self.last_action[2]),
                                     }))
        p = np.asarray(P_np, dtype=np.float64) if P_np is not None else np.eye(64)
        state = self.builder.build(
            loss=loss, kd=kd, acc=acc,
            grad_norm=self._grad_norm(appr, param_groups),
            update_norm=self._update_norm(appr),
            param_norm=self._param_norm(appr),
            feature_mean=fmean,
            p_fro=float(np.linalg.norm(p, ord="fro")) if p.ndim == 2 else 0.0,
            p_trace=float(np.trace(p)) if p.ndim == 2 else 0.0,
            means=means,
            action=(None if self.last_action is None else {
                "distill_mult": float(self.last_action[0]),
                "apg_blend": float(self.last_action[1]),
                "lr_mult": float(self.last_action[2]),
            }),
        )
        if self.last_state is None:
            self.last_state = state.copy()
        if self.last_action is None:
            self.last_action = np.array([0.6864, 0.25, 1.0], dtype=np.float64)
        tr = Transition(
            state=self.last_state.copy(),
            action=self.last_action.copy(),
            reward=float(reward),
            next_state=state.copy(),
            arm=self.arm,
            info={"loss": _safe_float(loss), "kd": _safe_float(kd),
                  "acc": _safe_float(acc), "proto_cos": _safe_float(proto_cos),
                  "proto_dist": _safe_float(proto_dist)},
        )
        self.policy.observe(tr)
        self.metrics = {
            "loss": _safe_float(loss), "kd": _safe_float(kd),
            "acc": _safe_float(acc),
            "grad_norm": _safe_float(self._grad_norm(appr, param_groups)),
            "update_norm": _safe_float(self._update_norm(appr)),
            "param_norm": _safe_float(self._param_norm(appr)),
            "proto_cos": _safe_float(proto_cos),
            "proto_dist": _safe_float(proto_dist),
        }
        self.last_state = state.copy()
        self.n_observe += 1
        if self.n_observe % 20 == 0 or self.n_observe <= 5:
            self._log({
                "event": "step", "arm": self.arm, "n": self.n_observe,
                "reward": float(reward), "action": {
                    "distill_mult": float(self.last_action[0]),
                    "apg_blend": float(self.last_action[1]),
                    "lr_mult": float(self.last_action[2]),
                },
                "state": {k: _safe_float(v) for k, v in self.metrics.items()},
                "memory": len(self.policy.memory.slow),
            })

    def close(self) -> None:
        if self.log_fh is not None:
            self._log({"event": "close", "arm": self.arm,
                       "n_act": self.n_act, "n_observe": self.n_observe})
            self.log_fh.close()
            self.log_fh = None

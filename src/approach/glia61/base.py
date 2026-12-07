"""FSCCL-61 base action: the one and only H6_eff neutral point."""
from __future__ import annotations

from typing import Dict, Mapping

import numpy as np

BASE_ACTION: Dict[str, float] = {
    "distill_mult": 1.0,
    "apg_blend": 0.10,
    "lr_mult": 1.0,
}
BASE_ACTION_VEC = np.array(
    [BASE_ACTION["distill_mult"], BASE_ACTION["apg_blend"], BASE_ACTION["lr_mult"]],
    dtype=np.float64,
)
ACTION_KEYS = ("distill_mult", "apg_blend", "lr_mult")
# H6_eff safe ranges.  These are deliberately wider than BASE_ACTION but
# narrow enough that a policy cannot turn into an unbounded global LR knob.
ACTION_LOW = np.array([0.10, 0.00, 0.50], dtype=np.float64)
ACTION_HIGH = np.array([1.50, 1.00, 1.50], dtype=np.float64)


def action_vector(action: Mapping[str, float]) -> np.ndarray:
    return np.array([float(action.get(k, BASE_ACTION[k])) for k in ACTION_KEYS],
                    dtype=np.float64)


def clip_action(action: Mapping[str, float]) -> Dict[str, float]:
    v = np.clip(action_vector(action), ACTION_LOW, ACTION_HIGH)
    return {k: float(x) for k, x in zip(ACTION_KEYS, v)}


def action_delta(action: Mapping[str, float]) -> Dict[str, float]:
    v = action_vector(action) - BASE_ACTION_VEC
    return {k: float(x) for k, x in zip(ACTION_KEYS, v)}


def is_neutral(action: Mapping[str, float], atol: float = 1e-12) -> bool:
    return bool(np.all(np.abs(action_vector(action) - BASE_ACTION_VEC) <= atol))


def neutral_action() -> Dict[str, float]:
    return dict(BASE_ACTION)

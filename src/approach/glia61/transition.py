"""FSCCL-61 time-aligned transition contract.

A Transition61 stores only bounded summaries of the *current* training batch.
It never stores images, replay buffers, task identifiers, or future outcomes.
The action is the canonical seven-dimensional action actually applied to H6.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
from typing import Dict, Mapping, Optional

import numpy as np

from .action_schema import FULL_N, schema_fingerprint as action_schema_fingerprint
from ..glia40.state import STATE_NAMES


STATE_KEYS = tuple(STATE_NAMES)
STATE_DIM = len(STATE_KEYS)
if STATE_DIM != 32:
    raise RuntimeError("FSCCL-61 requires the frozen 32D StateObserver schema")
STATE_SCHEMA = "glia40_state_v1_32d"
STATE_SCHEMA_FINGERPRINT = hashlib.sha256(
    ("\n".join(STATE_KEYS)).encode("utf-8")).hexdigest()
OUTCOME_DIM = 5
TRANSITION_SCHEMA = "fsccl61_transition_v3"


def _vector(value, size: int, name: str) -> np.ndarray:
    arr = np.asarray(value, dtype=np.float64).reshape(-1)
    if arr.size != int(size):
        raise ValueError("%s must have %d values, got %d" % (name, size, arr.size))
    if not np.all(np.isfinite(arr)):
        raise ValueError("%s contains non-finite values" % name)
    return arr.copy()


def _finite_tree(value, name: str):
    """Validate/copy nested numeric summaries without retaining tensor objects."""
    if isinstance(value, Mapping):
        return {str(k): _finite_tree(v, "%s.%s" % (name, k))
                for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        arr = np.asarray(value, dtype=np.float64)
        if not np.all(np.isfinite(arr)):
            raise ValueError("%s contains non-finite values" % name)
        return arr.tolist()
    if isinstance(value, (int, float, np.number)):
        v = float(value)
        if not np.isfinite(v):
            raise ValueError("%s is non-finite" % name)
        return v
    if value is None or isinstance(value, (str, bool)):
        return value
    raise TypeError("%s has unsupported value type %s" % (name, type(value).__name__))


@dataclass
class Transition61:
    """Post-update experience with strict 32D state and 7D applied action."""

    state: np.ndarray
    action: np.ndarray
    reward: float
    next_state: np.ndarray
    outcome: np.ndarray
    arm: str = ""
    info: dict = field(default_factory=dict)
    layer_signals: dict = field(default_factory=dict)
    class_signals: dict = field(default_factory=dict)
    gradient_sketch: Optional[np.ndarray] = None
    jacobian_sketch: Optional[np.ndarray] = None
    feature_gradient_sketch: Optional[np.ndarray] = None
    kd_feature_gradient_sketch: Optional[np.ndarray] = None
    schema: str = TRANSITION_SCHEMA

    def __post_init__(self):
        if self.schema != TRANSITION_SCHEMA:
            raise ValueError("unsupported transition schema %r" % self.schema)
        self.state = _vector(self.state, STATE_DIM, "state")
        self.action = _vector(self.action, FULL_N, "action")
        self.next_state = _vector(self.next_state, STATE_DIM, "next_state")
        self.outcome = _vector(self.outcome, OUTCOME_DIM, "outcome")
        self.reward = float(self.reward)
        if not np.isfinite(self.reward):
            raise ValueError("reward must be finite")
        self.layer_signals = _finite_tree(self.layer_signals, "layer_signals")
        self.class_signals = _finite_tree(self.class_signals, "class_signals")
        self.info = _finite_tree(self.info, "info")
        if self.gradient_sketch is not None:
            self.gradient_sketch = np.asarray(
                self.gradient_sketch, dtype=np.float64).reshape(-1).copy()
            if not np.all(np.isfinite(self.gradient_sketch)):
                raise ValueError("gradient_sketch contains non-finite values")
        if self.jacobian_sketch is not None:
            self.jacobian_sketch = np.asarray(
                self.jacobian_sketch, dtype=np.float64).reshape(-1).copy()
            if self.jacobian_sketch.size != 64 or not np.all(np.isfinite(self.jacobian_sketch)):
                raise ValueError("jacobian_sketch must be finite 64D feature-space Jacobian")
        if self.feature_gradient_sketch is not None:
            self.feature_gradient_sketch = np.asarray(
                self.feature_gradient_sketch, dtype=np.float64).reshape(-1).copy()
            if self.feature_gradient_sketch.size != 64 or not np.all(
                    np.isfinite(self.feature_gradient_sketch)):
                raise ValueError("feature_gradient_sketch must be finite 64D")
        if self.kd_feature_gradient_sketch is not None:
            self.kd_feature_gradient_sketch = np.asarray(
                self.kd_feature_gradient_sketch, dtype=np.float64).reshape(-1).copy()
            if self.kd_feature_gradient_sketch.size != 64 or not np.all(
                    np.isfinite(self.kd_feature_gradient_sketch)):
                raise ValueError("kd_feature_gradient_sketch must be finite 64D")

    @property
    def action_dict(self) -> dict:
        return {
            "distill_mult": float(self.action[0]),
            "apg_blend": float(self.action[1]),
            "lr_mult": float(self.action[2]),
            "layer_scales": [float(x) for x in self.action[3:]],
        }

    def to_record(self) -> dict:
        """JSON-safe, bounded audit representation (no raw sample/gradient)."""
        return {
            "schema": self.schema,
            "state_schema": STATE_SCHEMA,
            "state_schema_fingerprint": STATE_SCHEMA_FINGERPRINT,
            "action_schema_fingerprint": action_schema_fingerprint(),
            "state": self.state.tolist(),
            "action": self.action.tolist(),
            "reward_proxy": self.reward,
            "outcome_proxy": self.outcome.tolist(),
            "next_state": self.next_state.tolist(),
            "layer_signals": self.layer_signals,
            "class_signals": self.class_signals,
            "gradient_sketch": (None if self.gradient_sketch is None
                                else self.gradient_sketch.tolist()),
            "jacobian_sketch": (None if self.jacobian_sketch is None
                                else self.jacobian_sketch.tolist()),
            "feature_gradient_sketch": (
                None if self.feature_gradient_sketch is None
                else self.feature_gradient_sketch.tolist()),
            "kd_feature_gradient_sketch": (
                None if self.kd_feature_gradient_sketch is None
                else self.kd_feature_gradient_sketch.tolist()),
            "info": self.info,
        }

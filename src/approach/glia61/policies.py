"""FSCCL-61 policy registry.

Stage 1B deliberately implements only two audit policies:
  * R61-FIXED: always returns BASE_ACTION, no hooks.
  * R61-ZEROHOOK: runs a side-effect-free hook and returns BASE_ACTION.

The 20 research mechanisms are NOT implemented here.  Requesting R61-M01..M20
fails immediately rather than silently falling back to a fixed policy.
"""
from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np

from .base import BASE_ACTION, clip_action
from ..glia40.state import Memory40


class BasePolicy61:
    name = "base61"
    needs_grad = False
    weighted_distill = False
    layer_action = False
    required_hooks: tuple = ()

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.0):
        # Independent RNG: never consume the global/training RNG in a zero path.
        self.rng = np.random.RandomState(int(seed))
        self.lr = float(lr)
        self.eps = float(eps)
        self.last_hooks: List[str] = []
        self.memory = Memory40()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_hooks = []
        return dict(BASE_ACTION)

    def observe(self, tr) -> None:
        self.memory.add(tr)

    def on_task_boundary(self) -> None:
        self.memory.clear_fast()


class FixedBasePolicy61(BasePolicy61):
    name = "R61-FIXED"


class ZeroHookPolicy61(BasePolicy61):
    name = "R61-ZEROHOOK"
    required_hooks = ("zero_probe",)

    def act(self, state: np.ndarray) -> Dict[str, float]:
        # Side-effect-free core-computation stand-in.  It proves the hook
        # counter path works without changing the action or consuming RNG.
        self.last_hooks = ["zero_probe"]
        return dict(BASE_ACTION)


POLICIES61 = {
    "R61-FIXED": FixedBasePolicy61,
    "R61-ZEROHOOK": ZeroHookPolicy61,
}


def build_policy61(arm: str, seed: int = 0, lr: float = 0.02, eps: float = 0.0):
    key = str(arm).upper()
    if key not in POLICIES61:
        if key.startswith("R61-M"):
            raise NotImplementedError(
                f"{key} is a research mechanism and is NOT_IMPLEMENTED in "
                "FSCCL-61 Stage 1B; refusing to substitute a fixed policy")
        raise KeyError(f"unknown FSCCL-61 arm: {key}")
    return POLICIES61[key](seed=seed, lr=lr, eps=eps)

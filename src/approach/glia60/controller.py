"""FSCCL-60 controller: same real H6 hooks, R41-R60 policy builder."""
from __future__ import annotations

from ..glia40.controller import Glia40Controller
from .policies import build_policy60


class Glia60Controller(Glia40Controller):
    """Reuse the audited FSCCL-40 hook path with a separate policy registry."""

    def __init__(self, arm: str, seed: int = 0, log_path: str = "",
                 lr: float = 0.02, eps: float = 0.35, grad_every: int = 4):
        super().__init__(
            arm=arm,
            seed=seed,
            log_path=log_path,
            lr=lr,
            eps=eps,
            grad_every=grad_every,
            policy_builder=build_policy60,
        )

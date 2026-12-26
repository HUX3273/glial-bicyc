# -*- coding: utf-8 -*-
"""C063: drift-ratio parameter anchor (DRA) on the H6-AR backbone.

H6-AR's stability mechanisms all act in feature/state space (routed
bidirectional distillation, LEBT spectral gates, APG old-class projector,
QMC-GC Gaussian transport).  None of them bounds the backbone's *parameter-space*
displacement between two task boundaries, although the boundary map A_g must
model exactly that displacement when it transports the stored old-class
Gaussians, and every hop re-estimates it through a nonlinear pushforward.

C063 adds a self-calibrated quadratic anchor on the backbone parameters:

    L_DRA(theta) = (rho / 2) * ||theta - theta^(t)||_2^2 / d_t

where theta^(t) is the backbone at the start of the current task and

    r_t = ||theta^(t) - theta^(t-1)||_2 / ||theta^(t-1)||_2,
    d_t = r_t * ||theta^(t)||_2

is the *observed* absolute drift scale of the immediately preceding task.
With rho = 0.5 the restoring-gradient norm at displacement d_t is exactly rho,
i.e. half of the clipped data-gradient norm (the optimizer clips the full
parameter gradient to 1.0).  No absolute weight-space radius, step size, task
index, protocol label, label, future state or held-out data enters.

The module is pure PyTorch, deterministic and RNG-free.  It is inert unless
H6InvariantConfig.use_drift_ratio_anchor is enabled (H6-AR only).
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional

import torch


class DriftRatioAnchor:
    """Self-calibrated parameter-space drift anchor for the H6-AR backbone."""

    def __init__(self, rho: float = 0.5, eps: float = 1e-12,
                 min_radius: float = 1e-8):
        self.rho = float(rho)
        self.eps = float(eps)
        self.min_radius = float(min_radius)
        if not math.isfinite(self.rho) or self.rho < 0.0:
            raise ValueError(f"rho must be finite and >= 0, got {rho!r}")
        if not math.isfinite(self.eps) or self.eps <= 0.0:
            raise ValueError(f"eps must be finite and > 0, got {eps!r}")
        if not math.isfinite(self.min_radius) or self.min_radius <= 0.0:
            raise ValueError(f"min_radius must be finite and > 0, got {min_radius!r}")
        self.prev_params: Optional[List[torch.Tensor]] = None
        self.prev_norm2: Optional[float] = None
        self.radius: Optional[float] = None   # d_t (absolute displacement units)
        self.drift: Optional[float] = None    # r_t (relative drift)
        self.task: Optional[int] = None
        self.penalty_calls: int = 0
        self.last_penalty: float = 0.0

    @staticmethod
    def _trainable_params(model) -> List[torch.Tensor]:
        return [p for p in model.parameters() if p.requires_grad]

    @torch.no_grad()
    def observe_task_start(self, model, task: int) -> Dict[str, object]:
        """Measure the just-finished task's drift and re-anchor to theta^(t).

        Called once at the start of every task, before any optimizer step of
        that task.  ``prev_params`` holds theta^(t-1), ``model`` holds
        theta^(t); their relative distance is the drift r_t of task t-1, and
        d_t = r_t * ||theta^(t)|| is the reference displacement used by the
        penalty during task t.  At the very first call (task 0) there is no
        reference yet, so ``drift``/``radius`` stay None and the penalty is
        inactive for that task.
        """
        params = self._trainable_params(model)
        norm2 = float(sum(float(p.detach().pow(2).sum().item()) for p in params))
        drift: Optional[float] = None
        if self.prev_params is not None and self.prev_norm2 is not None:
            if len(params) != len(self.prev_params):
                raise RuntimeError(
                    "C063 drift anchor parameter count changed between tasks: "
                    f"{len(params)} != {len(self.prev_params)}")
            diff2 = float(sum(
                float((p.detach() - q.detach().to(device=p.device, dtype=p.dtype)).pow(2).sum().item())
                for p, q in zip(params, self.prev_params)))
            denom = max(float(self.prev_norm2), self.eps)
            drift = math.sqrt(max(diff2, 0.0) / denom)
            self.drift = float(drift)
            self.radius = float(max(drift * math.sqrt(max(norm2, self.eps)),
                                    self.min_radius))
        else:
            self.drift = None
            self.radius = None
        self.task = int(task)
        self.prev_params = [p.detach().clone() for p in params]
        self.prev_norm2 = float(norm2)
        self.last_penalty = 0.0
        return {
            "task": int(task),
            "drift": self.drift,
            "radius": self.radius,
            "prev_norm2": self.prev_norm2,
            "rho": self.rho,
        }

    def penalty(self, model, active: bool = True) -> Optional[torch.Tensor]:
        """Return the scalar penalty tensor, or None when inactive.

        ``penalty = 0.5 * rho * ||theta - theta^(t)||^2 / d_t`` with the
        reference theta^(t) detached.  Returns None when ``active`` is False,
        when rho <= 0, or before the first drift observation.
        """
        if (not active) or self.rho <= 0.0 or self.radius is None \
                or self.prev_params is None:
            return None
        params = self._trainable_params(model)
        if len(params) != len(self.prev_params):
            raise RuntimeError(
                "C063 drift anchor parameter count changed: "
                f"{len(params)} != {len(self.prev_params)}")
        sq = None
        for p, p0 in zip(params, self.prev_params):
            d = p - p0.detach().to(device=p.device, dtype=p.dtype)
            term = d.pow(2).sum()
            sq = term if sq is None else sq + term
        if sq is None:
            return None
        pen = 0.5 * self.rho * sq / (float(self.radius) + self.eps)
        self.penalty_calls += 1
        self.last_penalty = float(pen.detach().item())
        return pen

    def state(self) -> Dict[str, object]:
        return {
            "task": self.task,
            "rho": self.rho,
            "drift": self.drift,
            "radius": self.radius,
            "penalty_calls": int(self.penalty_calls),
            "last_penalty": float(self.last_penalty),
        }

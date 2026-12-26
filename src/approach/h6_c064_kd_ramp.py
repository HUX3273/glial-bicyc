# -*- coding: utf-8 -*-
"""C064: within-task linear ramp of the LEBT routed distillation anchor.

H6-AR applies the routed bidirectional distillation term (L_new2old +
L_old2new + cycle terms + pair term) at constant relative strength from the
first optimizer step of every LEBT-active task, while the backbone still equals
old_model, the distiller/adapter MLPs are freshly initialised and the learning
rate is at its largest.  The stability gradient therefore competes with the
new-task CE gradient exactly during the high-LR acquisition phase.

C064 scales the whole routed KD term by a parameter-free linear epoch ramp

    m(e) = floor + (1 - floor) * e / (N - 1),   floor = 0.5, N = nepochs

so that the anchor is at half strength at epoch 0 and at full strength at the
final epoch.  Because the optimizer multiplies both the CE gradient and the KD
term by the same learning rate, the per-step relative KD/CE weight is exactly
m(e) * lam_bi; the ramp only shifts the acquisition/consolidation balance
across the task.  The schedule is defined on the epoch fraction, the same
convention as the backbone LR milestones, so it is identical across P0/P3 and
10/30/200ep.  Pure functions, no RNG, no data, no state.
"""
from __future__ import annotations

from typing import Dict, Optional


def kd_ramp_multiplier(epoch: int, nepochs: int, floor: float = 0.5) -> float:
    """Linear epoch-fraction ramp from ``floor`` (epoch 0) to 1.0 (last epoch).

    ``epoch`` is clamped into ``[0, nepochs - 1]``; ``nepochs <= 1`` returns
    1.0.  ``floor`` must lie in [0, 1].  The value is bounded in [floor, 1].
    """
    floor = float(floor)
    if not (0.0 <= floor <= 1.0):
        raise ValueError(f"kd_ramp_floor must be in [0,1], got {floor!r}")
    n = int(nepochs)
    if n <= 1:
        return 1.0
    e = min(max(int(epoch), 0), n - 1)
    frac = float(e) / float(n - 1)
    return float(floor + (1.0 - floor) * frac)


class KDRampTracker:
    """Per-task telemetry accumulator for the ramp multiplier."""

    def __init__(self, floor: float = 0.5):
        self.floor = float(floor)
        self.calls: int = 0
        self.min: Optional[float] = None
        self.max: Optional[float] = None
        self.sum: float = 0.0
        self.last: Optional[float] = None

    def reset(self) -> None:
        self.calls = 0
        self.min = None
        self.max = None
        self.sum = 0.0
        self.last = None

    def observe(self, value: float) -> float:
        v = float(value)
        self.calls += 1
        self.last = v
        self.sum += v
        self.min = v if self.min is None else min(self.min, v)
        self.max = v if self.max is None else max(self.max, v)
        return v

    def summary(self) -> Dict[str, object]:
        return {
            "calls": int(self.calls),
            "min": self.min,
            "max": self.max,
            "mean": (float(self.sum) / float(self.calls)) if self.calls else None,
            "last": self.last,
            "floor": float(self.floor),
        }

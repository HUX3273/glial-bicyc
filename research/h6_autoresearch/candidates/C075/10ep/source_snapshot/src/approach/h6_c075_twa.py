# -*- coding: utf-8 -*-
"""C075 BTWA — boundary-installed backbone tail weight averaging.

The H6-AR training loop freezes the last SGD iterate of the backbone at every
task boundary.  This module provides a protocol-generic, budget-relative
state-transition helper: average the floating backbone state over the final
low-LR tail of epochs and install that average in place at the task boundary,
before newborn prototype creation and boundary transport.

The helper is intentionally small and pure where possible:
  * ``tail_average_window(nepochs)`` defines the relative tail window;
  * ``StateAverageAccumulator`` accumulates floating state-dict entries in
    float64 on CPU and retains non-floating buffers from the last snapshot;
  * ``relative_state_delta`` measures how far the averaged state moved from
    the last iterate (telemetry);
  * ``flag_enabled`` is gated by the H6InvariantConfig flag and the
    ``GLIA_H6_TWA=0`` environment kill switch.
"""
from __future__ import annotations

import math
import os

import torch

ENV_FLAG = "GLIA_H6_TWA"
TAIL_FRAC = 0.10
MIN_TAIL_EPOCHS = 2


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the BTWA flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_backbone_tail_weight_average", False))


def tail_average_window(nepochs, frac: float = TAIL_FRAC,
                        min_epochs: int = MIN_TAIL_EPOCHS):
    """Return ``(start_epoch, tail_epochs)`` for an epoch budget.

    The tail is the last ``max(min_epochs, ceil(frac * N))`` epochs, clamped
    to ``[1, N]``.  It depends only on the task-local epoch budget; no task
    index, class count or protocol literal enters.
    """
    n = int(nepochs)
    if n <= 0:
        return 0, 0
    if n == 1:
        return 0, 1
    tail = max(int(min_epochs), int(math.ceil(float(frac) * n)))
    tail = max(1, min(n, tail))
    return n - tail, tail


class StateAverageAccumulator:
    """Exact equal-weight accumulator over model ``state_dict`` snapshots."""

    def __init__(self):
        self._sums = {}
        self._last_nonfloat = {}
        self._meta = {}
        self._order = []
        self.count = 0

    def update(self, state_dict):
        """Accumulate one full state-dict snapshot (e.g. end of an epoch)."""
        if not state_dict:
            raise ValueError("StateAverageAccumulator.update got an empty state_dict")
        seen = set()
        for key, value in state_dict.items():
            key = str(key)
            if key not in self._meta:
                self._order.append(key)
            t = value.detach()
            if t.is_floating_point():
                acc = t.to(device="cpu", dtype=torch.float64)
                if key not in self._sums:
                    self._sums[key] = acc.clone()
                else:
                    if tuple(self._sums[key].shape) != tuple(acc.shape):
                        raise ValueError(
                            "shape changed for %s: %s -> %s" % (
                                key, tuple(self._sums[key].shape), tuple(acc.shape)))
                    self._sums[key] = self._sums[key] + acc
            else:
                self._last_nonfloat[key] = t.to("cpu").clone()
            self._meta[key] = (tuple(t.shape), t.dtype, t.device)
            seen.add(key)
        if self.count > 0 and seen != set(self._order):
            raise ValueError("state_dict keys changed across snapshots")
        self.count += 1

    def average_state_dict(self):
        """Materialize the equal-weight average on each entry's last device."""
        if self.count <= 0:
            raise RuntimeError("StateAverageAccumulator is empty")
        out = {}
        for key in self._order:
            shape, dtype, device = self._meta[key]
            if key in self._sums:
                avg = (self._sums[key] / float(self.count)).to(
                    device=device, dtype=dtype).contiguous()
            else:
                avg = self._last_nonfloat[key].to(
                    device=device, dtype=dtype).contiguous()
            if tuple(avg.shape) != shape:
                raise RuntimeError("averaged shape mismatch for %s" % key)
            out[key] = avg
        return out

    def apply_averaged_state_(self, model):
        """Copy the averaged values into ``model`` in place; return the dict."""
        avg = self.average_state_dict()
        current = model.state_dict()
        if set(avg.keys()) != set(current.keys()):
            missing = sorted(set(current.keys()) - set(avg.keys()))
            extra = sorted(set(avg.keys()) - set(current.keys()))
            raise RuntimeError(
                "state_dict key mismatch: missing=%r extra=%r" % (missing[:5], extra[:5]))
        with torch.no_grad():
            for key, target in current.items():
                value = avg[key]
                if tuple(target.shape) != tuple(value.shape):
                    raise RuntimeError(
                        "shape mismatch for %s: target=%s value=%s" % (
                            key, tuple(target.shape), tuple(value.shape)))
                target.copy_(value.to(device=target.device, dtype=target.dtype))
        return avg


def relative_state_delta(reference_state, candidate_state) -> float:
    """Relative L2 change over floating state entries (float64 CPU math)."""
    num = 0.0
    den = 0.0
    for key, ref in reference_state.items():
        if not ref.is_floating_point():
            continue
        if key not in candidate_state:
            raise RuntimeError("candidate state missing key %r" % key)
        cand = candidate_state[key]
        if tuple(cand.shape) != tuple(ref.shape):
            raise RuntimeError("shape mismatch for key %r" % key)
        a = ref.detach().to(device="cpu", dtype=torch.float64)
        b = cand.detach().to(device="cpu", dtype=torch.float64)
        diff = b - a
        num += float((diff * diff).sum())
        den += float((a * a).sum())
    if den <= 0.0:
        return 0.0
    return float(math.sqrt(num) / max(math.sqrt(den), 1e-12))

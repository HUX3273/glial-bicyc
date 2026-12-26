# -*- coding: utf-8 -*-
"""C066 (BNC): task-balanced cumulative BatchNorm running statistics.

State channel targeted
----------------------
The ResNet18 backbone normalises every channel with ``BatchNorm2d`` running
statistics.  PyTorch's default update is an exponential moving average

    r_k = (1 - m) r_{k-1} + m b_k ,   m = 0.1

whose effective memory is 1/m = 10 training batches.  A 10ep task sees 190
(P0: 5000 images / 256) or 90 (P3: 2500 images / 256) training batches, so by
each task boundary the previous task's statistics retain weight at most
0.9**90 ~ 7.6e-5 (P3) or 0.9**190 ~ 2e-9 (P0): the shared normalisation frame
used by ``model.eval()`` (prototype creation in ``create_distributions`` and
adaptation inputs in ``_adapt_routed``) and by evaluation is effectively reset
on every task.  That reset is a recency-biased frame change on top of the
weight drift whose accumulated effect the boundary transport ``A_g`` has to
absorb; and it feeds back into every stored old-class Gaussian that is pushed
through the boundary.

Mechanism
---------
Switch every running-statistics BatchNorm module of the backbone to PyTorch's
built-in cumulative moving average by setting ``momentum = None``.  The k-th
training forward then uses weight 1/k:

    r_k = ((k - 1) / k) r_{k-1} + (1 / k) b_k
        = (1 / k) * sum_{j=1..k} b_j

i.e. the running statistic is the exact arithmetic mean of every batch
statistic seen since the beginning of the run (the batch counter
``num_batches_tracked`` is persistent across task boundaries).  The estimator
is therefore batch-balanced over the whole history: every past batch keeps
weight 1/k forever instead of being forgotten exponentially.  (Tasks t >= 1
contribute the same number of batches within one protocol; task 0 uses the
rotation-augmented loader at batch 64 and therefore contributes more batches,
so it carries a larger fixed weight rather than being re-normalised per task.)
The per-boundary increment of the frame shrinks as O(1/k) instead of
resetting; the old task statistics are never erased.

Properties
----------
  * no new parameters, no task index, no protocol label, no RNG, no future
    information: the estimator depends only on the observed batches;
  * training-mode forward arithmetic is unchanged (BatchNorm normalises with
    batch statistics in train mode); only the eval-mode running statistics
    (and therefore the prototype/evaluation frame) change;
  * idempotent and fail-closed activation helper (counts eligible layers);
  * flag off -> nothing is touched (parent path bit-identical).
"""
from __future__ import annotations

from typing import Dict

import torch
from torch import nn


def _is_running_stat_bn(module: nn.Module) -> bool:
    return (isinstance(module, nn.modules.batchnorm._BatchNorm)
            and bool(getattr(module, "track_running_stats", False)))


def enable_cumulative_bn_stats(model: nn.Module) -> Dict[str, object]:
    """Switch every running-stat BatchNorm module to cumulative averaging.

    Idempotent: modules already at ``momentum = None`` are counted but not
    re-changed.  Returns a small activation record (eligible layers, layers
    with momentum None after the call, number changed by this call, names).
    """
    eligible = 0
    changed = []
    for name, mod in model.named_modules():
        if _is_running_stat_bn(mod):
            eligible += 1
            if mod.momentum is not None:
                mod.momentum = None
                changed.append(name)
    none_layers = sum(1 for _, mod in model.named_modules()
                      if _is_running_stat_bn(mod) and mod.momentum is None)
    return {
        "eligible_layers": int(eligible),
        "momentum_none_layers": int(none_layers),
        "changed_layers": int(len(changed)),
        "changed_names": list(changed),
    }


def snapshot_bn_stats(model: nn.Module) -> Dict[str, Dict[str, object]]:
    """Detached float32 snapshot of every running-stat BatchNorm module."""
    snap: Dict[str, Dict[str, object]] = {}
    for name, mod in model.named_modules():
        if _is_running_stat_bn(mod):
            nbt = getattr(mod, "num_batches_tracked", None)
            snap[name] = {
                "mean": mod.running_mean.detach().float().clone(),
                "var": mod.running_var.detach().float().clone(),
                "nbt": int(nbt.item()) if nbt is not None else 0,
            }
    return snap


def bn_stat_change(prev: Dict[str, Dict[str, object]],
                   curr: Dict[str, Dict[str, object]]) -> Dict[str, float]:
    """Relative L2 change of running mean / var between two snapshots.

    For each layer: ||mu_curr - mu_prev|| / (||mu_prev|| + eps) and likewise
    for the variance.  Also reports the maximum ``num_batches_tracked`` and the
    number of training batches elapsed (difference of the maxima).
    """
    mean_rels = []
    var_rels = []
    nbt_prev_max = 0
    nbt_curr_max = 0
    for name, cur in curr.items():
        p = prev.get(name) if prev else None
        if p is None:
            continue
        nbt_curr_max = max(nbt_curr_max, int(cur.get("nbt", 0)))
        nbt_prev_max = max(nbt_prev_max, int(p.get("nbt", 0)))
        dm = float((cur["mean"] - p["mean"]).norm())
        vm = float(p["mean"].norm()) + 1e-12
        dv = float((cur["var"] - p["var"]).norm())
        vv = float(p["var"].norm()) + 1e-12
        mean_rels.append(dm / vm)
        var_rels.append(dv / vv)
    if not mean_rels:
        return {
            "layers_compared": 0,
            "mean_rel_mean": 0.0, "mean_rel_max": 0.0,
            "var_rel_mean": 0.0, "var_rel_max": 0.0,
            "num_batches_tracked_max": int(nbt_curr_max),
            "batches_delta_max": 0,
        }
    return {
        "layers_compared": int(len(mean_rels)),
        "mean_rel_mean": float(sum(mean_rels) / len(mean_rels)),
        "mean_rel_max": float(max(mean_rels)),
        "var_rel_mean": float(sum(var_rels) / len(var_rels)),
        "var_rel_max": float(max(var_rels)),
        "num_batches_tracked_max": int(nbt_curr_max),
        "batches_delta_max": int(nbt_curr_max - nbt_prev_max),
    }


class BNCTracker:
    """Per-task telemetry accumulator for the cumulative BN statistics."""

    def __init__(self):
        self.reset()

    def reset(self) -> None:
        self.tasks = 0
        self.layers = 0
        self.last_mean_rel = None
        self.last_var_rel = None
        self.mean_rel_sum = 0.0
        self.var_rel_sum = 0.0
        self.max_mean_rel = 0.0
        self.max_var_rel = 0.0
        self.nbt_max = 0

    def observe(self, activation: Dict[str, object],
                change: Dict[str, float]) -> None:
        self.tasks += 1
        self.layers = int(activation.get("momentum_none_layers", self.layers))
        self.last_mean_rel = float(change.get("mean_rel_mean", 0.0))
        self.last_var_rel = float(change.get("var_rel_mean", 0.0))
        self.mean_rel_sum += self.last_mean_rel
        self.var_rel_sum += self.last_var_rel
        self.max_mean_rel = max(self.max_mean_rel, float(change.get("mean_rel_max", 0.0)))
        self.max_var_rel = max(self.max_var_rel, float(change.get("var_rel_max", 0.0)))
        self.nbt_max = max(self.nbt_max, int(change.get("num_batches_tracked_max", 0)))

    def summary(self) -> Dict[str, object]:
        return {
            "tasks": int(self.tasks),
            "cumulative_layers": int(self.layers),
            "mean_rel_sum": float(self.mean_rel_sum),
            "var_rel_sum": float(self.var_rel_sum),
            "max_mean_rel": float(self.max_mean_rel),
            "max_var_rel": float(self.max_var_rel),
            "num_batches_tracked_max": int(self.nbt_max),
        }

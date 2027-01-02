# -*- coding: utf-8 -*-
"""C140 VGR — validation-gated boundary refit (held-out pair early stopping).

Scientific object
-----------------
The H6-AR boundary transport map ``A_g`` is a 64 -> 2048 -> 64 GELU MLP refit
at every task boundary on the current task's training pairs
``(z_old(x), z_new(x))`` for ``nepochs // 2`` epochs of clipped SGD.  The refit
budget therefore grows linearly with the training budget: 5 epochs (45 P3 / 95
P0 steps) at 10ep, 15 epochs at 30ep and 100 epochs (900 / 1900 steps) at
200ep.  The adapter has ~130k parameters and the boundary offers only 2500
(P3) / 4500 (P0) training pairs, so the refit is the only component whose
*optimisation budget* grows by 6.7x between the 30ep confirmation stage and
the 200ep acceptance stage while the data do not.

The transport map is fitted on the *newborn* support only and then applied to
every stored old-class Gaussian (the support mismatch the architecture note
names).  An adapter that has started to memorise the training pairs is an
interpolating map whose behaviour off the training support is uncontrolled, so
at long budgets it can drag old prototypes into the newborn region (the
newborn->old capture measured in C074 200ep telemetry: 13.4% at stage 1 ->
42-50% at stages 15-19).  Conversely C116 showed that at 10ep the refit is
*underfit*: one extra epoch lifted all six 10ep deltas.

Mechanism
---------
Use the task's own held-out validation split (``val_loader``, already passed
to ``adapt_distributions``; unseen by the CE and by the backbone) to monitor
the deployed map's *pair generalisation* epoch by epoch, and stop the refit at
the epoch whose held-out pair-MSE is minimal when (and only when) a
generalisation gap is actually observed:

    tr_e = epoch mean of the training pair loss  (the same MSE term the
           parent refit minimises, averaged over the epoch),
    va_e = mean || A_g(z_old(x)) - z_new(x) ||^2   on the task's val split,
    gap_e = (va_e - tr_e) / max(va_e, eps) ,
    best  = min_{e' <= e} va_{e'} .

Stop after epoch ``e`` (and restore the best-``va`` adapter state) iff
``e + 1 < total_epochs`` and ``e + 1 >= MIN_EPOCHS`` and the held-out MSE has
not improved for ``PATIENCE`` consecutive epochs and ``gap_e > GAP_TOL``.
Otherwise the parent schedule runs to completion unchanged.  The held-out
evaluation indexes the validation dataset directly (deterministic val
transform, no DataLoader iterator, no worker seeding), so the global RNG
stream is untouched.

Properties
----------
1. Self-gating / horizon-adaptive: with no measurable generalisation gap
   (short budgets, where the refit is underfit) the rule never fires and the
   deployed adapter is bit-identical to the parent; at long budgets it can
   only *shorten* an overfitting refit and restore a lower-held-out-loss
   state.
2. Uses only the task's own training and validation splits, the same pair
   objective the parent refit minimises, and no labels beyond the current
   task, no task index, no protocol literal, no tuned dose.
3. No loss, no optimizer, no learning rate, no state write and no readout
   change: only the stopping epoch of the existing refit loop and, when it
   fires, the checkpoint selected by held-out pair-MSE.

The module exposes ``flag_enabled`` so the mechanism switches on only through
the H6-AR ``H6InvariantConfig`` flag (disable in tests with GLIA_H6_VGR=0).
"""
from __future__ import annotations

import math
import os
from typing import Dict

import torch

ENV_FLAG = "GLIA_H6_VGR"
MIN_EPOCHS = 3
PATIENCE = 2
GAP_TOL = 0.05
REL_TOL = 1e-3
_EPS = 1e-12


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the VGR flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_val_gated_refit_early_stop", False))


def make_static_batches(dataset, batch_size=256, max_items=None):
    """Deterministic, RNG-free batches of transformed images from a dataset.

    Indexes the dataset directly (no ``DataLoader`` iterator, which would draw
    a base seed from the global RNG even with zero workers).  ``max_items``
    limits the set to an evenly strided subset.  Accepts datasets whose items
    are ``(image, label)`` tuples or plain image tensors.
    """
    n = int(len(dataset))
    if n <= 0:
        return []
    idx = list(range(n))
    if max_items is not None and n > int(max_items):
        stride = max(1, n // int(max_items))
        idx = list(range(0, n, stride))[: int(max_items)]
    batches = []
    bs = max(1, int(batch_size))
    for i in range(0, len(idx), bs):
        chunk = idx[i:i + bs]
        items = []
        for j in chunk:
            item = dataset[j]
            items.append(item[0] if isinstance(item, (tuple, list)) else item)
        batches.append(torch.stack([torch.as_tensor(x) for x in items], dim=0))
    return batches


@torch.no_grad()
def pair_mse(map_fn, old_model, model, batches, device):
    """Mean squared pair error || map_fn(z_old(x)) - z_new(x) ||^2 / dim."""
    total = 0.0
    n = 0
    for batch in batches:
        images = batch[0] if isinstance(batch, (tuple, list)) else batch
        images = images.to(device, non_blocking=True)
        z_old = old_model(images).detach().float()
        z_new = model(images).detach().float()
        pred = map_fn(z_old).detach().float()
        total += float(((pred - z_new) ** 2).sum())
        n += int(z_new.numel())
    return total / float(max(n, 1))


class RefitGate:
    """Per-boundary held-out early-stopping state for one adapter refit."""

    def __init__(self, adapter, map_fn, old_model, model, val_batches,
                 device, total_epochs, task=0):
        self.adapter = adapter
        self.map_fn = map_fn
        self.old_model = old_model
        self.model = model
        self.val_batches = val_batches
        self.device = device
        self.total_epochs = int(max(1, total_epochs))
        self.task = int(task)
        self.best_val = float("inf")
        self.best_epoch = -1
        self.best_state = None
        self.bad = 0
        self.stopped = False
        self.epochs_run = 0
        self.history = []
        self.last_gap = 0.0
        self.last_val = 0.0
        self.last_train = 0.0

    def _snapshot(self):
        return {k: v.detach().clone() for k, v in self.adapter.state_dict().items()}

    def observe(self, epoch: int, train_mse: float) -> Dict[str, float]:
        """Measure held-out pair MSE after ``epoch`` and decide to stop."""
        epoch = int(epoch)
        self.epochs_run = epoch + 1
        va = pair_mse(self.map_fn, self.old_model, self.model, self.val_batches,
                      self.device)
        tr = float(train_mse)
        gap = (va - tr) / max(va, _EPS) if (math.isfinite(va) and math.isfinite(tr)) else 0.0
        self.last_val = float(va)
        self.last_train = tr
        self.last_gap = float(gap)
        if va < self.best_val * (1.0 - REL_TOL) or self.best_epoch < 0:
            self.best_val = float(va)
            self.best_epoch = int(epoch)
            self.best_state = self._snapshot()
            self.bad = 0
        else:
            self.bad += 1
        stop = False
        if (not self.stopped
                and (epoch + 1) < self.total_epochs
                and (epoch + 1) >= MIN_EPOCHS
                and self.bad >= PATIENCE
                and gap > GAP_TOL
                and self.best_state is not None):
            self.stopped = True
            stop = True
            try:
                self.adapter.load_state_dict(self.best_state, strict=True)
            except Exception:
                self.stopped = False
                stop = False
        rec = {"epoch": float(epoch), "val_mse": float(va), "train_mse": tr,
               "gap": float(gap), "best_val": float(self.best_val),
               "best_epoch": float(self.best_epoch), "bad": float(self.bad),
               "stop": bool(stop)}
        self.history.append(rec)
        return rec

    def stats(self) -> Dict[str, float]:
        gaps = [r["gap"] for r in self.history]
        return {
            "vgr_active": 1.0,
            "vgr_total_epochs": float(self.total_epochs),
            "vgr_epochs_run": float(self.epochs_run),
            "vgr_stopped_early": 1.0 if self.stopped else 0.0,
            "vgr_best_epoch": float(max(self.best_epoch, 0)),
            "vgr_best_val_mse": float(self.best_val) if math.isfinite(self.best_val) else 0.0,
            "vgr_final_val_mse": float(self.last_val),
            "vgr_final_train_mse": float(self.last_train),
            "vgr_gap_last": float(self.last_gap),
            "vgr_gap_max": float(max(gaps)) if gaps else 0.0,
            "vgr_val_evals": float(len(self.history)),
            "vgr_val_batches": float(len(self.val_batches)),
            "vgr_applied": 1.0 if self.stopped else 0.0,
        }


def telemetry_record(stats: Dict[str, float], task: int, phase: str = "boundary") -> dict:
    rec = {"event": "h6_c140_vgr", "phase": str(phase), "task": int(task)}
    rec.update({k: float(v) for k, v in stats.items()})
    return rec

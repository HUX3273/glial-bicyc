# -*- coding: utf-8 -*-
"""C116 HIBR — horizon-invariant convergence-gated boundary adapter refit.

Scientific object
-----------------
At every task boundary ``t > 0`` H6-AR fits the boundary transport map
``A_g`` (a 64 -> 2048 -> 64 GELU MLP, ~131k parameters) on the current task's
paired features ``(z_old(x), z_new(x))`` (2500 rows on P3, 5000 on P0).  The
refit loop is

    for epoch in range(self.nepochs // 2):

so the *boundary optimization size* is tied to the *global training budget*:
5 epochs at 10ep, 15 at 30ep, 100 at 200ep (45 / 135 / 900 optimizer steps on
P3; 95 / 285 / 1900 on P0).  The same boundary operator is therefore fitted
to wildly different effective capacity across the budget ladder.  Because the
fitted map is then applied to *out-of-support* stored old-class Gaussians, an
over-fitted boundary map (200ep: 100 epochs on a fixed 2500-row paired set)
degrades the extrapolation that the whole memory transport depends on, while
at 10ep the 5-epoch fit may still be short of its own optimum.  This is the
"per-boundary update size" axis of mechanism generalisation: the boundary
operator should be fit to the same *convergence state*, not to a budget-
proportional epoch count.

Mechanism
---------
Replace the budget-proportional epoch count with a fixed, horizon-invariant
budget cap plus a plateau stopping rule on the boundary refit objective:

    E_cap = refit_gate_max_epochs (6), independent of nepochs / protocol / size
    stop after epoch e when e >= min_epochs (3) and the relative improvement of
    the epoch-mean refit loss over the previous epoch stays below rel_tol
    (0.01) for ``patience`` (2) consecutive epochs, or at e == E_cap.

The rule uses only the refit loss already computed in the loop; no labels,
task index, protocol literal, held-out data or new loss term enters.  With
the flag off the parent loop bound ``nepochs // 2`` is used bit-for-bit; with
the flag on the boundary fit is capped at the same 6 epochs on every budget
(10ep: 5 -> up to 6; 30ep: 15 -> up to 6; 200ep: 100 -> up to 6), so the
boundary operator's optimization size no longer scales with the training
horizon.  The adapter LR schedule milestones (30, 60, 90 epochs) then never
fire inside the refit, which is itself consistent across budgets.
"""
from __future__ import annotations

import math
import os
from typing import Dict, List, Optional

ENV_FLAG = "GLIA_H6_C116"

DEFAULT_MIN_EPOCHS = 3
DEFAULT_MAX_EPOCHS = 6
DEFAULT_REL_TOL = 0.01
DEFAULT_PATIENCE = 2


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the C116 flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_convergence_gated_refit", False))


def gate_params(cfg):
    """Read ``(min_epochs, max_epochs, rel_tol, patience)`` from the config."""
    mn = int(getattr(cfg, "refit_gate_min_epochs", DEFAULT_MIN_EPOCHS))
    mx = int(getattr(cfg, "refit_gate_max_epochs", DEFAULT_MAX_EPOCHS))
    tol = float(getattr(cfg, "refit_gate_rel_tol", DEFAULT_REL_TOL))
    pat = int(getattr(cfg, "refit_gate_patience", DEFAULT_PATIENCE))
    return mn, mx, tol, pat


def refit_epoch_budget(nepochs: int, enabled: bool,
                       max_epochs: int = DEFAULT_MAX_EPOCHS) -> int:
    """Parent loop bound is ``nepochs // 2``; when the gate is enabled the loop
    is bounded by the fixed horizon-invariant cap ``max_epochs``."""
    if not enabled:
        return int(nepochs) // 2
    return int(max_epochs)


class RefitStoppingGate:
    """Plateau stopping rule over epoch-mean boundary refit losses.

    Fail-closed behaviour: a non-finite epoch loss never counts as a plateau
    (it resets the low-improvement streak) and the loop simply runs to the
    fixed cap.  ``stopped_early`` is True only when the plateau rule (not the
    cap) ended the loop.
    """

    def __init__(self, min_epochs: int = DEFAULT_MIN_EPOCHS,
                 max_epochs: int = DEFAULT_MAX_EPOCHS,
                 rel_tol: float = DEFAULT_REL_TOL,
                 patience: int = DEFAULT_PATIENCE):
        if int(min_epochs) < 1 or int(max_epochs) < int(min_epochs):
            raise ValueError(
                f"invalid refit gate budget: min={min_epochs} max={max_epochs}")
        if float(rel_tol) < 0.0 or int(patience) < 1:
            raise ValueError(
                f"invalid refit gate rule: rel_tol={rel_tol} patience={patience}")
        self.min_epochs = int(min_epochs)
        self.max_epochs = int(max_epochs)
        self.rel_tol = float(rel_tol)
        self.patience = int(patience)
        self.history: List[Optional[float]] = []
        self.epochs_run = 0
        self.stopped_early = False
        self.low_streak = 0
        self.first_loss: Optional[float] = None
        self.last_loss: Optional[float] = None
        self.best_loss: Optional[float] = None

    def observe(self, mean_loss: float) -> bool:
        """Record one epoch-mean loss; return True iff the loop should stop."""
        self.epochs_run += 1
        try:
            v = float(mean_loss)
        except (TypeError, ValueError):
            v = float("nan")
        if not math.isfinite(v):
            self.low_streak = 0
            self.history.append(None)
            return self.epochs_run >= self.max_epochs
        self.history.append(v)
        if self.first_loss is None:
            self.first_loss = v
        self.last_loss = v
        self.best_loss = v if self.best_loss is None else min(self.best_loss, v)
        if self.epochs_run >= self.max_epochs:
            return True
        if self.epochs_run >= self.min_epochs and len(self.history) >= 2:
            prev = self.history[-2]
            if prev is not None and abs(prev) > 1e-12:
                rel = (prev - v) / max(abs(prev), 1e-12)
                if rel < self.rel_tol:
                    self.low_streak += 1
                else:
                    self.low_streak = 0
                if self.low_streak >= self.patience:
                    self.stopped_early = True
                    return True
        return False

    def rel_gain(self) -> float:
        if self.first_loss is None or self.last_loss is None:
            return 0.0
        return float((self.first_loss - self.last_loss)
                     / max(abs(self.first_loss), 1e-12))

    def summary(self) -> Dict[str, float]:
        return {
            "epochs_run": int(self.epochs_run),
            "max_epochs": int(self.max_epochs),
            "stopped_early": bool(self.stopped_early),
            "first_loss": float(self.first_loss) if self.first_loss is not None else 0.0,
            "last_loss": float(self.last_loss) if self.last_loss is not None else 0.0,
            "best_loss": float(self.best_loss) if self.best_loss is not None else 0.0,
            "rel_gain": self.rel_gain(),
        }


def build_gate(cfg) -> Optional[RefitStoppingGate]:
    """Return a gate when the flag is enabled, else None (parent path)."""
    if not flag_enabled(cfg):
        return None
    mn, mx, tol, pat = gate_params(cfg)
    return RefitStoppingGate(mn, mx, tol, pat)


def telemetry_record(gate: RefitStoppingGate, budget: int, task: int = 0) -> Dict[str, float]:
    """Numeric telemetry record (event starts with ``h6_``; aggregated by the
    Controller's ``diag_counts`` as maxima)."""
    return {
        "event": "h6_c116_refit_gate",
        "phase": "boundary_refit",
        "task": int(task),
        "c116_gate_active": 1,
        "c116_refit_epochs_run": int(gate.epochs_run),
        "c116_refit_epochs_cap": int(budget),
        "c116_refit_stopped_early": int(bool(gate.stopped_early)),
        "c116_refit_first_loss": float(gate.first_loss) if gate.first_loss is not None else 0.0,
        "c116_refit_last_loss": float(gate.last_loss) if gate.last_loss is not None else 0.0,
        "c116_refit_best_loss": float(gate.best_loss) if gate.best_loss is not None else 0.0,
        "c116_refit_rel_gain": float(gate.rel_gain()),
    }

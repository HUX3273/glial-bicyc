"""Helpers for carrying H6 adapter scheduler progress across task boundaries.

The adapter and its optimizer are rebuilt for each representation boundary.
The scheduler can still retain its cumulative progress so its existing
fit-epoch milestones describe the full sequence of boundary fits.
"""
from __future__ import annotations

from copy import deepcopy


def capture_scheduler_state(scheduler):
    """Return an independent snapshot of a torch scheduler's state."""
    return deepcopy(scheduler.state_dict())


def restore_scheduler_state(scheduler, state) -> bool:
    """Restore scheduler progress and its active LR onto a fresh optimizer.

    ``LRScheduler.load_state_dict`` restores scheduler bookkeeping but does not
    set the new optimizer's parameter-group learning rates. Restore both so the
    next boundary starts at the same point in the existing schedule.
    """
    if state is None:
        return False
    snapshot = deepcopy(state)
    scheduler.load_state_dict(snapshot)
    last_lrs = snapshot.get("_last_lr")
    groups = scheduler.optimizer.param_groups
    if last_lrs is None or len(last_lrs) != len(groups):
        raise ValueError("saved scheduler state does not match optimizer parameter groups")
    for group, lr in zip(groups, last_lrs):
        group["lr"] = float(lr)
    return True

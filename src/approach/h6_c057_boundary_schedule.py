"""C057 HRS: horizon-relative boundary A-map optimizer schedule.

The boundary-local adapter refit (``bicyc_lebt.Appr._adapt_routed`` and
``_adapt_unrouted_quadrature``) runs ``nepochs // 2`` epochs with a fresh SGD
optimizer.  The parent builder ``bicyc.Appr.get_adapter_optimizer`` uses the
fixed milestones ``(30, 60, 90)``, which are exactly ``0.3/0.6/0.9`` of the
200-epoch boundary horizon (``200 // 2 == 100``) written as absolute epoch
numbers.  At shorter budgets those milestones are never reached, so the refit
keeps the full initial learning rate for its whole horizon while the backbone
optimizer (``bicyc.Appr.get_optimizer``) uses the horizon-relative milestones
``(int(0.3 * n), int(0.6 * n), int(0.9 * n))``.

This module only computes the horizon-relative boundary milestones and the
analytic integrated learning-rate profile used for telemetry and tests.  It
contains no training logic and no state; all functions are pure.
"""
from __future__ import annotations

PARENT_MILESTONES = (30, 60, 90)
PARENT_GAMMA = 0.1
HORIZON_FRACTIONS = (0.3, 0.6, 0.9)


def boundary_epochs(nepochs) -> int:
    """Number of epochs of the boundary-local adapter refit."""
    return max(1, int(nepochs) // 2)


def boundary_milestones(nepochs):
    """Horizon-relative MultiStepLR milestones for the boundary refit.

    Uses the same integer convention as the backbone optimizer
    (``int(f * horizon)`` for ``f in (0.3, 0.6, 0.9)``) with the boundary
    horizon ``nepochs // 2``.  Milestones are clamped to ``[1, H]``,
    de-duplicated and kept ascending so that ``MultiStepLR`` is well defined
    for every budget.  At ``nepochs == 200`` the result is exactly the parent
    tuple ``(30, 60, 90)``.
    """
    horizon = boundary_epochs(nepochs)
    out = []
    for frac in HORIZON_FRACTIONS:
        step = int(float(frac) * horizon)
        step = max(1, min(horizon, step))
        if not out or step > out[-1]:
            out.append(step)
    return tuple(out)


def integrated_lr(milestones, epochs, lr0, gamma=PARENT_GAMMA) -> float:
    """Sum of the per-epoch learning rates over ``epochs`` epochs.

    Mirrors ``torch.optim.lr_scheduler.MultiStepLR``: during epoch ``e``
    (0-indexed) the rate is ``lr0 * gamma ** #{m in milestones : m <= e}``.
    """
    ms = tuple(sorted(int(m) for m in milestones))
    total = 0.0
    for epoch in range(max(0, int(epochs))):
        passed = sum(1 for m in ms if m <= epoch)
        total += float(lr0) * (float(gamma) ** passed)
    return float(total)


def schedule_summary(nepochs, lr_adapter) -> dict:
    """Analytic boundary schedule summary for one budget."""
    horizon = boundary_epochs(nepochs)
    ms = boundary_milestones(nepochs)
    lr0 = float(lr_adapter)
    integ = integrated_lr(ms, horizon, lr0)
    parent = integrated_lr(PARENT_MILESTONES, horizon, lr0)
    return {
        "boundary_epochs": int(horizon),
        "milestones": [int(m) for m in ms],
        "lr_adapter": lr0,
        "integrated_lr": float(integ),
        "parent_milestones": [int(m) for m in PARENT_MILESTONES],
        "parent_integrated_lr": float(parent),
        "dose_ratio_vs_parent": float(integ / parent) if parent > 0.0 else 1.0,
    }


def horizon_relative_enabled(cfg) -> bool:
    """True only when the H6 invariant config explicitly enables HRS."""
    return bool(cfg is not None and getattr(
        cfg, "use_horizon_relative_boundary_schedule", False))


def param_vector(module):
    """Flat float32 snapshot of a module's parameters (detached)."""
    import torch
    parts = [p.detach().reshape(-1).float() for p in module.parameters()]
    if not parts:
        return torch.zeros(0)
    return torch.cat(parts)


def param_update_norm(module, theta0) -> float:
    """Euclidean distance between the current parameters and a snapshot."""
    if theta0 is None:
        return 0.0
    cur = param_vector(module)
    if cur.numel() != theta0.numel() or cur.numel() == 0:
        return 0.0
    return float((cur - theta0.to(cur.device)).norm().item())

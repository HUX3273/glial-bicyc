# -*- coding: utf-8 -*-
"""C138 BCA - class-conditional (centroid) anchor decomposition.

Scientific object
-----------------
On LEBT-active tasks the only backbone-reaching distillation term is

    L_inst = (1/B) sum_i || D_g(z_new_i) - z_old_i ||^2 / S
           = MSE(D_g(z_new), z_old) ,

with D_g = LEBTSpectralTransport(distiller, P_D).  For the current batch's
labels y_i the residual r_i = D_g(z_new_i) - z_old_i decomposes orthogonally
into a class-conditional centroid component and a within-class component:

    r_i = rbar_{c(i)} + (r_i - rbar_{c(i)}) ,
    L_inst = L_cc + L_within ,
    L_cc     = (1/B) sum_i || rbar_{c(i)} ||^2 / S ,
    L_within = (1/B) sum_i || r_i - rbar_{c(i)} ||^2 / S ,

an exact identity (no approximation).  The deployed readout is a
class-conditional Gaussian classifier: it consumes class means and class
covariances, not instance-level coordinates.  L_cc is the part of the anchor
that constrains the class-conditional means the readout actually uses; the
within-class component L_within additionally pins every sample's deviation
from its class centroid to the previous model's deviation on the same image.
At 200ep the task-local CE saturates early (~87% train accuracy by epoch 20)
and the backbone spends ~170 further epochs in the anchor-dominated regime;
the within-class pin keeps the new task's within-class geometry tied to the
old frame while the CE has to fit the new classes in the remaining slack.

Mechanism
---------
Keep the full instance anchor for the distiller (its parameter gradient is
untouched for every dose) and scale only the *backbone's* within-class anchor
component by (1 - g):

    g(D)   = min(1, (D / 20)^2)            D = mastery-integrated CE epochs
    L_eff  = L_cc + (1 - g) * L_within(z_new)
                  + g * L_within(z_new.detach())

At g = 0: L_eff = L_inst (exact parent).  At g = 1: the backbone receives
only the class-conditional centroid anchor while the distiller still trains
on the full instance anchor, because L_within(z_new.detach()) is the same
function of the distiller parameters as L_within(z_new).  No task id, task
count, protocol literal or future information is used: labels are the current
batch's own CE targets and D comes from the task's own CE trajectory (tracked
by the base MGO module).

The module exposes ``flag_enabled`` so the mechanism switches on only through
the H6-AR ``H6InvariantConfig`` flag (disable in tests with GLIA_H6_BCA=0).
"""
from __future__ import annotations

import math
import os
from typing import Dict, Optional

import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_BCA"
D_SCALE = 20.0
_EPS = 1e-12


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the BCA flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_class_conditional_anchor", False))


def mastery_dose(D: float) -> float:
    """Quadratic mastery ramp g(D) = min(1, (D / 20)^2) in [0, 1]."""
    try:
        d = float(D)
    except Exception:
        return 0.0
    if not math.isfinite(d) or d <= 0.0:
        return 0.0
    return float(min(1.0, (d / float(D_SCALE)) ** 2))


def class_decomposition(res: torch.Tensor, targets: Optional[torch.Tensor]):
    """Exact orthogonal split of per-sample residuals into centroid + within.

    Returns ``(L_cc, L_within)`` in per-sample mean squared-norm units (i.e.
    ``mean_i ||.||^2``), or ``None`` when the inputs are unusable.
    """
    if res is None or res.ndim != 2:
        return None
    if targets is None:
        return None
    B, S = int(res.shape[0]), int(res.shape[1])
    if B < 2 or S < 1:
        return None
    try:
        t = targets.detach().reshape(-1).to(device=res.device, dtype=torch.long)
    except Exception:
        return None
    if int(t.numel()) != B:
        return None
    t = t - int(t.min().item())
    tmax = int(t.max().item()) + 1
    if tmax < 1 or tmax > B:
        return None
    cnt = torch.zeros(tmax, device=res.device, dtype=res.dtype)
    cnt.index_add_(0, t, torch.ones(B, device=res.device, dtype=res.dtype))
    sums = torch.zeros(tmax, S, device=res.device, dtype=res.dtype)
    sums.index_add_(0, t, res)
    means = sums / cnt.clamp_min(1.0).unsqueeze(1)
    r_cc = means[t]
    r_within = res - r_cc
    l_cc = (r_cc ** 2).sum(dim=1).mean()
    l_within = (r_within ** 2).sum(dim=1).mean()
    return l_cc, l_within


def anchor_loss(z_new: torch.Tensor, z_old: torch.Tensor, z_old_hat: torch.Tensor,
                D_g, targets: Optional[torch.Tensor], dose: float):
    """Return ``(L_eff, stats)`` in the parent anchor's MSE units.

    ``z_old_hat`` is ``D_g(z_new)`` already computed by the caller.  At
    ``dose <= 0`` the parent MSE is returned unchanged (exact pass-through).
    """
    S = float(max(1, int(z_old_hat.shape[-1])))
    l_inst = F.mse_loss(z_old_hat, z_old)
    stats: Dict[str, float] = {
        "ok": 0, "dose": float(dose), "l_inst": float(l_inst.detach()),
        "l_cc": 0.0, "l_within": 0.0, "within_share": 0.0, "removed_share": 0.0,
    }
    try:
        if dose is None or float(dose) <= 1e-12 or targets is None:
            return l_inst, stats
        res = z_old_hat - z_old
        dec = class_decomposition(res, targets)
        if dec is None:
            return l_inst, stats
        l_cc, l_within = dec
        l_cc_m = l_cc / S
        l_within_m = l_within / S
        res_det = D_g(z_new.detach()) - z_old.detach()
        dec_det = class_decomposition(res_det, targets)
        if dec_det is None:
            return l_inst, stats
        l_within_det = dec_det[1] / S
        g = float(min(1.0, max(0.0, float(dose))))
        l_eff = l_cc_m + (1.0 - g) * l_within_m + g * l_within_det
        tot = float((l_cc_m + l_within_m).detach())
        share = float(l_within_m.detach()) / max(tot, _EPS)
        stats.update({
            "ok": 1,
            "dose": g,
            "l_cc": float(l_cc_m.detach()),
            "l_within": float(l_within_m.detach()),
            "within_share": float(min(1.0, max(0.0, share))),
            "removed_share": float(g * min(1.0, max(0.0, share))),
        })
        return l_eff, stats
    except Exception:
        return l_inst, stats


def _init_state(owner) -> None:
    if not hasattr(owner, "_bca_acc"):
        owner._bca_acc = {"batches": 0, "ok": 0, "share": 0.0, "removed": 0.0,
                          "dose": 0.0, "l_inst": 0.0, "l_cc": 0.0, "l_within": 0.0}
    if not hasattr(owner, "_bca_reported"):
        owner._bca_reported = {"batches": 0, "ok": 0, "share": 0.0, "removed": 0.0,
                               "dose": 0.0, "l_inst": 0.0, "l_cc": 0.0, "l_within": 0.0}


def reset_task(owner) -> None:
    _init_state(owner)
    owner._bca_acc = {"batches": 0, "ok": 0, "share": 0.0, "removed": 0.0,
                      "dose": 0.0, "l_inst": 0.0, "l_cc": 0.0, "l_within": 0.0}


def accumulate(owner, stats: Dict[str, float]) -> None:
    """Accumulate one batch of BCA statistics (never raises)."""
    try:
        _init_state(owner)
        acc = owner._bca_acc
        acc["batches"] += 1
        if int(stats.get("ok", 0)) > 0:
            acc["ok"] += 1
            acc["share"] += float(stats.get("within_share", 0.0))
            acc["removed"] += float(stats.get("removed_share", 0.0))
            acc["dose"] += float(stats.get("dose", 0.0))
            acc["l_inst"] += float(stats.get("l_inst", 0.0))
            acc["l_cc"] += float(stats.get("l_cc", 0.0))
            acc["l_within"] += float(stats.get("l_within", 0.0))
    except Exception:
        pass


def telemetry_record(owner, task: int, mastery_epochs: float = 0.0) -> Dict[str, float]:
    """Per-task BCA summary since the previous emission (write-only)."""
    _init_state(owner)
    acc = owner._bca_acc
    n = int(acc.get("ok", 0))
    rec = {
        "event": "h6_c138_bca",
        "phase": "task_end",
        "task": int(task),
        "bca_active": 1,
        "bca_batches_delta": float(acc.get("batches", 0)),
        "bca_decomposed_batches_delta": float(n),
        "bca_within_share_delta": (float(acc["share"]) / n) if n > 0 else 0.0,
        "bca_removed_share_delta": (float(acc["removed"]) / n) if n > 0 else 0.0,
        "bca_dose_delta": (float(acc["dose"]) / n) if n > 0 else 0.0,
        "bca_l_inst_delta": (float(acc["l_inst"]) / n) if n > 0 else 0.0,
        "bca_l_cc_delta": (float(acc["l_cc"]) / n) if n > 0 else 0.0,
        "bca_l_within_delta": (float(acc["l_within"]) / n) if n > 0 else 0.0,
        "bca_mastery_epochs_delta": float(mastery_epochs),
    }
    reset_task(owner)
    return rec

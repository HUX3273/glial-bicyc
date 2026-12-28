# -*- coding: utf-8 -*-
"""C104 UAC — unrouted anti-collapse for the KD-pulled feature tensor.

Scientific object
-----------------
In H6-AR the shared feature tensor ``z`` is moved by channels that operate on
**different views** of it:

* CE + anti-collapse act on the APG-routed view ``features_cls = P z``
  (``bicyc_apg.Appr.train_backbone``: ``cls_loss`` on ``features_cls`` and
  ``loss_ac(features_cls, beta)``);
* the KD anchor ``L_new2old = || D_g(z_new) - z_old ||^2`` acts on the
  **unrouted** view ``features_kd = z`` (identity view, APG plastic mode);
* the canonical readout consumes the unrouted view ``z``.

The APG operator ``P`` suppresses the old-class directions (the ``P_old``
projection, ``GLIA_APG_OLD_PROJ=0.5``, ``GLIA_APG_OLD_MIX=0.75``) — precisely
the directions in which the KD anchor pulls ``z`` toward the frozen old
coordinates.  The routed view is therefore structurally **blind** to the
rank/scale collapse the KD objective induces in the unrouted tensor: for a
collapse ``Delta`` inside the suppressed span, ``P Delta ~ 0`` and
``loss_ac(P(z+Delta)) ~ loss_ac(P z)``.  The side effect of the retention
objective is not limited by the existing plasticity regularizer because the
regularizer acts on a different (routed) view.

Mechanism
---------
Relocate the frozen anti-collapse functional to the **unrouted** feature
tensor — the tensor the KD objective actually moves and the tensor the readout
consumes:

    ac = loss_ac( features , beta )        instead of  loss_ac(features_cls, beta)

with the frozen ``alpha``, ``beta`` and the frozen ``loss_ac`` form
(``bicyc.py:32–38``: ``-mean(clamp(diag(cholesky(cov(v) + 1e-6 I)), max=beta))``).
The regularizer's dose and its position in ``total_loss`` are unchanged; only
the view it is computed on moves.  No new state, no new parameters, no task
index, no protocol literal.  Flag off (or legacy variant) reproduces the
parent arithmetic bit-for-bit; when routing is off (``features_cls == z``)
the two views coincide and UAC is bit-identical to the parent.

The module exposes ``flag_enabled`` (``H6InvariantConfig`` flag
``use_unrouted_anti_collapse`` plus the ``GLIA_H6_UAC=0`` kill switch),
``unrouted_anti_collapse`` and ``UACStats``.
"""
from __future__ import annotations

import os
from typing import Dict, Tuple

import torch

from approach.bicyc import loss_ac

ENV_FLAG = "GLIA_H6_UAC"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the UAC flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_unrouted_anti_collapse", False))


def unrouted_anti_collapse(features_cls: torch.Tensor, features: torch.Tensor,
                           beta: float, flag_on: bool
                           ) -> Tuple[torch.Tensor, Dict[str, float]]:
    """Frozen anti-collapse term on the chosen view.

    When ``flag_on`` is true the term is the frozen ``loss_ac`` functional
    computed on the **unrouted** tensor (the KD-pulled, readout-consumed
    view); otherwise it is the parent term computed on the routed tensor
    ``features_cls`` (bit-for-bit).  Returns ``(loss, stats)`` where ``loss``
    enters ``total_loss`` with the frozen ``alpha`` exactly as the parent's
    term did, and ``stats`` carries the mechanism telemetry.
    """
    if features.shape != features_cls.shape:
        raise ValueError(
            "UAC: routed/unrouted feature shape mismatch "
            f"({tuple(features_cls.shape)} vs {tuple(features.shape)})")
    if not (bool(torch.isfinite(features).all())
            and bool(torch.isfinite(features_cls).all())):
        raise ValueError("UAC: non-finite feature input")
    if flag_on:
        view = features
        tag = "unrouted"
    else:
        view = features_cls
        tag = "routed"
    loss, _det = loss_ac(view, beta)
    with torch.no_grad():
        cov = torch.cov(view.detach().float().T)
        L = torch.linalg.cholesky(
            cov + 1e-6 * torch.eye(cov.shape[0], device=cov.device))
        ch = torch.diag(L)
        stats = {
            "uac_active": 1 if tag == "unrouted" else 0,
            "uac_view": tag,
            "uac_ch_diag_mean": float(ch.mean()),
            "uac_viol_frac": float((ch > beta).float().mean()),
        }
    return loss, stats


class UACStats:
    """Per-task telemetry accumulator (no training effect)."""

    def __init__(self):
        self.batches = 0
        self.routed_diag_sum = 0.0
        self.unrouted_diag_sum = 0.0
        self.routed_viol_sum = 0.0
        self.unrouted_viol_sum = 0.0

    def update(self, stats: Dict[str, float]) -> None:
        self.batches += 1
        if stats["uac_view"] == "unrouted":
            self.unrouted_diag_sum += float(stats["uac_ch_diag_mean"])
            self.unrouted_viol_sum += float(stats["uac_viol_frac"])
        else:
            self.routed_diag_sum += float(stats["uac_ch_diag_mean"])
            self.routed_viol_sum += float(stats["uac_viol_frac"])

    def reset(self) -> None:
        self.batches = 0
        self.routed_diag_sum = 0.0
        self.unrouted_diag_sum = 0.0
        self.routed_viol_sum = 0.0
        self.unrouted_viol_sum = 0.0

    def task_record(self, t: int) -> Dict[str, object]:
        n = max(self.batches, 1)
        return {
            "event": "h6_c104_uac",
            "phase": "task_end",
            "task": int(t),
            "uac_active": 1,
            "uac_batches": int(self.batches),
            "uac_routed_ch_diag_mean": float(self.routed_diag_sum / n),
            "uac_unrouted_ch_diag_mean": float(self.unrouted_diag_sum / n),
            "uac_routed_viol_frac": float(self.routed_viol_sum / n),
            "uac_unrouted_viol_frac": float(self.unrouted_viol_sum / n),
            "uac_gap": float((self.unrouted_viol_sum - self.routed_viol_sum) / n),
        }

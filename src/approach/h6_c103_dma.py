# -*- coding: utf-8 -*-
"""C103 DMA — decision-margin anchor for the H6-AR new->old KD term.

Scientific object
-----------------
H6-AR's only backbone-reaching KD term is the paired coordinate anchor

    L_new2old = mean_b || D_g(z_new_b) - z_old_b ||^2        (lambda_bi = 2.95)

(``bicyc_lebt.Appr._distill_routed``).  The official readout consumes neither
the raw coordinates nor the coordinate residual: it L2-normalises the query and
the stored prototypes and returns the argmin of per-class quadratic forms
(``bicyc.Appr.eval`` with ``covs_inverted = inv(norm_cov(shrink_cov(cov, 3)))``).
The coordinate anchor therefore protects a strictly stronger, scale-sensitive
invariant than retention needs, and because it is an unnormalised Euclidean MSE
its dose grows with feature power along the chain (teacher feature power
2.16x P0 / 4.13x P3, parent anchor MSE 2.10 vs 38.36 in C100's diag_counts),
crowding out acquisition.

Mechanism
---------
Replace the coordinate target by a per-instance **decision-margin anchor**.
For each instance ``b`` the stored readout scores (the exact canonical
arithmetic, restricted to the old classes) define a target decision

    c*_b = argmin_{c < n_old} s_c(z_old[b]),      s_c(z) = (n(z) - n(mu_c))^T
                                                   P_c (n(z) - n(mu_c)),

and the anchor requires ``D_g(z_new[b])`` to keep that decision with a fixed
margin ``m``:

    L_DMA = (1/B) sum_b (1/(n_old - 1)) sum_{c != c*_b}
            relu( s_{c*}(D_g(z_new[b])) - s_c(D_g(z_new[b])) + m ).

Properties
----------
* Exactly the decision invariant the readout consumes (argmin preservation with
  a margin); strictly weaker than coordinate matching, so radial/coordinate KD
  budget is freed for acquisition.
* Scale-invariant by construction: the scores are computed on L2-normalised
  features, so the anchor's dose does not grow with feature power along the
  chain (unlike the parent MSE).
* Per-instance target decisions keep the instance pairing that C100 showed is
  load-bearing on P3; no batch-moment aggregation is introduced.
* Flag off (or legacy variant) reproduces the parent arithmetic bit-for-bit.
* No new state, no new parameters, no task index, no protocol literal; the
  anchor remains the same single backbone-reaching KD term, only its target
  structure changes.

The module exposes ``flag_enabled`` (``H6InvariantConfig`` flag
``use_decision_margin_anchor`` plus the ``GLIA_H6_DMA=0`` kill switch),
``old_class_scores``, ``decision_margin_anchor`` and ``DMAStats``.
"""
from __future__ import annotations

import os
from typing import Dict, Tuple

import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_DMA"

# Fixed structural margin in normalised-score units.  The readout's
# between-class score gaps on real H6-AR features are O(0.1-1); the margin is
# a small robustness floor, not a dose knob, and is identical on P0 and P3.
DMA_MARGIN = 0.05


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the DMA flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_decision_margin_anchor", False))


def old_class_scores(z: torch.Tensor, means: torch.Tensor,
                     covs_inverted: torch.Tensor, n_old: int,
                     normalize: bool) -> torch.Tensor:
    """Canonical-readout quadratic form restricted to the old classes.

    Returns ``[B, n_old]`` where entry ``[b, c]`` is the exact score the
    official readout would use for old class ``c`` on feature ``z[b]``:
    ``(n(z) - n(mu_c))^T P_c (n(z) - n(mu_c))`` with the stored means
    ``mu_c = means[c]`` and precision matrices ``P_c = covs_inverted[c]``.
    Lower is better (the readout takes the argmin).  Gradients flow through
    ``z`` (the anchor must train the backbone through ``z_old_hat``).
    """
    mu_old = means[:n_old]
    P_old = covs_inverted[:n_old]
    if normalize:
        u = F.normalize(z, p=2, dim=-1)
        m = F.normalize(mu_old, p=2, dim=-1)
    else:
        u = z
        m = mu_old
    diff = u.unsqueeze(1) - m.unsqueeze(0)              # [B, n_old, S]
    res = diff.unsqueeze(2) @ P_old.unsqueeze(0)        # [B, n_old, S, S]
    res = res @ diff.unsqueeze(3)
    return res.squeeze(2).squeeze(2)                    # [B, n_old]


def decision_margin_anchor(z_old: torch.Tensor, z_old_hat: torch.Tensor,
                           means: torch.Tensor, covs_inverted: torch.Tensor,
                           n_old: int, normalize: bool,
                           margin: float = DMA_MARGIN
                           ) -> Tuple[torch.Tensor, Dict[str, float]]:
    """Decision-margin anchor on the paired new->old residual.

    ``z_old`` is the frozen teacher response (detached target decisions);
    ``z_old_hat = D_g(z_new)`` is grad-carrying.  Returns ``(loss, stats)``
    where ``loss`` replaces the parent ``F.mse_loss(z_old_hat, z_old)`` in the
    KD composition and ``stats`` carries the mechanism telemetry.
    """
    if z_old.shape != z_old_hat.shape:
        raise ValueError(
            "DMA anchor: shape mismatch between z_old and z_old_hat "
            f"({tuple(z_old.shape)} vs {tuple(z_old_hat.shape)})")
    if n_old < 2:
        raise ValueError(f"DMA anchor needs at least two old classes, got {n_old}")
    if not (bool(torch.isfinite(z_old).all())
            and bool(torch.isfinite(z_old_hat).all())):
        raise ValueError("DMA anchor: non-finite input")

    s_old = old_class_scores(z_old, means, covs_inverted, n_old, normalize)
    s_hat = old_class_scores(z_old_hat, means, covs_inverted, n_old, normalize)
    target = torch.argmin(s_old, dim=1)                 # [B]  c*_b (detached)

    # per-instance, per-wrong-class hinge:
    #   h_b,c = relu( s_hat[b, c*] - s_hat[b, c] + margin ),  c != c*
    s_target = torch.gather(s_hat, 1, target.unsqueeze(1))          # [B, 1]
    margin_mat = torch.full_like(s_hat, float(margin))
    margin_mat.scatter_(1, target.unsqueeze(1), 0.0)                # zero at c*
    viol = s_target + margin_mat - s_hat                             # [B, n_old]
    viol = viol.scatter_(1, target.unsqueeze(1), 0.0)               # exclude c*
    loss = viol.clamp_min(0.0).sum(dim=1).mean() / float(n_old - 1)

    with torch.no_grad():
        s_old_d = s_old.detach()
        s_hat_d = s_hat.detach()
        flip = (torch.argmin(s_hat_d, dim=1) != target).float().mean()
        sorted_old = s_old_d.sort(dim=1).values
        gap = (sorted_old[:, 1] - sorted_old[:, 0]).mean()
        stats = {
            "dma_margin_viol_mean": float(viol.detach().clamp_min(0.0).mean()),
            "dma_flip_frac": float(flip),
            "dma_mean_gap": float(gap),
            "dma_old_classes": int(n_old),
        }
    return loss, stats


class DMAStats:
    """Per-task telemetry accumulator (no training effect)."""

    def __init__(self):
        self.batches = 0
        self.viol_sum = 0.0
        self.flip_sum = 0.0
        self.gap_sum = 0.0
        self.n_old_last = 0

    def update(self, stats: Dict[str, float]) -> None:
        self.batches += 1
        self.viol_sum += float(stats["dma_margin_viol_mean"])
        self.flip_sum += float(stats["dma_flip_frac"])
        self.gap_sum += float(stats["dma_mean_gap"])
        self.n_old_last = int(stats["dma_old_classes"])

    def reset(self) -> None:
        self.batches = 0
        self.viol_sum = 0.0
        self.flip_sum = 0.0
        self.gap_sum = 0.0
        self.n_old_last = 0

    def task_record(self, t: int) -> Dict[str, object]:
        n = max(self.batches, 1)
        return {
            "event": "h6_c103_dma",
            "phase": "task_end",
            "task": int(t),
            "dma_active": 1,
            "dma_batches": int(self.batches),
            "dma_margin_viol_mean": float(self.viol_sum / n),
            "dma_flip_frac": float(self.flip_sum / n),
            "dma_mean_gap": float(self.gap_sum / n),
            "dma_old_classes": int(self.n_old_last),
        }

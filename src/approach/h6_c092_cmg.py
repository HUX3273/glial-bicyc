# -*- coding: utf-8 -*-
"""C092 CMG — old-prototype competition margin on current-task features.

Scientific object
-----------------
The canonical readout (``bicyc.Appr.eval``, patched official path) classifies
a query by the normalized Mahalanobis distance to every stored class
prototype,

    u = normalize(z),  m_c = normalize(mu_c),  d_c(u) = (u - m_c)^T P_c (u - m_c)

with ``P_c = covs_inverted[c]``.  On the C074 parent 10ep evidence the
candidate's *within-task* accuracy (``acc_taw``) is at or above B0 on almost
every cell (P3 t19 +12.0pp, t8 +13.6pp, t14 +2.6pp, t0/t1 only -0.6pp), yet
its *task-agnostic* terminal accuracy (``acc_tag``) is below B0 exactly on
the recurring thin coverage cells.  Decomposing ``taw - tag`` gives the
fraction of queries whose own new class is nearest among the current task's
classes but a stored OLD class prototype is closer in the full argmin
(cross-task absorption): the candidate absorbs +15.0pp more of P3 t19 and
+14.4pp more of P3 t8 queries into old-class prototypes than B0.

During LEBT-active training the only terms that touch the current-task
feature tensor are the CE/AC channel (APG-routed) and the new->old KD anchor
``L_new2old = ||D_g(z_new) - z_old||^2``; on the plastic modes of P_D the
anchor degenerates into a raw coordinate pin toward the previous frame
(``D_g = x + (D(x)-x)P_D`` with M_D floor 0.15), which places the new task's
features *inside* the old-feature region where the stored old prototypes
compete most strongly.  Nothing in the objective asks the new-class features
to be closer to their own class than to the nearest stored old prototype in
the readout's own metric.

Mechanism
---------
Add a one-sided competition margin term on the raw feature tensor of the
current batch, evaluated in the exact geometry of the canonical readout:

    u_i      = normalize(z_i)                       (differentiable)
    d_old,i  = min_c d_c(u_i)   over stored old classes c = 1..n_old
               with m_c = normalize(mu_c), P_c = covs_inverted[c]  (detached)
    m_hat    = running normalized class centroid of the current task
               (detached EMA-free mean of seen features per local class)
    d_own,i  = (u_i - m_hat[y_i])^T P_bar (u_i - m_hat[y_i]),  P_bar = mean_c P_c
    L_CMG    = mean_i relu(d_own,i - d_old,i)        (margin 0, hinge)

``L_CMG > 0`` only on samples whose nearest stored old prototype is closer
than their own running class centroid in the readout metric; the gradient
pushes those samples toward their own centroid and away from the competing
old prototype (through ``u_i`` only; prototypes, precisions and centroids are
detached).  It is added to the routed KD total with a fixed unit weight
(``MARGIN_WEIGHT = 1.0``), only on LEBT-active tasks where stored old classes
and precisions exist, and only when the H6-AR config flag
``use_competition_margin`` is on.  No task index, class count, protocol
literal or tuned scalar enters; flag off -> bit-identical parent.
"""
from __future__ import annotations

import os

import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_C092"
MARGIN = 0.0
MARGIN_WEIGHT = 1.0


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the CMG flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_competition_margin", False))


@torch.no_grad()
def update_running(run_sum: torch.Tensor, run_cnt: torch.Tensor,
                   features: torch.Tensor, targets: torch.Tensor,
                   n_new: int) -> None:
    """Accumulate detached per-class feature sums for the current task."""
    z = features.detach().float()
    y = targets.detach().long().reshape(-1)
    valid = (y >= 0) & (y < int(n_new))
    if not bool(valid.any()):
        return
    z = z[valid]
    y = y[valid]
    onehot = F.one_hot(y, num_classes=int(n_new)).float()          # (B, n_new)
    run_sum.add_(onehot.t() @ z)
    run_cnt.add_(onehot.sum(0))


@torch.no_grad()
def running_directions(run_sum: torch.Tensor, run_cnt: torch.Tensor):
    """Normalized running centroids ``(n_new, S)`` and validity mask."""
    cnt = run_cnt.clamp_min(1.0).unsqueeze(1)
    m = run_sum / cnt
    m = F.normalize(m, p=2, dim=-1)
    return m, (run_cnt > 0)


def competition_margin_loss(features: torch.Tensor, targets: torch.Tensor,
                            old_means: torch.Tensor, old_precision: torch.Tensor,
                            run_sum: torch.Tensor, run_cnt: torch.Tensor,
                            margin: float = MARGIN):
    """Hinge competition margin; returns ``(loss, stats)`` or ``(None, stats)``.

    ``features`` (B,S) carries gradient; everything else is detached.
    """
    stats = {
        "c092_cmg_samples": 0.0,
        "c092_cmg_violations": 0.0,
        "c092_cmg_hinge_sum": 0.0,
        "c092_cmg_d_own_sum": 0.0,
        "c092_cmg_d_old_min_sum": 0.0,
    }
    m_run, valid_cls = running_directions(run_sum, run_cnt)
    y = targets.detach().long().reshape(-1)
    if int(old_means.shape[0]) < 1 or not bool(valid_cls.any()):
        return None, stats
    sample_valid = valid_cls[y]
    n_valid = int(sample_valid.sum())
    if n_valid <= 0:
        return None, stats

    with torch.no_grad():
        m_old = F.normalize(old_means.detach().float(), p=2, dim=-1)     # (C,S)
        P_old = old_precision.detach().float()                           # (C,S,S)
        P_bar = P_old.mean(0)                                            # (S,S)
        own = m_run[y]                                                   # (B,S)
    u = F.normalize(features.float(), p=2, dim=-1)                       # (B,S) grad
    diff = u.unsqueeze(1) - m_old.unsqueeze(0)                           # (B,C,S)
    res = torch.einsum("bcs,csd->bcd", diff, P_old)
    d_old = (res * diff).sum(-1)                                         # (B,C)
    d_min = d_old.min(dim=1).values                                      # (B,)
    diff_own = u - own
    d_own = ((diff_own @ P_bar) * diff_own).sum(-1)                      # (B,)
    hinge = torch.relu(d_own + float(margin) - d_min)
    sel = sample_valid.float()
    loss = (hinge * sel).sum() / sel.sum().clamp_min(1.0)

    with torch.no_grad():
        stats["c092_cmg_samples"] = float(n_valid)
        stats["c092_cmg_violations"] = float(((hinge > 0) & sample_valid).sum())
        stats["c092_cmg_hinge_sum"] = float((hinge * sel).sum())
        stats["c092_cmg_d_own_sum"] = float((d_own * sel).sum())
        stats["c092_cmg_d_old_min_sum"] = float((d_min * sel).sum())
    return loss, stats

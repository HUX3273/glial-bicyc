"""C110 RGF — Readout-Geometry Fisher objective on the raw readout view.

Scientific object
-----------------
H6-AR's only new-task learning objective is the task-local linear-head
cross-entropy on the APG-routed view ``features_cls = P z``.  For a task-local
head ``W`` with ``local_C`` rows the CE feature gradient is
``W^T (softmax(W P z) - y) / B``, which lies in the row span of ``W`` and
therefore shapes at most ``local_C`` directions of the 64-D shared tensor per
batch (10 on P0, 5 on P3).  The deployed class-conditional Gaussian readout
consumes the full 64-D *raw* view ``z`` through L2-normalised features and
class means; the KD objective anchors only pointwise old-model responses on
the current batch and never shapes the current task's class-conditional
geometry.  Neither objective therefore represents the class-conditional
angular geometry that the readout actually uses for new classes, and the gap
is protocol-dependent (P3 has half the ``local_C`` and twice the task births).

This module supplies the missing label-aware, scale-free, full-rank
class-conditional angular scatter objective on the raw readout view:

    u_i    = z_i / ||z_i||_2
    m_c    = normalize( mean_{i: y_i = c} u_i )        (classes with n_c >= 2)
    L_W    = mean_i (1 - <u_i, m_{y_i}>)               within-class angular scatter
    L_B    = mean_{c < c'} (1 - <m_c, m_{c'}>)         between-class mean scatter
    L_RGF  = L_W + L_B

Both terms are bounded in [0, 2], invariant to positive feature rescaling,
depend only on the current batch's features and labels (no task id, protocol,
class count or future information), and are well-defined for any class split.
Degenerate batches (< 2 classes with at least two samples) return a zero loss
that stays connected to the autograd graph.
"""
from __future__ import annotations

from typing import Dict, Tuple

import torch
import torch.nn.functional as F


def readout_geometry_fisher(
    features: torch.Tensor,
    targets: torch.Tensor,
    *,
    eps: float = 1e-8,
) -> Tuple[torch.Tensor, Dict[str, float]]:
    """Class-conditional angular Fisher objective on the raw readout view.

    Parameters
    ----------
    features : (B, S) tensor of raw shared features (the view the memory and
        canonical readout consume).
    targets : (B,) integer current-task labels.
    eps : numerical floor for normalisation.

    Returns
    -------
    loss : scalar tensor connected to ``features`` (zero when degenerate).
    stats : scalar telemetry dictionary (all finite floats).
    """
    if features.ndim != 2:
        raise ValueError(
            f"readout_geometry_fisher expects 2-D features, got {tuple(features.shape)}")
    if targets.ndim != 1 or int(targets.shape[0]) != int(features.shape[0]):
        raise ValueError(
            "readout_geometry_fisher expects targets shape (B,) matching features")
    if not bool(torch.isfinite(features).all()):
        raise FloatingPointError("non-finite features in readout_geometry_fisher")

    z = features
    u = F.normalize(z, p=2, dim=-1, eps=eps)
    feat_norm = z.detach().norm(dim=-1).mean()

    with torch.no_grad():
        uniq = torch.unique(targets)
        valid_classes = []
        counts = {}
        for c in uniq.tolist():
            n_c = int((targets == int(c)).sum())
            if n_c >= 2:
                valid_classes.append(int(c))
                counts[int(c)] = n_c

    base_stats: Dict[str, float] = {
        "rgf_active": 0.0,
        "rgf_loss": 0.0,
        "rgf_within": 0.0,
        "rgf_between": 0.0,
        "rgf_classes": 0.0,
        "rgf_samples": 0.0,
        "rgf_feat_norm": float(feat_norm),
    }
    if len(valid_classes) < 2:
        zero = (u * 0.0).sum()
        return zero, base_stats

    means = []
    within_terms = []
    valid_samples = 0
    for c in valid_classes:
        idx = targets == int(c)
        n_c = int(idx.sum())
        valid_samples += n_c
        mu_c = u[idx].mean(dim=0)
        m_c = F.normalize(mu_c, p=2, dim=-1, eps=eps)
        means.append(m_c)
        within_terms.append((1.0 - (u[idx] * m_c.unsqueeze(0)).sum(dim=-1)).mean())

    M = torch.stack(means, dim=0)
    within = torch.stack(within_terms).mean()
    gram = M @ M.t()
    k = int(M.shape[0])
    iu = torch.triu_indices(k, k, offset=1, device=u.device)
    between = (1.0 - gram[iu[0], iu[1]]).mean()
    loss = within + between

    stats = dict(base_stats)
    stats.update({
        "rgf_active": 1.0,
        "rgf_loss": float(loss.detach()),
        "rgf_within": float(within.detach()),
        "rgf_between": float(between.detach()),
        "rgf_classes": float(k),
        "rgf_samples": float(valid_samples),
    })
    return loss, stats

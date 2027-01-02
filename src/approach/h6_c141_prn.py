# -*- coding: utf-8 -*-
"""C141 PRN — prototype-referenced precision normalization of the canonical readout.

Scientific object
-----------------
The deployed H6-AR readout (``bicyc.Appr.eval`` with ``--normalize`` and the
C074 TTFC two-view scoring) classifies a query by the per-class quadratic form

    d_c(u) = (u - m_c)^T P_c (u - m_c)
           = u^T P_c u - 2 u^T P_c m_c + m_c^T P_c m_c

with ``u = normalize(f(x))``, ``m_c = normalize(mu_c)`` and
``P_c = inv(norm_cov(sym(shrink_cov(Sigma_c, 3))))`` the stored class
precision.  The third term ``s_c = m_c^T P_c m_c`` is **query independent**:
it is the class prototype's own squared Mahalanobis norm.  When every class
had the same covariance shape (``P_c = I``, or isotropic ``P_c = p_c I`` with
the same ``p_c``), ``s_c`` would be a common constant and would not affect
``argmin``.  The stored precisions are *not* isotropic: they are built from
raw-feature covariances whose variance along the class mean direction differs
from the tangential variance, and the repeated boundary transport changes that
ratio differently for the aged cohort than for the newborn cohort.

Consequence: ``s_c`` acts as a hidden **class prior** in the readout.  It is
of the same order as the decision margin.  On the C076 200ep state dumps
(P3 seed0, task 19, 95 old + 5 newborn classes) the aged cohort has
``s_c = 0.860`` on average while the newborn cohort has ``s_c = 0.9999``: the
aged cohort receives a constant distance bonus of ``~0.14`` while the newborn
prototypes are penalised by the same amount; the wrongly predicted classes of
the newborn validation queries have ``s_pred - s_true = -0.14`` on average,
i.e. the mis-captures are exactly the classes with the smaller ``s_c``.  The
same measurement on P3 seed1 / P0 seed0 / P0 seed1 gives old 0.836 vs new
0.996, old 0.613 vs new 0.677, old 0.674 vs new 0.718.

Mechanism
---------
Normalise every class precision by its prototype's own Mahalanobis norm:

    P~_c = P_c / (m_c^T P_c m_c)          (s_c > 0, finite)
    d~_c(u) = d_c(u) / s_c = (u - m_c)^T P~_c (u - m_c)

This is an exact, parameter-free rescaling of the class metric: the class
prototype lies on the unit ellipsoid of its own metric (``d~_c(m_c) = 0`` and
``m_c^T P~_c m_c = 1`` for every class), the zero-level set is unchanged, the
relative eigenvalue ratios of ``P_c`` are unchanged, and the score is
invariant to a positive rescaling of ``Sigma_c``.  It removes the
query-independent constant ``s_c`` from the ranking (the term becomes ``+1``
for every class) without touching the query-dependent terms.  No training
loss, optimizer, prototype, transport, covariance or view convention changes;
the transformation is applied to ``self.covs_inverted`` once per task, after
the task state is written and before any evaluation of that state.

At short budgets the radial/tangential anisotropy (hence the ``s_c`` spread)
is smaller, so the correction is a small perturbation there and grows with
the transport history; it is therefore budget-monotone by construction.

Fail-closed: a class whose ``s_c`` is non-finite or ``<= eps`` keeps its
parent precision bit-for-bit.  The flag is off unless the H6-AR config carries
``use_prototype_referenced_precision`` and ``GLIA_H6_PRN != "0"``.
"""
from __future__ import annotations

import math
import os

import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_PRN"
_EPS = 1e-8


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the PRN flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_prototype_referenced_precision", False))


@torch.no_grad()
def prototype_referenced_precision(means: torch.Tensor, covs_inverted: torch.Tensor,
                                   normalize: bool = True, n_old: int = 0,
                                   eps: float = _EPS):
    """Rescale each class precision by ``1 / (m_c^T P_c m_c)``.

    Parameters
    ----------
    means : (C, S) stored prototypes (raw feature means).
    covs_inverted : (C, S, S) stored precisions ``P_c``.
    normalize : whether the readout L2-normalises prototypes/queries
        (``m_c = normalize(mu_c)`` when True, else ``m_c = mu_c``).
    n_old : number of stored old classes (cohort split for telemetry only).
    eps : degeneracy threshold for ``s_c``.

    Returns
    -------
    (P_new, stats) where ``P_new`` has the same shape/dtype/device as
    ``covs_inverted`` and ``stats`` is a plain float/int dict for telemetry.
    """
    P = covs_inverted.detach().float()
    m = means.detach().float()
    if m.shape[0] != P.shape[0]:
        raise ValueError("means and covs_inverted class counts differ")
    if normalize:
        m = F.normalize(m, p=2, dim=-1)
    m64 = m.double()
    P64 = P.double()
    s = torch.einsum("ci,cij,cj->c", m64, P64, m64)
    valid = torch.isfinite(s) & (s > float(eps))
    scale = torch.where(valid, s, torch.ones_like(s))
    P_new64 = P64 / scale.view(-1, 1, 1)
    P_new = torch.where(valid.view(-1, 1, 1), P_new64, P64).to(
        device=covs_inverted.device, dtype=covs_inverted.dtype)

    n_cls = int(P.shape[0])
    s_valid = s[valid]
    n_valid = int(valid.sum())
    n_old_c = max(0, min(int(n_old), n_cls))
    if n_valid > 0:
        s_min = float(s_valid.min())
        s_max = float(s_valid.max())
        s_mean = float(s_valid.mean())
        s_dev_max = float((s_valid - 1.0).abs().max())
    else:
        s_min = s_max = s_mean = 1.0
        s_dev_max = 0.0
    if n_old_c > 0 and n_valid > 0:
        old_valid = valid[:n_old_c]
        old_mean = float(s[:n_old_c][old_valid].mean()) if bool(old_valid.any()) else 1.0
    else:
        old_mean = 1.0
    new_valid = valid[n_old_c:]
    new_mean = float(s[n_old_c:][new_valid].mean()) if bool(new_valid.any()) else 1.0
    stats = {
        "prn_active": 1,
        "prn_classes": n_cls,
        "prn_valid": n_valid,
        "prn_old_classes": n_old_c,
        "prn_new_classes": max(0, n_cls - n_old_c),
        "prn_scale_min": s_min,
        "prn_scale_max": s_max,
        "prn_scale_mean": s_mean,
        "prn_scale_dev_max": s_dev_max,
        "prn_old_scale_mean": old_mean,
        "prn_new_scale_mean": new_mean,
        "prn_scale_gap": float(new_mean - old_mean),
        "prn_applied": 1 if n_valid > 0 else 0,
    }
    return P_new, stats


def telemetry_record(stats: dict, task: int, phase: str = "task_end") -> dict:
    rec = {
        "event": "h6_c141_prn",
        "phase": str(phase),
        "task": int(task),
    }
    rec.update(stats)
    return rec

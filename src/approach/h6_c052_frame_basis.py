"""C052 live-frame protection basis: orthogonal Procrustes frame tracking.

During a routed task t the APG old-class projector protects the directions of
the top singular subspace of the stored old-class means.  Those means were
transported into the feature frame of the *previous* backbone (``old_model``),
while the cross-entropy feature gradient it preconditions lives in the *live*
frame of the backbone being trained.  C052 keeps the projector aligned with the
live frame by tracking the orthogonal Procrustes rotation between the paired
frozen old-model features and the live features of the current minibatch:

    R* = argmin_{R^T R = I} || (Z_old - mean) R - (Z_new - mean) ||_F^2
       = U V^T   for   C = Z_old_c^T Z_new_c = U S V^T

The protection directions are rotated as ``Q_live = R^T Q`` (a direction q in
old coordinates acts on the live row-vector feature b = a R as q_live = R^T q).
Everything is computed from the current batch's own model outputs; no task
index, protocol label or future information enters.
"""
from __future__ import annotations

import numpy as np
import torch


def procrustes_rotation(old_feats: torch.Tensor, new_feats: torch.Tensor):
    """Return ``(R, stats)`` with orthogonal ``R`` rotating old->new, or ``(None, None)``.

    ``old_feats`` / ``new_feats`` are [B, S] batches of paired features from
    ``old_model`` and the live backbone on the same images.  The rotation is
    the exact orthogonal Procrustes solution ``R = U V^T`` of the centered
    cross-covariance ``C = old_c^T new_c = U diag(S) V^T``.
    """
    with torch.no_grad():
        if old_feats is None or new_feats is None:
            return None, None
        if old_feats.ndim != 2 or new_feats.ndim != 2:
            return None, None
        if tuple(old_feats.shape) != tuple(new_feats.shape):
            return None, None
        if old_feats.shape[0] < 2 or old_feats.shape[1] < 1:
            return None, None
        a = old_feats.detach().float()
        b = new_feats.detach().float().to(device=a.device)
        if not (torch.isfinite(a).all() and torch.isfinite(b).all()):
            return None, None
        ac = a - a.mean(dim=0, keepdim=True)
        bc = b - b.mean(dim=0, keepdim=True)
        nb = float(bc.norm())
        na = float(ac.norm())
        if not (na > 1e-8 and nb > 1e-8):
            return None, None
        C = ac.t() @ bc
        if not torch.isfinite(C).all():
            return None, None
        try:
            U, S, Vh = torch.linalg.svd(C)
        except Exception:
            return None, None
        R = U @ Vh
        if not torch.isfinite(R).all():
            return None, None
        D = int(R.shape[0])
        eye = torch.eye(D, device=R.device, dtype=R.dtype)
        frob_dev = float((R - eye).norm())
        orth_err = float((R.t() @ R - eye).norm())
        resid = float((ac @ R - bc).norm() / nb)
        stats = {
            "batch": int(a.shape[0]),
            "dim": D,
            "frob_dev": frob_dev,
            "orth_err": orth_err,
            "resid": resid,
        }
        return R.detach(), stats


def rotate_basis(Q: np.ndarray, R: torch.Tensor) -> np.ndarray:
    """Map basis columns of ``Q`` ([S, k], old frame) into the live frame: ``R^T Q``."""
    q = np.asarray(Q, dtype=np.float64)
    r = R.detach().double().cpu().numpy()
    return r.T @ q


def basis_subspace_distance(Q: np.ndarray, Q_live: np.ndarray) -> float:
    """Frobenius distance between the two orthonormal-basis projectors."""
    q0 = np.asarray(Q, dtype=np.float64)
    q1 = np.asarray(Q_live, dtype=np.float64)
    p0 = q0 @ q0.T
    p1 = q1 @ q1.T
    return float(np.linalg.norm(p1 - p0, ord="fro"))

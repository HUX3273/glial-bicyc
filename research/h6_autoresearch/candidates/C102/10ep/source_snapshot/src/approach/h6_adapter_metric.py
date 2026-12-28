# -*- coding: utf-8 -*-
"""R355-RMAR: readout-metric adapter regression for the routed H6 A-adapter.

Default-off. When GLIA_H6_A_RMAR != "on", enabled() is False and the existing
F.mse_loss(z_old_to_new, z_new) path is executed unchanged.

When on, the routed A pair-MSE is replaced by
    L = (1/B) sum_i (1/S) e_i^T Qbar_{y_i} e_i,
    e_i = nu(A_g(z_i^-)) - nu(z_i^+),
where Qbar_y is the trace-normalized current-task pairwise precision:
    Q_y = P_y + (1/(C_t-1)) sum_{c!=y} P_c,   Qbar_y = Q_y / (tr(Q_y)/S).
P_c are the deployed current-class precision matrices (shrink_cov(.,3),
symmetrize, norm_cov if is_normalization, inverse), built detached from the
frozen current model and current-task training images only.
"""
from __future__ import annotations

import json
import os
import time

import numpy as np
import torch
import torch.nn.functional as F

ENV_FLAG = "GLIA_H6_A_RMAR"
ENV_DIAG = "GLIA_H6_A_RMAR_DIAG_PATH"
EPS = 1e-12


def enabled() -> bool:
    return str(os.environ.get(ENV_FLAG, "off") or "off").strip().lower() == "on"


def _feat_norm(z, is_normalization):
    if is_normalization:
        return F.normalize(z, p=2, dim=-1)
    return z


def _emit_diag(rec):
    path = os.environ.get(ENV_DIAG, "")
    if not path:
        return
    try:
        d = os.path.dirname(os.path.abspath(path))
        if d:
            os.makedirs(d, exist_ok=True)
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    except Exception:
        pass


def build_precision_bank(appr, t, trn_loader, val_loader):
    """Build detached current-task precision matrices P_c and Qbar_y.

    Mirrors create_distributions + the post-adaptation deployed precision path.
    Returns (qbar, telemetry) where qbar is (C_t, S, S) detached on device.
    Does not write to any appr state.
    """
    from itertools import compress
    from approach.mvgb import ClassMemoryDataset, ClassDirectoryDataset

    device = appr.device
    S = int(appr.S)
    transforms = val_loader.dataset.transform
    labels = list(trn_loader.dataset.labels)
    base = int(appr.task_offset[t])
    C_t = int(len(np.unique(trn_loader.dataset.labels)))
    t0 = time.time()

    model = appr.model
    mode_was_training = model.training
    model.eval()
    precs = []
    try:
        with torch.no_grad():
            for c in range(C_t):
                train_indices = torch.tensor(labels) == c + base
                if isinstance(trn_loader.dataset.images, list):
                    imgs = list(compress(trn_loader.dataset.images, train_indices.tolist()))
                    ds = ClassDirectoryDataset(imgs, transforms)
                else:
                    ds = ClassMemoryDataset(trn_loader.dataset.images[train_indices], transforms)
                n_ds = len(ds)
                feats = torch.full((2 * n_ds, S), 0.0, device=device)
                frm = 0
                for start in range(0, n_ds, 128):
                    end = min(start + 128, n_ds)
                    images = torch.stack([ds[i] for i in range(start, end)], 0).to(device, non_blocking=True)
                    bsz = images.size(0)
                    feats[frm:frm + bsz] = model(images)
                    feats[frm + bsz:frm + 2 * bsz] = model(torch.flip(images, dims=(3,)))
                    frm += 2 * bsz
                cov_raw = torch.cov(feats.T)
                cov = appr.shrink_cov(cov_raw, appr.shrink)
                if appr.adaptation_strategy == "diag":
                    cov = torch.diag(torch.diag(cov))
                cov_eval = appr._symmetrize(appr.shrink_cov(cov, 3))
                if appr.is_normalization:
                    cov_eval = appr.norm_cov(cov_eval.unsqueeze(0)).squeeze(0)
                prec = torch.linalg.inv(cov_eval)
                if not torch.isfinite(prec).all():
                    raise RuntimeError("R355_PRECISION_INVALID: non-finite precision")
                if not torch.allclose(prec, prec.t(), atol=1e-4, rtol=1e-4):
                    raise RuntimeError("R355_PRECISION_INVALID: non-symmetric precision")
                ev = torch.linalg.eigvalsh(prec)
                if float(ev.min()) <= 0.0:
                    raise RuntimeError("R355_PRECISION_INVALID: non-positive-definite precision")
                precs.append(prec.detach())
    finally:
        model.train(mode_was_training)

    P = torch.stack(precs, 0)                       # (C_t, S, S)
    total = P.sum(dim=0)
    qbar = torch.empty_like(P)
    for y in range(C_t):
        if C_t > 1:
            Q = P[y] + (total - P[y]) / float(C_t - 1)
        else:
            Q = P[y]
        tr = torch.trace(Q)
        if not torch.isfinite(tr) or float(tr) <= 0.0:
            raise RuntimeError("R355_PRECISION_INVALID: bad trace")
        qbar[y] = (Q / (tr / float(S))).detach()

    ev_all = torch.linalg.eigvalsh(qbar)
    telemetry = {
        "task": int(t), "C_t": C_t, "S": S,
        "qbar_trace_min": float(torch.diagonal(qbar, dim1=1, dim2=2).sum(-1).min()),
        "qbar_trace_max": float(torch.diagonal(qbar, dim1=1, dim2=2).sum(-1).max()),
        "qbar_eig_min": float(ev_all.min()),
        "qbar_eig_max": float(ev_all.max()),
        "qbar_cond_max": float((ev_all[:, -1] / ev_all[:, 0].clamp_min(EPS)).max()),
        "build_sec": round(time.time() - t0, 2),
    }
    _emit_diag(telemetry)
    print(f"[r355-rmar] task {t} C_t={C_t} qbar_eig_min={telemetry['qbar_eig_min']:.4g} "
          f"qbar_cond_max={telemetry['qbar_cond_max']:.4g} build_sec={telemetry['build_sec']}",
          flush=True)
    return qbar, telemetry


def rmar_loss(z_old_to_new, z_new, targets, qbar, task_offset, is_normalization):
    """R355 objective: (1/B) sum_i (1/S) e_i^T Qbar_{y_i} e_i."""
    S = z_old_to_new.shape[-1]
    e = _feat_norm(z_old_to_new, is_normalization) - _feat_norm(z_new, is_normalization)
    y = (targets - int(task_offset)).long().to(e.device)
    Qy = qbar[y]                                    # (B, S, S)
    quad = torch.einsum("bi,bij,bj->b", e, Qy, e)
    return quad.mean() / float(S)

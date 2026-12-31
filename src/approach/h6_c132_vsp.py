# -*- coding: utf-8 -*-
"""C132 VSP — held-out validation-split estimation of newborn prototypes.

Scientific object
-----------------
At the end of task ``t`` the deployed readout stores, for every newborn class
c, the Gaussian sufficient statistics of the model's features evaluated on the
task's *training* split (``bicyc.Appr.create_distributions``):

    mu_c      = mean_i f(x_i)   over x_i in the training split (all labels c),
    Sigma_c   = cov_i  f(x_i)   over the same two-view pooled features,

and the canonical readout scores a query by
``d_c(u) = (u - m_c)^T P_c (u - m_c)`` with ``u, m_c`` L2-normalised, ``m_c =
normalize(mu_c)`` and ``P_c = inv(norm_cov(shrink_cov(Sigma_c, 3)))``.

At short budgets the training features of a task are close to its held-out
feature distribution.  At long budgets the backbone is trained on the same
images for up to 200 epochs with a task-local CE head; the training features
move to satisfy the CE margins and are memorised, while the features of
unseen images (the queries the readout is evaluated on) do not.  The training
split prototype ``mu_c`` is therefore displaced from the query distribution,
and the newborn class's queries fall closer to old (previously transported)
prototypes than to their own displaced prototype -- the observed "newborn
capture" whose size grows with the training budget.

Mechanism
---------
Estimate the newborn sufficient statistics on the task's *held-out validation
split* (``val_loader``, the 10% per-class split of the current task's
training images that the method already receives and that the CE optimiser
never sees) instead of the training split:

    mu_c^val  = mean of two-view pooled f(x) over x in Val_c,
    Sigma_c^val = cov of the same pooled features,

with the identical two-view pooling, ``shrink_cov(cov, self.shrink)`` and
``diag`` processing as the parent.  The validation split is a held-out sample
of the *same* current-task training distribution (never the evaluation split,
never old-task data), so the estimate is an unbiased held-out prototype whose
displacement is sampling noise only.

Budget monotonicity: the train/validation prototype gap (measured online at
every birth and reported in telemetry) is the train-val feature generalisation
gap, which grows with the number of training epochs; at 10ep it is small, so
the intervention is close to the parent, while at 200ep it acts on the
memorised training prototype.  Nothing in training, transport, the CE head,
the readout metric or the eval path changes; no task id / protocol constant is
used; degenerate splits (< 2 validation images for a class, missing dataset
fields) fail closed to the parent training-split prototype.
"""
from __future__ import annotations

import os
from typing import Dict, List, Optional

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image

ENV_FLAG = "GLIA_H6_VSP"
_BATCH = 64


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the VSP flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_validation_split_prototypes", False))


def _unit_cos(a: torch.Tensor, b: torch.Tensor) -> float:
    a = a.detach().float().reshape(-1)
    b = b.detach().float().reshape(-1)
    na = float(a.norm())
    nb = float(b.norm())
    if na <= 1e-12 or nb <= 1e-12:
        return 0.0
    return float(torch.dot(a, b) / (na * nb))


@torch.no_grad()
def class_two_view_features(appr, dataset, idx: np.ndarray) -> Optional[torch.Tensor]:
    """Deterministic two-view pooled features of the selected val images.

    Returns a ``(2m, S)`` float32 tensor on ``appr.device`` (first ``m`` rows
    are the unflipped view, the next ``m`` rows the flipped view), or ``None``
    when the split is unusable.  No DataLoader is used, so no worker RNG is
    consumed and the training trajectory is untouched.
    """
    if idx is None or len(idx) < 2:
        return None
    images = dataset.images
    transform = dataset.transform
    was_training = bool(appr.model.training)
    appr.model.eval()
    try:
        f_pos, f_neg = [], []
        m = len(idx)
        for start in range(0, m, _BATCH):
            chunk = idx[start:start + _BATCH]
            batch = torch.stack([transform(Image.fromarray(images[int(i)])) for i in chunk], dim=0)
            batch = batch.to(appr.device, non_blocking=True)
            f_pos.append(appr.model(batch).detach().float())
            f_neg.append(appr.model(torch.flip(batch, dims=(3,))).detach().float())
        if not f_pos:
            return None
        return torch.cat(f_pos + f_neg, dim=0)
    finally:
        appr.model.train(was_training)


@torch.no_grad()
def estimate_class_stats(appr, dataset, idx: np.ndarray):
    """Return ``(mu, cov, cov_raw, noise_cos)`` for one class or ``None``."""
    feats = class_two_view_features(appr, dataset, idx)
    if feats is None or not bool(torch.isfinite(feats).all()):
        return None
    m = int(len(idx))
    if int(feats.shape[0]) != 2 * m:
        return None
    mu = feats.mean(dim=0)
    cov_raw = torch.cov(feats.t())
    cov = appr.shrink_cov(cov_raw, appr.shrink)
    if str(getattr(appr, "adaptation_strategy", "full")) == "diag":
        cov = torch.diag(torch.diag(cov))
    # split-half noise floor on the paired images (even vs odd image index)
    try:
        pos = feats[:m]
        neg = feats[m:]
        even = torch.cat([pos[0::2], neg[0::2]], dim=0).mean(dim=0)
        odd = torch.cat([pos[1::2], neg[1::2]], dim=0).mean(dim=0)
        noise_cos = _unit_cos(even, odd)
    except Exception:
        noise_cos = 0.0
    return mu, cov, cov_raw, float(noise_cos)


@torch.no_grad()
def replace_newborn_prototypes(appr, t: int, val_loader, n_new: int) -> Dict[str, float]:
    """Replace the ``n_new`` freshly appended training-split prototypes by
    held-out validation-split estimates (in place, before PGQ birth init).

    Returns one telemetry record (``event == "h6_c132_vsp"``).
    """
    rec: Dict[str, float] = {
        "event": "h6_c132_vsp",
        "phase": "task_end",
        "task": int(t),
        "vsp_active": 1,
        "vsp_classes": 0,
        "vsp_fallback": 0,
        "vsp_samples": 0,
        "vsp_gap_cos_mean": 0.0,
        "vsp_gap_cos_min": 1.0,
        "vsp_gap_rel_mean": 0.0,
        "vsp_noise_cos_mean": 1.0,
    }
    n_new = int(n_new)
    if n_new <= 0:
        return rec
    ds = getattr(val_loader, "dataset", None)
    if ds is None or not hasattr(ds, "images") or not hasattr(ds, "labels") \
            or not hasattr(ds, "transform") or ds.images is None or len(ds.labels) == 0:
        rec["vsp_fallback"] = float(n_new)
        return rec
    n_seen = int(appr.means.shape[0])
    if n_seen < n_new:
        rec["vsp_fallback"] = float(n_new)
        return rec
    labels = np.asarray(ds.labels)
    offset = int(appr.task_offset[int(t)])
    gaps_cos: List[float] = []
    gaps_rel: List[float] = []
    noises: List[float] = []
    replaced = 0
    fallback = 0
    samples = 0
    for c in range(n_new):
        g = int(c) + offset
        idx = np.where(labels == g)[0]
        stats = estimate_class_stats(appr, ds, idx)
        if stats is None:
            fallback += 1
            continue
        mu_val, cov_val, cov_raw_val, noise_cos = stats
        row = n_seen - n_new + c
        mu_tr = appr.means[row].detach().float()
        gaps_cos.append(_unit_cos(mu_tr, mu_val))
        denom = float(mu_tr.norm())
        gaps_rel.append(float((mu_val.float() - mu_tr).norm()) / max(denom, 1e-12))
        noises.append(float(noise_cos))
        dtype = appr.means.dtype
        appr.means[row] = mu_val.to(dtype=dtype)
        appr.covs[row] = cov_val.to(dtype=appr.covs.dtype)
        appr.covs_raw[row] = cov_raw_val.to(dtype=appr.covs_raw.dtype)
        replaced += 1
        samples += int(len(idx))
    rec["vsp_classes"] = float(replaced)
    rec["vsp_fallback"] = float(fallback)
    rec["vsp_samples"] = float(samples)
    if gaps_cos:
        rec["vsp_gap_cos_mean"] = float(np.mean(gaps_cos))
        rec["vsp_gap_cos_min"] = float(np.min(gaps_cos))
        rec["vsp_gap_rel_mean"] = float(np.mean(gaps_rel))
        rec["vsp_noise_cos_mean"] = float(np.mean(noises))
    return rec

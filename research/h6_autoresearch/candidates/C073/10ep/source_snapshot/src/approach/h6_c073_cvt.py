# -*- coding: utf-8 -*-
"""C073 CVT — clean-view transport of the boundary adapter refit.

Scientific object
-----------------
H6-AR's long-term memory (``appr.means`` / ``appr.covs`` / ``appr.covs_raw``)
is built by ``bicyc.Appr.create_distributions`` with the **clean (val/test)
transform** of the task's training images.  The boundary adapter refit
(``bicyc_lebt._adapt_routed`` after LEBT onset and the official
``bicyc.Appr.adapt_distributions`` / its H6-local PGQ copy before onset),
however, fits ``A`` on (``old_model`` -> ``model``) feature pairs produced from
the **augmented train transform** (RandomCrop + RandomHorizontalFlip +
TrivialAugmentWide on CIFAR), and then applies the fitted map to the clean-view
Gaussians of every stored old class.

The refit therefore solves

    A* = argmin_A  E_{x ~ D_aug}  || A(f_old(x)) - f_new(x) ||^2   (+ anchors)

and the state write applies it to

    (mu_c, Sigma_c)  built from  x ~ D_clean .

The distribution shift between the two input views is a systematic covariate
offset: ``A`` is never trained on the clean manifold it must transport, so
its residual on the clean-view class cloud is uncontrolled and grows with the
distance between the augmented and clean feature distributions.  Every
boundary composes this offset into the stored old-class state (P0: 5 LEBT
boundaries, P3: 15), which is exactly the regime in which the cross-task
competition deficit (dtaw > 0 with dgap < 0) of the C015 lineage appears.

Mechanism
---------
Fit the deployed boundary transport on the same clean view the memory is built
in: replace the augmented (z_old, z_new) pairs of the refit with pairs
computed from the *same images* under the **val/test transform**, via a
one-pass deterministic dataset wrapper that re-applies the clean transform of
the task's val dataset to the underlying raw images.  The adapter objective,
warm start, optimizer, schedule, anchors, masks, moment write and all other
paths are untouched; only the covariate distribution of the supervised pairs
changes.

The clean transform is read from the already-stored
``val_data_loaders[t].dataset.transform`` (the same object
``create_distributions`` uses), so the pairing uses exactly the statistics the
readout consumes.  This is a *data-view* correction: no coefficient, no task
index, no class count, no protocol literal.

Fail-closed behaviour: if the clean transform cannot be resolved (missing
val loader / missing dataset images / unsupported storage), the mechanism
raises rather than silently falling back to the augmented view.
"""
from __future__ import annotations

import os
from typing import Dict

import numpy as np
import torch
from torch.utils.data import Dataset
from PIL import Image

ENV_FLAG = "GLIA_H6_CVT"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the CVT flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_clean_view_boundary_refit", False))


class _CleanViewDataset(Dataset):
    """Deterministic clean-view twin of a task's train split.

    Wraps the raw image storage of ``base`` (the train dataset of the current
    task) and applies ``clean_transform`` (the val/test transform of the same
    task) on every ``__getitem__``.  Returns ``(image, y)`` like the parent
    dataset so a plain DataLoader drop-in works.
    """

    def __init__(self, base, clean_transform):
        self.base = base
        self.clean_transform = clean_transform
        self.labels = getattr(base, "labels", None)
        self.images = getattr(base, "images", None)
        if self.images is None or self.labels is None:
            raise ValueError("clean-view pairing requires dataset.labels/images")

    def __len__(self):
        return len(self.base)

    def __getitem__(self, index):
        raw = self.images[index]
        if isinstance(raw, (str, os.PathLike)):
            image = Image.open(raw).convert("RGB")
        else:
            image = Image.fromarray(np.asarray(raw))
        image = self.clean_transform(image)
        y = int(self.labels[index])
        return image, y


def clean_view_loader(appr, t, trn_loader, val_loader):
    """Build a clean-view DataLoader twin of ``trn_loader`` for task ``t``.

    The clean transform is resolved from the val loader of the *same* task
    (the exact object ``create_distributions`` uses to build the stored
    prototypes).  Falls back to the parent's val loader argument if the
    stored per-task val loaders are unavailable.  Returns ``None`` when the
    clean transform cannot be resolved (caller decides how to fail).
    """
    clean_transform = None
    cand = None
    vl = getattr(appr, "val_data_loaders", None) or []
    if vl and int(t) < len(vl) and getattr(vl[int(t)], "dataset", None) is not None:
        cand = vl[int(t)].dataset
    elif getattr(val_loader, "dataset", None) is not None:
        cand = val_loader.dataset
    if cand is not None:
        clean_transform = getattr(cand, "transform", None)
        if clean_transform is None:
            clean_transform = getattr(cand, "transforms", None)
    if clean_transform is None:
        return None
    twin = _CleanViewDataset(trn_loader.dataset, clean_transform)
    return torch.utils.data.DataLoader(
        twin,
        batch_size=trn_loader.batch_size,
        num_workers=trn_loader.num_workers,
        shuffle=False,
        drop_last=False,
    )


def view_shift_stats(z_aug: torch.Tensor, z_clean: torch.Tensor,
                     sample: int = 4096) -> Dict[str, float]:
    """Measurable size of the augmented-vs-clean feature shift.

    Returns per-view mean norms, the mean/median pair distance between the
    same image's two views, and the relative shift
    ``||mean_clean - mean_aug|| / ||mean_clean||`` — the direct observable of
    the covariate offset the parent refit ignores.
    """
    out = {
        "cvt_pairs": 0,
        "cvt_aug_mean_norm": 0.0,
        "cvt_clean_mean_norm": 0.0,
        "cvt_pair_dist_mean": 0.0,
        "cvt_pair_dist_median": 0.0,
        "cvt_pair_dist_rel": 0.0,
        "cvt_view_shift_rel": 0.0,
    }
    if z_aug is None or z_clean is None:
        return out
    a = z_aug.detach().float().reshape(-1, z_aug.shape[-1])
    c = z_clean.detach().float().reshape(-1, z_clean.shape[-1])
    n = min(int(a.shape[0]), int(c.shape[0]))
    if n < 2:
        return out
    if n > sample:
        idx = torch.arange(n)[:sample]
        a = a[idx]
        c = c[idx]
        n = int(sample)
    else:
        a = a[:n]
        c = c[:n]
    ma = a.mean(dim=0)
    mc = c.mean(dim=0)
    pair = (a - c).norm(dim=1)
    denom = float(mc.norm())
    out.update({
        "cvt_pairs": int(n),
        "cvt_aug_mean_norm": float(ma.norm()),
        "cvt_clean_mean_norm": float(denom),
        "cvt_pair_dist_mean": float(pair.mean()),
        "cvt_pair_dist_median": float(pair.median()),
        "cvt_pair_dist_rel": float(pair.mean() / max(denom, 1e-12)),
        "cvt_view_shift_rel": float((mc - ma).norm() / max(denom, 1e-12)),
    })
    return out

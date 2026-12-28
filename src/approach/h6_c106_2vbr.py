# -*- coding: utf-8 -*-
"""C106 2VBR — two-view pooled boundary-refit pairs.

Scientific object
-----------------
Every stored prototype (old or newborn) is a **two-view pooled** statistic:
``create_distributions`` builds class means/covariances from the concatenation
of ``f(x)`` and ``f(flip(x))`` (pooled mean ``mu_po = 0.5 (mu_+ + mu_-)`` and a
pooled covariance that carries the flip-dispersion term).  The boundary
A-map, however, is regressed on **single-view** pairs

    A* = argmin_A E_x || A(f_old(x)) - f_new(x) ||^2

(and the paired ridge-affine teacher is fitted on the same single-view rows).
The regression's covariate/target functionals are therefore single-view
features while the objects it is applied to (the stored pooled prototypes)
are two-view functionals.

C106 hypothesis: pooling both sides of every boundary-refit pair over the
two views,

    z_old^2v = 0.5 [ f_old(x) + f_old(flip x) ],
    z_new^2v = 0.5 [ f_new(x) + f_new(flip x) ],

aligns the regression's source/target functional with the pooled prototype
functional and reduces the view-noise variance of the paired covariates
(errors-in-variables attenuation of the fitted map): the view-specific
component of each paired feature acts as covariate noise for the regression
the readout ultimately uses (transported class centres).

Scope of the change
-------------------
Boundary refit only: the per-batch paired features inside ``_adapt_routed``
and ``_adapt_unrouted_quadrature`` (for tasks before LEBT onset) and the
paired rows of ``_h6_affine_support_teacher``.  No loss form, weight, mask,
prototype, covariance, readout or training step is modified; with the flag
off the parent single-view arithmetic is reproduced bit-for-bit (no extra
forward pass, no extra RNG draw).
"""
from __future__ import annotations

import os

import torch

ENV_FLAG = "GLIA_H6_C106"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the 2VBR flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_boundary_refit_two_view_pairs", False))


@torch.no_grad()
def two_view_pooled(model, images):
    """Return ``(z_avg, view_gap)`` with ``z_avg = 0.5(f(x) + f(flip x))``.

    ``view_gap`` is the relative mean flip displacement
    ``mean_b ||f(x_b) - f(flip x_b)|| / (mean_b ||f(x_b)|| + 1e-8)`` — the
    telemetry quantity that shows the two views actually differ on real data.
    """
    z_pos = model(images)
    z_neg = model(torch.flip(images, dims=(3,)))
    z = 0.5 * (z_pos + z_neg)
    zp = z_pos.detach().float()
    zn = z_neg.detach().float()
    gap = float((zp - zn).norm(dim=1).mean()) / (float(zp.norm(dim=1).mean()) + 1e-8)
    return z, gap


@torch.no_grad()
def refit_pair_features(model, old_model, images, enabled, stats=None):
    """Paired boundary-refit features.

    ``enabled=False`` reproduces the parent single-view pair bit-for-bit and
    performs no flip forward.  ``enabled=True`` computes the two-view pooled
    pair ``(z_new^2v, z_old^2v)`` and records the view gaps into ``stats``.
    """
    if not enabled:
        return model(images), old_model(images), None
    z_new, gap_new = two_view_pooled(model, images)
    z_old, gap_old = two_view_pooled(old_model, images)
    if stats is not None:
        stats.update(int(images.shape[0]), gap_old, gap_new)
    return z_new, z_old, (gap_new, gap_old)


class RefitPairStats:
    """Running boundary-refit pair statistics (telemetry only)."""

    def __init__(self):
        self.batches = 0
        self.samples = 0
        self.gap_old_sum = 0.0
        self.gap_new_sum = 0.0

    def update(self, n, gap_old, gap_new):
        n = int(n)
        self.batches += 1
        self.samples += n
        self.gap_old_sum += float(gap_old)
        self.gap_new_sum += float(gap_new)

    def record(self, task, epochs):
        b = max(1, int(self.batches))
        return {
            "event": "h6_c106_2vbr",
            "phase": "boundary_refit",
            "task": int(task),
            "c106_refit_epochs": int(epochs),
            "c106_pooled_batches": int(self.batches),
            "c106_pooled_samples": int(self.samples),
            "c106_view_gap_old": float(self.gap_old_sum / b),
            "c106_view_gap_new": float(self.gap_new_sum / b),
        }

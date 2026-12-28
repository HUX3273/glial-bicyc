# -*- coding: utf-8 -*-
"""C097 SGNA — feature-scale-gauge-normalised stability anchor.

Scientific object
-----------------
The H6-AR new->old anchor is a raw-coordinate mean squared error

    L_anchor(z_new, z_old) = mean_i || D_g(z_new_i) - z_old_i ||^2 ,

computed in ``bicyc_lebt.Appr._distill_routed`` as ``L_new2old`` and weighted
by the frozen ``lambda_bi = 2.95`` together with the adapter / cycle MSE terms.
``z_old`` is the frozen previous model's feature of the current batch and
``D_g(z) = z + (D(z) - z) P_D`` is the LEBT spectral transport map.

The canonical readout is invariant to a global positive rescaling of the
feature frame: every query and every stored prototype is L2-normalised before
the Mahalanobis form is evaluated, so ``(z, mu) -> (alpha z, alpha mu)`` leaves
every decision unchanged.  The cross-entropy term is invariant as well once the
classifier head rescales with the features.  The anchor is *not* invariant: it
scales as ``alpha^2``.  Consequently the effective stability/plasticity ratio
``||grad_anchor|| / ||grad_CE||`` grows with the arbitrary feature-scale gauge
of the frame, which is not a constant of the algorithm:

  * every LEBT boundary pushes the stored old-class Gaussians through ``A_g``;
    the transport dilates the stored within-class trace by ~1.09-1.15x per hop
    (C069 archive; Brain design record for C095 10ep P3: mean within-class
    energy 160.79 at task 5 -> 1078.25 at task 19, a 6.7x growth over 14 hops),
    i.e. the model's feature scale itself grows along the chain;
  * the frozen ``lambda_bi`` was calibrated at the feature scale of the onset
    configuration, so the *relative* anchor dose is the onset dose multiplied
    by ``s_t^2 / s_ref^2`` (up to ~6.7x at the end of P3 and ~1.7x at the end
    of P0 at 10ep, and larger at longer budgets).

This gauge drift is protocol-dependent by construction: P3 accumulates 15
LEBT hops (tasks 5..19) against 5 on P0, so the same frozen config imposes a
much stiffer anchor on late P3 tasks than on P0.  It predicts the observed
failure profile: late-task acquisition deficits (P3 t14/t19, P0 t9) and the
long-horizon late-task acquisition collapse, with P3 hit harder than P0.

Mechanism
---------
Measure the teacher feature power of every routed batch,

    s_t^2 = mean_{i,d} z_old[i, d]^2          (detached, frozen teacher),

capture the reference ``s_ref^2`` at the first routed (LEBT-active) batch of
the run, and express the anchor in relative units:

    f_t = min(1, s_ref^2 / max(s_t^2, eps))   in [MIN_FACTOR, 1]
    L_anchor' = f_t * L_anchor

``f_t`` is 1 at the onset batch (bit-identical parent arithmetic there) and
decreases in proportion to the accumulated feature-power growth; it never
exceeds 1 (the mechanism never strengthens the anchor beyond the frozen
onset dose).  Only ``L_new2old`` is rescaled: it is the sole KD term whose
gradient reaches the backbone (``L_old2new``, the cycles and the cosine
``L_pair`` train the adapter / distiller only and are left untouched so the
boundary transport fit is not slowed down).

Everything is derived from observable model state: no task index, no protocol
label, no future information and no stored old samples enter.  ``f_t`` depends
on the feature-scale gauge only; under a global rescaling of the frame the
factor is invariant, so the anchor's relative dose becomes gauge-invariant.

Telemetry (emitted from ``bicyc_lebt_apg.post_train_process`` as an
``h6_c097_sgna`` record, aggregated into diag_counts by max): ``c097_sgna_active``,
``c097_sgna_batches``, ``c097_sgna_ref2``, ``c097_sgna_s2_last``,
``c097_sgna_growth_max`` (max s_t^2/s_ref^2), ``c097_sgna_factor_last``,
``c097_sgna_factor_min``, ``c097_sgna_weaken_max`` (max 1 - f_t).
"""
from __future__ import annotations

import math
import os

ENV_FLAG = "GLIA_H6_SGNA"
# Numerical guard only: bounds the extreme tail of the factor.  The observed
# range at the 10ep screen is ~[0.15, 1.0]; the floor never binds in practice.
MIN_FACTOR = 0.05
EPS_S2 = 1e-12


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the SGNA flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_scale_gauge_normalized_anchor", False))


def feature_power(z_old) -> float:
    """Mean squared feature magnitude of a detached teacher batch."""
    if z_old is None:
        return 0.0
    try:
        zf = z_old.detach().float()
        if zf.numel() == 0:
            return 0.0
        s2 = float(zf.pow(2).mean().item())
    except Exception:
        return 0.0
    if not math.isfinite(s2) or s2 <= 0.0:
        return 0.0
    return s2


class AnchorScaleGauge:
    """Run-fixed reference gauge for the new->old anchor dose."""

    def __init__(self, min_factor: float = MIN_FACTOR):
        self.min_factor = float(min_factor)
        self.ref2 = None
        self.batches = 0
        self.s2_last = 0.0
        self.s2_max = 0.0
        self.factor_last = 1.0
        self.factor_min = 1.0
        self.factor_sum = 0.0
        self.weaken_max = 0.0

    def observe(self, z_old) -> float:
        """Return the multiplicative factor for the current routed batch."""
        s2 = feature_power(z_old)
        if s2 <= 0.0:
            # Fail open: never modify the parent arithmetic on degenerate input.
            return 1.0
        if self.ref2 is None:
            self.ref2 = s2
        self.batches += 1
        self.s2_last = s2
        self.s2_max = max(self.s2_max, s2)
        growth = s2 / max(self.ref2, EPS_S2)
        raw = self.ref2 / max(s2, EPS_S2)
        factor = min(1.0, raw)
        factor = max(self.min_factor, factor)
        self.factor_last = float(factor)
        self.factor_min = min(self.factor_min, float(factor))
        self.factor_sum += float(factor)
        self.weaken_max = max(self.weaken_max, 1.0 - float(factor))
        self._last_growth = float(growth)
        return float(factor)

    @property
    def growth_max(self) -> float:
        if self.ref2 is None or self.ref2 <= 0.0:
            return 0.0
        return float(self.s2_max / self.ref2)

    def stats(self) -> dict:
        return {
            "batches": int(self.batches),
            "ref2": float(self.ref2) if self.ref2 is not None else 0.0,
            "s2_last": float(self.s2_last),
            "growth_max": float(self.growth_max),
            "factor_last": float(self.factor_last),
            "factor_min": float(self.factor_min),
            "factor_mean": (float(self.factor_sum / self.batches) if self.batches else 0.0),
            "weaken_max": float(self.weaken_max),
        }

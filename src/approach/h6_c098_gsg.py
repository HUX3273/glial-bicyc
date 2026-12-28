# -*- coding: utf-8 -*-
"""C098 GSG — gauge-consistent APG separability gate for old-class protection.

Scientific object
-----------------
H6-AR scales its native APG old-class protection by the observed loss of
stored old-class Fisher separability produced by the boundary transport
(``bicyc_lebt_apg.adapt_distributions``):

    exposure_gain = 1 / (1 + sep_loss)          in [0.5, 1]
    apg_old_proj_eff = 0.5 * exposure_gain

and ``_current_operator`` uses ``apg_old_proj_eff`` inside the composite
plastic-channel preconditioner.  The gate was introduced so that APG
old-class protection is *reduced* when the A-map transport damages old-class
separability (bounded exposure), instead of staying at full strength.

``amap_separability_loss(old_means, new_means, old_covs)`` measures

    sb   = mean_c || mu_c - mean(mu) ||^2                 (old frame)
    sbn  = mean_c || mu'_c - mean(mu') ||^2               (new frame)
    sw   = mean_c tr(Sigma_c)                             (old frame)
    r_before = sb / (sb + sw),  r_after = sbn / (sbn + sw)
    sep_loss = clip(1 - r_after / r_before, 0, 1)

The ratio is NOT invariant to the feature-scale gauge of the transported
frame: after the transport every stored Gaussian is re-estimated from the
mapped QMC cloud, and the pushforward dilates the within-class trace by
~1.09-1.15x per hop (C069 archive; the Brain design record for C095 10ep P3
reports mean within-class energy 160.79 at task 5 -> 1078.25 at task 19, a
6.7x growth).  A pure dilation ``mu' = alpha mu``, ``Sigma' = alpha^2 Sigma``
multiplies ``sbn`` by ``alpha^2`` while the denominator still uses the
*pre-transport* ``sw``, so

    r_after = alpha^2 sb / (alpha^2 sb + sw) > r_before

and ``sep_loss`` collapses toward 0 (clipped) exactly when the accumulated
transport damage is largest.  In the frozen runs ``exposure_gain`` reaches
1.0 at late tasks (diag_counts: apg_old_proj_eff = 0.5, exposure_gain = 1.0)
even though the stored old-class SNR falls from 0.666 to 0.422 over P3's
LEBT era: the gate is silently disabled by the transport dilation, which is
a units error (between-class scatter in the new frame divided by within-class
scatter in the old frame).

Mechanism
---------
Evaluate both separability ratios in a common gauge: use the *transported*
within-class scatter in the denominator of the post-transport ratio,

    sw' = mean_c tr(Sigma'_c)                      (transported frame)
    r_before = sb  / (sb  + sw )
    r_after  = sbn / (sbn + sw')
    sep_loss = clip(1 - r_after / r_before, 0, 1)

The map is exact and parameter-free:

  * under a pure frame dilation (mu -> alpha mu, Sigma -> alpha^2 Sigma) both
    numerator and denominator of r_after scale by alpha^2, so sep_loss is
    exactly invariant and equals 0 when the shape is preserved;
  * under a genuine loss of separability (SNR drop, as measured on P3:
    0.666 -> 0.422) sep_loss becomes positive at the late tasks, restoring
    the gate's intended release of APG old-class protection;
  * it uses only stored statistics already available at the boundary
    (``old_means``, ``old_covs`` before the transport and ``self.means``,
    ``self.covs`` after it); no data, label, task index, protocol literal or
    future information enters; nothing in the readout, transport write or
    training loss is modified.

Telemetry (emitted as an ``h6_c098_gsg`` record from
``bicyc_lebt_apg.adapt_distributions``, max-aggregated into diag_counts):
``c098_gsg_calls``, ``c098_sep_legacy``, ``c098_sep_gauge``,
``c098_gain_legacy``, ``c098_gain_gauge``, ``c098_gauge_excess``,
``c098_sb``, ``c098_sw``, ``c098_sbn``, ``c098_swn``,
``c098_swn_over_sw``, ``c098_sbn_over_sb``.
"""
from __future__ import annotations

import math
import os

ENV_FLAG = "GLIA_H6_GSG"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the GSG flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_gauge_consistent_separability", False))


def separability_terms(old_means, new_means, old_covs, new_covs):
    """Return the four raw second-moment terms (sb, sbn, sw, swn) or None."""
    try:
        om = old_means.detach().float() if hasattr(old_means, "detach") else None
        nm = new_means.detach().float() if hasattr(new_means, "detach") else None
        oc = old_covs.detach().float() if hasattr(old_covs, "detach") else None
        nc = new_covs.detach().float() if hasattr(new_covs, "detach") else None
        if om is None or nm is None or oc is None or nc is None:
            return None
        if om.ndim != 2 or nm.shape != om.shape or om.numel() == 0:
            return None
        if oc.shape[0] != om.shape[0] or nc.shape[0] != om.shape[0]:
            return None
        if oc.shape[1:] != (om.shape[1], om.shape[1]) or nc.shape[1:] != (om.shape[1], om.shape[1]):
            return None
        n_c = max(1, int(om.shape[0]))
        mc = om - om.mean(0, keepdim=True)
        mnc = nm - nm.mean(0, keepdim=True)
        sb = float((mc * mc).sum().item()) / n_c
        sbn = float((mnc * mnc).sum().item()) / n_c
        sw = float(oc.diagonal(dim1=-2, dim2=-1).sum().item()) / n_c
        swn = float(nc.diagonal(dim1=-2, dim2=-1).sum().item()) / n_c
        vals = (sb, sbn, sw, swn)
        if not all(math.isfinite(v) and v >= 0.0 for v in vals):
            return None
        return sb, sbn, sw, swn
    except Exception:
        return None


def amap_separability_loss_gauge(old_means, new_means, old_covs, new_covs) -> float:
    """Gauge-consistent relative loss of stored old-class separability.

    Identical in form to ``h6_invariant_ops.amap_separability_loss`` except
    that the post-transport ratio uses the transported within-class scatter
    ``swn`` instead of the pre-transport ``sw``, so a uniform dilation of the
    transported frame cancels exactly.  Returns a bounded value in [0, 1];
    0.0 (fail open) on degenerate or non-finite input.
    """
    terms = separability_terms(old_means, new_means, old_covs, new_covs)
    if terms is None:
        return 0.0
    sb, sbn, sw, swn = terms
    eps = 1e-8 * max(1.0, sb + sw, sbn + swn)
    r_before = sb / (sb + sw + eps)
    r_after = sbn / (sbn + swn + eps)
    if r_before <= 0.0:
        return 0.0
    val = 1.0 - r_after / r_before
    if not math.isfinite(val):
        return 0.0
    return float(max(0.0, min(1.0, val)))


def amap_separability_loss_legacy(old_means, new_means, old_covs) -> float:
    """Parent mixed-gauge ratio (diagnostic reference only)."""
    terms = separability_terms(old_means, new_means, old_covs, old_covs)
    if terms is None:
        return 0.0
    sb, sbn, sw, _swn = terms
    eps = 1e-8 * max(1.0, sb + sw, sbn + sw)
    r_before = sb / (sb + sw + eps)
    r_after = sbn / (sbn + sw + eps)
    if r_before <= 0.0:
        return 0.0
    val = 1.0 - r_after / r_before
    if not math.isfinite(val):
        return 0.0
    return float(max(0.0, min(1.0, val)))


def exposure_gain_from_sep(sep_loss: float, scale: float = 1.0) -> float:
    """Parent bounded exposure gain 1 / (1 + scale * sep_loss)."""
    c = max(0.0, float(scale))
    loss = max(0.0, min(1.0, float(sep_loss)))
    return float(1.0 / (1.0 + c * loss))

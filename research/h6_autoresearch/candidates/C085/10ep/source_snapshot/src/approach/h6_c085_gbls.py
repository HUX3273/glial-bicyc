# -*- coding: utf-8 -*-
"""C085 GBLS — gauge-balanced LEBT sufficient statistics (compliant resubmission).

Scientific object
-----------------
Every LEBT-active boundary pushes each stored old-class Gaussian through the
boundary map ``A_g`` and re-estimates its moments from the mapped QMC cloud::

    mu_c' = mean(A_g(X_c)),   Sigma_c' = Cov(A_g(X_c)),   X_c = mu_c + Z L_c^T .

The stored covariance trace is therefore re-scaled by the local Jacobian of
``A_g`` at every hop (measured ~1.09-1.10x per LEBT hop, C069 archive).  A
class born at task ``s`` has been transported ``t - s`` times, so at task ``t``
the stored old-class covariances carry a **heterogeneous gauge**::

    Sigma_c  ~  g_c * Sigma_c^0 ,    g_c ~ (1.1)^(t - s_c)   (up to ~4x at t=15 on P3)

The readout itself is gauge-free (``norm_cov`` divides each covariance by its
own diagonal), so this drift is invisible there.  But every active LEBT/APG
statistic that averages covariances *across classes* uses the raw stored
matrices:

  1. ``lebt_controller.build``: ``Sig = mean_c covs_raw_c`` -> trace-normalised
     ``Sig_n`` -> the slow Ca operator ``C_slow`` (EMA with tau=0.5).  Every
     LEBT mask is a function of C_slow: ``v_old = diag(U_old^T C_slow U_old)``
     and ``v_new = diag(U_new^T C_slow U_new)`` drive the consolidation /
     overlap profiles ``ca_*`` / ``ov_*`` and therefore ``M_A``, ``M_D``,
     ``P_A``, ``P_D`` and the cycle weights ``W_cyc``.
  2. ``apg_support_confidence``: ``w_j = mean_c q_j^T Sigma_c q_j`` (the
     within-class term of the per-direction support confidence, computed on
     ``self.covs``).  It drives the APG support prior (free-gain channel) and
     the calibrated old-class protection weights ``pold_w`` (C015).

A class whose gauge grew by ~4x contributes ~4x the weight of a newborn class
to each of these cross-class averages.  As boundaries accumulate the routing
geometry is therefore dominated by the oldest classes' (inflated) covariance
structure rather than by a class-balanced view of stored memory.

Scope note (source fact, verified on the base tree): the H6-AR active build
path calls ``build_full_discriminative_basis(centres, covs=...)`` with
``grad_z=None``, which falls to the raw class-centre scatter ``zc^T zc / B``
and does NOT invoke ``whitened_centers_fisher_basis`` (that helper is only
reached through ``extract_subspace_and_weights``).  GBLS therefore targets
exactly the two active cross-class covariance averages above and makes no
claim about a whitening-matrix site.

Provenance
----------
This is the compliant resubmission of the C082 GBLS hypothesis.  C082's 10ep
canonical metrics satisfied the strict gate (STAGE_PASSED) but its evidence
block violated the schema guard (non-diag_counts key in ``activation_counts``
and a list-typed ``effect_counters``); the Controller memory records the
hypothesis as explicitly NOT falsified and asks for a resubmission with a
compliant evidence block.  The mathematics below is unchanged; only the
module/flag/counter names and the evidence block are new.

Mechanism
---------
Gauge-fix the sufficient statistics: inside those cross-class averages, use
each class's **shape** covariance with its mean diagonal normalised to one::

    Sigma~_c = Sigma_c / (tr(Sigma_c) / S)     (trace(Sigma~_c) = S)

The map is exact and parameter-free:

  * if all classes share the same gauge (tr Sigma_c / S = const), Sigma~_c
    equals Sigma_c up to that common scalar and the downstream quantities are
    unchanged (a common rescaling of every covariance only rescales the
    trace-normalised Sig_n / C_slow and the confidence ratio
    c_j = b_j / (b_j + w_j) is invariant);
  * if gauges differ, the cross-class weighting becomes uniform by
    construction: no class's influence grows with its age (number of hops);
  * the raw stored state (means, covs, covs_raw) is NOT modified; the readout
    is NOT modified; the mask definitions are NOT modified -- only the inputs
    of the two cross-class covariance averages named above.

Scalar averages of the trace (e.g. ``amap_separability_loss``'s sw = mean_c
tr(Sigma_c)) are deliberately left untouched: normalising each class before
averaging a scalar leaves the mean of the normalised traces equal to the mean
trace (a no-op), so there is nothing to balance there.

Telemetry counters emitted per stage as an ``h6_c085_gbls`` record:
``g085_active``, ``g085_classes``, ``g085_gauge_cv`` (coefficient of variation
of per-class mean diagonal at stage end), ``g085_sw_delta_rel`` (relative
Frobenius change between the gauge-balanced and raw mean covariance), and the
per-site call counts (``g085_conf_site_calls``, ``g085_slow_ca_site_calls``,
``g085_sites_total``).  Custom counters live only in the telemetry JSONL; the
candidate card's mechanism-evidence block uses the four generic diag_counts
keys.
"""
from __future__ import annotations

import os

import torch

ENV_FLAG = "GLIA_H6_GBLS"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the GBLS flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_gauge_balanced_lebt_stats", False))


def gauge_normalize_covs(covs: torch.Tensor, eps: float = 1e-12) -> torch.Tensor:
    """Return ``covs`` with each class's mean diagonal rescaled to 1.

    ``covs`` is ``(C, S, S)``; the output has the same shape, float32 dtype and
    device, with ``tr(Sigma~_c) = S`` for every class (per-class scalar gauge
    only, shape/correlation structure preserved exactly).
    """
    if not torch.is_tensor(covs) or covs.ndim != 3 or covs.shape[1] != covs.shape[2]:
        raise ValueError(f"covs must be (C, S, S), got {tuple(getattr(covs, 'shape', ()))}")
    x = covs.detach().float()
    mean_diag = torch.diagonal(x, dim1=-2, dim2=-1).mean(dim=-1).clamp_min(float(eps))
    return x / mean_diag[:, None, None]


def gauge_balanced_mean_cov(covs: torch.Tensor, eps: float = 1e-12) -> torch.Tensor:
    """Class-balanced mean covariance ``mean_c Sigma_c / (tr Sigma_c / S)``."""
    return gauge_normalize_covs(covs, eps=eps).mean(dim=0)


@torch.no_grad()
def gauge_cv(covs: torch.Tensor) -> float:
    """Coefficient of variation of per-class mean-diagonal covariance scale."""
    if not torch.is_tensor(covs) or covs.ndim != 3 or covs.shape[0] < 2:
        return 0.0
    m = torch.diagonal(covs.detach().float(), dim1=-2, dim2=-1).mean(dim=-1).clamp_min(1e-12)
    return float(m.std(unbiased=False) / m.mean())


@torch.no_grad()
def sw_relative_change(covs: torch.Tensor, eps: float = 1e-12) -> float:
    """Relative Frobenius change between gauge-balanced and raw mean covariance."""
    if not torch.is_tensor(covs) or covs.ndim != 3 or covs.shape[0] < 1:
        return 0.0
    x = covs.detach().float()
    raw = x.mean(dim=0)
    bal = gauge_normalize_covs(x, eps=eps).mean(dim=0)
    return float((bal - raw).norm() / raw.norm().clamp_min(1e-12))


@torch.no_grad()
def subspace_overlap(U_a: torch.Tensor, U_b: torch.Tensor, rank: int) -> float:
    """Mean squared cosine between the top-``rank`` column subspaces (telemetry)."""
    if U_a is None or U_b is None:
        return 0.0
    r = int(max(1, min(int(rank), U_a.shape[1], U_b.shape[1])))
    a = U_a[:, :r].detach().float()
    b = U_b[:, :r].detach().float()
    a = a / a.norm(dim=0, keepdim=True).clamp_min(1e-12)
    b = b / b.norm(dim=0, keepdim=True).clamp_min(1e-12)
    c = a.t() @ b
    return float((c * c).sum() / float(r))

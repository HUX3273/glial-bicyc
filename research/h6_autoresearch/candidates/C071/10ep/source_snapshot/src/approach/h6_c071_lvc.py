"""C071 LVC — log-volume completion of the canonical normalized Mahalanobis readout.

Scientific object
-----------------
The canonical readout (``bicyc.Appr.eval``, the path ``patch_eval_official``
routes every LEBT-active stage to) scores class ``c`` by the quadratic form

    d_c(u) = (u - m_c)^T P_c (u - m_c),

with ``u = normalize(features)``, ``m_c = normalize(mu_c)`` and
``P_c = C_c^{-1}`` where ``C_c = norm_cov(sym(shrink_cov(Sigma_c, 3)))`` is the
unit-diagonal correlation matrix built from the stored class covariance
(``bicyc.Appr.train_loop``).

For a class-conditional Gaussian ``u | y=c ~ N(m_c, C_c)`` with equal priors the
exact Bayes discriminant is

    d_c(u) + log det C_c ,

so the parent score is the exact Bayes rule only when every ``det C_c`` is
equal (homoscedastic case).  The stored covariances are *heteroscedastic and
cohort dependent*: newborn classes carry a raw feature covariance, old classes
carry the covariance of a composition of nonlinear boundary transports
(QMC-GC closure).  The dropped normaliser ``log det C_c`` is therefore an
uncontrolled class-specific prior term.

Mechanism
---------
Complete the discriminant with the exact normalisation constant

    b_c = log det C_c = - log det P_c ,     s_c(u) = d_c(u) + b_c ,

computed once per stage from the stored ``covs_inverted``.  ``b`` is centred
(``b <- b - mean(b)``), which leaves ``argmin`` unchanged.  The term is
scale-free (``C_c`` has unit diagonal), parameter-free and task/protocol
agnostic: it uses only the stored second-order statistics the readout already
consumes, changes no training path, no prototype, no metric matrix and no
hyper-parameter.

Fail-open behaviour: a non-positive / non-finite determinant contributes a
zero bias for that class and all biases stay finite.  The module exposes
``flag_enabled`` so the mechanism can only switch on through the H6-AR
``H6InvariantConfig`` flag (or be disabled for tests with ``GLIA_H6_LVC=0``).
"""
from __future__ import annotations

import math
import os
from typing import Dict

import torch

ENV_FLAG = "GLIA_H6_LVC"


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the LVC flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_readout_log_volume_completion", False))


@torch.no_grad()
def log_volume_bias_from_precision(covs_inverted: torch.Tensor) -> torch.Tensor:
    """Per-class additive bias ``b_c = log det C_c = -log det P_c`` (centred).

    ``covs_inverted[c]`` is ``P_c = C_c^{-1}`` as built by ``train_loop``.
    The determinant is evaluated in float64 on CPU from the symmetrised
    precision; a non-positive sign or a non-finite value sets that class's
    entry to 0.0 (fail-open).  The returned vector is mean-centred (argmin is
    invariant to a common additive constant) and is float32 on CPU.
    """
    if covs_inverted is None:
        return torch.zeros(0, dtype=torch.float32)
    P = covs_inverted.detach().float().cpu().double()
    if P.ndim != 3 or P.shape[1] != P.shape[2] or P.shape[0] == 0:
        return torch.zeros(0, dtype=torch.float32)
    n = int(P.shape[0])
    b = torch.zeros(n, dtype=torch.float64)
    for c in range(n):
        pc = 0.5 * (P[c] + P[c].t())
        try:
            sign, logabsdet = torch.linalg.slogdet(pc)
            s = float(sign)
            ld = float(logabsdet)
            if s > 0.0 and math.isfinite(ld):
                # log det C_c = - log det P_c
                b[c] = -ld
        except Exception:
            b[c] = 0.0
    if not bool(torch.isfinite(b).all()):
        b = torch.zeros(n, dtype=torch.float64)
    if n > 0:
        b = b - b.mean()
    return b.to(dtype=torch.float32)


def apply_log_volume_bias(dist: torch.Tensor, bias: torch.Tensor) -> torch.Tensor:
    """Return ``dist + bias`` broadcast over the class axis (pure helper)."""
    if dist is None or bias is None:
        return dist
    if bias.numel() == 0 or int(bias.numel()) != int(dist.shape[-1]):
        return dist
    b = bias.to(device=dist.device, dtype=dist.dtype).reshape(1, -1)
    return dist + b


def bias_summary(bias: torch.Tensor, n_new: int = 0) -> Dict[str, float]:
    """Telemetry summary of the per-class log-volume bias.

    ``n_new`` is the number of classes born in the most recent task (the last
    ``n_new`` rows of the stored statistics); the cohort gap
    ``mean(b_new) - mean(b_old)`` is the direct observable of a systematic
    volume difference between the newborn and the transported cohorts.
    """
    if bias is None or bias.numel() == 0:
        return {
            "lvc_classes": 0,
            "lvc_bias_std": 0.0,
            "lvc_bias_range": 0.0,
            "lvc_bias_absmean": 0.0,
            "lvc_bias_old_mean": 0.0,
            "lvc_bias_new_mean": 0.0,
            "lvc_bias_cohort_gap": 0.0,
        }
    b = bias.detach().float()
    n = int(b.numel())
    nn = max(0, min(int(n_new), n))
    no = n - nn
    old_mean = float(b[:no].mean()) if no > 0 else 0.0
    new_mean = float(b[no:].mean()) if nn > 0 else 0.0
    return {
        "lvc_classes": n,
        "lvc_bias_std": float(b.std(unbiased=False)),
        "lvc_bias_range": float(b.max() - b.min()),
        "lvc_bias_absmean": float(b.abs().mean()),
        "lvc_bias_old_mean": old_mean,
        "lvc_bias_new_mean": new_mean,
        "lvc_bias_cohort_gap": float(new_mean - old_mean),
    }

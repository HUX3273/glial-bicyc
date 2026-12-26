"""C054 TPRC: tangent-projected readout covariance.

The canonical BiCyC readout classifies a feature ``x`` by comparing the
L2-normalised feature ``x^ = x/||x||`` with the L2-normalised prototype
``mu^ = mu/||mu||``:

    d_c(x) = (x^ - mu^_c)^T P_c (x^ - mu^_c),      P_c = inv(R_c)

where ``R_c = norm_cov(shrink_cov(Sigma_c, 3))`` is built from the stored
RAW-feature covariance ``Sigma_c`` (plus the 3x mean-diagonal shrinkage and
the per-coordinate correlation normalisation).

The difference ``x^ - mu^_c`` is tangent to the unit sphere at ``mu^_c`` (to
first order orthogonal to ``u_c = mu_c/||mu_c||``), yet ``Sigma_c`` contains a
radial component along ``u_c`` (feature-norm variance and radial-tangent
covariance) that the normalised readout never compares.  Through the inverse
of ``shrink_cov(Sigma_c, 3)`` that radial component enters the tangent block of
the precision as a Schur-complement term: in the raw (un-normalised) metric

    [(Sigma + 3 mu I)^{-1}]_tt = ( Sigma_tt + 3 mu I_tt
                                   - sigma_rt sigma_rt^T / sigma_rr )^{-1}

i.e. the parent metric on the tangent space is the precision *conditioned on*
the discarded radial coordinate, and it depends on the radial variance
``sigma_rr`` and the radial-tangent covariance ``sigma_rt``.  The correlation
normalisation then rescales this by the per-coordinate diagonal, which does not
remove the dependence.

Boundary transport multiplies the stored covariance by the adapter Jacobian at
every hop; the component along ``u_c`` (feature-norm drift) grows along a task
chain (C015 30ep: within-class trace P0 273.6 -> 605.2, P3 325.8 -> 1984.6).
The parent metric therefore keeps deforming through a direction the readout
never reads.

TPRC replaces the stored covariance by its tangent projection at the class
mean direction

    Sigma~_c = Pi_c Sigma_c Pi_c,      Pi_c = I - u_c u_c^T

before the unchanged parent pipeline ``shrink_cov(., 3) -> norm_cov -> inv``.
The scalar ``1/||mu_c||^2`` of the normalisation Jacobian cancels exactly in
that pipeline and is omitted.  ``Sigma~_c`` satisfies

  * ``Sigma~_c u_c = 0`` and ``d^T Sigma~_c d = d^T Sigma_c d`` for every
    tangent ``d`` (the tangent second moment is preserved exactly);
  * ``P~_c`` is *exactly invariant* to any radial modification
    ``Sigma_c + lambda u u^T + u v^T + v u^T``, because ``Pi_c`` annihilates
    all of it -- the readout metric no longer depends on norm drift;
  * in the un-normalised metric ``P~_c[tt] = (Sigma_tt + 3 mu~ I)^{-1}``, the
    marginal tangent precision instead of the conditional Schur complement.

Everything is opt-in (``tprc_enabled`` requires the H6 config flag and the
LEBT routed path) and fail-open to the parent covariance on a degenerate
(``||mean|| <= eps``) mean; non-finite input raises.
"""
from __future__ import annotations

import torch


def tprc_enabled(cfg, lebt_active) -> bool:
    """True iff TPRC is requested on an H6 config and the LEBT path is live."""
    if cfg is None or not bool(lebt_active):
        return False
    return bool(getattr(cfg, "use_tangent_readout_covariance", False))


def tangent_project_covariance(mean: torch.Tensor, cov: torch.Tensor,
                               eps: float = 1e-8):
    """Return ``(cov_tangent, meta)`` with ``cov_tangent = Pi cov Pi``.

    ``Pi = I - u u^T`` with ``u = mean / ||mean||``.  The input covariance is
    symmetrised first.  A degenerate mean (``||mean|| <= eps``) falls back to
    the symmetrised raw covariance with ``meta['fallback'] = True`` so the
    readout state can never become invalid; non-finite input raises.
    ``meta['radial_fraction']`` is ``u^T cov u / tr(cov)`` in [0, 1]: the share
    of the stored variance that lives along the readout-discarded direction.
    """
    m = torch.as_tensor(mean).detach().float().reshape(-1)
    c = torch.as_tensor(cov).detach().float()
    d = int(m.numel())
    if c.ndim != 2 or c.shape != (d, d):
        raise ValueError(f"tangent_project_covariance expects cov [{d},{d}], got {tuple(c.shape)}")
    if not bool(torch.isfinite(m).all()) or not bool(torch.isfinite(c).all()):
        raise FloatingPointError("tangent_project_covariance received non-finite input")
    c = 0.5 * (c + c.transpose(0, 1))
    norm = torch.linalg.vector_norm(m, ord=2)
    if float(norm) <= float(eps):
        return c, {"fallback": True, "reason": "degenerate_mean", "radial_fraction": 0.0,
                   "trace_ratio": 1.0}
    u = m / norm
    trace = float(torch.diagonal(c).sum())
    radial_var = float((u @ c @ u).clamp_min(0.0))
    eye = torch.eye(d, device=c.device, dtype=c.dtype)
    proj = eye - torch.outer(u, u)
    c_t = proj @ c @ proj
    c_t = 0.5 * (c_t + c_t.transpose(0, 1))
    if not bool(torch.isfinite(c_t).all()):
        raise FloatingPointError("tangent_project_covariance produced non-finite covariance")
    trace_t = float(torch.diagonal(c_t).sum())
    meta = {
        "fallback": False,
        "reason": "",
        "radial_fraction": radial_var / max(trace, 1e-12),
        "trace_ratio": trace_t / max(trace, 1e-12),
    }
    return c_t, meta

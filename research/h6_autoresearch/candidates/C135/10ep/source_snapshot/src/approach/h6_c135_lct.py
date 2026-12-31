# -*- coding: utf-8 -*-
r"""C135 LCT-A - linearized (affine-regression) covariance transport, active.

Scientific object
-----------------
At every task boundary the deployed transport map ``A_g`` (the boundary adapter
routed through ``P_A``) pushes each stored old-class Gaussian ``N(mu_c, Sigma_c)``
through a deterministic QMC cloud ``X`` and the parent re-estimates the class
covariance from the mapped cloud ``Y = A_g(X)``:

    mu_c'      = mean(Y)
    Sigma_c'   = Cov(Y)                       (Monte-Carlo push-forward)

For a nonlinear map the push-forward covariance splits into two parts

    Cov(Y) = Cov(Y, X) Sigma_c^{-1} Cov(X, Y)  +  Cov(Y - T(X))
             \____________ linear part _______/    \_ curvature residual _/

where ``T`` is the best affine approximation of ``A_g`` over the class's own
Gaussian support (``T(x) = mu_Y + Cov(Y,X) Sigma_c^{-1} (x - mu_c)``).  The
curvature residual is a PSD "blur" that is added at every hop; a curved
network acts like a direction-agnostic diffusion on the stored correlation
shape, so the old-class correlation shape flattens toward isotropy while a
freshly born class (estimated from the current model's train features) is
sharp.  In the L2-normalised Mahalanobis readout a flattened old-class
precision gives smaller quadratic distances on generic queries than the sharp
newborn Gaussian, so the newborn loses its own queries to old prototypes at
long horizons (C074 200ep P3 telemetry: stored covariance condition-number
median 395 -> 80, old-class SNR 0.698 -> 0.192, newborn->old capture 13.4%
(stage 1) -> 36.6% (10) -> 50.2% (17)).

Mechanism
---------
Replace only the second-moment write of the transported old-class Gaussians by
the linear part of the push-forward:

    J_hat      = Cov(Y, X) Sigma_c^{-1}              (affine regression Jacobian)
    Sigma_lin  = J_hat Sigma_c J_hat^T = Cov(Y,X) Sigma_c^{-1} Cov(X,Y)

and blend it with the parent Monte-Carlo covariance by a state-derived,
budget-adaptive weight

    g(D)       = min(1, (D / D_RAMP) ** 2),   D_RAMP = 20
    Sigma_out  = (1 - g) Sigma_mc + g Sigma_lin

where ``D`` is the current task's own mastery-integrated CE time (mastery
epochs, the same state observable introduced by C131 MGO and used by C129):
``D`` grows with the fraction of the task's own CE reference the running CE
EMA has removed, one unit per epoch.  ``g`` has NO dead zone: it is strictly
positive as soon as ``D > 0``, is ~0.1-0.2 at a 10-epoch task and reaches 1.0
by ``D >= 20`` (a 30-epoch and 200-epoch task).  The transported mean stays
``mean(Y)`` (the affine fit maps mu_c to mu_Y exactly), the covariance
processing (shrink_cov, diag strategy) and the ``covs_raw`` write are
unchanged, and the newborn class path is untouched.

Relation to C133 (the failed reference)
---------------------------------------
C133 (LCT, sha b9e037fc78bf) used the same estimator with a dead zone
``g = clamp((D - 10)/20, 0, 1)^2``.  On a 10-epoch task that weight is exactly
zero on every boundary, so the compliance guard rejected it as an empty op
("effect counter lct_boundaries_delta=0 < 1") and the hypothesis was never
tested (its 10ep metrics are the C122 AVP parent's).  C135 removes the dead
zone (the only change to the mechanism) so the mechanism is actually exercised
by the 10ep screen while staying mild there; the C133 mathematical hypothesis
and its falsifier are preserved unchanged.

Properties
----------
1. Exact identity on affine maps: if A_g is affine on the cloud, Sigma_lin ==
   Sigma_mc and the blend changes nothing.
2. Loewner bound: 0 <= Sigma_lin <= Sigma_mc (the residual covariance is PSD),
   so the linearized covariance never inflates a class.
3. Deterministic: the cloud is regenerated from the stored Gaussian with the
   same moment-matched QMC design used by the QMC-GC state write.
4. No task id, task count, protocol literal or future information enters: the
   blend is a function of the task's own observed CE trajectory only.
5. Fail-closed: degenerate or non-finite inputs return the parent covariance.

The module exposes ``flag_enabled`` so the mechanism switches on only through
the H6-AR ``H6InvariantConfig`` flag (disable in tests with GLIA_H6_C135_LCT=0).
"""
from __future__ import annotations

import math
import os
from typing import Dict, List, Optional, Tuple

import torch

ENV_FLAG = "GLIA_H6_C135_LCT"
EMA_DECAY = 0.95
D_RAMP = 20.0
RIDGE_REL = 1e-8
_EPS = 1e-12


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the LCT flag and env allows it."""
    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_linearized_cov_transport", False))


def _init_state(owner) -> None:
    if not hasattr(owner, "_lct_B"):
        owner._lct_B = 1
    if not hasattr(owner, "_lct_ema"):
        owner._lct_ema = None
    if not hasattr(owner, "_lct_ref_sum"):
        owner._lct_ref_sum = 0.0
        owner._lct_ref_n = 0
        owner._lct_ref = None
        owner._lct_D = 0.0
        owner._lct_batches = 0
        owner._lct_events = 0
        owner._lct_classes = 0
        owner._lct_blend_last = 0.0
        owner._lct_reported = {}
        for name in ("resid", "tr_ratio", "cond_mc", "cond_lin", "cond_old", "shape_fro"):
            setattr(owner, "_lct_sum_" + name, 0.0)
            setattr(owner, "_lct_cnt_" + name, 0)


def reset_task(owner, batches_per_epoch: int) -> None:
    """Reset the per-task mastery state and the LCT telemetry accumulators."""
    _init_state(owner)
    owner._lct_B = max(1, int(batches_per_epoch or 1))
    owner._lct_ema = None
    owner._lct_ref_sum = 0.0
    owner._lct_ref_n = 0
    owner._lct_ref = None
    owner._lct_D = 0.0
    owner._lct_batches = 0
    owner._lct_events = 0
    owner._lct_classes = 0
    owner._lct_blend_last = 0.0
    owner._lct_reported = {}
    for name in ("resid", "tr_ratio", "cond_mc", "cond_lin", "cond_old", "shape_fro"):
        setattr(owner, "_lct_sum_" + name, 0.0)
        setattr(owner, "_lct_cnt_" + name, 0)


def observe_mastery(owner, base_loss) -> float:
    """Per-batch mastery update; returns the task's mastery-integrated epochs D.

    ``D = sum_b mu_b / B`` with ``mu_b = clamp(1 - CE_ema_b / CE_ref, 0, 1)``
    and ``B`` the number of batches per epoch; the reference is the mean CE of
    the task's first epoch.  Identical observable to C131 MGO / C129 MGBR.
    """
    _init_state(owner)
    try:
        l = float(base_loss.detach()) if hasattr(base_loss, "detach") else float(base_loss)
    except Exception:
        l = 0.0
    if not math.isfinite(l) or l < 0.0:
        l = 0.0
    ema = owner._lct_ema
    owner._lct_ema = l if ema is None else (EMA_DECAY * float(ema) + (1.0 - EMA_DECAY) * l)
    B = max(1, int(owner._lct_B))
    owner._lct_batches += 1
    if owner._lct_ref is None:
        owner._lct_ref_sum += l
        owner._lct_ref_n += 1
        if owner._lct_ref_n >= B:
            owner._lct_ref = max(float(owner._lct_ref_sum) / float(owner._lct_ref_n), _EPS)
    else:
        ref = float(owner._lct_ref)
        mu = 1.0 - float(owner._lct_ema) / max(ref, _EPS)
        mu = min(1.0, max(0.0, mu))
        owner._lct_D += mu / float(B)
    return float(owner._lct_D)


def mastery_blend(owner) -> float:
    """Quadratic mastery ramp g(D) = min(1, (D/D_RAMP)^2); no dead zone."""
    _init_state(owner)
    try:
        D = float(getattr(owner, "_lct_D", 0.0))
    except Exception:
        return 0.0
    if not math.isfinite(D) or D <= 0.0:
        return 0.0
    u = D / D_RAMP
    if u >= 1.0:
        return 1.0
    return float(u * u)


def _sym(M: torch.Tensor) -> torch.Tensor:
    return 0.5 * (M + M.t())


def corr_cond(M: torch.Tensor) -> float:
    """Condition number of the correlation shape of a covariance matrix."""
    try:
        C = _sym(M.detach().double())
        d = torch.diagonal(C)
        if not bool(torch.isfinite(C).all()) or float(d.min()) <= 0.0:
            return float("nan")
        sd = d.clamp_min(_EPS).sqrt()
        R = C / (sd[:, None] * sd[None, :])
        R = _sym(R)
        ev = torch.linalg.eigvalsh(R)
        lo = float(ev.min().clamp_min(1e-15))
        hi = float(ev.max())
        if not (math.isfinite(lo) and math.isfinite(hi)) or lo <= 0.0:
            return float("nan")
        return float(hi / lo)
    except Exception:
        return float("nan")


def corr_shape_fro(Ma: torch.Tensor, Mb: torch.Tensor) -> float:
    """Frobenius distance between the correlation shapes of two covariances."""
    try:
        out = []
        for M in (Ma, Mb):
            C = _sym(M.detach().double())
            d = torch.diagonal(C).clamp_min(_EPS).sqrt()
            out.append(C / (d[:, None] * d[None, :]))
        return float(torch.linalg.matrix_norm(out[0] - out[1], ord="fro"))
    except Exception:
        return float("nan")


def linear_covariance(X: torch.Tensor,
                      Y: torch.Tensor) -> Tuple[Optional[torch.Tensor], Dict[str, float]]:
    """Affine-regression (linearized) push-forward covariance of Y given X.

    Returns ``(Sigma_lin in float64, stats)``.  ``Sigma_lin`` is PSD by
    construction (``W^T A W``) and bounded by ``Cov(Y)`` in Loewner order.  On
    degenerate input it returns ``(None, {})`` so the caller keeps the parent.
    """
    stats: Dict[str, float] = {}
    try:
        Xd = X.detach().double()
        Yd = Y.detach().double()
        if Xd.ndim != 2 or Yd.ndim != 2 or Xd.shape != Yd.shape or Xd.shape[0] < 4:
            return None, {}
        if not (bool(torch.isfinite(Xd).all()) and bool(torch.isfinite(Yd).all())):
            return None, {}
        n = int(Xd.shape[0])
        Xc = Xd - Xd.mean(dim=0, keepdim=True)
        Yc = Yd - Yd.mean(dim=0, keepdim=True)
        denom = float(max(n - 1, 1))
        Sxx = (Xc.t() @ Xc) / denom
        Sxy = (Xc.t() @ Yc) / denom
        Syy = (Yc.t() @ Yc) / denom
        Sxx = _sym(Sxx)
        Syy = _sym(Syy)
        d = int(Sxx.shape[0])
        tr_xx = float(torch.diagonal(Sxx).sum())
        lam = RIDGE_REL * max(tr_xx / float(max(d, 1)), _EPS)
        eye = torch.eye(d, dtype=torch.float64, device=Sxx.device)
        A = Sxx + lam * eye
        try:
            W = torch.linalg.solve(A, Sxy)
        except Exception:
            W = torch.linalg.lstsq(A, Sxy).solution
        if not bool(torch.isfinite(W).all()):
            return None, {}
        cov_lin = _sym(W.t() @ A @ W)
        ev = torch.linalg.eigvalsh(cov_lin)
        if float(ev.min()) < 0.0:
            vals, vecs = torch.linalg.eigh(cov_lin)
            cov_lin = _sym((vecs * vals.clamp_min(0.0)) @ vecs.t())
        tr_mc = float(torch.diagonal(Syy).sum())
        tr_lin = float(torch.diagonal(cov_lin).sum())
        resid = _sym(Syy - cov_lin)
        ev_r = torch.linalg.eigvalsh(resid)
        stats = {
            "tr_mc": tr_mc,
            "tr_lin": tr_lin,
            "tr_ratio": (tr_lin / tr_mc) if tr_mc > _EPS else 1.0,
            "resid_frac": (1.0 - tr_lin / tr_mc) if tr_mc > _EPS else 0.0,
            "resid_min_eig": float(ev_r.min()),
            "resid_max_eig": float(ev_r.max()),
        }
        return cov_lin, stats
    except Exception:
        return None, {}


def transported_covariance(pgq, mu, cov_old, samples_new, blend: float):
    """Return ``(cov_out_float32, stats)`` or ``(None, {})`` when inert/unavailable.

    ``blend`` is g(D) in [0, 1].  ``blend <= 0`` returns ``(None, {})`` so the
    caller keeps the parent Monte-Carlo covariance bit-identical.
    """
    if blend is None or float(blend) <= 0.0:
        return None, {}
    try:
        if pgq is None or not hasattr(pgq, "cloud_from_gaussian"):
            return None, {}
        if str(getattr(pgq, "mode", "")) != "qmc_gaussian_closure":
            return None, {}
        X, _meta = pgq.cloud_from_gaussian(mu, cov_old)
        Y = samples_new
        if X is None or Y is None or X.shape != Y.shape:
            return None, {}
        cov_lin, st = linear_covariance(X, Y)
        if cov_lin is None:
            return None, {}
        Yd = Y.detach().double()
        Yc = Yd - Yd.mean(dim=0, keepdim=True)
        cov_mc = _sym((Yc.t() @ Yc) / float(max(int(Yd.shape[0]) - 1, 1)))
        g = float(blend)
        cov_out = (1.0 - g) * cov_mc + g * cov_lin.to(device=cov_mc.device)
        cov_out = _sym(cov_out)
        ev = torch.linalg.eigvalsh(cov_out)
        if float(ev.min()) < 0.0:
            vals, vecs = torch.linalg.eigh(cov_out)
            cov_out = _sym((vecs * vals.clamp_min(0.0)) @ vecs.t())
        if not bool(torch.isfinite(cov_out).all()):
            return None, {}
        cov_out = cov_out.to(device=Y.device, dtype=Y.dtype)
        st = dict(st)
        st["blend"] = g
        st["cond_old"] = corr_cond(cov_old)
        st["cond_mc"] = corr_cond(cov_mc)
        st["cond_out"] = corr_cond(cov_out)
        st["cond_lin"] = corr_cond(cov_lin)
        st["shape_fro_mc_lin"] = corr_shape_fro(cov_mc, cov_lin)
        return cov_out, st
    except Exception:
        return None, {}


def _add_finite(owner, name: str, val) -> None:
    try:
        v = float(val)
    except Exception:
        return
    if not math.isfinite(v):
        return
    acc = "_lct_sum_" + name
    cnt = "_lct_cnt_" + name
    setattr(owner, acc, float(getattr(owner, acc, 0.0)) + v)
    setattr(owner, cnt, int(getattr(owner, cnt, 0)) + 1)


def record_boundary(owner, stats_list: List[Dict[str, float]], blend: float) -> None:
    """Accumulate one boundary event (diagnostics only)."""
    _init_state(owner)
    try:
        owner._lct_blend_last = float(blend)
        owner._lct_events += 1
        for st in stats_list:
            owner._lct_classes += 1
            _add_finite(owner, "resid", st.get("resid_frac", 0.0))
            _add_finite(owner, "tr_ratio", st.get("tr_ratio", 1.0))
            _add_finite(owner, "cond_mc", st.get("cond_mc", float("nan")))
            _add_finite(owner, "cond_lin", st.get("cond_lin", float("nan")))
            _add_finite(owner, "cond_old", st.get("cond_old", float("nan")))
            _add_finite(owner, "shape_fro", st.get("shape_fro_mc_lin", 0.0))
    except Exception:
        pass


def telemetry_record(owner, task: int) -> Dict[str, float]:
    """Task-level delta summary of the LCT boundary writes since last emission."""
    _init_state(owner)
    n = int(getattr(owner, "_lct_classes", 0))
    ev = int(getattr(owner, "_lct_events", 0))
    prev = getattr(owner, "_lct_reported", {}) or {}
    p_n = int(prev.get("classes", 0))
    p_ev = int(prev.get("events", 0))
    dn = max(0, n - p_n)
    dev = max(0, ev - p_ev)
    out = {
        "event": "h6_c135_lct",
        "phase": "task_end",
        "task": int(task),
        "lct_active": 1.0 if dev > 0 else 0.0,
        "lct_boundaries_delta": float(dev),
        "lct_classes_delta": float(dn),
        "lct_blend_last_delta": float(getattr(owner, "_lct_blend_last", 0.0)),
        "lct_mastery_epochs_delta": float(getattr(owner, "_lct_D", 0.0)),
    }
    for name, key in (("resid", "lct_resid_frac_mean_delta"),
                      ("tr_ratio", "lct_tr_ratio_mean_delta"),
                      ("cond_mc", "lct_cond_mc_mean_delta"),
                      ("cond_lin", "lct_cond_lin_mean_delta"),
                      ("cond_old", "lct_cond_old_mean_delta"),
                      ("shape_fro", "lct_shape_fro_mean_delta")):
        acc = "_lct_sum_" + name
        cnt = "_lct_cnt_" + name
        tot = float(getattr(owner, acc, 0.0))
        c = int(getattr(owner, cnt, 0))
        ptot = float(prev.get(acc, 0.0))
        pc = int(prev.get(cnt, 0))
        dtot = max(0.0, tot - ptot)
        dc = max(0, c - pc)
        out[key] = (dtot / dc) if dc > 0 else 0.0
    snap = {"classes": n, "events": ev}
    for name in ("resid", "tr_ratio", "cond_mc", "cond_lin", "cond_old", "shape_fro"):
        acc = "_lct_sum_" + name
        cnt = "_lct_cnt_" + name
        snap[acc] = float(getattr(owner, acc, 0.0))
        snap[cnt] = int(getattr(owner, cnt, 0))
    owner._lct_reported = snap
    return out

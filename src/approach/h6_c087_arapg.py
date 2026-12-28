# -*- coding: utf-8 -*-
"""C087 AR-APG — Acquisition-Reserved APG operator.

Scientific object
-----------------
On APG-active tasks the plastic-channel feature gradient (CE + anti-collapse)
is routed through the effective operator built in
``bicyc_lebt_apg.Appr._current_operator``:

    P = 0.975 I + 0.025 P_apg - 0.375 g Q_old diag(pold_w) Q_old^T

(``GLIA_APG_BLEND=0.10``, ``GLIA_APG_OLD_MIX=0.75``, ``GLIA_APG_OLD_PROJ=0.5``
in the frozen base).  The old-class protection term attenuates the CE feature
gradient along directions that overlap the stored old-class discriminants while
the KD channel is left unrouted (``features_kd = features.view_as(features)``).
The C076 200ep feature-gradient telemetry measured ~15% CE retention loss vs
100% KD retention, a CE/KD feature-gradient ratio that falls from ~1.7 to ~0.86
after APG, and an immediate (diagonal) acquisition collapse on later tasks
that deepens with task index while the operator spectrum stays stable
(trace ~59/64, min eigenvalue ~0.60).

Mechanism
---------
Estimate the current task's discriminative subspace ``U_t`` (rank <= C - 1)
from the current task's own training features via the generalized Fisher
problem

    S_B u = lambda (S_W + eps I) u,

keep the directions with effective positive eigenvalues (capped at C - 1 and
orthonormalised by QR), and reserve them in the operator:

    Q_t = I - U_t U_t^T
    P_acq = U_t U_t^T + Q_t P Q_t

On ``span(U_t)``: ``P_acq = I`` (the current task's discriminative directions
are not attenuated); on the orthogonal complement ``P_acq = Q_t P Q_t`` (the
old-class protection stays in force).  When ``U_t`` is not yet identifiable
(fewer than two classes / degenerate statistics) ``P_acq = P`` exactly.

The statistics use only the current task's training features and labels from
the current window of optimizer steps (no stored old images, no future
information, no class-count or protocol literal).  The subspace is scale
invariant: a global feature rescaling multiplies S_B and S_W by the same a^2
and leaves the generalized eigenvalues and the orthonormal basis unchanged.

``flag_enabled`` gates the mechanism on the H6-AR config flag
``use_acquisition_reserved_apg`` (environment kill switch ``GLIA_H6_ARAPG=0``).
"""
from __future__ import annotations

from typing import Dict, Optional, Tuple

import numpy as np

ENV_FLAG = "GLIA_H6_ARAPG"
_EPS = 1e-12


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the flag and the env allows it."""
    import os

    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_acquisition_reserved_apg", False))


def _as_numpy_f64(x) -> np.ndarray:
    if hasattr(x, "detach"):
        x = x.detach()
    if hasattr(x, "cpu"):
        x = x.cpu()
    if hasattr(x, "numpy"):
        x = x.numpy()
    return np.asarray(x, dtype=np.float64)


def _as_numpy_i64(x) -> np.ndarray:
    if hasattr(x, "detach"):
        x = x.detach()
    if hasattr(x, "cpu"):
        x = x.cpu()
    if hasattr(x, "numpy"):
        x = x.numpy()
    return np.asarray(x, dtype=np.int64).reshape(-1)


def subspace_from_stats(
    counts: np.ndarray,
    sums: np.ndarray,
    second: np.ndarray,
    eps_rel: float = 0.1,
    eig_rel_tol: float = 1e-4,
    max_rank: Optional[int] = None,
) -> Tuple[Optional[np.ndarray], Dict[str, float]]:
    """Generalized Fisher discriminative subspace from class sufficient stats.

    Parameters
    ----------
    counts : [C] sample counts per class in the window.
    sums   : [C, S] sum of features per class.
    second : [C, S, S] sum of outer products z z^T per class.
    eps_rel: relative ridge on S_W (eps = eps_rel * tr(S_W) / S); keeps the
             generalized problem scale free and well conditioned.
    eig_rel_tol: a generalized eigenvalue is effective when it exceeds
             eig_rel_tol * lambda_max.
    max_rank: optional cap (default: number of present classes - 1).

    Returns (U, info); U is [S, r] with orthonormal columns, or None when the
    window cannot identify at least one effective direction.
    """
    counts = np.asarray(counts, dtype=np.float64).reshape(-1)
    sums = np.asarray(sums, dtype=np.float64)
    second = np.asarray(second, dtype=np.float64)
    info: Dict[str, float] = {"rank": 0, "n_present": 0, "n_samples": 0}
    if sums.ndim != 2 or second.ndim != 3:
        return None, info
    if sums.shape[0] != counts.shape[0] or second.shape[:2] != sums.shape:
        return None, info
    dim = int(sums.shape[1])
    if second.shape[2] != dim or dim < 1:
        return None, info
    valid = counts >= 2.0
    n_present = int(np.sum(valid))
    n_samples = float(np.sum(counts[valid])) if n_present else 0.0
    info["n_present"] = n_present
    info["n_samples"] = int(round(n_samples))
    if n_present < 2 or n_samples < 4.0:
        return None, info
    c = counts[valid]
    s = sums[valid]
    q = second[valid]
    means = s / c[:, None]
    total_n = float(np.sum(c))
    mu_bar = np.sum(s, axis=0) / max(total_n, _EPS)
    # Within-class scatter: sum_c (sum_i z_i z_i^T - n_c mu_c mu_c^T).
    sw = np.sum(q, axis=0) - (s / c[:, None]).T @ s
    sw = 0.5 * (sw + sw.T)
    # Between-class scatter: sum_c n_c (mu_c - mu_bar)(mu_c - mu_bar)^T.
    mc = means - mu_bar[None, :]
    sb = (mc * c[:, None]).T @ mc
    sb = 0.5 * (sb + sb.T)
    mean_var = float(np.trace(sw)) / float(dim)
    if not np.isfinite(mean_var) or mean_var <= 0.0:
        return None, info
    eps = float(eps_rel) * mean_var
    if not np.isfinite(eps) or eps <= 0.0:
        eps = max(mean_var, 1.0) * 1e-12
    A = sw + eps * np.eye(dim, dtype=np.float64)
    wa, Va = np.linalg.eigh(0.5 * (A + A.T))
    wa = np.clip(wa, 1e-30, None)
    W = (Va * (1.0 / np.sqrt(wa))[None, :]) @ Va.T
    W = 0.5 * (W + W.T)
    Bt = W @ sb @ W
    Bt = 0.5 * (Bt + Bt.T)
    lam, V = np.linalg.eigh(Bt)
    lam = lam[::-1]
    V = V[:, ::-1]
    lam_max = float(lam[0]) if lam.size else 0.0
    if not np.isfinite(lam_max) or lam_max <= 0.0:
        return None, info
    r_cap = int(n_present - 1)
    if max_rank is not None:
        r_cap = min(r_cap, int(max_rank))
    r_cap = max(0, min(r_cap, dim))
    if r_cap <= 0:
        return None, info
    thr = float(eig_rel_tol) * lam_max
    sel = [j for j in range(r_cap) if float(lam[j]) > thr]
    if not sel:
        return None, info
    U_raw = W @ V[:, sel]
    Q, _R = np.linalg.qr(U_raw, mode="reduced")
    Q = np.ascontiguousarray(Q, dtype=np.float64)
    total_pos = float(np.sum(np.clip(lam, 0.0, None)))
    sel_sum = float(np.sum(np.clip(lam[sel], 0.0, None)))
    info.update({
        "rank": int(Q.shape[1]),
        "eig_top": float(lam_max),
        "eig_min_selected": float(lam[sel[-1]]),
        "eig_trace": float(np.sum(np.clip(lam[:r_cap], 0.0, None))),
        "energy_frac": float(sel_sum / max(total_pos, _EPS)),
        "eps": float(eps),
        "mean_var": float(mean_var),
    })
    return Q, info


def reserve_operator(
    P: np.ndarray, U: Optional[np.ndarray]
) -> Tuple[np.ndarray, Dict[str, float]]:
    """``P_acq = U U^T + (I - U U^T) P (I - U U^T)``.

    U must have orthonormal columns [S, r].  ``U is None`` or r == 0 returns
    the symmetrised parent operator bit-for-bit with zero statistics.
    """
    P = np.asarray(P, dtype=np.float64)
    if P.ndim != 2 or P.shape[0] != P.shape[1]:
        raise ValueError(f"P must be square, got {P.shape}")
    dim = int(P.shape[0])
    Ps = 0.5 * (P + P.T)
    zero = {
        "rank": 0, "trace_delta": 0.0, "release_on_u": 0.0,
        "p_on_u_mean": 1.0, "identity_err": 0.0,
        "min_eig": float(np.min(np.linalg.eigvalsh(Ps))),
        "max_eig": float(np.max(np.linalg.eigvalsh(Ps))),
    }
    if U is None:
        return Ps.copy(), zero
    U = np.asarray(U, dtype=np.float64)
    if U.ndim != 2 or U.shape[0] != dim or U.shape[1] == 0:
        return Ps.copy(), zero
    if not np.isfinite(U).all() or not np.isfinite(Ps).all():
        raise ValueError("non-finite operator or subspace")
    P_u = U @ U.T
    Q = np.eye(dim, dtype=np.float64) - P_u
    M = P_u + Q @ Ps @ Q
    M = 0.5 * (M + M.T)
    diag_u = np.diag(U.T @ Ps @ U)
    release_on_u = float(np.mean(1.0 - diag_u))
    ev = np.linalg.eigvalsh(M)
    stats = {
        "rank": int(U.shape[1]),
        "trace_delta": float(np.trace(M) - np.trace(Ps)),
        "release_on_u": release_on_u,
        "p_on_u_mean": float(np.mean(diag_u)),
        "identity_err": float(np.max(np.abs(M @ U - U))),
        "min_eig": float(ev[0]),
        "max_eig": float(ev[-1]),
    }
    return M, stats


def grad_probe_stats(
    grad: np.ndarray, P: np.ndarray, U: np.ndarray
) -> Dict[str, float]:
    """CE feature-gradient alignment statistics for one routed batch.

    ``grad`` is the pre-routing gradient [B, S] of the CE loss w.r.t. the
    feature tensor; the routed gradient is ``grad @ P.T`` (row convention).
    """
    g = np.asarray(grad, dtype=np.float64)
    if g.ndim != 2:
        raise ValueError(f"grad must be [B,S], got {g.shape}")
    P = np.asarray(P, dtype=np.float64)
    U = np.asarray(U, dtype=np.float64)
    gp = g @ P.T
    gu = g @ U
    gpu = gp @ U
    g2 = float(np.sum(g * g))
    gp2 = float(np.sum(gp * gp))
    gu2 = float(np.sum(gu * gu))
    gpu2 = float(np.sum(gpu * gpu))
    e_before = gu2 / max(g2, _EPS)
    e_after = gpu2 / max(g2, _EPS)
    if gu2 <= 1e-18 * max(g2, 1e-30):
        att_u = 0.0
    else:
        att_u = 1.0 - gpu2 / gu2
    return {
        "calls": 1,
        "e_before": float(e_before),
        "e_after": float(e_after),
        "att_u": float(att_u),
        "norm_ratio": float((gp2 ** 0.5) / max(g2 ** 0.5, _EPS)),
    }


class OnlineFisherTracker:
    """Windowed per-class sufficient statistics -> generalized Fisher basis.

    ``observe`` accumulates class-conditional sums and second moments from the
    current task's training batches only; ``step`` installs a fresh subspace
    every ``every`` optimizer steps and resets the window (so each subspace
    reflects the current representation window, never a previous task).
    """

    def __init__(
        self,
        dim: int,
        every: int = 10,
        eps_rel: float = 0.1,
        eig_rel_tol: float = 1e-4,
        max_rank: Optional[int] = None,
    ):
        self.dim = int(dim)
        if self.dim <= 0:
            raise ValueError(f"dim must be positive, got {dim}")
        self.every = max(1, int(every))
        self.eps_rel = float(eps_rel)
        self.eig_rel_tol = float(eig_rel_tol)
        self.max_rank = None if max_rank is None else int(max_rank)
        self.U: Optional[np.ndarray] = None
        self.info: Dict[str, float] = {}
        self.steps = 0
        self.windows = 0
        self.installs = 0
        self.last_install_step = -1
        self._counts: Optional[np.ndarray] = None
        self._sums: Optional[np.ndarray] = None
        self._second: Optional[np.ndarray] = None

    def _ensure(self, n_classes: int) -> None:
        if self._counts is not None and int(self._counts.shape[0]) >= n_classes:
            return
        C = max(int(n_classes), 2)
        counts = np.zeros(C, dtype=np.float64)
        sums = np.zeros((C, self.dim), dtype=np.float64)
        second = np.zeros((C, self.dim, self.dim), dtype=np.float64)
        if self._counts is not None:
            k = min(C, int(self._counts.shape[0]))
            counts[:k] = self._counts[:k]
            sums[:k] = self._sums[:k]
            second[:k] = self._second[:k]
        self._counts, self._sums, self._second = counts, sums, second

    def observe(self, features, labels) -> None:
        z = _as_numpy_f64(features)
        y = _as_numpy_i64(labels)
        if z.ndim != 2 or int(z.shape[1]) != self.dim:
            return
        if int(y.shape[0]) != int(z.shape[0]) or int(z.shape[0]) == 0:
            return
        if not np.isfinite(z).all():
            return
        if int(y.min()) < 0:
            return
        n_classes = int(y.max()) + 1
        self._ensure(n_classes)
        for c in range(n_classes):
            mask = y == c
            k = int(np.sum(mask))
            if k == 0:
                continue
            zc = z[mask]
            self._counts[c] += float(k)
            self._sums[c] += np.sum(zc, axis=0)
            self._second[c] += zc.T @ zc

    def install(self) -> bool:
        if self._counts is None:
            return False
        U, info = subspace_from_stats(
            self._counts, self._sums, self._second,
            eps_rel=self.eps_rel, eig_rel_tol=self.eig_rel_tol,
            max_rank=self.max_rank,
        )
        self.windows += 1
        self._counts.fill(0.0)
        self._sums.fill(0.0)
        self._second.fill(0.0)
        if U is None:
            self.info = dict(info or {})
            return False
        self.U = U
        self.info = dict(info)
        self.installs += 1
        self.last_install_step = int(self.steps)
        return True

    def step(self) -> bool:
        self.steps += 1
        if self.steps % self.every == 0:
            return self.install()
        return False

    def flush(self) -> bool:
        if self._counts is None or float(np.sum(self._counts)) <= 0.0:
            return False
        return self.install()


def maybe_attach_grad_probe(appr, features_cls, P_np):
    """Register a read-only hook measuring CE gradient alignment with U_t.

    The hook sees ``grad_output`` of the routed feature tensor (the pre-routing
    CE feature gradient g) and compares g with its routed image g P^T inside
    span(U_t).  It returns None so the gradient is untouched.
    """
    if not bool(getattr(appr, "_arapg_probe_on", False)):
        return None
    tracker = getattr(appr, "_arapg_tracker", None)
    if tracker is None or getattr(tracker, "U", None) is None:
        return None
    if not getattr(features_cls, "requires_grad", False):
        return None
    import torch

    U = torch.as_tensor(
        np.ascontiguousarray(tracker.U), device=features_cls.device,
        dtype=torch.float32)
    P = torch.as_tensor(
        np.asarray(P_np, dtype=np.float32), device=features_cls.device,
        dtype=torch.float32)
    acc = getattr(appr, "_arapg_grad_acc", None)
    if not isinstance(acc, dict):
        acc = {}
        appr._arapg_grad_acc = acc
    for k in ("e_before", "e_after", "att_u", "norm_ratio"):
        acc.setdefault(k, 0.0)
    acc.setdefault("calls", 0)

    def _hook(grad):
        with torch.no_grad():
            g = grad.detach().float()
            gp = g @ P.t()
            gu = g @ U
            gpu = gp @ U
            g2 = float(g.pow(2).sum())
            gp2 = float(gp.pow(2).sum())
            gu2 = float(gu.pow(2).sum())
            gpu2 = float(gpu.pow(2).sum())
            acc["calls"] = int(acc.get("calls", 0)) + 1
            acc["e_before"] = float(acc.get("e_before", 0.0)) + gu2 / max(g2, _EPS)
            acc["e_after"] = float(acc.get("e_after", 0.0)) + gpu2 / max(g2, _EPS)
            if gu2 <= 1e-18 * max(g2, 1e-30):
                att = 0.0
            else:
                att = 1.0 - gpu2 / gu2
            acc["att_u"] = float(acc.get("att_u", 0.0)) + att
            acc["norm_ratio"] = float(acc.get("norm_ratio", 0.0)) + (
                (gp2 ** 0.5) / max(g2 ** 0.5, _EPS))
        return None

    return features_cls.register_hook(_hook)

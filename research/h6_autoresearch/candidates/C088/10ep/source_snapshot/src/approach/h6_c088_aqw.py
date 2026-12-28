# -*- coding: utf-8 -*-
"""C088 AQW — Acquisition-metric whitening of the CE feature gradient.

Scientific object
-----------------
On APG-active tasks the CE feature gradient is routed through the effective
operator ``P`` built in ``bicyc_lebt_apg.Appr._current_operator`` while the
canonical readout is a unit-sphere Mahalanobis discriminant with per-class
precision matrices.  The CE head is an affine map on the raw 64-D feature, so
its feature gradient lives in the raw Euclidean metric: directions with large
current-task within-class variance receive the same weight as low-variance
directions, although the readout's precision down-weights the former.  The C076
200ep telemetry records a feature-norm drift (12.5 -> ~32), within-class
scatter growth far exceeding between-class growth, and an immediate (diagonal)
acquisition collapse on later tasks.

Mechanism
---------
Accumulate the current task's class-conditional sufficient statistics from the
current window of optimizer steps (training features and labels only).  Form
the window within-class scatter

    S_W = sum_c sum_{i in c} (z_i - mu_c)(z_i - mu_c)^T,

regularise ``A = S_W + eps I`` with ``eps = rho * tr(S_W) / S`` (rho = 0.1),
and build the trace-normalised inverse square root

    M = A^{-1/2},        M~ = S * M / tr(M)     (tr(M~) = S, mean gain 1).

The CE feature gradient is then preconditioned as

    g_out = M~ P g_in,

i.e. the operator passed to the gradient-routing autograd node is the composed
matrix ``C = M~ P`` (row convention: ``grad_input = grad_output @ C^T``).
``P`` itself, the old-class protection, the KD channel, the LEBT transport and
the readout are untouched.

Properties
----------
* Scale invariance: multiplying features by a > 0 scales S_W by a^2, M by
  a^{-1}, and leaves M~ exactly unchanged (the operator depends only on the
  shape of the current-task within-class covariance).
* Isotropic limit: S_W proportional to I gives M~ = I and C = P exactly
  (bit-identical parent operator).
* Dose: tr(M~) = S keeps the mean gain at one; the mechanism redistributes
  gradient gain across directions (the optimizer clips the global gradient
  norm at 1.0, so the effective change is directional).
* Regularisation: eigenvalues of A lie in [eps, lambda_max + eps], bounding the
  gain spread of M~ without any clamp or fallback.

``flag_enabled`` gates the mechanism on the H6-AR config flag
``use_acquisition_metric_whitening`` (environment kill switch ``GLIA_H6_AQW=0``).
"""
from __future__ import annotations

from typing import Dict, Optional, Tuple

import numpy as np

ENV_FLAG = "GLIA_H6_AQW"
_EPS = 1e-12


def flag_enabled(cfg) -> bool:
    """True only when the H6 config carries the flag and the env allows it."""
    import os

    if str(os.environ.get(ENV_FLAG, "")).strip() == "0":
        return False
    return bool(getattr(cfg, "use_acquisition_metric_whitening", False))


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


def within_scatter_from_stats(
    counts: np.ndarray, sums: np.ndarray, second: np.ndarray
) -> Tuple[Optional[np.ndarray], int, int]:
    """Within-class scatter from class sufficient statistics.

    Returns (S_W, n_present, n_samples); S_W is None when fewer than two
    classes have at least two samples or the scatter is degenerate.
    """
    counts = np.asarray(counts, dtype=np.float64).reshape(-1)
    sums = np.asarray(sums, dtype=np.float64)
    second = np.asarray(second, dtype=np.float64)
    if sums.ndim != 2 or second.ndim != 3:
        return None, 0, 0
    if sums.shape[0] != counts.shape[0] or second.shape[:2] != sums.shape:
        return None, 0, 0
    dim = int(sums.shape[1])
    if second.shape[2] != dim or dim < 1:
        return None, 0, 0
    valid = counts >= 2.0
    n_present = int(np.sum(valid))
    n_samples = int(round(float(np.sum(counts[valid])))) if n_present else 0
    if n_present < 2 or n_samples < 4:
        return None, n_present, n_samples
    c = counts[valid]
    s = sums[valid]
    q = second[valid]
    sw = np.sum(q, axis=0) - (s / c[:, None]).T @ s
    sw = 0.5 * (sw + sw.T)
    if not np.isfinite(sw).all():
        return None, n_present, n_samples
    return sw, n_present, n_samples


def whitening_operator(
    sw: np.ndarray, rho: float = 0.1
) -> Tuple[Optional[np.ndarray], Dict[str, float]]:
    """Trace-normalised inverse square root of ``S_W + rho * mean_var * I``.

    Returns (M, info); M is [S, S] symmetric PSD with tr(M) = S, or None when
    the scatter is degenerate.
    """
    info: Dict[str, float] = {
        "aniso": 0.0, "gain_max": 1.0, "gain_min": 1.0,
        "mean_abs_log_gain": 0.0, "eps": 0.0, "mean_var": 0.0,
    }
    sw = np.asarray(sw, dtype=np.float64)
    if sw.ndim != 2 or sw.shape[0] != sw.shape[1]:
        raise ValueError(f"S_W must be square, got {sw.shape}")
    dim = int(sw.shape[0])
    sw = 0.5 * (sw + sw.T)
    mean_var = float(np.trace(sw)) / float(dim)
    info["mean_var"] = mean_var
    if not np.isfinite(mean_var) or mean_var <= 0.0:
        return None, info
    eps = float(rho) * mean_var
    if not np.isfinite(eps) or eps <= 0.0:
        eps = max(mean_var, 1.0) * 1e-12
    info["eps"] = float(eps)
    A = sw + eps * np.eye(dim, dtype=np.float64)
    wa, Va = np.linalg.eigh(0.5 * (A + A.T))
    wa = np.clip(wa, 1e-30, None)
    info["aniso"] = float(wa[-1] / max(mean_var, _EPS))
    raw = (Va * (1.0 / np.sqrt(wa))[None, :]) @ Va.T
    tr_raw = float(np.trace(raw))
    if not np.isfinite(tr_raw) or tr_raw <= 0.0:
        return None, info
    M = raw * (float(dim) / tr_raw)
    M = 0.5 * (M + M.T)
    if not np.isfinite(M).all():
        return None, info
    ev = np.linalg.eigvalsh(M)
    info.update({
        "gain_max": float(ev[-1]),
        "gain_min": float(ev[0]),
        "mean_abs_log_gain": float(np.mean(np.abs(np.log(np.clip(ev, 1e-12, None))))),
    })
    return M, info


def compose_operator(
    P: np.ndarray, M: Optional[np.ndarray]
) -> Tuple[np.ndarray, Dict[str, float]]:
    """Return ``C = M P`` and its statistics; M=None returns P unchanged."""
    P = np.asarray(P, dtype=np.float64)
    if P.ndim != 2 or P.shape[0] != P.shape[1]:
        raise ValueError(f"P must be square, got {P.shape}")
    Ps = 0.5 * (P + P.T)
    if M is None:
        return Ps.copy(), {
            "trace_before": float(np.trace(Ps)),
            "trace_after": float(np.trace(Ps)),
            "sym_min_eig": float(np.min(np.linalg.eigvalsh(Ps))),
            "sym_max_eig": float(np.max(np.linalg.eigvalsh(Ps))),
            "fro_ratio": 1.0,
        }
    M = np.asarray(M, dtype=np.float64)
    if M.shape != Ps.shape:
        raise ValueError(f"M shape {M.shape} does not match P shape {Ps.shape}")
    if not np.isfinite(M).all() or not np.isfinite(Ps).all():
        raise ValueError("non-finite operator or metric")
    C = M @ Ps
    sym = 0.5 * (C + C.T)
    ev = np.linalg.eigvalsh(sym)
    fro_p = float(np.linalg.norm(Ps, ord="fro"))
    stats = {
        "trace_before": float(np.trace(Ps)),
        "trace_after": float(np.trace(C)),
        "sym_min_eig": float(ev[0]),
        "sym_max_eig": float(ev[-1]),
        "fro_ratio": float(np.linalg.norm(C, ord="fro") / max(fro_p, _EPS)),
    }
    return C, stats


def grad_probe_stats(
    grad: np.ndarray, P: np.ndarray, C: np.ndarray
) -> Dict[str, float]:
    """Feature-gradient direction statistics for one routed batch.

    ``grad`` is the pre-routing gradient [B, S] of the CE loss; the parent
    routing gives ``grad @ P.T`` and the whitened routing ``grad @ C.T``.
    """
    g = np.asarray(grad, dtype=np.float64)
    if g.ndim != 2:
        raise ValueError(f"grad must be [B,S], got {g.shape}")
    P = np.asarray(P, dtype=np.float64)
    C = np.asarray(C, dtype=np.float64)
    gp = g @ P.T
    gc = g @ C.T
    g2 = float(np.sum(g * g))
    gp2 = float(np.sum(gp * gp))
    gc2 = float(np.sum(gc * gc))
    denom_b = max((g2 * gp2) ** 0.5, _EPS)
    denom_a = max((g2 * gc2) ** 0.5, _EPS)
    cos_b = float(np.sum(g * gp)) / denom_b
    cos_a = float(np.sum(g * gc)) / denom_a
    return {
        "calls": 1,
        "cos_before": float(cos_b),
        "cos_after": float(cos_a),
        "norm_ratio_before": float((gp2 ** 0.5) / max(g2 ** 0.5, _EPS)),
        "norm_ratio_after": float((gc2 ** 0.5) / max(g2 ** 0.5, _EPS)),
    }


class OnlineWithinClassTracker:
    """Windowed current-task within-class scatter -> whitening operator."""

    def __init__(self, dim: int, every: int = 10, rho: float = 0.1):
        self.dim = int(dim)
        if self.dim <= 0:
            raise ValueError(f"dim must be positive, got {dim}")
        self.every = max(1, int(every))
        self.rho = float(rho)
        self.M: Optional[np.ndarray] = None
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
        sw, n_present, n_samples = within_scatter_from_stats(
            self._counts, self._sums, self._second)
        self.windows += 1
        self._counts.fill(0.0)
        self._sums.fill(0.0)
        self._second.fill(0.0)
        info: Dict[str, float] = {
            "n_present": float(n_present), "n_samples": float(n_samples),
        }
        if sw is None:
            self.info = info
            return False
        M, winfo = whitening_operator(sw, rho=self.rho)
        info.update(winfo)
        self.info = info
        if M is None:
            return False
        self.M = M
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


def maybe_attach_grad_probe(appr, features_cls, P_routed):
    """Read-only hook measuring the whitening rotation of the CE gradient.

    Uses the parent operator and the composed operator stored by
    ``_current_operator`` (falls back to ``P_routed`` for both when absent).
    Returns None so the gradient is untouched.
    """
    if not bool(getattr(appr, "_aqw_probe_on", False)):
        return None
    tracker = getattr(appr, "_aqw_tracker", None)
    if tracker is None or getattr(tracker, "M", None) is None:
        return None
    if not getattr(features_cls, "requires_grad", False):
        return None
    import torch

    P_par = getattr(appr, "_aqw_parent_np", None)
    if P_par is None:
        P_par = P_routed
    P_t = torch.as_tensor(
        np.asarray(P_par, dtype=np.float32), device=features_cls.device,
        dtype=torch.float32)
    C_t = torch.as_tensor(
        np.asarray(P_routed, dtype=np.float32), device=features_cls.device,
        dtype=torch.float32)
    acc = getattr(appr, "_aqw_grad_acc", None)
    if not isinstance(acc, dict):
        acc = {}
        appr._aqw_grad_acc = acc
    for k in ("cos_before", "cos_after", "norm_ratio_before", "norm_ratio_after"):
        acc.setdefault(k, 0.0)
    acc.setdefault("calls", 0)

    def _hook(grad):
        with torch.no_grad():
            g = grad.detach().float()
            gp = g @ P_t.t()
            gc = g @ C_t.t()
            g2 = float(g.pow(2).sum())
            gp2 = float(gp.pow(2).sum())
            gc2 = float(gc.pow(2).sum())
            eps = _EPS
            acc["calls"] = int(acc.get("calls", 0)) + 1
            acc["cos_before"] = float(acc.get("cos_before", 0.0)) + float(
                torch.sum(g * gp)) / max((g2 * gp2) ** 0.5, eps)
            acc["cos_after"] = float(acc.get("cos_after", 0.0)) + float(
                torch.sum(g * gc)) / max((g2 * gc2) ** 0.5, eps)
            acc["norm_ratio_before"] = float(acc.get("norm_ratio_before", 0.0)) + (
                (gp2 ** 0.5) / max(g2 ** 0.5, eps))
            acc["norm_ratio_after"] = float(acc.get("norm_ratio_after", 0.0)) + (
                (gc2 ** 0.5) / max(g2 ** 0.5, eps))
        return None

    return features_cls.register_hook(_hook)

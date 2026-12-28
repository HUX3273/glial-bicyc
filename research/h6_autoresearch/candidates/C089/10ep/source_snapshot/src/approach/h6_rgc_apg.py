"""RGC-APG: reliability-gated complementary metric for H6 plastic routing.

All tracker state is current-task/current-window only.  A Snapshot is immutable:
the same object supplies the matrix used by autograd and every diagnostic.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional
from types import MappingProxyType
import math

import numpy as np
import torch


@dataclass(frozen=True)
class RGCSnapshot:
    version: int
    parent: np.ndarray
    composed: np.ndarray
    D: np.ndarray
    R: np.ndarray
    M: np.ndarray
    H: np.ndarray
    gamma: float
    rank_a: int
    rank_b: int
    cosines: tuple
    telemetry: dict


def _sym(x):
    return 0.5 * (x + x.T)


def _invsqrt_spd(a):
    w, v = np.linalg.eigh(_sym(np.asarray(a, dtype=np.float64)))
    if not np.isfinite(w).all() or float(w.min()) <= 0.0:
        raise np.linalg.LinAlgError("matrix is not finite SPD")
    return (v * (1.0 / np.sqrt(w))) @ v.T


def _scatter(stats, d):
    counts, sums, seconds = stats
    present = [c for c, n in enumerate(counts) if n >= 2]
    if len(present) < 2:
        return None, None, 0
    sw = np.zeros((d, d), dtype=np.float64)
    means = []
    weights = []
    for c in present:
        n = int(counts[c])
        mu = sums[c] / n
        sw += seconds[c] - np.outer(sums[c], sums[c]) / n
        means.append(mu)
        weights.append(n)
    means = np.asarray(means)
    weights = np.asarray(weights, dtype=np.float64)
    center = np.average(means, axis=0, weights=weights)
    sb = np.zeros((d, d), dtype=np.float64)
    for n, mu in zip(weights, means):
        delta = mu - center
        sb += n * np.outer(delta, delta)
    sw = _sym(sw)
    sb = _sym(sb)
    return sw, sb, len(present)


def _fisher_basis(stats, d):
    sw, sb, nclass = _scatter(stats, d)
    if sw is None:
        return np.zeros((d, 0), dtype=np.float64), None, nclass
    ridge = 0.1 * max(float(np.trace(sw)), 0.0) / d
    if not math.isfinite(ridge) or ridge <= 0:
        return np.zeros((d, 0), dtype=np.float64), None, nclass
    a = sw + ridge * np.eye(d)
    ai = _invsqrt_spd(a)
    whitened = _sym(ai @ sb @ ai)
    w, v = np.linalg.eigh(whitened)
    order = np.argsort(w)[::-1]
    w, v = w[order], v[:, order]
    tol = np.finfo(np.float64).eps * max(d, nclass) * max(float(w.max()), 1.0)
    keep = w > tol
    if not np.any(keep):
        return np.zeros((d, 0), dtype=np.float64), sw, nclass
    raw = ai @ v[:, keep]
    # Euclidean orthonormal basis is required for principal-angle geometry.
    q, r = np.linalg.qr(raw, mode="reduced")
    diag = np.abs(np.diag(r))
    good = diag > np.finfo(np.float64).eps * max(1.0, float(diag.max()))
    return q[:, good], sw, nclass


def _metric(sw, d):
    ridge = 0.1 * max(float(np.trace(sw)), 0.0) / d
    if not math.isfinite(ridge) or ridge <= 0:
        raise np.linalg.LinAlgError("invalid within-scatter ridge")
    ai = _invsqrt_spd(sw + ridge * np.eye(d))
    m = d * ai / float(np.trace(ai))
    return _sym(m)


def build_snapshot(parent, stats_a, stats_b, stats_pool, version):
    """Build one complete immutable operator snapshot; raise on invalid state."""
    raw_p = np.asarray(parent, dtype=np.float64)
    if raw_p.ndim != 2 or raw_p.shape[0] != raw_p.shape[1] or not np.isfinite(raw_p).all():
        raise ValueError("invalid parent operator")
    parent_symerr = float(np.linalg.norm(raw_p - raw_p.T) /
                           max(np.linalg.norm(raw_p), 1e-12))
    if parent_symerr > 1e-8:
        raise np.linalg.LinAlgError("parent operator is not symmetric")
    p = _sym(raw_p)
    d = p.shape[0]
    if float(np.linalg.eigvalsh(p).min()) <= 0:
        raise np.linalg.LinAlgError("parent operator is not SPD")
    ua, swa, ca = _fisher_basis(stats_a, d)
    ub, swb, cb = _fisher_basis(stats_b, d)
    if ua.shape[1] == 0 or ub.shape[1] == 0:
        raise ValueError("split-half Fisher basis unavailable")
    cross = ua.T @ ub
    left, singular, right_t = np.linalg.svd(cross, full_matrices=False)
    singular = np.clip(singular, 0.0, 1.0)
    vectors = []
    for i, sigma in enumerate(singular):
        denom = math.sqrt(2.0 * (1.0 + float(sigma)))
        if denom <= 0:
            continue
        v = (ua @ left[:, i] + ub @ right_t.T[:, i]) / denom
        vectors.append(v)
    if not vectors:
        raise ValueError("no principal consensus directions")
    v = np.column_stack(vectors)
    gram_err = float(np.linalg.norm(v.T @ v - np.eye(v.shape[1])))
    if gram_err > 1e-6:
        raise np.linalg.LinAlgError("principal consensus vectors are not orthonormal")
    k = min(v.shape[1], singular.size)
    v = v[:, :k]
    sig = singular[:k]
    D = _sym((v * (sig ** 2)) @ v.T)
    ev = np.linalg.eigvalsh(D)
    if ev.min() < -1e-8 or ev.max() > 1.0 + 1e-8:
        raise np.linalg.LinAlgError("reliability matrix outside [0,I]")
    D = _sym((v * np.clip(sig ** 2, 0.0, 1.0)) @ v.T)
    R = _sym(np.eye(d) - D)
    gamma = float(np.trace(D)) / max(1, min(ca - 1, cb - 1, d))
    gamma = float(np.clip(gamma, 0.0, 1.0))
    sw_pool, _, cp = _scatter(stats_pool, d)
    if sw_pool is None or cp < 2:
        raise ValueError("pooled within scatter unavailable")
    M = _metric(sw_pool, d)
    H = _sym(np.eye(d) + gamma * R @ (M - np.eye(d)) @ R)
    hw, hv = np.linalg.eigh(H)
    if not np.isfinite(hw).all() or float(hw.min()) <= 0:
        raise np.linalg.LinAlgError("guarded metric is not SPD")
    hs = (hv * np.sqrt(hw)) @ hv.T
    raw_composed = hs @ p @ hs
    composed_symerr = float(np.linalg.norm(raw_composed - raw_composed.T) /
                             max(np.linalg.norm(raw_composed), 1e-12))
    if composed_symerr > 1e-8:
        raise np.linalg.LinAlgError("per-batch congruence is not symmetric")
    composed = _sym(raw_composed)
    ew = np.linalg.eigvalsh(composed)
    if not np.isfinite(ew).all() or float(ew.min()) <= 0:
        raise np.linalg.LinAlgError("composed operator is not SPD")
    telemetry = {
        "rgc_active": 1, "rgc_version": int(version),
        "rgc_rank_a": int(ua.shape[1]), "rgc_rank_b": int(ub.shape[1]),
        "rgc_classes_a": int(ca), "rgc_classes_b": int(cb),
        "rgc_classes_pool": int(cp), "rgc_cos_min": float(sig.min()),
        "rgc_cos_mean": float(sig.mean()), "rgc_cos_max": float(sig.max()),
        "rgc_tr_D": float(np.trace(D)), "rgc_gamma": gamma,
        "rgc_M_eig_min": float(np.linalg.eigvalsh(M).min()),
        "rgc_M_eig_max": float(np.linalg.eigvalsh(M).max()),
        "rgc_H_eig_min": float(hw.min()), "rgc_H_eig_max": float(hw.max()),
        "rgc_H_cond": float(hw.max() / hw.min()),
        "rgc_P_symerr": parent_symerr,
        "rgc_C_symerr": composed_symerr,
        "rgc_C_eig_min": float(ew.min()), "rgc_C_eig_max": float(ew.max()),
    }
    for x in (p, composed, D, R, M, H):
        x.setflags(write=False)
    return RGCSnapshot(int(version), p, composed, D, R, M, H, gamma,
                       int(ua.shape[1]), int(ub.shape[1]), tuple(float(x) for x in sig),
                       MappingProxyType(dict(telemetry)))


class RGCTracker:
    """Ten-step current-task window with install-after-step causal semantics."""
    def __init__(self, dim=64, window=10):
        self.dim, self.window = int(dim), int(window)
        self.version = 0
        self.steps = 0
        self._reset_stats()
        self.snapshot: Optional[RGCSnapshot] = None
        self.last_install_error = ""

    def _new_stats(self, nclass):
        return ([0] * nclass,
                np.zeros((nclass, self.dim), dtype=np.float64),
                np.zeros((nclass, self.dim, self.dim), dtype=np.float64))

    def _reset_stats(self):
        self.a = self._new_stats(100)
        self.b = self._new_stats(100)
        self.pool = self._new_stats(100)

    def reset_task(self):
        """Discard current-task evidence; keep a monotonic run-wide version counter."""
        self.steps = 0
        self._reset_stats()
        self.snapshot = None
        self.last_install_error = ""

    @staticmethod
    def _add(stats, x, y):
        counts, sums, seconds = stats
        for c in np.unique(y):
            c = int(c)
            z = x[y == c]
            if z.size == 0:
                continue
            counts[c] += int(z.shape[0])
            sums[c] += z.sum(axis=0)
            seconds[c] += z.T @ z

    def observe_after_step(self, features, targets, parent):
        self.last_install_error = ""
        x = np.asarray(features, dtype=np.float64)
        y = np.asarray(targets, dtype=np.int64)
        if x.ndim != 2 or x.shape[1] != self.dim or len(x) != len(y):
            raise ValueError("RGC tracker received mis-shaped batch")
        if y.size and (int(y.min()) < 0 or int(y.max()) >= len(self.a[0])):
            raise ValueError("RGC tracker labels must be global CIFAR-100 ids in [0,99]")
        if not np.isfinite(x).all():
            self.last_install_error = "nonfinite_features"
            self.snapshot = None
            self.steps = 0
            self._reset_stats()
            return None
        self._add(self.a, x[::2], y[::2])
        self._add(self.b, x[1::2], y[1::2])
        self._add(self.pool, x, y)
        self.steps += 1
        if self.steps % self.window:
            return None
        next_version = self.version + 1
        try:
            snap = build_snapshot(parent, self.a, self.b, self.pool, next_version)
        except Exception as exc:
            self.last_install_error = type(exc).__name__ + ":" + str(exc)
            self.snapshot = None  # fail closed to the live parent operator
            self._reset_stats()
            return None
        self.snapshot = snap
        self.version = next_version
        self.last_install_error = ""
        self._reset_stats()
        return snap


class _RGCGradient(torch.autograd.Function):
    @staticmethod
    def forward(ctx, x, operator, D, probe):
        ctx.save_for_backward(operator, D)
        ctx.probe = probe
        return x.view_as(x)

    @staticmethod
    def backward(ctx, grad_output):
        operator, D = ctx.saved_tensors
        # Exact same immutable snapshot tensors are used for routing and probes.
        g_in = grad_output.detach().float()
        g_out = grad_output @ operator.T
        g_out_f = g_out.detach().float()
        D_probe = D.detach().float()
        R = torch.eye(D.shape[0], device=D.device, dtype=torch.float32) - D_probe
        eps = 1e-12
        ctx_probe = ctx.probe
        if ctx_probe is not None:
            scalars = []
            for basis in (D_probe, R):
                before = g_in @ basis
                after = g_out_f @ basis
                scalars.extend((before.pow(2).sum(), after.pow(2).sum()))
            scalars.extend((
                torch.nn.functional.cosine_similarity(
                    g_in.reshape(1, -1), g_out_f.reshape(1, -1), dim=1).reshape(()),
                g_out_f.norm() / (g_in.norm() + eps),
            ))
            values = torch.stack(scalars).detach().cpu().tolist()
            ctx_probe.update({
                "rgc_ce_energy_d_in": float(values[0]),
                "rgc_ce_energy_d_out": float(values[1]),
                "rgc_ce_energy_r_in": float(values[2]),
                "rgc_ce_energy_r_out": float(values[3]),
                "rgc_ce_cosine": float(values[4]),
                "rgc_ce_norm_ratio": float(values[5]),
            })
        return g_out, None, None, None


def route_gradient_snapshot(features, snapshot: RGCSnapshot, probe: Optional[Dict] = None,
                             operator: Optional[torch.Tensor] = None):
    """Route and measure with one immutable snapshot; no tracker reads in backward.

    Production may pass the exact tensor constructed by the base APG router; tests
    may omit it and exercise the standalone snapshot conversion path.
    """
    if operator is None:
        operator = torch.as_tensor(np.array(snapshot.composed), device=features.device,
                                   dtype=features.dtype).detach()
    else:
        operator = operator.detach()
    D = torch.as_tensor(np.array(snapshot.D), device=features.device,
                        dtype=features.dtype).detach()
    if probe is not None:
        probe.setdefault("rgc_snapshot_version", int(snapshot.version))
        probe.setdefault("rgc_snapshot_batch_id",
                         int(snapshot.telemetry.get("rgc_batch_id", -1)))
        probe.setdefault("rgc_version_match", 1)
        probe.setdefault("rgc_route_used", 1)
    return _RGCGradient.apply(features, operator, D, probe)


def bind_parent(snapshot: RGCSnapshot, parent, batch_id: int) -> RGCSnapshot:
    """Bind the window metric to this batch's live parent APG operator."""
    raw_p = np.asarray(parent, dtype=np.float64)
    if raw_p.shape != snapshot.H.shape or not np.isfinite(raw_p).all():
        raise ValueError("invalid per-batch parent operator")
    parent_symerr = float(np.linalg.norm(raw_p - raw_p.T) /
                           max(np.linalg.norm(raw_p), 1e-12))
    if parent_symerr > 1e-8:
        raise np.linalg.LinAlgError("per-batch parent operator is not symmetric")
    p = _sym(raw_p)
    if float(np.linalg.eigvalsh(p).min()) <= 0:
        raise np.linalg.LinAlgError("per-batch parent operator is not SPD")
    hw, hv = np.linalg.eigh(snapshot.H)
    hs = (hv * np.sqrt(hw)) @ hv.T
    raw_composed = hs @ p @ hs
    composed_symerr = float(np.linalg.norm(raw_composed - raw_composed.T) /
                             max(np.linalg.norm(raw_composed), 1e-12))
    if composed_symerr > 1e-8:
        raise np.linalg.LinAlgError("per-batch congruence is not symmetric")
    composed = _sym(raw_composed)
    ew = np.linalg.eigvalsh(composed)
    if not np.isfinite(ew).all() or float(ew.min()) <= 0:
        raise np.linalg.LinAlgError("per-batch composed operator is not SPD")
    telem = dict(snapshot.telemetry)
    telem.update({
        "rgc_batch_id": int(batch_id),
        "rgc_C_eig_min": float(ew.min()),
        "rgc_C_eig_max": float(ew.max()),
        "rgc_parent_symerr_batch": parent_symerr,
        "rgc_C_symerr": composed_symerr,
    })
    for x in (p, composed):
        x.setflags(write=False)
    return RGCSnapshot(snapshot.version, p, composed, snapshot.D, snapshot.R,
                       snapshot.M, snapshot.H, snapshot.gamma, snapshot.rank_a,
                       snapshot.rank_b, snapshot.cosines, MappingProxyType(dict(telem)))

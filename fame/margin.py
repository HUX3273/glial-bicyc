# -*- coding: utf-8 -*-
"""FAMe core: smooth margin, sparse fp16 facets, and fixed-size state.

Standalone module: imports only numpy/torch/typing/dataclasses/struct.
No BiCyc/H6 modules, no data loaders, no replay.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Optional, Tuple

import numpy as np
import torch


def smooth_margin(logits: torch.Tensor, labels: torch.Tensor, tau: float) -> torch.Tensor:
    """Conservative multiclass margin m_tau = z_y - tau*logsumexp_{c!=y}(z_c/tau).

    Supports logits [C] with scalar label or [B, C] with labels [B].
    """
    if tau <= 0:
        raise ValueError("tau must be positive")
    scalar = logits.dim() == 1
    if scalar:
        logits = logits.unsqueeze(0)
        labels = labels.reshape(1)
    if logits.dim() != 2:
        raise ValueError("logits must be [B, C] or [C]")
    b, c = logits.shape
    if c < 2:
        raise ValueError("smooth_margin requires at least two output coordinates")
    labels = labels.to(dtype=torch.long, device=logits.device).reshape(-1)
    if labels.numel() != b:
        raise ValueError("labels must match batch size")
    rows = torch.arange(b, device=logits.device)
    true_logit = logits[rows, labels]
    masked = logits / float(tau)
    mask = torch.zeros_like(masked, dtype=torch.bool)
    mask[rows, labels] = True
    comp = masked.masked_fill(mask, float("-inf"))
    lse = torch.logsumexp(comp, dim=1)
    m = true_logit - float(tau) * lse
    return m[0] if scalar else m


def flatten_grad(grads) -> np.ndarray:
    """Flatten a tuple/list of torch gradients to a float64 numpy vector."""
    parts = []
    for g in grads:
        if g is None:
            raise RuntimeError("missing gradient for a model parameter")
        parts.append(g.detach().reshape(-1).to(torch.float64).cpu().numpy())
    return np.concatenate(parts) if parts else np.zeros(0, dtype=np.float64)


def margin_and_grad(model, x: torch.Tensor, y, tau: float):
    """Return (margin float, dense flat gradient np.float64, logits detached)."""
    params = [p for p in model.parameters() if p.requires_grad]
    logits = model(x)
    if logits.dim() == 1:
        logits = logits.unsqueeze(0)
    y_t = torch.as_tensor([int(y)], dtype=torch.long, device=logits.device)
    m = smooth_margin(logits, y_t, tau)
    grads = torch.autograd.grad(m, params, create_graph=False, retain_graph=False)
    return float(m.detach().cpu().item()), flatten_grad(grads), logits.detach()


@dataclass
class SparseSpec:
    """Storage specification for one facet.

    Sparse: top-k int32 indices + fp16 values + 4 fp32 scalars (b, eps, d, kappa).
    Dense oracle: full float32 values + 4 fp32 scalars.
    """

    k: int
    dense: bool = False

    @property
    def block_bytes(self) -> int:
        return (4 * self.k + 16) if self.dense else (6 * self.k + 16)


class Facet:
    """A single affine margin facet.

    Sparse facet stores idx (int32[k]) and val (float16[k]); dense oracle stores
    val (float32[p]) with idx=None.  Scalars are float32 (b, eps, d, kappa).
    No inputs, labels, logits, features, model or task metadata are stored.
    """

    __slots__ = ("idx", "val", "b", "eps", "d", "kappa")

    def __init__(self, idx: Optional[np.ndarray], val: np.ndarray,
                 b: float, eps: float, d: float, kappa: float):
        self.idx = idx
        self.val = val
        self.b = np.float32(b)
        self.eps = np.float32(eps)
        self.d = np.float32(d)
        self.kappa = np.float32(kappa)

    # ---- numeric helpers -------------------------------------------------
    def values_f32(self) -> np.ndarray:
        return self.val.astype(np.float32, copy=False)

    def norm(self) -> float:
        v = self.values_f32().astype(np.float64)
        return float(np.sqrt(np.dot(v, v)))

    def norm_const(self, eps0: float = 1e-8) -> float:
        return self.norm() + float(self.eps) + float(eps0)

    def dot(self, vec: np.ndarray) -> float:
        if self.idx is None:
            return float(np.dot(self.values_f32().astype(np.float64), vec))
        return float(np.dot(self.values_f32().astype(np.float64),
                            vec[self.idx].astype(np.float64)))

    def affine(self, theta: np.ndarray) -> float:
        return self.dot(theta) + float(self.b)

    def lower_bound(self, theta: np.ndarray) -> float:
        d = float(self.d)
        return (self.affine(theta) - float(self.eps) * d
                - 0.5 * float(self.kappa) * d * d)

    def constraint_h(self, theta: np.ndarray, u: np.ndarray) -> float:
        """h_i(u) = lower_bound(theta) + a~^T u - c ||u|| - kappa/2 ||u||^2."""
        un = float(np.sqrt(np.dot(u, u)))
        d = float(self.d)
        c = float(self.eps) + float(self.kappa) * d
        return (self.lower_bound(theta) + self.dot(u)
                - c * un - 0.5 * float(self.kappa) * un * un)

    def advance(self, step_norm: float) -> None:
        self.d = np.float32(float(self.d) + float(step_norm))

    def scalar_dict(self) -> dict:
        return {"b": float(self.b), "eps": float(self.eps),
                "d": float(self.d), "kappa": float(self.kappa)}

    def to_bytes(self, spec: SparseSpec) -> bytes:
        if spec.dense:
            if self.idx is not None:
                raise ValueError("dense spec requires dense facet")
            vals = np.asarray(self.val, dtype=np.float32).reshape(-1)
            if vals.size != spec.k:
                raise ValueError("dense facet width mismatch")
            return vals.tobytes() + struct.pack("<ffff", self.b, self.eps, self.d, self.kappa)
        idx = np.full(spec.k, -1, dtype=np.int32)
        val = np.zeros(spec.k, dtype=np.float16)
        if self.idx is not None:
            n = min(spec.k, int(self.idx.size))
            idx[:n] = self.idx[:n].astype(np.int32)
            val[:n] = self.val[:n].astype(np.float16)
        return (idx.tobytes() + val.tobytes()
                + struct.pack("<ffff", self.b, self.eps, self.d, self.kappa))


def topk_sparsify_fp16(grad: np.ndarray, k: int) -> Tuple[np.ndarray, np.ndarray, float]:
    """Global top-k abs sparsification with fp16 values; residual vs final stored vector.

    Returns (idx int32[k], val float16[k], eps float).  Ties are broken by lower
    coordinate index (stable), and selected indices are stored in ascending order.
    """
    g = np.asarray(grad, dtype=np.float64).reshape(-1)
    p = int(g.size)
    if k <= 0:
        raise ValueError("k must be positive")
    kk = min(int(k), p)
    if kk == p:
        sel = np.arange(p, dtype=np.int64)
    else:
        order = np.lexsort((np.arange(p, dtype=np.int64), -np.abs(g)))
        sel = np.sort(order[:kk])
    idx = np.zeros(int(k), dtype=np.int32)
    val = np.zeros(int(k), dtype=np.float16)
    idx[:kk] = sel.astype(np.int32)
    val[:kk] = g[sel].astype(np.float16)
    # residual against the *final stored* fp16 sparse vector (transient p-vector)
    tilde = np.zeros(p, dtype=np.float64)
    tilde[sel] = val[:kk].astype(np.float64)
    eps = float(np.linalg.norm(g - tilde))
    return idx, val, eps


def build_facet(grad: np.ndarray, margin: float, theta: np.ndarray,
                spec: SparseSpec, kappa: float = 0.0) -> Facet:
    """Convert a dense gradient at (theta, margin) into a stored facet."""
    g = np.asarray(grad, dtype=np.float64).reshape(-1)
    th = np.asarray(theta, dtype=np.float64).reshape(-1)
    if g.size != th.size:
        raise ValueError("gradient/theta dimension mismatch")
    if not np.isfinite(g).all() or not np.isfinite(th).all():
        raise ValueError("non-finite gradient or theta")
    if not np.isfinite(float(margin)) or not np.isfinite(float(kappa)):
        raise ValueError("non-finite margin or kappa")
    if float(kappa) < 0.0:
        raise ValueError("kappa must be non-negative")
    if spec.dense:
        val = g.astype(np.float32)
        b = float(margin) - float(np.dot(g, th))
        return Facet(None, val, b, 0.0, 0.0, float(kappa))
    idx, val, eps = topk_sparsify_fp16(g, spec.k)
    tilde_vals = val.astype(np.float64)
    dot = float(np.dot(tilde_vals, th[idx].astype(np.float64)))
    b = float(margin) - dot
    return Facet(idx, val, b, eps, 0.0, float(kappa))


__all__ = [
    "smooth_margin", "margin_and_grad", "flatten_grad",
    "SparseSpec", "Facet", "topk_sparsify_fp16", "build_facet",
]

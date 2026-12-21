# -*- coding: utf-8 -*-
"""Minimal faithful reference baselines for the FAMe synthetic harness.

All baselines share a plain-SGD optimizer interface; task-aware baselines
(diagonal EWC, OGD) receive task-boundary sample lists from the harness only.
No baseline is integrated with BiCyc/H6.
"""
from __future__ import annotations

import struct
from typing import Callable, List, Optional, Sequence, Tuple

import numpy as np
import torch
import torch.nn.functional as F

from .learner import _flat_grad_of_loss, _set_theta, _theta_vec
from .margin import flatten_grad, margin_and_grad


def _fd_compress(rows: np.ndarray, capacity: int) -> np.ndarray:
    """Frequent Directions shrink rows (r, d) to at most capacity rows."""
    r = rows.shape[0]
    if r <= capacity:
        return rows.astype(np.float64, copy=True)
    u, s, vt = np.linalg.svd(rows.astype(np.float64), full_matrices=False)
    if s.size <= capacity:
        return (s[:, None] * vt)[:capacity]
    delta = float(s[capacity] ** 2)
    s_new = np.sqrt(np.maximum(s[:capacity] ** 2 - delta, 0.0))
    return s_new[:, None] * vt[:capacity]


class PlainSGD:
    def __init__(self, model, eta: float = 0.1, loss_fn: Optional[Callable] = None):
        self.model, self.eta = model, float(eta)
        self.loss_fn = loss_fn or (lambda logits, y: F.cross_entropy(logits, y))
        self.p = int(sum(q.numel() for q in model.parameters()))
        self.steps = 0

    def step(self, x: torch.Tensor, y) -> dict:
        if x.dim() == 1:
            x = x.unsqueeze(0)
        y_t = y if torch.is_tensor(y) else torch.as_tensor([int(y)])
        y_t = y_t.reshape(-1)
        th0 = _theta_vec(self.model)
        loss0 = self.loss_fn(self.model(x), y_t)
        g = _flat_grad_of_loss(self.model, loss0)
        u = -self.eta * g
        _set_theta(self.model, th0 + u)
        with torch.no_grad():
            loss1 = float(self.loss_fn(self.model(x), y_t).detach().cpu().item())
        self.steps += 1
        un = float(np.sqrt(np.dot(u, u)))
        g0n = float(np.sqrt(np.dot(g, g)))
        return {"u_norm": un, "u0_norm": self.eta * g0n,
                "plasticity_ratio": 1.0 if g0n > 1e-12 else 1.0,
                "loss_before": float(loss0.detach().cpu().item()),
                "loss_after": loss1, "status": "sgd"}

    def memory_report(self) -> dict:
        return {"state_bytes_fixed": 0, "active_bytes": 0, "transient_gradient_bytes_f64": self.p * 8}

    def state_dict_audit(self) -> dict:
        return {"steps": self.steps}


class DiagonalEWC:
    """Task-boundary diagonal EWC with per-task Fisher and parameter anchor."""

    def __init__(self, model, eta: float = 0.1, lam: float = 10.0,
                 loss_fn: Optional[Callable] = None):
        self.model, self.eta, self.lam = model, float(eta), float(lam)
        self.loss_fn = loss_fn or (lambda logits, y: F.cross_entropy(logits, y))
        self.p = int(sum(q.numel() for q in model.parameters()))
        self.anchors: List[np.ndarray] = []
        self.fishers: List[np.ndarray] = []
        self.steps = 0

    def end_task(self, samples: Sequence[Tuple[torch.Tensor, int]]) -> None:
        theta = _theta_vec(self.model)
        fisher = np.zeros(self.p, dtype=np.float64)
        n = 0
        for x, y in samples:
            if x.dim() == 1:
                x = x.unsqueeze(0)
            logits = self.model(x)
            logp = F.log_softmax(logits, dim=-1)[0, int(y)]
            params = [q for q in self.model.parameters() if q.requires_grad]
            grads = torch.autograd.grad(logp, params, retain_graph=False)
            g = flatten_grad(grads)
            fisher += g * g
            n += 1
        if n:
            fisher /= float(n)
        self.anchors.append(theta.copy())
        self.fishers.append(fisher)
        self._last_task_n = n

    def step(self, x: torch.Tensor, y) -> dict:
        if x.dim() == 1:
            x = x.unsqueeze(0)
        y_t = y if torch.is_tensor(y) else torch.as_tensor([int(y)])
        y_t = y_t.reshape(-1)
        th0 = _theta_vec(self.model)
        loss0 = self.loss_fn(self.model(x), y_t)
        g = _flat_grad_of_loss(self.model, loss0)
        if self.anchors:
            pen = 0.0
            gpen = np.zeros(self.p, dtype=np.float64)
            for anchor, fisher in zip(self.anchors, self.fishers):
                diff = th0 - anchor
                pen += 0.5 * self.lam * float(np.dot(fisher, diff * diff))
                gpen += self.lam * fisher * diff
            g_total = g + gpen
        else:
            pen = 0.0
            g_total = g
        u = -self.eta * g_total
        _set_theta(self.model, th0 + u)
        with torch.no_grad():
            loss1 = float(self.loss_fn(self.model(x), y_t).detach().cpu().item())
        self.steps += 1
        g0n = float(np.sqrt(np.dot(g_total, g_total)))
        return {"u_norm": float(np.sqrt(np.dot(u, u))), "u0_norm": self.eta * g0n,
                "plasticity_ratio": 1.0, "loss_before": float(loss0.detach().cpu().item()),
                "loss_after": loss1, "ewc_penalty": float(pen), "status": "ewc"}

    def memory_report(self) -> dict:
        nt = len(self.anchors)
        b = nt * 2 * self.p * 4
        return {"state_bytes_fixed": b, "active_bytes": b, "n_tasks": nt,
                "transient_gradient_bytes_f64": self.p * 8}

    def state_dict_audit(self) -> dict:
        return {"n_anchors": len(self.anchors), "p": self.p}


class OGD:
    """Orthogonal Gradient Descent: task-boundary old-task gradient directions."""

    def __init__(self, model, eta: float = 0.1, loss_fn: Optional[Callable] = None):
        self.model, self.eta = model, float(eta)
        self.loss_fn = loss_fn or (lambda logits, y: F.cross_entropy(logits, y))
        self.p = int(sum(q.numel() for q in model.parameters()))
        self.basis = np.zeros((0, self.p), dtype=np.float64)
        self.steps = 0

    def end_task(self, samples: Sequence[Tuple[torch.Tensor, int]]) -> None:
        g_sum = np.zeros(self.p, dtype=np.float64)
        for x, y in samples:
            if x.dim() == 1:
                x = x.unsqueeze(0)
            loss = self.loss_fn(self.model(x), torch.as_tensor([int(y)]))
            g_sum += _flat_grad_of_loss(self.model, loss)
        g = g_sum / max(len(samples), 1)
        # modified Gram-Schmidt against existing basis
        for row in self.basis:
            g = g - float(np.dot(g, row)) * row
        n = float(np.linalg.norm(g))
        if n > 1e-10:
            self.basis = np.vstack([self.basis, g / n])

    def step(self, x: torch.Tensor, y) -> dict:
        if x.dim() == 1:
            x = x.unsqueeze(0)
        y_t = y if torch.is_tensor(y) else torch.as_tensor([int(y)])
        y_t = y_t.reshape(-1)
        th0 = _theta_vec(self.model)
        loss0 = self.loss_fn(self.model(x), y_t)
        g = _flat_grad_of_loss(self.model, loss0)
        if self.basis.shape[0]:
            g_proj = g - self.basis.T @ (self.basis @ g)
        else:
            g_proj = g
        u = -self.eta * g_proj
        _set_theta(self.model, th0 + u)
        with torch.no_grad():
            loss1 = float(self.loss_fn(self.model(x), y_t).detach().cpu().item())
        self.steps += 1
        g0n = float(np.sqrt(np.dot(g, g)))
        return {"u_norm": float(np.sqrt(np.dot(u, u))), "u0_norm": self.eta * g0n,
                "plasticity_ratio": (float(np.linalg.norm(g_proj)) / g0n) if g0n > 1e-12 else 1.0,
                "loss_before": float(loss0.detach().cpu().item()), "loss_after": loss1,
                "status": "ogd", "n_dirs": int(self.basis.shape[0])}

    def memory_report(self) -> dict:
        b = int(self.basis.shape[0] * self.p * 4)
        return {"state_bytes_fixed": b, "active_bytes": b, "n_dirs": int(self.basis.shape[0]),
                "transient_gradient_bytes_f64": self.p * 8}

    def state_dict_audit(self) -> dict:
        return {"n_dirs": int(self.basis.shape[0]), "p": self.p}


class SketchOGD:
    """Fixed-size Frequent-Directions sketch of margin gradients + nullspace projection."""

    def __init__(self, model, eta: float = 0.1, capacity: int = 8,
                 tau: float = 1.0, loss_fn: Optional[Callable] = None):
        self.model, self.eta = model, float(eta)
        self.capacity = int(max(1, capacity))
        self.tau = float(tau)
        self.loss_fn = loss_fn or (lambda logits, y: F.cross_entropy(logits, y))
        self.p = int(sum(q.numel() for q in model.parameters()))
        self.S = np.zeros((0, self.p), dtype=np.float64)
        self.steps = 0
        self.skipped = 0

    def _project(self, g: np.ndarray) -> np.ndarray:
        if self.S.shape[0] == 0:
            return g
        Q, _ = np.linalg.qr(self.S.T)
        return g - Q @ (Q.T @ g)

    def step(self, x: torch.Tensor, y) -> dict:
        if x.dim() == 1:
            x = x.unsqueeze(0)
        y_t = y if torch.is_tensor(y) else torch.as_tensor([int(y)])
        y_t = y_t.reshape(-1)
        th0 = _theta_vec(self.model)
        loss0 = self.loss_fn(self.model(x), y_t)
        g = _flat_grad_of_loss(self.model, loss0)
        g_proj = self._project(g)
        u = -self.eta * g_proj
        _set_theta(self.model, th0 + u)
        with torch.no_grad():
            loss1 = float(self.loss_fn(self.model(x), y_t).detach().cpu().item())
        # acquire gradient of current example after update
        m, a, _ = margin_and_grad(self.model, x, int(y_t[0].item()), self.tau)
        if np.isfinite(m) and m >= 0.0 and np.isfinite(a).all():
            rows = np.vstack([self.S, a[None, :]]) if self.S.shape[0] else a[None, :]
            self.S = _fd_compress(rows, self.capacity)
        else:
            self.skipped += 1
        self.steps += 1
        g0n = float(np.sqrt(np.dot(g, g)))
        return {"u_norm": float(np.sqrt(np.dot(u, u))), "u0_norm": self.eta * g0n,
                "plasticity_ratio": (float(np.linalg.norm(g_proj)) / g0n) if g0n > 1e-12 else 1.0,
                "loss_before": float(loss0.detach().cpu().item()), "loss_after": loss1,
                "status": "sketchogd", "sketch_rows": int(self.S.shape[0])}

    def memory_report(self) -> dict:
        b = int(self.capacity * self.p * 4 + 16)
        return {"state_bytes_fixed": b, "active_bytes": b, "capacity": self.capacity,
                "transient_gradient_bytes_f64": self.p * 8}

    def state_dict_audit(self) -> dict:
        return {"sketch_shape": list(self.S.shape), "p": self.p}


class QGPMReference:
    """Minimal QGPM-style quantized subspace reference (not official QGPM)."""

    def __init__(self, model, eta: float = 0.1, capacity: int = 8,
                 tau: float = 1.0, loss_fn: Optional[Callable] = None):
        self.model, self.eta = model, float(eta)
        self.capacity = int(max(1, capacity))
        self.tau = float(tau)
        self.loss_fn = loss_fn or (lambda logits, y: F.cross_entropy(logits, y))
        self.p = int(sum(q.numel() for q in model.parameters()))
        self.q = np.zeros((0, self.p), dtype=np.int8)
        self.scale = np.zeros((0,), dtype=np.float32)
        self.steps = 0

    def _dequant(self) -> np.ndarray:
        if self.q.shape[0] == 0:
            return np.zeros((0, self.p), dtype=np.float64)
        return self.q.astype(np.float64) * self.scale[:, None].astype(np.float64)

    def _project(self, g: np.ndarray) -> np.ndarray:
        S = self._dequant()
        if S.shape[0] == 0:
            return g
        Q, _ = np.linalg.qr(S.T)
        return g - Q @ (Q.T @ g)

    def _set_rows(self, rows: np.ndarray) -> None:
        rows = _fd_compress(rows, self.capacity)
        if rows.shape[0] == 0:
            self.q = np.zeros((0, self.p), dtype=np.int8)
            self.scale = np.zeros((0,), dtype=np.float32)
            return
        scale = np.maximum(np.max(np.abs(rows), axis=1) / 127.0, 1e-12)
        q = np.clip(np.round(rows / scale[:, None]), -127, 127).astype(np.int8)
        self.q, self.scale = q, scale.astype(np.float32)

    def step(self, x: torch.Tensor, y) -> dict:
        if x.dim() == 1:
            x = x.unsqueeze(0)
        y_t = y if torch.is_tensor(y) else torch.as_tensor([int(y)])
        y_t = y_t.reshape(-1)
        th0 = _theta_vec(self.model)
        loss0 = self.loss_fn(self.model(x), y_t)
        g = _flat_grad_of_loss(self.model, loss0)
        g_proj = self._project(g)
        u = -self.eta * g_proj
        _set_theta(self.model, th0 + u)
        with torch.no_grad():
            loss1 = float(self.loss_fn(self.model(x), y_t).detach().cpu().item())
        m, a, _ = margin_and_grad(self.model, x, int(y_t[0].item()), self.tau)
        if np.isfinite(m) and m >= 0.0 and np.isfinite(a).all():
            cur = self._dequant()
            rows = np.vstack([cur, a[None, :]]) if cur.shape[0] else a[None, :]
            self._set_rows(rows)
        self.steps += 1
        g0n = float(np.sqrt(np.dot(g, g)))
        return {"u_norm": float(np.sqrt(np.dot(u, u))), "u0_norm": self.eta * g0n,
                "plasticity_ratio": (float(np.linalg.norm(g_proj)) / g0n) if g0n > 1e-12 else 1.0,
                "loss_before": float(loss0.detach().cpu().item()), "loss_after": loss1,
                "status": "qgpm_ref", "sketch_rows": int(self.q.shape[0])}

    def memory_report(self) -> dict:
        b = int(self.capacity * (self.p + 4) + 16)
        return {"state_bytes_fixed": b, "active_bytes": b, "capacity": self.capacity,
                "transient_gradient_bytes_f64": self.p * 8}

    def state_dict_audit(self) -> dict:
        return {"q_shape": list(self.q.shape), "p": self.p}


class AFCS:
    """Affine Functional Constraint Sketch baseline (fixed-rank FD affine sketch)."""

    def __init__(self, model, eta: float = 0.1, tau: float = 1.0,
                 rank: int = 8, sketch_dim: Optional[int] = None,
                 seed: int = 0, loss_fn: Optional[Callable] = None):
        self.model, self.eta, self.tau = model, float(eta), float(tau)
        self.rank = int(max(1, rank))
        self.loss_fn = loss_fn or (lambda logits, y: F.cross_entropy(logits, y))
        self.p = int(sum(q.numel() for q in model.parameters()))
        self._sketch_dim = sketch_dim
        self.seed = int(seed)
        self.S = np.zeros((0, self.p + 1), dtype=np.float64)
        self.steps = 0
        self._omega = None
        self.n_fallback = 0

    def _input_dim(self):
        return int(getattr(self.model, "_fame_input_dim"))

    def _ensure_omega(self, c: int) -> None:
        if self._omega is not None and self._omega.shape[0] == c:
            return
        s = self._sketch_dim or c
        s = int(max(1, min(int(s), 64)))
        rs = np.random.RandomState(self.seed + 991)
        omega = (rs.randint(0, 2, size=(c, s)) * 2 - 1).astype(np.float64) / np.sqrt(float(s))
        self._omega = omega

    def _logit_jacobian(self, x: torch.Tensor) -> np.ndarray:
        if x.dim() == 1:
            x = x.unsqueeze(0)
        params = [q for q in self.model.parameters() if q.requires_grad]
        logits = self.model(x)[0]
        c = int(logits.numel())
        rows = []
        for j in range(c):
            grads = torch.autograd.grad(logits[j], params, retain_graph=(j < c - 1))
            rows.append(flatten_grad(grads))
        return np.stack(rows, axis=0)

    def _project(self, theta: np.ndarray, u0: np.ndarray):
        if self.S.shape[0] == 0:
            return u0.copy(), 0.0, 0.0, 0.0
        A = self.S[:, :self.p]
        c = self.S[:, self.p]
        r = A @ theta + c
        E0 = float(np.dot(r, r))
        u0_e = A @ (theta + u0) + c
        E_u0 = float(np.dot(u0_e, u0_e))
        if E_u0 <= E0 + 1e-12 * max(1.0, E0):
            return u0.copy(), 0.0, E0, E_u0
        G = A @ A.T
        try:
            evals, evecs = np.linalg.eigh(G)
            evals = np.maximum(evals, 0.0)
        except Exception:
            evals = evecs = None

        def u_of_lam(lam: float) -> np.ndarray:
            if lam <= 0.0:
                return u0.copy()
            if evals is not None:
                rhs = A @ u0 + r
                y = evecs @ ((evecs.T @ rhs) / (evals + 1.0 / lam))
                return u0 - A.T @ y
            B = G + (1.0 / lam) * np.eye(G.shape[0])
            return u0 - A.T @ np.linalg.solve(B, A @ u0 + r)

        def energy(u: np.ndarray) -> float:
            z = A @ (theta + u) + c
            return float(np.dot(z, z))

        lo, hi = 1e-12, 1.0
        u_hi = u_of_lam(hi)
        e_hi = energy(u_hi)
        it = 0
        while e_hi > E0 + 1e-10 * max(1.0, E0) and hi < 1e14 and it < 80:
            lo = hi
            hi *= 10.0
            u_hi = u_of_lam(hi)
            e_hi = energy(u_hi)
            it += 1
        if e_hi > E0 + 1e-8 * max(1.0, E0):
            # pinv limit: project onto nullspace of A
            try:
                u = u0 - A.T @ (np.linalg.pinv(G) @ (A @ u0 + r))
                return u, float("inf"), E0, energy(u)
            except Exception:
                self.n_fallback += 1
                return np.zeros_like(u0), float("inf"), E0, E0
        for _ in range(60):
            mid = float(np.sqrt(lo * hi)) if lo > 0 else hi / 2.0
            u_mid = u_of_lam(mid)
            if energy(u_mid) <= E0 + 1e-10 * max(1.0, E0):
                hi = mid
                u_hi = u_mid
                e_hi = energy(u_mid)
            else:
                lo = mid
        return u_hi, hi, E0, e_hi

    def step(self, x: torch.Tensor, y) -> dict:
        if x.dim() == 1:
            x = x.unsqueeze(0)
        y_t = y if torch.is_tensor(y) else torch.as_tensor([int(y)])
        y_t = y_t.reshape(-1)
        th0 = _theta_vec(self.model)
        loss0 = self.loss_fn(self.model(x), y_t)
        g = _flat_grad_of_loss(self.model, loss0)
        u0 = -self.eta * g
        u, lam, E0, E1 = self._project(th0, u0)
        _set_theta(self.model, th0 + u)
        with torch.no_grad():
            loss1 = float(self.loss_fn(self.model(x), y_t).detach().cpu().item())
        # append current-example affine Jacobian constraint at updated parameters
        th1 = _theta_vec(self.model)
        J = self._logit_jacobian(x)  # [C, p]
        c = int(J.shape[0])
        self._ensure_omega(c)
        D = self._omega.T @ J  # [s, p]
        M = np.hstack([D, (-D @ th1)[:, None]])
        rows = np.vstack([self.S, M]) if self.S.shape[0] else M
        self.S = _fd_compress(rows, self.rank)
        self.steps += 1
        g0n = float(np.sqrt(np.dot(u0, u0)))
        return {"u_norm": float(np.sqrt(np.dot(u, u))), "u0_norm": g0n,
                "plasticity_ratio": (float(np.sqrt(np.dot(u, u))) / g0n) if g0n > 1e-12 else 1.0,
                "loss_before": float(loss0.detach().cpu().item()), "loss_after": loss1,
                "status": "afcs", "lam": float(lam), "energy_before": float(E0),
                "energy_after": float(E1), "sketch_rows": int(self.S.shape[0])}

    def memory_report(self) -> dict:
        b = int(self.rank * (self.p + 1) * 4 + 16)
        return {"state_bytes_fixed": b, "active_bytes": b, "rank": self.rank,
                "transient_gradient_bytes_f64": self.p * 8}

    def state_dict_audit(self) -> dict:
        return {"sketch_shape": list(self.S.shape), "p": self.p}


__all__ = ["PlainSGD", "DiagonalEWC", "OGD", "SketchOGD",
           "QGPMReference", "AFCS"]

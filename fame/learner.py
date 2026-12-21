# -*- coding: utf-8 -*-
"""FAMe learner: fixed-size sparse affine margin-facet memory + convex projection."""
from __future__ import annotations

import struct
import time
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Sequence

import numpy as np
import torch
import torch.nn.functional as F

from .margin import Facet, SparseSpec, build_facet, flatten_grad, margin_and_grad, smooth_margin
from .solver import facet_lower_bounds, solve_projection


@dataclass
class FAMeConfig:
    tau: float = 1.0
    K: int = 16
    k: int = 8
    eta: float = 0.1
    eps0: float = 1e-8
    dense: bool = False
    kappa: float = 0.0
    tol: float = 1e-6
    dual_tol: float = 1e-12
    selector: str = "dual"
    selector_seed: int = 0


def _theta_vec(model) -> np.ndarray:
    with torch.no_grad():
        vec = torch.nn.utils.parameters_to_vector(
            [p.detach().reshape(-1) for p in model.parameters()])
    return vec.to(torch.float64).cpu().numpy().copy()


def _set_theta(model, vec: np.ndarray) -> None:
    params = [p for p in model.parameters()]
    with torch.no_grad():
        t = torch.as_tensor(np.asarray(vec), dtype=params[0].dtype,
                            device=params[0].device)
        torch.nn.utils.vector_to_parameters(t, params)


def _flat_grad_of_loss(model, loss: torch.Tensor) -> np.ndarray:
    params = [p for p in model.parameters() if p.requires_grad]
    grads = torch.autograd.grad(loss, params, create_graph=False, retain_graph=False)
    return flatten_grad(grads)


def select_active_indices(pool: Sequence[Facet], mu: np.ndarray,
                          theta: np.ndarray, eps0: float, K: int,
                          dual_tol: float = 1e-12) -> List[int]:
    """Exact lexicographic active-set rule from the FAMe proposal.

    1. positive normalized dual multiplier (mu = lambda * c_i) first;
    2. among active, larger normalized dual multiplier first;
    3. fill remaining slots with smallest certified normalized slack distance
       rho_i = lower_bound_i(theta) / (||a~_i|| + eps_i + eps0).
    Deterministic tie-break: original pool order (lower index first).
    """
    m = len(pool)
    if K >= m:
        return list(range(m))
    mu = np.asarray(mu, dtype=np.float64).reshape(-1)
    if mu.size != m:
        raise ValueError("dual multiplier length mismatch")
    lower = facet_lower_bounds(pool, theta)
    rho = np.empty(m, dtype=np.float64)
    for i, f in enumerate(pool):
        rho[i] = float(lower[i]) / max(f.norm_const(eps0), 1e-12)
    active = [i for i in range(m) if mu[i] > float(dual_tol)]
    inactive = [i for i in range(m) if mu[i] <= float(dual_tol)]
    active.sort(key=lambda i: (-float(mu[i]), i))
    inactive.sort(key=lambda i: (float(rho[i]), i))
    chosen = (active + inactive)[:int(K)]
    return sorted(chosen)


class FAMeLearner:
    """Task-free, rehearsal-free optimizer-side continual learner."""

    def __init__(self, model: torch.nn.Module, config: FAMeConfig,
                 loss_fn: Optional[Callable] = None,
                 kappa_fn: Optional[Callable] = None):
        self.model = model
        self.cfg = config
        self.loss_fn = loss_fn or (lambda logits, y: F.cross_entropy(logits, y))
        self.kappa_fn = kappa_fn
        p = int(sum(q.numel() for q in model.parameters()))
        self.p = p
        if config.K < 1 or config.k < 1:
            raise ValueError("K and k must be positive")
        if config.dense and int(config.k) != p:
            raise ValueError("dense mode requires k == p")
        self.spec = SparseSpec(k=(p if config.dense else int(config.k)),
                               dense=bool(config.dense))
        self.facets: List[Facet] = []
        self.steps = 0
        self.n_new_total = 0
        self.n_ineligible_total = 0
        self.n_evicted_total = 0
        self.n_solver_fallback = 0
        self.n_infeasible_total = 0
        self._header = struct.pack("<4sIIIII", b"FAME", 1, int(config.K),
                                   int(self.spec.k), 1 if config.dense else 0, int(p))

    # ---- persistent state accounting ------------------------------------
    def state_bytes(self) -> bytes:
        """Fixed-size serialization (K slots), independent of stream length."""
        chunks = [self._header]
        zero = bytes(self.spec.block_bytes)
        for slot in range(int(self.cfg.K)):
            if slot < len(self.facets):
                chunks.append(self.facets[slot].to_bytes(self.spec))
            else:
                chunks.append(zero)
        return b"".join(chunks)

    def state_size_bytes(self) -> int:
        return len(self.state_bytes())

    def active_state_bytes(self) -> int:
        return len(self._header) + sum(f.to_bytes(self.spec).__len__() for f in self.facets)

    def memory_report(self) -> Dict:
        return {
            "K": int(self.cfg.K), "k": int(self.spec.k), "dense": bool(self.cfg.dense),
            "n_facets": len(self.facets),
            "per_facet_bytes": int(self.spec.block_bytes),
            "state_bytes_fixed": self.state_size_bytes(),
            "active_bytes": self.active_state_bytes(),
            "transient_gradient_bytes_f64": int(self.p * 8),
        }

    def state_dict_audit(self) -> Dict:
        """Return only persistent fields; used by no-hidden-data tests."""
        return {
            "facets": [{"idx": None if f.idx is None else f.idx.copy(),
                        "val": f.val.copy(), "b": float(f.b), "eps": float(f.eps),
                        "d": float(f.d), "kappa": float(f.kappa)}
                       for f in self.facets],
            "config": {"tau": self.cfg.tau, "K": self.cfg.K, "k": self.cfg.k,
                       "eta": self.cfg.eta, "eps0": self.cfg.eps0,
                       "dense": self.cfg.dense},
            "counters": {"steps": self.steps, "n_new_total": self.n_new_total,
                         "n_ineligible_total": self.n_ineligible_total,
                         "n_evicted_total": self.n_evicted_total},
        }

    # ---- main step -------------------------------------------------------
    def _kappa_for(self, x: torch.Tensor, y: int, margin: float,
                   theta: np.ndarray) -> float:
        if self.kappa_fn is not None:
            return float(self.kappa_fn(x, y, self.model, theta, margin))
        return float(self.cfg.kappa)

    def _select_pool(self, pool: List[Facet], mu: np.ndarray, theta: np.ndarray) -> List[int]:
        K = int(self.cfg.K)
        rule = str(getattr(self.cfg, "selector", "dual"))
        if rule == "dual":
            return select_active_indices(pool, mu, theta, self.cfg.eps0, K, self.cfg.dual_tol)
        m = len(pool)
        if K >= m:
            return list(range(m))
        if rule == "recent":
            return sorted(range(m - K, m))
        if rule in ("smallest", "smallest_slack", "smallest_margin"):
            lower = facet_lower_bounds(pool, theta)
            rho = np.array([float(lower[i]) / max(pool[i].norm_const(self.cfg.eps0), 1e-12)
                            for i in range(m)])
            chosen = sorted(range(m), key=lambda i: (float(rho[i]), i))[:K]
            return sorted(chosen)
        if rule == "random":
            rs = np.random.RandomState(int(self.cfg.selector_seed) + 7919 * int(self.steps) + 13)
            chosen = rs.permutation(m)[:K].tolist()
            return sorted(int(i) for i in chosen)
        raise ValueError(f"unknown FAMe selector {rule!r}")

    def step(self, x: torch.Tensor, y, loss_fn: Optional[Callable] = None) -> Dict:
        """Process one minibatch (usually one sample) and return diagnostics."""
        loss_fn = loss_fn or self.loss_fn
        if x.dim() == 1:
            x = x.unsqueeze(0)
        if not torch.is_tensor(y):
            y = torch.as_tensor([int(y)], dtype=torch.long)
        y = y.reshape(-1)
        b = int(x.shape[0])
        if y.numel() != b:
            raise ValueError("x/y batch mismatch")
        theta0 = _theta_vec(self.model)
        logits0 = self.model(x)
        loss0 = loss_fn(logits0, y)
        g0 = _flat_grad_of_loss(self.model, loss0)
        u0 = -float(self.cfg.eta) * g0

        _ts0 = time.perf_counter()
        proj = solve_projection(self.facets, theta0, u0, tol=self.cfg.tol,
                                eps0=self.cfg.eps0)
        solver_time = time.perf_counter() - _ts0
        u = np.asarray(proj["u"], dtype=np.float64)
        status = proj["status"]
        if proj.get("fallback"):
            self.n_solver_fallback += 1
        # Safety: if the solver failed and zero is feasible, do not violate retained facets.
        if proj["max_violation"] > max(self.cfg.tol * 10, 1e-5):
            lower = facet_lower_bounds(self.facets, theta0)
            if lower.size == 0 or float(np.min(lower)) >= -1e-7:
                u = np.zeros_like(u0)
                status = "fallback_zero"
                self.n_infeasible_total += 1
            else:
                self.n_infeasible_total += 1

        u_norm = float(np.sqrt(np.dot(u, u)))
        theta1 = theta0 + u
        _set_theta(self.model, theta1)
        for f in self.facets:
            f.advance(u_norm)

        # Acquire new facets AFTER the constrained update at theta1.
        new_facets: List[Facet] = []
        new_margins: List[float] = []
        for i in range(b):
            xi = x[i:i + 1]
            yi = int(y[i].item())
            m_i, a_i, _ = margin_and_grad(self.model, xi, yi, float(self.cfg.tau))
            if not np.isfinite(m_i) or not np.isfinite(a_i).all():
                raise RuntimeError("non-finite margin or gradient during acquisition")
            if m_i < 0.0:
                self.n_ineligible_total += 1
                continue
            kap = self._kappa_for(xi, yi, m_i, theta1)
            f = build_facet(a_i, m_i, theta1, self.spec, kappa=kap)
            new_facets.append(f)
            new_margins.append(float(m_i))

        pool = list(self.facets) + new_facets
        n_evicted = 0
        probe_info = {"probe_called": False, "max_mu": 0.0, "n_active_dual": 0}
        if len(pool) > int(self.cfg.K):
            probe_info["probe_called"] = True
            logits1 = self.model(x)
            loss1 = loss_fn(logits1, y)
            g1 = _flat_grad_of_loss(self.model, loss1)
            u_probe = -float(self.cfg.eta) * g1
            _tp0 = time.perf_counter()
            probe = solve_projection(pool, theta1, u_probe, tol=self.cfg.tol,
                                     eps0=self.cfg.eps0)
            solver_time += time.perf_counter() - _tp0
            mu = np.asarray(probe["mu"], dtype=np.float64)
            chosen = self._select_pool(pool, mu, theta1)
            n_evicted = len(pool) - len(chosen)
            self.n_evicted_total += n_evicted
            probe_info.update({
                "max_mu": float(np.max(mu)) if mu.size else 0.0,
                "n_active_dual": int(np.sum(mu > self.cfg.dual_tol)),
                "probe_status": probe["status"],
                "probe_violation": float(probe["max_violation"]),
            })
            self.facets = [pool[i] for i in chosen]
        else:
            self.facets = pool

        self.steps += 1
        self.n_new_total += len(new_facets)
        with torch.no_grad():
            loss_after = float(loss_fn(self.model(x), y).detach().cpu().item())
        u0_norm = float(np.sqrt(np.dot(u0, u0)))
        return {
            "status": status,
            "solver_time": float(solver_time),
            "solver_fallback": bool(proj.get("fallback", False)),
            "max_violation": float(proj["max_violation"]),
            "u0_norm": u0_norm,
            "u_norm": u_norm,
            "plasticity_ratio": (u_norm / u0_norm) if u0_norm > 1e-12 else 1.0,
            "loss_before": float(loss0.detach().cpu().item()),
            "loss_after": loss_after,
            "n_new_facets": len(new_facets),
            "n_ineligible": b - len(new_facets),
            "n_pool": len(pool),
            "n_evicted": n_evicted,
            "n_facets": len(self.facets),
            "new_margins": new_margins,
            "probe": probe_info,
            "new_facets": new_facets,
            "theta": theta1,
        }


__all__ = ["FAMeConfig", "FAMeLearner", "select_active_indices",
           "_theta_vec", "_set_theta", "_flat_grad_of_loss"]

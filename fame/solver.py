# -*- coding: utf-8 -*-
"""Convex projection solver for FAMe facets.

Solves
    min_u 0.5 ||u - u0||^2
    s.t.  lower_i(theta) + a~_i^T u - c_i ||u|| - 0.5 kappa_i ||u||^2 >= 0
for all retained/candidate facets, with c_i = eps_i + kappa_i d_i.

The sparse dual solver works in the facet space (M <= K+B) and never forms a
p x p matrix.  A dense SLSQP / optional CVXPY reference is provided for tests.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence

import numpy as np
from scipy.optimize import minimize


def _stack(facets: Sequence, p: int):
    m = len(facets)
    if m == 0:
        return None
    dense_flags = [f.idx is None for f in facets]
    if any(dense_flags) and not all(dense_flags):
        raise ValueError("mixed dense/sparse facets in one pool are not supported")
    if all(dense_flags):
        idx = np.tile(np.arange(p, dtype=np.int32), (m, 1))
        vals = np.stack([np.asarray(f.val, dtype=np.float32) for f in facets]).astype(np.float64)
    else:
        k = int(facets[0].idx.size)
        for f in facets:
            if int(f.idx.size) != k:
                raise ValueError("sparse facet width mismatch")
        idx = np.stack([np.asarray(f.idx, dtype=np.int32) for f in facets])
        vals = np.stack([np.asarray(f.val, dtype=np.float16).astype(np.float64)
                         for f in facets])
    b = np.array([float(f.b) for f in facets], dtype=np.float64)
    eps = np.array([float(f.eps) for f in facets], dtype=np.float64)
    d = np.array([float(f.d) for f in facets], dtype=np.float64)
    kappa = np.array([float(f.kappa) for f in facets], dtype=np.float64)
    norms = np.sqrt(np.sum(vals * vals, axis=1))
    return {"idx": idx, "vals": vals, "b": b, "eps": eps, "d": d,
            "kappa": kappa, "norms": norms, "m": m, "p": p}


def _dot_rows(vals: np.ndarray, idx: np.ndarray, vec: np.ndarray) -> np.ndarray:
    # vals/idx [M, w]; vec [p]
    return np.sum(vals * vec[idx], axis=1)


def _lower_from_arrays(arr, theta: np.ndarray) -> np.ndarray:
    aff = _dot_rows(arr["vals"], arr["idx"], theta) + arr["b"]
    d = arr["d"]
    return aff - arr["eps"] * d - 0.5 * arr["kappa"] * d * d


def _h_from_arrays(arr, theta: np.ndarray, u: np.ndarray) -> np.ndarray:
    lower = _lower_from_arrays(arr, theta)
    un = float(np.sqrt(np.dot(u, u)))
    c = arr["eps"] + arr["kappa"] * arr["d"]
    return lower + _dot_rows(arr["vals"], arr["idx"], u) - c * un \
        - 0.5 * arr["kappa"] * un * un


def facet_h_values(facets: Sequence, theta: np.ndarray, u: np.ndarray) -> np.ndarray:
    arr = _stack(facets, int(theta.size))
    if arr is None:
        return np.zeros(0, dtype=np.float64)
    return _h_from_arrays(arr, np.asarray(theta, dtype=np.float64),
                          np.asarray(u, dtype=np.float64))


def facet_lower_bounds(facets: Sequence, theta: np.ndarray) -> np.ndarray:
    arr = _stack(facets, int(theta.size))
    if arr is None:
        return np.zeros(0, dtype=np.float64)
    return _lower_from_arrays(arr, np.asarray(theta, dtype=np.float64))


def _dual_terms(arr, mu: np.ndarray, u0: np.ndarray, eps0: float = 1e-8):
    cnorm = arr["norms"] + arr["eps"] + float(eps0)
    lam = mu / cnorm
    # A = sum_i lam_i * a~_i  (sparse accumulation over facet rows)
    a_vec = np.zeros(arr["p"], dtype=np.float64)
    # accumulate via flat bincount-like indexing; M is small
    vals = arr["vals"] * lam[:, None]
    np.add.at(a_vec, arr["idx"].reshape(-1), vals.reshape(-1))
    c_coef = arr["eps"] + arr["kappa"] * arr["d"]
    C = float(np.dot(lam, c_coef))
    K = float(np.dot(lam, arr["kappa"]))
    v = u0 + a_vec
    if K <= 0.0 and C <= 0.0:
        u = v
    else:
        nv = float(np.sqrt(np.dot(v, v)))
        if nv <= C:
            u = np.zeros_like(v)
        else:
            u = (v * ((nv - C) / nv)) / (1.0 + K)
    return u, lam, cnorm, a_vec


def solve_projection(facets: Sequence, theta: np.ndarray, u0: np.ndarray,
                     tol: float = 1e-6, max_iter: int = 100,
                     fallback_slsqp: bool = True, eps0: float = 1e-8) -> Dict:
    """Solve the FAMe convex projection with the sparse dual L-BFGS-B solver."""
    theta = np.asarray(theta, dtype=np.float64).reshape(-1)
    u0 = np.asarray(u0, dtype=np.float64).reshape(-1)
    p = int(theta.size)
    arr = _stack(facets, p)
    if arr is None:
        return {"u": u0.copy(), "lam": np.zeros(0), "mu": np.zeros(0),
                "status": "no_facets", "max_violation": 0.0, "n_iter": 0,
                "objective": 0.0, "fallback": False}
    m = arr["m"]
    h0 = _h_from_arrays(arr, theta, u0)
    if float(np.min(h0)) >= -tol:
        return {"u": u0.copy(), "lam": np.zeros(m), "mu": np.zeros(m),
                "status": "u0_feasible", "max_violation": 0.0, "n_iter": 0,
                "objective": 0.0, "fallback": False}

    def fun(mu):
        mu = np.maximum(np.asarray(mu, dtype=np.float64), 0.0)
        u, lam, cnorm, _ = _dual_terms(arr, mu, u0, eps0)
        h = _h_from_arrays(arr, theta, u)
        diff = u - u0
        val = -0.5 * float(np.dot(diff, diff)) + float(np.dot(lam, h))
        grad = h / cnorm
        return val, grad

    res = minimize(fun, np.zeros(m), jac=True, method="L-BFGS-B",
                   bounds=[(0.0, None)] * m,
                   options={"maxiter": max_iter, "ftol": 1e-12, "gtol": 1e-8,
                            "maxls": 50, "maxcor": 20})
    mu = np.maximum(np.asarray(res.x, dtype=np.float64), 0.0)
    u, lam, cnorm, _ = _dual_terms(arr, mu, u0, eps0)
    h = _h_from_arrays(arr, theta, u)
    max_viol = float(max(0.0, -float(np.min(h))))
    diff = u - u0
    obj = 0.5 * float(np.dot(diff, diff))
    status = "dual_converged" if (max_viol <= tol) else "dual_tol"
    out = {"u": u, "lam": lam, "mu": mu, "status": status,
           "max_violation": max_viol, "n_iter": int(getattr(res, "nit", 0)),
           "objective": obj, "fallback": False,
           "dual_residual": max_viol, "solver_message": str(res.message)}
    if max_viol > max(tol, 1e-6) and fallback_slsqp and p <= 200:
        ref = solve_projection_slsqp(facets, theta, u0, tol=tol, eps0=eps0)
        if ref["max_violation"] < out["max_violation"]:
            ref["fallback"] = True
            return ref
    return out


def _h_and_jac_batch(arr, theta: np.ndarray, u: np.ndarray):
    lower = _lower_from_arrays(arr, theta)
    un = float(np.sqrt(np.dot(u, u)))
    c = arr["eps"] + arr["kappa"] * arr["d"]
    h = lower + _dot_rows(arr["vals"], arr["idx"], u) - c * un \
        - 0.5 * arr["kappa"] * un * un
    a_full = np.zeros((arr["m"], arr["p"]), dtype=np.float64)
    for i in range(arr["m"]):
        a_full[i, arr["idx"][i]] = arr["vals"][i]
    if un > 1e-12:
        jac = a_full - (c / un)[:, None] * u[None, :] - arr["kappa"][:, None] * u[None, :]
    else:
        jac = a_full  # subgradient 0 for ||u|| term at u=0
    return h, jac


def solve_projection_slsqp(facets: Sequence, theta: np.ndarray, u0: np.ndarray,
                           tol: float = 1e-7, maxiter: int = 300,
                           eps0: float = 1e-8) -> Dict:
    """Dense reference solver (SLSQP on primal u; tiny problems only)."""
    theta = np.asarray(theta, dtype=np.float64).reshape(-1)
    u0 = np.asarray(u0, dtype=np.float64).reshape(-1)
    p = int(theta.size)
    arr = _stack(facets, p)
    if arr is None:
        return {"u": u0.copy(), "lam": np.zeros(0), "mu": np.zeros(0),
                "status": "no_facets", "max_violation": 0.0, "n_iter": 0,
                "objective": 0.0, "fallback": True}

    def obj(u):
        d = u - u0
        return 0.5 * float(np.dot(d, d)), d

    def cons(u):
        h, _ = _h_and_jac_batch(arr, theta, u)
        return h

    def cons_jac(u):
        _, J = _h_and_jac_batch(arr, theta, u)
        return J

    res = minimize(obj, u0, jac=True, method="SLSQP",
                   constraints=[{"type": "ineq", "fun": cons, "jac": cons_jac}],
                   options={"maxiter": maxiter, "ftol": 1e-12, "disp": False})
    u = np.asarray(res.x, dtype=np.float64)
    h = _h_from_arrays(arr, theta, u)
    max_viol = float(max(0.0, -float(np.min(h))))
    diff = u - u0
    return {"u": u, "lam": np.zeros(arr["m"]), "mu": np.zeros(arr["m"]),
            "status": "slsqp_converged" if max_viol <= tol else "slsqp_tol",
            "max_violation": max_viol, "n_iter": int(getattr(res, "nit", 0)),
            "objective": 0.5 * float(np.dot(diff, diff)), "fallback": True,
            "solver_message": str(res.message)}


def solve_projection_cvxpy(facets: Sequence, theta: np.ndarray, u0: np.ndarray):
    """Optional dense conic reference using CVXPY (requires cvxpy installed)."""
    import cvxpy as cp  # local import so the core has no hard cvxpy dependency

    theta = np.asarray(theta, dtype=np.float64).reshape(-1)
    u0 = np.asarray(u0, dtype=np.float64).reshape(-1)
    p = int(theta.size)
    arr = _stack(facets, p)
    u = cp.Variable(p)
    r = cp.Variable(nonneg=True)
    cons = [cp.norm(u, 2) <= r]
    if arr is not None:
        lower = _lower_from_arrays(arr, theta)
        c = arr["eps"] + arr["kappa"] * arr["d"]
        # Build a_i^T u as a dense linear expression (tiny reference only).
        A_dense = np.zeros((arr["m"], p), dtype=np.float64)
        for i in range(arr["m"]):
            A_dense[i, arr["idx"][i]] = arr["vals"][i]
        for i in range(arr["m"]):
            expr = (lower[i] + A_dense[i] @ u - c[i] * r
                    - 0.5 * arr["kappa"][i] * cp.square(r))
            cons.append(expr >= 0)
    prob = cp.Problem(cp.Minimize(0.5 * cp.sum_squares(u - u0)), cons)
    solver = None
    for cand in ("CLARABEL", "ECOS", "SCS"):
        if cand in cp.installed_solvers():
            solver = cand
            break
    prob.solve(solver=solver)
    uu = np.asarray(u.value, dtype=np.float64).reshape(-1)
    h = _h_from_arrays(arr, theta, uu) if arr is not None else np.zeros(0)
    return {"u": uu, "status": prob.status,
            "objective": float(prob.value) if prob.value is not None else None,
            "max_violation": float(max(0.0, -float(np.min(h)))) if h.size else 0.0,
            "solver": solver}


__all__ = [
    "facet_h_values", "facet_lower_bounds", "solve_projection",
    "solve_projection_slsqp", "solve_projection_cvxpy",
]

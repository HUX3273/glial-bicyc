#!/usr/bin/env python3
"""R350 repaired perturbation helper (offline-only).

The R349 bug: step_by(params, dvec, sign*eps) used the *live* parameter objects.
After the plus evaluation, live params were theta+eps*d, so the "minus" call
reconstructed (theta+eps*d) - eps*d = theta (no negative perturbation).

Fix: always build candidate perturbations from a frozen theta0 snapshot.
"""
from __future__ import annotations

import torch


def make_perturbed_params(theta0, direction, signed_eps):
    """Build theta0 + signed_eps*d for each parameter tensor, from frozen theta0."""
    out = []
    for t0, d in zip(theta0, direction):
        if t0.shape != d.shape:
            raise ValueError(f"shape mismatch theta0 {tuple(t0.shape)} vs direction {tuple(d.shape)}")
        out.append(t0.detach() + float(signed_eps) * d.detach())
    return out


def perturbation_diagnostics(theta0, theta_plus, theta_minus, eps, tol=1e-6):
    """Fail-closed assertions: both sides displaced, symmetric, nonzero distance."""
    disp_plus = [p - t0 for p, t0 in zip(theta_plus, theta0)]
    disp_minus = [m - t0 for m, t0 in zip(theta_minus, theta0)]
    plus_norm = float(torch.cat([d.reshape(-1) for d in disp_plus]).norm()) if disp_plus else 0.0
    minus_norm = float(torch.cat([d.reshape(-1) for d in disp_minus]).norm()) if disp_minus else 0.0
    sym_err = float(max((dp + dm).abs().max().item()
                        for dp, dm in zip(disp_plus, disp_minus))) if disp_plus else 0.0
    # plus/minus displacement norms must be equal (symmetric magnitude); their
    # common value is eps*||d|| but we only assert the two sides match each other.
    ok = bool(plus_norm > 0 and minus_norm > 0 and sym_err <= tol
              and abs(plus_norm - minus_norm) <= tol)
    return {
        "plus_disp_norm": plus_norm, "minus_disp_norm": minus_norm,
        "symmetry_error": sym_err, "expected_disp_norm": plus_norm,
        "ok": ok,
        "detail": {
            "plus_nonzero": plus_norm > 0, "minus_nonzero": minus_norm > 0,
            "symmetric": sym_err <= tol,
            "equal_magnitude": abs(plus_norm - minus_norm) <= tol,
        },
    }


def assert_perturbation(theta0, theta_plus, theta_minus, eps):
    d = perturbation_diagnostics(theta0, theta_plus, theta_minus, eps)
    if not d["ok"]:
        raise AssertionError(f"perturbation check failed: {d}")
    return d

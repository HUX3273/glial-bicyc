# -*- coding: utf-8 -*-
"""C050 — Polarity-Swapped Spectral D Transport (PSST).

The frozen LEBT spectral transport on the D (new -> old) map is

    D_g(x) = x + (D(x) - x) P_D = x (I - P_D) + D(x) P_D.

P_D is a symmetric PSD mask with eigenvalues ``M_D,j`` in ``[floor_D, 1] =
[0.15, 1]``, built at task boundary from the consolidated old-space modes. The
direct identity path therefore carries weight ``1 - M_D,j`` and the learned
distiller ``D`` carries weight ``M_D,j``:

* on consolidated core modes (``M_D`` near 1) the output is almost ``D(x)`` and
  the backbone feature receives its gradient only through the fresh MLP's
  Jacobian, with essentially no direct stale-coordinate pull;
* on plastic modes (``M_D`` near the 0.15 floor) the output is almost ``x``, so
  the backbone feature is pulled **directly** toward the stale old-model
  coordinates ``z_old`` with weight ``1 - 0.15 = 0.85``.

That allocation is polarity-inverted relative to what a continual learner wants:
the identity anchor should hold consolidated old-space coordinates (retention),
while the learnable residual should absorb deformation on plastic/new directions
(acquisition). C045 removed the identity bypass everywhere and thereby improved
acquisition but lost retention; C047 relaxed the whole coordinate anchor to an
affine quotient and also lost retention. PSST instead swaps the two branches by
the same mask:

    D_g^swap(x) = x P_D + D(x) (I - P_D).

Now consolidated modes (``M_D`` near 1) are anchored directly by the identity
path, and plastic modes (``M_D`` near the floor) are handled by the learned
distiller, which is trained by the same L_new2old objective. The convex-combination
bounds are unchanged (``x`` and ``D(x)`` weights are still nonnegative and sum to
one for every mode), so the operator remains a convex combination of the input
and the distiller output.

No task index, protocol label or future information enters; the switch is a pure
change to how the existing spectral mask is applied to the D transport.
"""
from __future__ import annotations

import torch


def _validate_p(P: torch.Tensor) -> torch.Tensor:
    if P.ndim != 2 or P.shape[0] != P.shape[1]:
        raise ValueError(f"polarity mask must be square [D,D], got {tuple(P.shape)}")
    if not torch.isfinite(P).all():
        raise RuntimeError("polarity mask contains non-finite values")
    return P


@torch.no_grad()
def polarity_gate_stats(P: torch.Tensor) -> dict:
    """Mean identity/residual branch weights and eigenvalue bounds of P_D."""
    P = _validate_p(P)
    D = int(P.shape[0])
    tr = float(torch.diagonal(P).sum().item())
    identity_fraction = tr / float(max(D, 1))
    residual_fraction = max(1.0 - identity_fraction, 0.0)
    ev = torch.linalg.eigvalsh(0.5 * (P + P.t())).clamp_min(0.0)
    return {
        "polarity_identity_gate_trace_fraction": identity_fraction,
        "polarity_residual_gate_trace_fraction": residual_fraction,
        "polarity_p_d_trace": tr,
        "polarity_p_d_min": float(ev.min().item()),
        "polarity_p_d_max": float(ev.max().item()),
        "polarity_p_d_dim": D,
    }


@torch.no_grad()
def polarity_swapped_forward(x: torch.Tensor, residual_out: torch.Tensor,
                              P: torch.Tensor) -> torch.Tensor:
    """``x P_D + residual_out (I - P_D)`` (row-vector convention)."""
    P = _validate_p(P)
    if x.ndim != 2 or x.shape[1] != P.shape[0]:
        raise ValueError(f"polarity x shape mismatch: {tuple(x.shape)}")
    if residual_out.shape != x.shape:
        raise ValueError(
            f"polarity residual_out shape mismatch: {tuple(residual_out.shape)}")
    eye = torch.eye(P.shape[0], device=x.device, dtype=x.dtype)
    return x @ P + residual_out @ (eye - P)


def accumulate_polarity_telemetry(acc: dict, P: torch.Tensor, loss: torch.Tensor,
                                  features: torch.Tensor) -> dict:
    """Return an updated per-task telemetry accumulator for PSST.

    One-shot per task: ``loss`` is the current batch's ``L_new2old`` and
    ``features`` is the backbone feature tensor. The feature-gradient norm is
    measured once to prove the swapped branch actually carries a nonzero
    backbone-feature gradient (the identity branch alone is an anchor; the
    residual branch is what lets features move). Diagnostics never change the
    loss or the optimizer step.
    """
    out = dict(acc)
    gate = polarity_gate_stats(P)
    out.update(gate)
    out["batches"] = int(out.get("batches", 0)) + 1
    out["polarity_events"] = int(out.get("polarity_events", 0)) + 1
    if not out.get("polarity_probed"):
        try:
            grads = torch.autograd.grad(
                loss, features, retain_graph=True, allow_unused=True)
            norm = float(sum(
                float(g.pow(2).sum()) for g in grads if g is not None)) ** 0.5
            out["polarity_feature_grad_norm"] = norm
            out["polarity_probed"] = True
        except Exception:                       # diagnostics must never break training
            out["polarity_feature_grad_norm"] = float(out.get("polarity_feature_grad_norm", 0.0))
            out["polarity_probed"] = False
    return out

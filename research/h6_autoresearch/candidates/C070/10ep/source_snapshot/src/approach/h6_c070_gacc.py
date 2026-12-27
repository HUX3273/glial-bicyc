"""C070 GACC: gauge-fixed angular cycle closure at the boundary A-map refit.

Root-cause repair of the crashed C058 OSCC mechanism (section 5B re-run)
------------------------------------------------------------------------
C058 added a raw-coordinate frozen-distiller cycle-closure penalty
``w * mean_u ||D_g(A_g(u)) - u||^2`` on Gaussian probes from the stored old
classes to the boundary adapter refit, and crashed deterministically
(CANDIDATE_RUNTIME_ERROR): the stored covariance trace exploded
(``lebt_old_sig_trace`` 330,923.8 vs C015 761.9) and ``torch.linalg.cholesky``
raised "not positive-definite" at t7.  The crash is a property of the LOSS
GEOMETRY, not of the hypothesis: for a residual map that is contractive on the
routed subspace (D_g(z) = z + (d(z) - z) P_D, P_D mask with floor 0.15), the
squared residual has a direct radial descent direction.  Along v -> s v,

    ||D_g(s v) - u||^2 ~ ||s (v + (d(s v) - s v) P_D) - u||^2

decreases by increasing s whenever the routed contraction leaves
D_g(v) = c v + eps with c < 1 and the probe target u is fixed; the optimum of
the penalty therefore drives ||A_g(u)|| -> infinity.  Each boundary compounds
the inflation until the covariance state loses positive definiteness.

Gauge fix
---------
Replace the norm with the scale-free ANGULAR cycle residual on the stored
old-class MEANS:

    L_GACC = mean_c [ 1 - cos( D_g(A_g(mu_c)), mu_c ) ]          (1)

with D_g the frozen task-trained routed distiller (parameters frozen, input
Jacobian kept) and mu_c the stored pre-adaptation old-class centres.

Exact scale gauge: for every s > 0, cos(s w, u) = cos(w, u), so
L_GACC(s w) = L_GACC(w): the penalty is identically invariant to any positive
rescaling of D_g's output.  Its gradient wrt w is
    d/dw [1 - cos(w, u)] = -(1/||w||) [ u_hat - cos(w,u) w_hat ],
which is ORTHOGONAL to w ( <u_hat - cos w_hat, w_hat> = cos - cos = 0 ).
The radial descent direction that crashed C058 is therefore removed
identically, not damped by a clamp: the penalty can only rotate the cycle
output, never reward expanding it.

Why this should bind
--------------------
The boundary refit optimises MSE on CURRENT-TASK pairs only
(``_adapt_routed``); on the old-class support the map is an unconstrained
extrapolation regularised only by the ridge-affine anchor whose weight is
``n_centres / n_pairs`` (~0.01-0.04).  The parent's cross-task failure
signature is dtaw >> 0 with dgap < 0 (H6-AR is better than B0 within a task
but loses the cross-task decision competition), i.e. the transported prototype
DIRECTIONS - the only prototype coordinate the canonical L2-normalised
readout consumes - drift per hop.  GACC pins the composition D_g o A_g back
onto each stored prototype's own direction, using the frozen distiller as the
already-trained inverse reference, and deliberately acts on the means, not the
Gaussian clouds (the covariance write is untouched).

Dose
----
w = lambda_cycle / lambda_bi (2.0 / 2.95 at the frozen runner flags) - the
same cycle:MSE balance the joint training objective uses; no new
hyperparameter.

Flag / isolation
----------------
``H6InvariantConfig.use_gacc_angular_cycle_closure`` (default False; set True
on the H6-AR entry only).  Env override ``GLIA_H6_GACC=0`` disables.  Flag
off -> no frozen distiller pass, no penalty, exact parent refit.

Telemetry (one ``h6_c070_gacc`` record per LEBT-active boundary, via
``Appr._apg_emit``)
    activation: gacc_calls (refit batches with the penalty), gacc_classes
    effect:     gacc_ang_before / gacc_ang_after, gacc_cos_before / _after,
                gacc_ang_improved_frac, gacc_probe_norm_ratio_before / _after,
                gacc_old_trace_ratio_mean (C058 crash-signature monitor)
"""
from __future__ import annotations

import os

import torch
import torch.nn.functional as F


EVENT = "h6_c070_gacc"


def flag_enabled(cfg) -> bool:
    """True only when the H6-AR config carries the GACC flag (env can disable)."""
    if cfg is None:
        return False
    if os.environ.get("GLIA_H6_GACC", "").strip() == "0":
        return False
    return bool(getattr(cfg, "use_gacc_angular_cycle_closure", False))


def route_cycle(v: torch.Tensor, distiller_net, P: torch.Tensor) -> torch.Tensor:
    """Frozen routed distiller D_g(v) = v + (net(v) - v) P (LEBTSpectralTransport)."""
    return v + (distiller_net(v) - v) @ P


def angular_cycle_loss(a_out: torch.Tensor, distiller_net, P: torch.Tensor,
                       targets: torch.Tensor):
    """Equation (1): mean_c [1 - cos(D_g(A_g(mu_c)), mu_c)] and per-class cos.

    ``a_out`` must be A_g(old_means) with gradients attached to the adapter;
    ``targets`` are detached inside.  Gradients flow through D_g's input
    Jacobian into A_g; D_g's own parameters are expected to be frozen.
    """
    tgt = targets.detach()
    cyc = route_cycle(a_out, distiller_net, P)
    cos = F.cosine_similarity(cyc.float(), tgt.float(), dim=1, eps=1e-8).clamp(-1.0, 1.0)
    return (1.0 - cos).mean(), cos.detach()


@torch.no_grad()
def angular_cycle_metrics(a_out: torch.Tensor, distiller_net, P: torch.Tensor,
                          targets: torch.Tensor) -> dict:
    """Evaluation-only metrics for the GACC telemetry record."""
    tgt = targets.detach().float()
    cyc = route_cycle(a_out.detach(), distiller_net, P).float()
    cos = F.cosine_similarity(cyc, tgt, dim=1, eps=1e-8).clamp(-1.0, 1.0)
    num = cyc.norm(dim=1)
    den = tgt.norm(dim=1).clamp_min(1e-12)
    return {
        "ang_mean": float((1.0 - cos).mean()),
        "cos_mean": float(cos.mean()),
        "cos_min": float(cos.min()),
        "norm_ratio_mean": float((num / den).mean()),
        "n_classes": int(tgt.shape[0]),
    }


def freeze_parameters(net: torch.nn.Module):
    """Freeze net params (input Jacobian kept); returns a restore callable."""
    flags = []
    for p in net.parameters():
        flags.append((p, bool(p.requires_grad)))
        p.requires_grad_(False)
    net.eval()

    def restore():
        for p, flag in flags:
            p.requires_grad_(flag)

    return restore


class GACCTracker:
    """Cumulative per-run telemetry for the angular cycle closure."""

    def __init__(self):
        self.boundaries = 0
        self.calls_total = 0
        self.classes_total = 0
        self.ang_before_sum = 0.0
        self.ang_after_sum = 0.0
        self.last = {}

    def on_boundary(self, task: int, before: dict, after: dict, calls: int,
                    weight: float, n_classes: int, trace_ratio: float) -> dict:
        self.boundaries += 1
        self.calls_total += int(calls)
        self.classes_total += int(n_classes)
        self.ang_before_sum += float(before["ang_mean"])
        self.ang_after_sum += float(after["ang_mean"])
        rec = {
            "event": EVENT,
            "task": int(task),
            "gacc_calls": int(calls),
            "gacc_classes": int(n_classes),
            "gacc_weight": float(weight),
            "gacc_ang_before": float(before["ang_mean"]),
            "gacc_ang_after": float(after["ang_mean"]),
            "gacc_cos_before": float(before["cos_mean"]),
            "gacc_cos_after": float(after["cos_mean"]),
            "gacc_cos_min_before": float(before["cos_min"]),
            "gacc_cos_min_after": float(after["cos_min"]),
            "gacc_ang_improved_frac": float(
                max(0.0, float(before["ang_mean"]) - float(after["ang_mean"]))
                / max(float(before["ang_mean"]), 1e-12)),
            "gacc_probe_norm_ratio_before": float(before["norm_ratio_mean"]),
            "gacc_probe_norm_ratio_after": float(after["norm_ratio_mean"]),
            "gacc_old_trace_ratio_mean": float(trace_ratio),
            "gacc_boundaries": int(self.boundaries),
        }
        self.last = dict(rec)
        return rec

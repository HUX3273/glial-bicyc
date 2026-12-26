"""C059 PGST: Prototype-Gram Shape-Consistent boundary transport.

Problem (cross-task interference on the canonical readout):
The official BiCyC readout (used for acc_tag on every stage via patch_eval_official)
compares L2-normalized features and L2-normalized stored prototypes with a
correlation-normalized Mahalanobis quadratic form. C015 improves within-task
accuracy (acc_taw) but loses cross-task competition (tag - taw gap becomes more
negative than B0). C057 showed that under-fitting the boundary adapter starves
between-class prototype separation (between-scatter collapse) and blows up
cross-task confusion while within-task accuracy stays moderate. C058 showed that
an unconstrained raw-coordinate cycle penalty on stored Gaussians explodes
covariance trace and breaks Cholesky.

PGST hypothesis: the boundary refit supervises A_g only on current-task pairs,
leaving its action on the relative shape of the stored prototype constellation
unconstrained off that narrow support. Regularizing only the gauge-free internal
shape of A_g(old_means) against G(old_means) preserves inter-prototype geometry
while leaving global translation, global rotation and global scale (frame motion)
completely free.

Gauge-free shape descriptor: for a point matrix X in R^{n x S},
    Xc = X - mean_n(X),   G(X) = Xc Xc^T / sum(Xc^2).
G(X) is symmetric with unit trace (non-degenerate X) and is exactly invariant
under X -> s * Q X^T + 1 t^T for any nonzero scalar s, orthogonal matrix Q and
translation vector t. Loss:
    L_shape = || G(Y) - G(M) ||_F^2 / || G(M) ||_F^2,   Y = map(M),   M detached.
Its gradient with respect to Y sums to zero (translation gauge) and is orthogonal
to Yc (scale gauge). Pure matmul, no Cholesky, no external teacher, no old
exemplars, no task-index or protocol branch. Fixed weight 2.0 for all protocols.
"""
from __future__ import annotations

import math
import os
import torch

SHAPE_WEIGHT_DEFAULT = 2.0
MIN_ENERGY = 1e-8


def pgst_enabled(cfg, variant=None) -> bool:
    """True only for H6-AR with the candidate config flag explicitly enabled."""
    v = str(variant if variant is not None else os.environ.get("GLIA_H6_VARIANT", "legacy")).strip()
    if v != "H6-AR" or cfg is None:
        return False
    return bool(getattr(cfg, "use_prototype_gram_shape_transport", False))


def pgst_weight(cfg) -> float:
    """Fixed dimensionless shape weight (default 2.0, uniform across protocols)."""
    raw = SHAPE_WEIGHT_DEFAULT if cfg is None else getattr(cfg, "prototype_gram_shape_weight", SHAPE_WEIGHT_DEFAULT)
    try:
        w = float(raw)
    except (TypeError, ValueError):
        return 0.0
    if not math.isfinite(w) or w <= 0.0:
        return 0.0
    return w


def gram_normalize(X: torch.Tensor) -> torch.Tensor:
    """Centroid-centered trace-normalized Gram matrix of a 2-D point cloud."""
    if X.ndim != 2:
        raise ValueError(f"gram_normalize expects [N, D], got {tuple(X.shape)}")
    Xf = X.float()
    Xc = Xf - Xf.mean(dim=0, keepdim=True)
    G = Xc @ Xc.t()
    energy = (Xc * Xc).sum().clamp_min(MIN_ENERGY)
    return G / energy


def build_pgst_context(cfg, old_means, variant=None, weight=None):
    """Precompute detached target Gram statistics once per boundary.

    Returns None when disabled or degenerate so caller paths stay bit-identical.
    """
    if not pgst_enabled(cfg, variant=variant):
        return None
    if old_means is None:
        return None
    w = float(weight) if weight is not None else pgst_weight(cfg)
    if not math.isfinite(w) or w <= 0.0:
        return None
    M = old_means.detach().float().clone()
    if M.ndim != 2 or int(M.shape[0]) < 2 or not bool(torch.isfinite(M).all()):
        return None
    G_ref = gram_normalize(M).detach()
    denom = float(G_ref.pow(2).sum().item())
    if not math.isfinite(denom) or denom <= 1e-12:
        return None
    return {
        "M": M,
        "gram_ref": G_ref,
        "denom": denom,
        "weight": w,
        "calls": 0,
        "steps": 0,
        "warm_loss": 0.0,
        "loss_acc": torch.zeros((), dtype=torch.float32, device=M.device),
        "loss_last": torch.zeros((), dtype=torch.float32, device=M.device),
        "first_grad_norm": 0.0,
        "param_list": [],
        "param_init": [],
    }


def pgst_raw_loss(map_fn, ctx):
    """Differentiable normalized Gram-shape residual ||G(Y)-G(M)||_F^2 / ||G(M)||_F^2."""
    Y = map_fn(ctx["M"])
    Yf = Y.float()
    Yc = Yf - Yf.mean(dim=0, keepdim=True)
    G = (Yc @ Yc.t()) / (Yc * Yc).sum().clamp_min(MIN_ENERGY)
    return (G - ctx["gram_ref"]).pow(2).sum() / float(ctx["denom"])


def snapshot_params(params):
    return [p.detach().clone() for p in params]


def pgst_add_loss(loss, map_fn, ctx):
    """Add weighted PGST term to the refit loss and accumulate detached stats.

    On the first batch of a boundary, probes the gradient norm of the weighted
    shape term with respect to adapter parameters (retain_graph=True) so formal
    telemetry records a direct non-zero gradient activation measurement.
    """
    l = pgst_raw_loss(map_fn, ctx)
    if ctx["calls"] == 0 and ctx["param_list"]:
        try:
            grads = torch.autograd.grad(
                l * float(ctx["weight"]), ctx["param_list"],
                retain_graph=True, allow_unused=True)
            sq = 0.0
            for g in grads:
                if g is not None:
                    sq += float(g.detach().float().pow(2).sum().item())
            ctx["first_grad_norm"] = float(math.sqrt(max(0.0, sq)))
        except Exception:
            ctx["first_grad_norm"] = 0.0
    ctx["calls"] += 1
    ctx["loss_acc"] = ctx["loss_acc"] + l.detach().float()
    ctx["loss_last"] = l.detach().float()
    weighted = (l * float(ctx["weight"])).to(dtype=loss.dtype)
    return loss + weighted


def pgst_finalize(map_fn, adapter, ctx):
    """Post-refit detached summary metrics for JSONL telemetry."""
    with torch.no_grad():
        Y = map_fn(ctx["M"]).detach().float()
        M = ctx["M"]
        Yc = Y - Y.mean(dim=0, keepdim=True)
        G = (Yc @ Yc.t()) / (Yc * Yc).sum().clamp_min(MIN_ENERGY)
        final_loss = float(((G - ctx["gram_ref"]).pow(2).sum()) / float(ctx["denom"]))
        centroid_shift = float((Y.mean(0) - M.mean(0)).norm().item())
        rel_rms_shift = float(((Y - M).pow(2).mean().sqrt()
                               / M.pow(2).mean().sqrt().clamp_min(1e-8)).item())
        p0 = ctx.get("param_init") or []
        p_now = [p for p in adapter.parameters() if p.requires_grad]
        p_norm = 0.0
        d_norm = 0.0
        for a, b in zip(p0, p_now):
            p_norm += float(a.float().pow(2).sum().item())
            d_norm += float((b.detach().float().cpu() - a.float().cpu()).pow(2).sum().item())
        param_rel = float(math.sqrt(max(0.0, d_norm)) / max(math.sqrt(max(0.0, p_norm)), 1e-12))
    calls = int(ctx["calls"])
    mean_loss = float(ctx["loss_acc"].item()) / max(1, calls)
    return {
        "shape_loss_warm": float(ctx["warm_loss"]),
        "shape_loss_mean": mean_loss,
        "shape_loss_last_batch": float(ctx["loss_last"].item()),
        "shape_loss_final_eval": final_loss,
        "first_shape_grad_norm": float(ctx["first_grad_norm"]),
        "centroid_shift_norm": centroid_shift,
        "proto_rel_rms_shift": rel_rms_shift,
        "adapter_rel_param_delta": param_rel,
    }

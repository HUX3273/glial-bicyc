"""C053 RAH: readout-aligned radial-equalized acquisition head.

The canonical BiCyC readout compares L2-normalised features ``x/||x||`` with
L2-normalised stored prototypes ``mu/||mu||`` under a normalised Mahalanobis
metric.  The training criterion, however, feeds raw features into an affine
head ``W f + b``: cross-entropy can separate classes through per-sample radial
scale (feature norm) and rewards norm growth that the canonical readout
discards, and the quadratic new->old distillation anchor then sees an inflated
feature scale (feature second moment grows monotonically along a task chain).

RAH equalises every training feature to the batch mean norm before the affine
head,

    r_i   = ||f_i||_2,        r_bar = (1/B) sum_j r_j
    f~_i  = (r_bar / r_i) f_i = r_bar * f_i / ||f_i||

so the head becomes a cosine classifier with a data-determined temperature
``r_bar`` shared by the whole batch.  For a downstream loss with gradient
``g_i = dL/df~_i`` the feature gradient is

    dL/df_i = (r_bar / r_i) (g_i - (g_i . f^_i) f^_i)
              + (1/B) (sum_j g_j . f^_j) f^_i

i.e. the per-sample radial component is replaced by the batch mean of the
radial derivatives (a single shared scale mode), while the tangential
(angular) component keeps the exact geometry of the normalised readout.  The
map is a pure function of the current batch (no labels, task index, protocol
label or future information).

Everything here is opt-in: ``rah_enabled`` is true only when the H6 config
carries ``use_readout_aligned_ce`` and the LEBT routed path is active.
"""
from __future__ import annotations

import torch

# Fields accumulated by the CE criterion when RAH is on (diagnostic only).
_STAT_KEYS = (
    "calls", "batches", "mean_norm_sum", "norm_cv_sum",
    "scale_min", "scale_max", "nonunit_fraction_sum", "zero_rows",
)


def rah_enabled(cfg, lebt_active) -> bool:
    """True iff RAH is requested on an H6 config and the LEBT path is live."""
    if cfg is None or not bool(lebt_active):
        return False
    return bool(getattr(cfg, "use_readout_aligned_ce", False))


def empty_rah_stats() -> dict:
    return {
        "calls": 0, "batches": 0, "mean_norm_sum": 0.0, "norm_cv_sum": 0.0,
        "scale_min": float("inf"), "scale_max": 0.0,
        "nonunit_fraction_sum": 0.0, "zero_rows": 0,
    }


def accumulate_rah_stats(acc: dict, stats: dict) -> None:
    """Accumulate one batch's equalisation statistics into ``acc`` in place."""
    acc["calls"] = int(acc.get("calls", 0)) + 1
    acc["batches"] = int(acc.get("batches", 0)) + int(stats["batch"])
    acc["mean_norm_sum"] = float(acc.get("mean_norm_sum", 0.0)) + float(stats["mean_norm"])
    acc["norm_cv_sum"] = float(acc.get("norm_cv_sum", 0.0)) + float(stats["norm_cv"])
    acc["scale_min"] = min(float(acc.get("scale_min", float("inf"))), float(stats["scale_min"]))
    acc["scale_max"] = max(float(acc.get("scale_max", 0.0)), float(stats["scale_max"]))
    acc["nonunit_fraction_sum"] = (float(acc.get("nonunit_fraction_sum", 0.0))
                                   + float(stats["nonunit_fraction"]))
    acc["zero_rows"] = int(acc.get("zero_rows", 0)) + int(stats["zero_rows"])


def summarize_rah_stats(acc: dict) -> dict:
    """Convert accumulated sums into averages; empty accumulators stay inert."""
    calls = int(acc.get("calls", 0))
    if calls <= 0:
        return {"calls": 0, "batches": 0, "mean_norm_mean": 0.0, "norm_cv_mean": 0.0,
                "scale_min": 0.0, "scale_max": 0.0, "nonunit_fraction_mean": 0.0,
                "zero_rows": int(acc.get("zero_rows", 0))}
    return {
        "calls": calls,
        "batches": int(acc["batches"]),
        "mean_norm_mean": float(acc["mean_norm_sum"]) / calls,
        "norm_cv_mean": float(acc["norm_cv_sum"]) / calls,
        "scale_min": float(acc["scale_min"]),
        "scale_max": float(acc["scale_max"]),
        "nonunit_fraction_mean": float(acc["nonunit_fraction_sum"]) / calls,
        "zero_rows": int(acc["zero_rows"]),
    }


def radial_equalize_features(features: torch.Tensor, eps: float = 1e-6):
    """Equalise every row of ``features`` [B, D] to the batch mean L2 norm.

    Returns ``(equalized, stats)``.  The scale factor is a differentiable
    function of the batch norms (not detached): the returned tensor is the
    exact value of ``f_i * mean_j ||f_j|| / ||f_i||`` and every row has L2
    norm ``r_bar``.  Rows with norm <= eps are scaled by ``r_bar / eps`` and
    therefore stay (near) zero; they are counted in ``stats['zero_rows']``.
    Non-finite input raises (fail-closed: an inert dispatch must be visible).
    """
    if features.ndim != 2:
        raise ValueError(f"radial_equalize_features expects [B, D], got {tuple(features.shape)}")
    if not bool(torch.isfinite(features).all()):
        raise FloatingPointError("radial_equalize_features received non-finite features")
    norms = torch.linalg.vector_norm(features, ord=2, dim=1)
    mean_norm = norms.mean()
    safe = norms.clamp_min(float(eps))
    scale = mean_norm / safe
    equalized = features * scale.unsqueeze(1)
    if not bool(torch.isfinite(equalized).all()):
        raise FloatingPointError("radial_equalize_features produced non-finite features")
    with torch.no_grad():
        n = norms.detach().float()
        mean_n = float(mean_norm.detach())
        std_n = float(n.std(unbiased=False)) if int(n.numel()) > 1 else 0.0
        sc = scale.detach()
        stats = {
            "batch": int(features.shape[0]),
            "mean_norm": mean_n,
            "norm_cv": std_n / max(mean_n, 1e-12),
            "scale_min": float(sc.min()),
            "scale_max": float(sc.max()),
            "nonunit_fraction": float((sc - 1.0).abs().gt(1e-3).float().mean()),
            "zero_rows": int((n <= float(eps)).sum()),
        }
    return equalized, stats

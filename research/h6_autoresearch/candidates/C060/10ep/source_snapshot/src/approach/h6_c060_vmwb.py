"""C060 VMWB: View-Matched Within-View Birth Moments.

Source-verified defect (src/approach/bicyc.py:549-594, create_distributions):
for each newborn class the official code loads training features with
`val_loader.dataset.transform` (the deterministic test/validation transform,
without horizontal flip, data_loader.py:351-352 and main_incremental.py:303) and
then pools BOTH `f(images)` and `f(flip(images))` into one `2n` row matrix before
computing `.mean(0)` and `torch.cov` — while canonical `eval` classifies ONLY
single-view unflipped test features `f(x_test)`.

By the exact two-group ANOVA / Bessel decomposition for equal group size n:
    mu_pool    = (mu0 + mu1) / 2
    cov_pool   = (2(n-1)/(2n-1)) * cov_within + (n / (2*(2n-1))) * d d^T
where mu0, mu1 are the per-view sample means, c_v the per-view Bessel-corrected
sample covariances, cov_within = (c0 + c1)/2 and d = mu0 - mu1.

Consequences for the canonical readout `P_c = inv(norm_cov(shrink_cov(covs[c],3)))`:
1. mu_pool is biased relative to the unflipped test-feature mean mu0 by -d/2.
2. cov_pool contains a rank-1 phantom variance direction along d of trace
   (n / (2*(2n-1))) * ||d||^2 that single-view unflipped test features do NOT have.
   After norm_cov and inversion this reduces precision along d and distorts the
   correlation ellipsoid of each newborn class differently depending on its
   cohort's flip asymmetry -> cross-task prototype competition interference.

VMWB replaces ONLY the newborn moment estimator on H6-AR's override of
create_distributions:
    mu_star       = mu0 = mean(f0)
    cov_within    = 0.5 * (torch.cov(f0^T) + torch.cov(f1^T))
and leaves shrink_cov, adaptation_strategy, covs_raw append, QMC birth init and
all transport/loss/readout code untouched. Pure torch, no RNG, no exemplars.
"""
from __future__ import annotations

import math
import os
import torch


def vmwb_enabled(cfg, variant=None) -> bool:
    """True only for H6-AR with the candidate config flag explicitly enabled."""
    v = str(variant if variant is not None else os.environ.get("GLIA_H6_VARIANT", "legacy")).strip()
    if v != "H6-AR" or cfg is None:
        return False
    return bool(getattr(cfg, "use_view_matched_birth_moments", False))


def compute_view_matched_moments(f0: torch.Tensor, f1: torch.Tensor):
    """Return (mu_view0, cov_within, stats) for equal-length view-0/view-1 sets.

    f0: features of unflipped images through `val_loader.dataset.transform`.
    f1: features of `torch.flip(images, dims=(3,))` on the same images, same shape.
    """
    if not isinstance(f0, torch.Tensor) or not isinstance(f1, torch.Tensor):
        raise ValueError("f0 and f1 must be torch tensors")
    if f0.ndim != 2 or f1.shape != f0.shape:
        raise ValueError(f"expected equal 2-D shapes, got {tuple(f0.shape)} and {tuple(f1.shape)}")
    n = int(f0.shape[0])
    if n < 2:
        raise ValueError(f"within-view covariance requires n >= 2 samples, got n={n}")
    a = f0.detach().float()
    b = f1.detach().float()
    if not bool(torch.isfinite(a).all()) or not bool(torch.isfinite(b).all()):
        raise ValueError("view feature matrices must be finite")

    mu0 = a.mean(dim=0)
    mu1 = b.mean(dim=0)
    c0 = torch.cov(a.t())
    c1 = torch.cov(b.t())
    cov_within = 0.5 * (c0 + c1)

    both = torch.cat([a, b], dim=0)
    mu_pool = both.mean(dim=0)
    cov_pool = torch.cov(both.t())

    d = mu0 - mu1
    rank1_trace = (float(n) / (2.0 * float(2 * n - 1))) * float(d.pow(2).sum().item())
    tr_pool = float(torch.diagonal(cov_pool).sum().item())
    tr_within = float(torch.diagonal(cov_within).sum().item())
    between_frac = max(0.0, rank1_trace) / max(tr_pool, 1e-12)
    mu_shift_norm = float((mu0 - mu_pool).norm().item())
    vcos = torch.dot(mu0, mu_pool) / (mu0.norm().clamp_min(1e-12) * mu_pool.norm().clamp_min(1e-12))
    ang_shift_deg = float(math.degrees(math.acos(max(-1.0, min(1.0, float(vcos.item()))))))
    cov_rel_change = float(((cov_within - cov_pool).norm()
                            / cov_pool.norm().clamp_min(1e-12)).item())
    # exact finite-sample reconstruction error of cov_pool from identity formula
    recon = (2.0 * (n - 1) / (2 * n - 1)) * cov_within + (float(n) / (2.0 * (2 * n - 1))) * (d.unsqueeze(1) @ d.unsqueeze(0))
    recon_rel_err = float(((cov_pool - recon).norm() / cov_pool.norm().clamp_min(1e-12)).item())

    stats = {
        "n_samples_view": n,
        "view_diff_norm": float(d.norm().item()),
        "mu_shift_norm": mu_shift_norm,
        "mu_ang_shift_deg": ang_shift_deg,
        "rank1_between_trace": rank1_trace,
        "pooled_trace": tr_pool,
        "within_trace": tr_within,
        "between_var_frac": between_frac,
        "cov_rel_change": cov_rel_change,
        "anova_recon_rel_err": recon_rel_err,
    }
    return mu0.clone(), cov_within.clone(), stats


def summarize_birth_records(rows):
    """Aggregate per-class birth statistics into one per-task summary dict."""
    if not rows:
        return None
    keys_mean = ("view_diff_norm", "mu_shift_norm", "mu_ang_shift_deg", "between_var_frac", "cov_rel_change")
    out = {}
    for k in keys_mean:
        vals = [float(r[k]) for r in rows]
        out[k + "_mean"] = float(sum(vals) / len(vals))
    fracs = [float(r["between_var_frac"]) for r in rows]
    out["between_var_frac_min"] = float(min(fracs))
    out["between_var_frac_max"] = float(max(fracs))
    out["n_classes"] = len(rows)
    out["anova_recon_rel_err_max"] = float(max(float(r["anova_recon_rel_err"]) for r in rows))
    return out

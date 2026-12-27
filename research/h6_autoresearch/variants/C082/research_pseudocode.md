# C082 GBLS — statement-level pseudocode

Notation: `C` stored classes, `S` feature dim, `Sigma_c` `(S,S)` stored covariance of class c,
`q_j` orthonormal columns of the APG old-class basis `Q` (`self._apg_old_q`), `n_old` number of
stored old classes at the boundary.

```
# ---------------------------------------------------------------------------
# module h6_c082_gbls.py
# ---------------------------------------------------------------------------
ENV_FLAG = "GLIA_H6_GBLS"

def flag_enabled(cfg):
    if env(ENV_FLAG).strip() == "0": return False
    return bool(getattr(cfg, "use_gauge_balanced_lebt_stats", False))

def gauge_normalize_covs(covs, eps=1e-12):
    # covs: (C, S, S) -> per-class scalar gauge removed, mean diagonal = 1 (trace = S)
    if covs.ndim != 3 or covs.shape[1] != covs.shape[2]: raise ValueError
    x         = detach(covs).float()
    mean_diag = mean_over_i( diag(x, dim1=-2, dim2=-1) )        # (C,)
    mean_diag = clamp_min(mean_diag, eps)
    return x / mean_diag[:, None, None]

def gauge_balanced_mean_cov(covs, eps=1e-12):
    return mean_over_c( gauge_normalize_covs(covs, eps) )       # (S,S)

@no_grad
def gauge_cv(covs):                  # coefficient of variation of per-class mean diagonal
    m = clamp_min(mean_diag(covs), 1e-12)
    return std(m, unbiased=False) / mean(m)      # 0.0 if C < 2

@no_grad
def sw_relative_change(covs):        # effect counter: balanced vs raw mean covariance
    raw = mean_c(covs); bal = gauge_balanced_mean_cov(covs)
    return ||bal - raw||_F / max(||raw||_F, 1e-12)

@no_grad
def subspace_overlap(U_a, U_b, rank):   # mean squared cosine of top-rank subspaces
    ...

# ---------------------------------------------------------------------------
# H6InvariantConfig (h6_invariant_ops.py) — appended last
# ---------------------------------------------------------------------------
use_gauge_balanced_lebt_stats: bool = False

# glia61/config.py — H6-AR entry only
"H6-AR": dict(..., use_two_view_flip_consistent_readout=True,
                   use_gauge_balanced_lebt_stats=True)

# ---------------------------------------------------------------------------
# SITE 1 — slow-Ca mean covariance  (lebt_controller.LEBTController.build)
# ---------------------------------------------------------------------------
# parent:   Sig = appr.covs_raw[:n_old].mean(0);  Sig = sym(Sig);
#           Sig_n = Sig / sum(diag(Sig));  C_slow <- tau*C_slow + (1-tau)*Sig_n
cfg = getattr(getattr(appr, "_h6_hooks", None), "cfg", None)
if h6_c082_gbls.flag_enabled(cfg):
    Sig = h6_c082_gbls.gauge_balanced_mean_cov(appr.covs_raw[:n_old])
    self._gbls_sig_applied += 1
else:
    Sig = appr.covs_raw[:n_old].mean(0)
Sig   = 0.5 * (Sig + Sig.t())
Sig_n = Sig / clamp_min(sum(diag(Sig)), 1e-8)        # unchanged downstream
# then unchanged: lam, U_old = eigh(Sig_n) fallback; C_slow EMA; v_old/v_new;
# consolidation / overlap; M_A, M_D, P_A, P_D, W_cyc ...

# ---------------------------------------------------------------------------
# SITE 2 — APG support confidence  (h6_invariant_ops.apg_support_confidence)
# ---------------------------------------------------------------------------
def apg_support_confidence(old_means, old_covs, basis, gauge_normalize=False):
    ... q <- unit columns of basis; centered <- old_means - mean
    between   = mean_c( (centered @ q)^2 )                       # (k,) unchanged
    cov_sym   = 0.5 * (old_covs + old_covs^T)
    if gauge_normalize:
        cov_sym = h6_c082_gbls.gauge_normalize_covs(cov_sym)     # per-class mean diag -> 1
    within_all = einsum("sa,cst,ta->ca", q, cov_sym, q)          # unchanged
    within     = clamp_min(mean_c(within_all), 0)
    conf       = between / (between + within + 1e-8)
    return clamp(conf, 0, 1)

# caller: bicyc_lebt_apg.Appr._install_apg_support_prior(t)
gbls_on = h6_c082_gbls.flag_enabled(getattr(_hooks, "cfg", None))
conf    = apg_support_confidence(self.means, self.covs, self._apg_old_q,
                                 gauge_normalize=gbls_on)
if gbls_on: self._g082_conf_calls += 1
# unchanged downstream: conf -> pold_w = max-calibrated weights -> _apg.set_support_prior

# ---------------------------------------------------------------------------
# bicyc_lebt_apg.Appr.post_train_process(t, trn_loader) — telemetry only
# ---------------------------------------------------------------------------
if h6_c082_gbls.flag_enabled(cfg):
    n   = min(means.shape[0], covs_raw.shape[0])
    cv  = h6_c082_gbls.gauge_cv(covs_raw[:n])
    dsw = h6_c082_gbls.sw_relative_change(covs_raw[:n])
    conf_n = self._g082_conf_calls                      # site 2 calls so far
    sig_n  = self._lebt._gbls_sig_applied               # site 1 calls so far
    emit via _apg_emit({
        event: "h6_c082_gbls", phase: "task_end", task: t, gbls_active: 1,
        gbls_classes: n, gbls_gauge_cv: cv, gbls_sw_delta_rel: dsw,
        gbls_conf_site_calls: conf_n, gbls_slow_ca_site_calls: sig_n,
        gbls_sites_total: conf_n + sig_n})
```

## State and safety invariants

- Both sites are inside `torch.no_grad()` contexts (the helper detaches to float32); stored
  `means`/`covs`/`covs_raw` are read-only, no in-place writes.
- Flag off, or a config object without the attribute (`getattr(..., False)`): both sites take
  the parent branch bit-for-bit (the C015 fake-Appr test passes a `SimpleNamespace` without the
  attribute and stays identical).
- `gauge_balanced_mean_cov(g_c * Sigma_c) == gauge_balanced_mean_cov(Sigma_c)` for any positive
  per-class gauges; `gauge_normalize_covs` is a no-op (up to one common scalar) iff all class
  gauges are equal.
- `gbls_cv`, `gbls_sw_delta_rel` are finite floats (empty/degenerate inputs return 0.0).
- No new parameter, no RNG, no task index, no protocol literal, no data, no label.

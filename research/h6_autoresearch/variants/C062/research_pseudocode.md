# C062 — statement-level pseudocode (Angular class-centre routing basis)

All statements execute inside the existing boundary path; no training-loop change.

```
# ---- 0. LEBTController.build(t, appr, trn_loader) parent prefix (unchanged) ----
n_old = appr.means.shape[0]
Sig   = mean_c appr.covs_raw[:n_old][c];  Sig = sym(Sig)
Sig_n = Sig / trace(Sig)
C_slow = Sig_n if C_slow is None else tau*C_slow + (1-tau)*Sig_n
_centres = appr.means[:n_old].detach().float()
_covs    = appr.covs_raw[:n_old].detach().float()

# ---- 1. old-space discriminative basis (C062 changes only this geometry) -------
# parent:  _disc = _hooks.discriminative_old_basis(_centres, covs=_covs)
#   -> DiscriminativeSpectralRouter.build_full_discriminative_basis(
#          z=_centres, labels=None, grad_z=None, covs=_covs)
#   -> mode == "whitened_centers_fisher" and grad_z is None falls to:
#          zf = z.detach().float()
#          zc = zf - zf.mean(0, keepdim=True)
#          scatter = (zc^T zc) / B                       # raw Euclidean S_b
cfg = hooks.cfg
if cfg.use_normalized_center_basis:                      # C062, H6-AR only
    zf = F.normalize(_centres.detach().float(), p=2, dim=-1, eps=1e-8)   # unit sphere
    zc = zf - zf.mean(0, keepdim=True)
    scatter = (zc^T zc) / max(n_old, 1)                  # angular S_b
else:
    zc = _centres - _centres.mean(0, keepdim=True)
    scatter = (zc^T zc) / max(n_old, 1)                  # verbatim parent

evals, evecs = safe_sym_eigh(scatter, eps=1e-6)           # descending, orthonormal
if cfg.use_adaptive_rank:
    pr = (sum(evals)^2) / sum(evals^2); k_eff = clip(round(pr), min_rank, max_rank)
else:
    k_eff = min(legacy_k, D)
k_eff = max(1, min(k_eff, D))
rel = evals[:k_eff] / evals[0]
tau = median(rel).clamp_min(1e-4)
w = rel^soft_mask_gamma / (rel^soft_mask_gamma + tau^soft_mask_gamma)
energy = zeros(D); energy[:k_eff] = w; energy = energy / energy.sum()
U_old, e_old = evecs, energy

# ---- 2. parent suffix (unchanged formulas, evaluated on the angular U_old) -----
v_old = clamp_min(diag(U_old^T C_slow U_old), 0)
ca_old, K_old = consolidation(v_old / sum(v_old), cover=0.9, width=0.7)
e_cur_old = var(Zc @ U_old); e_cur_old = e_cur_old / sum(e_cur_old)
ov_old = sigmoid((log e_cur_old - log e_old) / ov_width)
core = ca_old * (1 - ov_old); bridge = ca_old * ov_old
M_D = floor_D + (1 - floor_D) * core + bridge_D * bridge
P_D = (U_old * M_D) @ U_old^T
W_cyc = ca_old / mean(ca_old)              # mean-normalised; used by L_cycle_old
# U_new / P_A / ca_new / W_cyc_new / M_A (A-map side) are NOT touched by C062

# ---- 3. C062 telemetry (diagnostic only, no gradient/state change) -------------
if cfg.use_normalized_center_basis:
    norms = ||mu_c||_2  (c = 1..n_old)
    c062_mean_norm_cv = std(norms, unbiased=False) / mean(norms)
    U_raw = eig_desc( (Zc_raw^T Zc_raw) / n_old )         # raw Euclidean basis
    c062_norm_vs_raw_basis_overlap = mean_i max_j | U_raw[:,i] . U_old[:,j] |
    old_basis_geometry = "normalized_center_scatter"
else:
    c062_mean_norm_cv = None; c062_norm_vs_raw_basis_overlap = None
    old_basis_geometry = "whitened_centers_fisher"

record = { task, n_old, K90_old, K90_new, ca_old_mean, ...,
           "old_basis_geometry": old_basis_geometry,
           "c062_normalized_center_basis": bool(cfg.use_normalized_center_basis),
           "c062_mean_norm_cv": c062_mean_norm_cv,
           "c062_norm_vs_raw_basis_overlap": c062_norm_vs_raw_basis_overlap,
           ... parent fields unchanged ... }
append record to controller.records; glial_diag(t) copies the three c062_* keys + geometry to JSONL
```

Invariants by construction:
* flag off -> `zf`, `zc`, `scatter`, `U_old` computed exactly as the parent.
* flag on -> `U_old` depends on `mu_c/||mu_c||` only; for any `s_c > 0`,
  `U_old({s_c mu_c}) == U_old({mu_c})` (up to eigenvector sign).
* `P_D` remains symmetric with spectrum in `[0.15, 1]`; `C_slow`, `U_new`, `P_A`, `M_A`,
  `W_cyc_new`, losses, APG and readout are unchanged.

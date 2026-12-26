# C054 — TPRC pseudocode (statement level)

## A. `tangent_project_covariance(mean, cov, eps=1e-8)`

```
INPUT:  mean [D], cov [D, D]
1. m = mean.detach().float().reshape(-1); c = cov.detach().float(); d = m.numel()
2. if c.ndim != 2 or c.shape != (d, d): raise ValueError
3. if not all(isfinite(m)) or not all(isfinite(c)): raise FloatingPointError
4. c = 0.5 * (c + c.T)
5. norm = ||m||_2
6. if norm <= eps:
       return c, {fallback: True, reason: "degenerate_mean",
                  radial_fraction: 0.0, trace_ratio: 1.0}
7. u = m / norm
8. trace      = tr(c)
9. radial_var = clamp_min(u^T c u, 0)
10. Pi = I - u u^T
11. c_t = 0.5 * ((Pi @ c @ Pi) + (Pi @ c @ Pi)^T)
12. if not all(isfinite(c_t)): raise FloatingPointError
13. trace_t = tr(c_t)
14. return c_t, {fallback: False, reason: "",
                 radial_fraction: radial_var / max(trace, 1e-12),
                 trace_ratio: trace_t / max(trace, 1e-12)}
```

## B. `_c054_recompute_readout_precision(self)` (bicyc_lebt_apg.Appr, no_grad)

```
covs = self.covs.clone()                       # [C, D, D]
n = covs.shape[0]
for i in 0..n-1:
    (c_t, meta) = tangent_project_covariance(self.means[i], covs[i])
    count fallbacks; record radial_fraction[i], trace_ratio[i]
    covs[i] = self._symmetrize(self.shrink_cov(c_t, 3))     # parent pipeline
if self.is_normalization:
    covs = self.norm_cov(covs)                               # parent pipeline
new_inv = torch.linalg.inv(covs)                             # parent pipeline
old_inv = self.covs_inverted
rel_change = ||new_inv - old_inv||_F / max(||old_inv||_F, 1e-12)   (nan if shape differs)
self.covs_inverted = new_inv                   # ONLY readout state rewritten
return {n_classes, fallbacks, radial_fraction_mean, radial_fraction_max,
        trace_ratio_mean, precision_rel_change}
```

`self.covs`, `self.covs_raw`, `self.means` are NOT written.

## C. Wiring on the H6-AR LEBT-routed path

```
# bicyc_lebt_apg.Appr.__init__
self._c054_tprc_active = False

# bicyc_lebt_apg.Appr.pre_train_process(t, trn_loader)
super().pre_train_process(t, trn_loader)          # sets self.lebt_active, builds LEBT/APG
... (existing APG support prior / task basis) ...
self._c054_tprc_active = tprc_enabled(self._h6_cfg, self.lebt_active)
     where tprc_enabled(cfg, lebt_active) =
         (cfg is not None) and bool(lebt_active) and bool(cfg.use_tangent_readout_covariance)

# main_incremental task loop (unchanged order):
#   appr.train(t, ...) = pre_train_process -> train_loop (adapt -> create_distributions
#                       -> covs_inverted from parent covs) -> post_train_process
#   then eval(u, ...) for u = 0..t

# bicyc_lebt_apg.Appr.post_train_process(t, trn_loader)
super().post_train_process(t, trn_loader)
if self._c054_tprc_active:
    stats = self._c054_recompute_readout_precision()      # rewrites covs_inverted
    emit JSONL to apg_s*.jsonl:
        {"event": "c054_tprc", "phase": "task_end", "task": t, "tprc_enabled": 1,
         "n_classes": ..., "fallbacks": ..., "radial_fraction_mean": ...,
         "radial_fraction_max": ..., "trace_ratio_mean": ...,
         "precision_rel_change": ...}
# ... existing support-refresh / capsule / telemetry / pgq blocks unchanged
```

## D. Readout (unchanged, official `bicyc.Appr.eval`)

```
diff = normalize(features) - normalize(means)        # tangent at mu^_c
dist_c = diff @ covs_inverted[c] @ diff              # argmin over seen classes
# covs_inverted[c] = inv(norm_cov(shrink_cov(Pi_c Sigma_c Pi_c, 3)))   when TPRC active
```

## E. Unchanged paths (invariants)

```
pre-LEBT tasks (lebt_active == False): _c054_tprc_active == False -> no rewrite
other H6 variants / legacy: cfg flag False or cfg None -> tprc_enabled False
covs, covs_raw, means, QMC transport clouds, LEBT C_slow/U/P_A/P_D/W_cyc,
APG operator/support confidence, L_new2old/L_old2new/cycles/SCC/loss_ac: untouched
```

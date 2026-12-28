# FG-CBW audit dataset for Brain (C082 GBLS, C088 AQW, C087 AR-APG, C076 diagnostics)

Branch: `evidence/FG-CBW-audit` (based on `evidence/C087-10ep-full`, so it also carries C076 10ep/30ep/200ep_full_diag and C087 10ep_full).

## 1. Candidate code branches (complete code)

- C082 GBLS: https://github.com/HUX3273/glial-bicyc/tree/ar/C082-10ep (commit `f51e37762ae0`)
- C088 AQW: https://github.com/HUX3273/glial-bicyc/tree/ar/C088-10ep (commit `a4b587fe0cd0`)
- C087 AR-APG: https://github.com/HUX3273/glial-bicyc/tree/ar/C087-10ep (commit `17520ad75308`)

## 2. Per-candidate export directories (code archive + diff + matrices + telemetry)

### C082 (GBLS)
- `candidates/C082/full/README.md`
- `candidates/C082/full/code/C082_code_and_docs.tar.gz` (full code tree)
- `candidates/C082/full/code/C082_scientific_only.patch` (exact diff vs base `22650455` restricted to `src/approach`, `tests`, `research/h6_autoresearch`)
- `candidates/C082/full/code/C082_vs_base_22650455.patch` (exact full diff)
- Matrices: `candidates/C082/full/matrices/{10ep,30ep}/{result.json,report.md,taskwise_decomposition.json,taskwise_report.md}`
- 10ep→30ep task-level comparison: `candidates/C082/full/matrices/C082_10ep_to_30ep_comparison.md`
- Telemetry: `candidates/C082/full/telemetry/{10ep,30ep}/{P0,P3}/seed0/` (diag JSONL + env/run_record/summary/identity_audit/telemetry.json etc.)
- Inventory: `candidates/C082/full/telemetry_inventory.json`

### C088 (AQW)
- `candidates/C088/full/README.md`
- `candidates/C088/full/code/C088_code_and_docs.tar.gz`
- `candidates/C088/full/code/C088_scientific_only.patch` (vs base `c69709ac`)
- `candidates/C088/full/code/C088_vs_base_c69709ac.patch`
- Matrices: `candidates/C088/full/matrices/10ep/{result.json,report.md,taskwise_decomposition.json,taskwise_report.md}`
- Telemetry: `candidates/C088/full/telemetry/10ep/{P0,P3}/seed0/`
- Inventory: `candidates/C088/full/telemetry_inventory.json`

### C087 (AR-APG) and C076 (reference)
- `candidates/C087/10ep_full/` (code archive, patch, taskwise report/decomposition, telemetry, inventory)
- `candidates/C076/{10ep,30ep,200ep_full_diag}/`

## 3. Code-level answers to Brain's two open questions

### 3.1 C082 GBLS — exactly which LEBT statistics are gauge-normalised
Source: `src/approach/h6_c082_gbls.py` + diff in `C082_scientific_only.patch`.

`gauge_normalize_covs(covs)` computes `g_c = mean_diag(Sigma_c) = tr(Sigma_c)/S` per class and returns `Sigma~_c = Sigma_c / g_c` (shape/correlation preserved, `tr(Sigma~_c)=S`); `gauge_balanced_mean_cov = mean_c Sigma~_c`.

Two and only two active sites are modified:
1. **Slow-Ca mean covariance** in `src/approach/lebt_controller.py` `LEBTController.build()`:
   `Sig = appr.covs_raw[:n_old].mean(0)` -> `Sig = h6_c082_gbls.gauge_balanced_mean_cov(appr.covs_raw[:n_old])` when flag on (counter `_gbls_sig_applied`). This feeds `Sig -> Sig_n -> C_slow -> v_old/v_new -> ca/ov -> M_A/M_D/P_A/P_D/W_cyc`.
2. **APG support-confidence within-class term** in `src/approach/h6_invariant_ops.py` `apg_support_confidence(..., gauge_normalize=True)` called from `bicyc_lebt_apg._install_apg_support_prior`:
   `within_all = einsum("sa,cst,ta->ca", q, gauge_normalize_covs(cov_sym), q); within = within_all.mean(0)`. Between term `b_j = mean_c(q_j^T(mu_c-mu_bar))^2` is untouched.

Explicitly NOT changed: stored `means/covs/covs_raw`, readout precision (`norm_cov`), `amap_separability_loss` scalar trace mean (mathematically invariant to per-class gauge), whitened-Fisher helper (not on active H6-AR build path), masks' definitions, losses, optimizer.
Flag: `H6InvariantConfig.use_gauge_balanced_lebt_stats` (H6-AR only), kill switch `GLIA_H6_GBLS=0`.
Telemetry event `h6_c082_gbls` per task in `apg_s0.jsonl` (`gbls_active`, `gbls_classes`, `gbls_gauge_cv`, `gbls_sw_delta_rel`, `gbls_conf_site_calls`, `gbls_slow_ca_site_calls`, `gbls_sites_total`).
Observed 10ep->30ep gauge statistics: P0 `gbls_gauge_cv` 0.093→0.149, `gbls_sw_delta_rel` 0.766→0.907; P3 0.116→0.219, 0.785→0.970 (full per-task series in telemetry JSONL).

### 3.2 C088 AQW — where the preconditioner acts, how M is built, order vs APG
Source: `src/approach/h6_c088_aqw.py` + `src/approach/bicyc_lebt_apg.py` (`_current_operator`), `src/approach/bicyc_apg.py` (`_route_features`, tracker/probe wiring).

- **Statistic**: online `OnlineWithinClassTracker(S, every=10)` consumes only the current task's training `(features, targets)` (window of 10 optimizer steps; `S_W = sum_c sum_i (z_i-mu_c)(z_i-mu_c)^T`).
- **Matrix**: `A = S_W + 0.1*tr(S_W)/S * I`; `M = A^{-1/2}`; `M~ = S*M/tr(M)` (trace-normalised, mean gain 1). Properties: exact feature-scale invariance; isotropic `S_W ∝ I` -> `M~=I` bit-identical parent.
- **Composition**: in `bicyc_lebt_apg.Appr._current_operator`, parent operator `P` is replaced by `C = M~ P` (`h6_c088_aqw.compose_operator(P, M)`), only when the APG routing gate is open and tracker has `M`.
- **Gradient order**: `_route_features` builds `features_cls = route_gradient(features, P_eff)` where `P_eff = C = M~ P`; gradient transform is `g_out = M~ P g_in` (CE+AC channel only). KD path is `features.view_as(features)` identity, unchanged. So AQW acts BEFORE the parent APG route (in the composed matrix `M~ P`), and never touches the KD channel, stored state, LEBT transport, or readout.
- **Telemetry event** `h6_c088_aqw` per task in `apg_s0.jsonl` (`aqw_active`, `aqw_installs`, `aqw_aniso`, `aqw_gain_min/max`, `aqw_mean_abs_log_gain`, `aqw_cos_before/after`, `aqw_norm_ratio_before/after`, `aqw_trace_before/after`, `aqw_fro_ratio`).
- Observed active tasks: P0 t6–t9 (`aniso` 7.9–10.3, gain [0.16,1.52], cos 0.998→0.94–0.95, norm ratio 0.96→1.12–1.15); P3 t6–t19 (`aniso` 15–18, gain [0.10,1.36], cos 0.996–0.999→0.94–0.97, norm ratio 0.94–0.96→1.01–1.09).

## 4. Task-level summaries

- C082 10ep: P0 +1.78/+0.74/+1.68 cov 8/10; P3 +1.51/+0.90/+0.44 cov 16/20 (STAGE_PASSED).
- C082 30ep: P0 +1.15/+1.18/-0.33 cov 7/10; P3 +2.29/+1.20/+0.44 cov 14/20 (ALGORITHM_GATE_FAILED). See `C082_10ep_to_30ep_comparison.md` for per-task 10ep→30ep terminal/immediate changes.
- C088 10ep: P0 +1.66/+0.70/+1.67 cov 8/10; P3 +1.54/+0.91/+0.63 cov 15/20 (misses 16/20 by one task).
- C087 10ep: P0 +1.79/+0.73/+1.65 cov 7/10; P3 +1.71/+0.95/+0.53 cov 13/20.

Definitions: `I` = diagonal acquisition gap, `D` = terminal gap = `I + R`, `R = P_C - P_B` = relative post-training advantage (not recovery, not official F_last). All telemetry is the exact server `diag/*.jsonl` plus run metadata; SHA-256 in each `telemetry_inventory.json`.

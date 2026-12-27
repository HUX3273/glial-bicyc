# C082 — GBLS: Gauge-Balanced LEBT Sufficient Statistics (implementation card)

- **cid**: C082
- **variant_key**: B (`variant_worktrees[1]`)
- **base**: `226504551a66a13a5be7e7f1709863e6ad8cad02` (C074 TTFC + harness sync; parent lineage C015 -> C074)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

Every LEBT-active boundary re-estimates each old-class covariance from the mapped QMC
cloud (`Sigma_c' = Cov(A_g(X_c))`), so the covariance trace follows the local Jacobian of
`A_g` (~1.09-1.10x per hop, C069 archive).  A class born at task `s` reaches task `t`
with a per-class covariance gauge ~ `1.1^(t-s)` (about 4x at t=15 on P3).

The readout is gauge-free (`norm_cov` divides each class by its own diagonal), but the
**active** cross-class covariance averages of the LEBT/APG state are not:

1. `lebt_controller.build`: `Sig = appr.covs_raw[:n_old].mean(0)` -> trace-normalised
   `Sig_n` -> `C_slow` (EMA tau=0.5) -> `v_old/v_new` -> consolidation/overlap ->
   `M_A`, `M_D`, `P_A`, `P_D`, `W_cyc`.
2. `apg_support_confidence`: `w_j = mean_c q_j^T Sigma_c q_j` (within-class term of the
   per-direction support confidence -> `c_j`, `pold_w`, free-gain channel).

A class whose gauge grew ~4x contributes ~4x the weight of a newborn class to these
averages; as boundaries accumulate the routing geometry is dominated by the oldest
classes' inflated covariance structure.

Source fact (verified on the base tree): H6-AR's active `build()` calls
`build_full_discriminative_basis(centres, covs=...)` with `grad_z=None`, which uses the
class-centre scatter `zc^T zc / B` and does NOT call `whitened_centers_fisher_basis`.
GBLS therefore touches only the two active covariance averages above.

## Mathematical mechanism

```
Sigma~_c   = Sigma_c / (tr(Sigma_c)/S)                    per-class gauge removed (trace = S)
Sig^GBLS   = mean_c Sigma~_c    (slow-Ca Sig; lebt_controller.build)
w_j^GBLS   = mean_c q_j^T Sigma~_c q_j   (apg_support_confidence within term)
```

- exact for arbitrary per-class gauges: `GBLS(a_c Sigma_c) == GBLS(Sigma_c)` for any `a_c > 0`;
- no-op when all class gauges are equal (up to one common scalar);
- `amap_separability_loss` `sw = mean_c tr(Sigma_c)` is a scalar mean -> per-class gauge
  normalisation is a mathematical no-op there and is deliberately left untouched;
- no new parameter, no task index, no class count, no protocol literal, no data.

## Code changes

- `src/approach/h6_c082_gbls.py` (new): `flag_enabled` (`GLIA_H6_GBLS=0` kill switch),
  `gauge_normalize_covs`, `gauge_balanced_mean_cov`, `gauge_cv`, `sw_relative_change`,
  `subspace_overlap`.
- `src/approach/h6_invariant_ops.py`: appended-last
  `use_gauge_balanced_lebt_stats: bool = False`; `apg_support_confidence(...,
  gauge_normalize=False)` normalises `cov_sym` per class before the within average.
- `src/approach/glia61/config.py`: enabled on the `H6-AR` entry only.
- `src/approach/lebt_controller.py`: import `h6_c082_gbls`; in `build()`, `Sig` uses
  `gauge_balanced_mean_cov(covs_raw[:n_old])` when the flag is on (counter
  `_gbls_sig_applied`), else the parent `.mean(0)`.
- `src/approach/bicyc_lebt_apg.py`: import `h6_c082_gbls`;
  `_install_apg_support_prior` passes `gauge_normalize=_gbls_on` and counts
  `_g082_conf_calls`; `post_train_process` emits one `h6_c082_gbls` record per stage
  (`gbls_active`, `gbls_classes`, `gbls_gauge_cv`, `gbls_sw_delta_rel`,
  `gbls_conf_site_calls`, `gbls_slow_ca_site_calls`, `gbls_sites_total`).
- `tests/test_h6_c082_gbls.py` (new): Verification Contract V1-V8 (9 tests).

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Boundary transport inflates each stored class covariance trace by the local Jacobian of A_g (~1.1x per hop), so older classes carry larger covariance gauges; the active cross-class covariance averages of the LEBT/APG state (slow-Ca mean covariance Sig driving C_slow/masks, and the within-class term w_j of the APG support confidence) are therefore dominated by the oldest classes. Normalising each class covariance to unit mean diagonal inside those two averages removes the age bias exactly with no new parameter.", "falsifier": "gbls_gauge_cv ~ 0 or gbls_sw_delta_rel ~ 0 on every boundary or gbls_sites_total not increasing (inert); or verified active telemetry (gauge_cv > 0, sw_delta_rel > 0, sites_total > 0) yet any of the six P0/P3 10ep/30ep signed deltas <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3); or systematic retention/thin-cell regression vs the C074/C076 base.", "activation_counts": ["lebt", "apg", "gbls_sites_total"], "effect_counters": ["gbls_gauge_cv", "gbls_sw_delta_rel", "gbls_conf_site_calls", "gbls_slow_ca_site_calls"]} -->

## Falsifier summary

Inert (`gbls_gauge_cv ~ 0` or `gbls_sw_delta_rel ~ 0` or stagnant site counters); active
but non-binding (active telemetry yet any six signed deltas <= 0 or coverage below
8/10 / 16/20); wrong direction (balanced statistics degrade retention/thin cells vs the
C074/C076 base); harmful (coverage drop).  Formal 10ep/30ep/200ep Gate verdicts are
Controller-owned.

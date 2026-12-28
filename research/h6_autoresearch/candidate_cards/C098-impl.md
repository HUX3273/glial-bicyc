# C098 — GSG: gauge-consistent APG separability gate (implementation card)

- **cid**: C098
- **variant_key**: B (`variant_worktrees[1]`)
- **base**: `66990c50ac4bf5587551da3dc63d6db2dc59eadd` (C074 `3e2b5361` + harness sync)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)
- **failed reference / sibling**: C095 (`e8212189`, MRAA-CC) / C096 (`33bb31f1`, fixed-unit control), both
  10ep seed0 `ALGORITHM_GATE_FAILED` on `coverage P3 seed0 15/20 < 16/20` only.

## Core hypothesis

H6-AR scales its native APG old-class protection by the observed loss of stored old-class separability
under the boundary transport: `exposure_gain = 1/(1+sep_loss)`, `apg_old_proj_eff = 0.5 * exposure_gain`,
used in `_current_operator` (`P = 0.975 I + 0.025 P_APG − 0.375 exposure_gain Q diag(w) Q^T`). The gate's
ratio is specified in **mixed feature-scale gauges**: `amap_separability_loss` divides the *post-transport*
between-class scatter `sbn` by `sbn + sw` where `sw` is the *pre-transport* within-class scatter. The
transport dilates the stored Gaussians ~1.09–1.15× per LEBT hop, which inflates `r_after = sbn/(sbn+sw)`
by the gauge factor and clips `sep_loss` to 0, so the gate is silently disabled at late tasks — observed
`exposure_gain = 1.0` while the P3 stored SNR falls from 0.666 (t5) to 0.422 (t19).

## Mathematical mechanism

```
sb  = mean_c ||mu_c  - mean(mu)  ||^2      (old frame)
sbn = mean_c ||mu'_c - mean(mu') ||^2      (transported frame)
sw  = mean_c tr(Sigma_c)                   (old frame)
sw' = mean_c tr(Sigma'_c)                  (transported frame, self.covs[:old_n])
r_before = sb / (sb + sw);   r_after = sbn / (sbn + sw')
sep_loss = clip(1 - r_after / r_before, 0, 1);   exposure_gain = 1/(1 + sep_loss)
```

- **Exact dilation invariance**: under `mu' = alpha mu`, `Sigma' = alpha^2 Sigma`, `sbn` and `sw'` both
  scale by `alpha^2`, so `r_after` and `sep_loss` are invariant; with preserved shape `sep_loss = 0`.
- The parent mixed-gauge ratio inflates `r_after` by `alpha^2` and clips to 0 (gate off); with the
  measured drift the gauge-consistent `sep_loss` at t19 is of order `1 - 0.422/0.666 ≈ 0.37`, giving
  `exposure_gain ≈ 0.73`, `apg_old_proj_eff ≈ 0.365` (vs 0.5): ~25% of the old-class suppression is
  released at late tasks while the onset task t5 (`sep_loss ≈ 0`) is identical to the parent.
- Only the scalar `sep_loss` changes; readout, transport write, training losses and state are untouched.
- No data, label, task index, protocol literal or future information enters.

## Files

| file | change |
|---|---|
| `src/approach/h6_c098_gsg.py` (new) | `flag_enabled`, `separability_terms`, `amap_separability_loss_gauge`, `amap_separability_loss_legacy`, `exposure_gain_from_sep` |
| `src/approach/h6_invariant_ops.py` | `H6InvariantConfig.use_gauge_consistent_separability: bool = False` (appended last) |
| `src/approach/glia61/config.py` | `use_gauge_consistent_separability=True` on the `H6-AR` entry only |
| `src/approach/bicyc_lebt_apg.py` | `adapt_distributions`: legacy call kept for the diagnostic field; gauge-consistent `sep_loss` used for the applied gain when the flag is on; `h6_c098_gsg` telemetry |
| `tests/test_h6_c098_gsg.py` (new) | 7 contract tests V1–V7 |

Telemetry (`h6_c098_gsg`, max-aggregated into diag_counts): `c098_gsg_active`, `c098_gsg_calls`,
`c098_sep_legacy`, `c098_sep_gauge`, `c098_gain_legacy`, `c098_gain_gauge`, `c098_gauge_excess`,
`c098_sb`, `c098_sw`, `c098_sbn`, `c098_swn`, `c098_swn_over_sw`, `c098_sbn_over_sb`.

## Verification (CPU only)

- Local: AST/import OK; `test_h6_c098_gsg` 7/7 OK; related regression subset 53/53 OK.
- Server CPU: fresh exact-named directory, base `git archive` + payload SHA256 verified, new tests and
  related regression modules on CPU, directory removed afterwards (details in the bundle `research_notes`).
- Forbidden-pattern scan of all added lines: 0 hits. `FROZEN_H6_EFF` hash unchanged (`2d93f81d…b287`).

## Falsifiers

1. Inert: `c098_gauge_excess <= 0.0001` on both protocols.
2. Active but non-binding: `c098_sep_gauge > 0.05`, `c098_gain_gauge < 0.95` on late tasks yet any of six
   signed deltas ≤ 0 or coverage < 8/10 (P0) / < 16/20 (P3).
3. Wrong direction: acquisition cells (P0 t9, P3 t14/t19) do not improve or retention (`F_last`, P3
   t8/t13) degrades.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The APG exposure gate compares post-transport between-class scatter sbn with pre-transport within-class scatter sw, so the ~1.09-1.15x/hop transport dilation inflates the post-transport ratio and clips sep_loss to 0, silently disabling the gate at late tasks (exposure_gain = 1.0 while P3 stored SNR falls 0.666 -> 0.422). Using the transported within-class scatter sw' in the post-transport denominator makes sep_loss dilation-invariant and restores the gate.", "falsifier": "c098_gauge_excess <= 0.0001 on both protocols (inert), or active telemetry (sep_gauge > 0.05, gain_gauge < 0.95) with any of the six 10ep seed0 signed deltas <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3), or acquisition cells unchanged / retention collapsing.", "activation_counts": ["lebt", "apg"], "effect_counters": {"c098_gsg_calls": 1, "c098_gauge_excess": 0.0001, "c098_swn_over_sw": 1.0}} -->

# R352 — Readout Metric Coherence after LEBT activation

**No training beyond the two seed-0 10ep R352-NORM jobs. No 30ep/200ep.** Source commit `9c6bfe50` (manifest `16aebf95...`, identical executable tree to R351). 96/96 tests pass (5 new R352 branch-selection tests).

## Key finding

**Canonical metrics are identical between R352-NORM and R352-RAW** (same `acc_tag` SHA256 `02338bc1...` P0 and `083b8624...` P3). Reason: `fsccl74/run_h6_reset.py::patch_eval_official()` replaces `Appr.eval` so that for `lebt_active` tasks it **always** calls the official superclass evaluator (`super().eval`, normalized Mahalanobis) — regardless of `lebt_scope`. Therefore the canonical readout in R351 QMC-GC controls was already the official normalized readout, and `--lebt-scope train` only changes the `pgq_eval` telemetry readout (`telemetry_scores` honours `lebt_scope`), not the canonical evaluation.

**Verdict: `READOUT_MISMATCH_NOT_SUPPORTED`.** The normalized readout reduces the *telemetry* old→new takeover fraction (P3 terminal 0.089→0.050) but does **not** improve old-query accuracy (slightly lower: P3 terminal 0.083→0.082; old-only 0.091→0.087) and cannot change the canonical P3 metrics because those already used the normalized readout. Per §5.2, close the readout hypothesis.

## Stage 0 (passed)

- Source commit `9c6bfe50`, clean tree; executable manifest `16aebf95...` matches archived R351 raw control.
- 5 branch tests pass: `scope=train` → `OfficialAppr.eval`; `distill_bidirectional` with `scope=train` → `_distill_routed`; `adapt_distributions` does not branch on `lebt_scope`; `scope=full` → raw-gate.
- 8 readout parity tests + full suite 96/96 pass.
- `normalize=True`, `GLIA_VAR=lebt`, `GLIA_H6_VARIANT=QMC-GC`, margin off, `lebt_scope=train` verified in run env/config.

## Canonical 10ep (seed 0)

| proto | metric | NORM | RAW | B0 | NORM−RAW | NORM−B0 |
|---|---|---:|---:|---:|---:|---:|
| P0 | A_last | 19.180 | 19.180 | 17.530 | +0.000 | +1.650 |
| P0 | A_inc | 30.583 | 30.583 | 30.094 | +0.000 | +0.490 |
| P0 | F_last | 8.930 | 8.930 | 10.240 | +0.000 | -1.310 |
| P3 | A_last | 8.350 | 8.350 | 7.420 | +0.000 | +0.930 |
| P3 | A_inc | 21.638 | 21.638 | 20.947 | +0.000 | +0.690 |
| P3 | F_last | 13.570 | 13.570 | 12.780 | +0.000 | +0.790 |

R352-NORM `acc_tag` SHA256 = R352-RAW `acc_tag` SHA256 exactly (both protocols).

## Dual-readout counterfactual (frozen R346 capsules, same state)

| proto | readout | old-query all-seen acc | old-query old-only acc | old→new takeover |
|---|---|---:|---:|---:|
| P0 | raw | 0.3449 | 0.3649 | 0.0981 |
| P0 | norm | 0.2761 | 0.2880 | 0.0826 |
| P3 | raw | 0.1872 | 0.2002 | 0.1002 |
| P3 | norm | 0.1639 | 0.1726 | 0.0746 |

## Telemetry comparison (paired states, corrected confusion semantics)

### P0
| role | terminal old_all | terminal old_only | terminal old→new | mean old_all (post-onset) | mean old→new |
|---|---:|---:|---:|---:|---:|
| RAW | 0.2067 | 0.2158 | 0.0654 | 0.2464 | 0.1183 |
| NORM | 0.1967 | 0.2032 | 0.0457 | 0.2387 | 0.1000 |
### P3
| role | terminal old_all | terminal old_only | terminal old→new | mean old_all (post-onset) | mean old→new |
|---|---:|---:|---:|---:|---:|
| RAW | 0.0832 | 0.0912 | 0.0888 | 0.1369 | 0.1082 |
| NORM | 0.0817 | 0.0865 | 0.0501 | 0.1356 | 0.0696 |

**Correction to R351 handoff:** the JSON field names `old_vs_new_confusion` are swapped relative to their actual meaning (`conf[ti,pi]` with `ti=1` old, `pi=1` old; the dict assigns `true_old_pred_old` to `conf[0,0]`=true-new-pred-new etc.). The R351 handoff's `old→new takeover` (0.776 etc.) was actually `new→old`. True P3 terminal old→new takeover is ~0.089 (RAW) / 0.050 (NORM); the ~0.78 figure was new-query-predicted-as-old. The substantive conclusion (old-class separability collapses: old-only acc ~0.09 at terminal) is unchanged and is the real failure mode.

## Condition-number decomposition (capsules, median over classes)

| proto | task | n_old | cond(Σ_c) | cond(S_c) | cond(R_c) | cond(Λ_c) |
|---|---:|---:|---:|---:|---:|---:|
| P0 | 2 | 30 | 677.6 | 5.2 | 6.0 | 6.0 |
| P0 | 5 | 60 | 1938.4 | 5.6 | 6.5 | 6.5 |
| P3 | 2 | 15 | 5106.7 | 8.9 | 11.7 | 11.7 |
| P3 | 5 | 30 | 25902.2 | 9.2 | 12.3 | 12.3 |
| P3 | 10 | 55 | 60712.6 | 9.3 | 12.6 | 12.6 |
| P3 | 15 | 80 | 74170.8 | 9.0 | 12.2 | 12.2 |
| P3 | 19 | 100 | 94778.3 | 9.4 | 12.6 | 12.6 |

Stored Σ_c is severely ill-conditioned (P3 up to ~95k), but `shrink_cov(3)` brings cond to ~9.4 and `norm_cov` to ~12.6. The deployed precision Λ_c is well-conditioned (cond ~12.6). So the earlier `old_covs` condition number was pre-processing and does not imply a numerically ill-conditioned deployed precision.

## Handoff

Close the readout-mismatch hypothesis (per §5.2). Do not tune λ/readout; the canonical readout was already normalized and the telemetry difference is a score-rescaling without old-query accuracy or canonical benefit. Return to Brain with these CSVs. No 30ep/200ep authorized.

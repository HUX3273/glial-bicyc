<!-- H6_MECHANISM_EVIDENCE {"hypothesis":"C014's absolute historical-support confidence c_j is direction-selective but systematically small (observed boundary means 0.15-0.43 on P0/P3), so using it raw as the P_old multiplier collapses total old-class protection and prevents the P3 coverage gain. Max-normalizing only the P_old weights w_j = c_j / max_l c_l preserves the relative ordering and restores full protection on the best-supported old direction while keeping C014's raw-confidence APG free-gain contraction unchanged.","activation_counts":["apg","pgq","lebt"],"effect_counters":{"apg":1},"falsifier":"If any t>0 boundary lacks h6_apg_support_refresh with support_installed=1, or pold_weight_max != 1 when support_conf_max < 1, or pold_weight_mean is not strictly greater than support_conf_mean, or pold_weight_std == 0 (empty or non-selective calibration), or task-end support_events stop increasing, the C015 mechanism did not execute as declared. If C015 10ep seed0 fails any of the six signed deltas or coverage thresholds (P0 >=8/10, P3 >=16/20), or 30ep seed0 fails any gate, or 200ep two-seed mean has any signed delta <=0 or either seed has coverage <80% on P0/P3, the hypothesis is falsified. Boundary calibration counters and task-end support_events in apg_s0.jsonl are the mechanism-specific evidence; generic apg/lebt/pgq counts alone are insufficient."} -->

# C015 — Relative-confidence calibration of APG's old-class projector after C014

- **Parent:** `5fac8b01e595` (C009: separability-gated APG old-class exposure; base of `ar/C015-10ep`)
- **Relation to C014:** retains C014's dispatch-validated support confidence, fail-closed boundary installation, and raw-confidence APG free-gain contraction; changes only the weighting of the old-class projector `P_old` from absolute support confidence `c_j` to its max-normalized relative confidence `w_j = c_j / max_l c_l`.
- **Direction:** A / open_direction, inheriting the boundary-local APG transport mechanism and the Research Brain historical synthesis.

## Observed C014 10ep failure and diagnostic evidence

C014 was a valid, active test of C013's hypothesis: `support_installed=1` at every post-task-0 boundary on both protocols, `support_conf_mean` was 0.329 down to 0.180 on P0 and 0.432 down to 0.165 on P3, `support_conf_std` was 0.10-0.29, and `support_events` accumulated to 153 on P0 and 152 on P3. The free-gain contraction was also non-zero (`free_gain_removed_total` 7.77 on P0 and 18.63 on P3; trace fractions roughly 0.3%-1.5%). Thus the mechanism executed; the null was not caused by inert dispatch.

C014's official v3_strict 10ep seed0 result still failed, but only on P3 coverage:

- P0: `d_A_last=+1.420`, `d_A_inc=+0.459`, `d_F_last=+1.760`; coverage **8/10** (passes, recovered one task over C009/C013's 7/10).
- P3: `d_A_last=+1.680`, `d_A_inc=+0.896`, `d_F_last=+0.490`; coverage **15/20** (still one task short of 16/20).
- Relative to C009/C013, C014 lifted P0 coverage 7/10 -> 8/10 and P3 `d_A_inc` +0.885 -> +0.896, but P3 `d_A_last` fell +1.850 -> +1.680 and P3 task 10 flipped from +0.60 to -0.60; P0 task 7 flipped -0.30 -> +0.10 while task 8 fell +0.50 -> 0.00. This is consistent with the raw absolute confidence weakening `P_old` too strongly on the longer P3 chain: its mean is only ~0.16 of C009's uniform protection after early tasks.

The raw `c_j = b_j/(b_j+w_j)` is an absolute Fisher ratio and is systematically below 1 because within-class spread dominates between-class mean scatter in the 64-D stored Gaussian state. Using it directly as the multiplier in `P_old = I - (proj * g_C009) Q diag(c) Q^T` collapses the total old-direction protection budget by roughly a factor of five, even though the ordering of `c_j` across directions is informative. C014's own design had flagged that if it failed coverage, the next candidate should adjust only the `P_old` weighting or the refresh contraction; here the retention loss points to `P_old` weighting.

## Scientific hypothesis

The per-direction ordering of C014's historical-support confidence is useful, but its absolute multiplicative scale is not calibrated for the old-class projection budget. Rescaling only the `P_old` weights by their maximum, `w_j = c_j / max_l c_l`, remains parameter-free and scale-free across protocols, restores full protection on the best-supported old direction, and releases relatively uncertain directions. This should recover at least one P3 terminal task and preserve all six positive signed deltas, while retaining C014's P0 coverage gain and keeping the APG free-gain contraction bit-identical to C014.

## Mathematical derivation

At a task boundary, with old-class stored means `mu_c`, covariances `Sigma_c`, and orthonormal old-class basis columns `q_j` of `Q`, retained from C014:

`b_j = (1/C) sum_c (q_j^T (mu_c - mu_bar))^2`,
`w0_j = (1/C) sum_c q_j^T Sigma_c q_j`,
`c_j = b_j / (b_j + w0_j + eps) in [0,1]`.

C015 defines the calibrated `P_old` weights

`w_j = c_j / (max_l c_l + eps) in [0,1]`.

The APG free-gain contraction keeps C014's raw confidence unchanged:

`M_c = Q diag(c) Q^T`, `S_c = I - M_c`,
`F_support = S_c F S_c`, `P_refresh = P_base + free_gain * F_support`.

Only the old-class projector changes:

`P_old^C015 = I - (apg_old_proj * g_C009) * Q diag(w) Q^T`,
`P_eff = (1 - apg_old_mix) P_refresh + apg_old_mix P_old^C015`.

Because `0 <= w_j <= 1`, `Q diag(w) Q^T` is PSD with eigenvalues <= 1 and `P_old^C015` stays symmetric with eigenvalues in `[1 - apg_old_proj * g_C009, 1]`, non-negative for the frozen `apg_old_proj=0.5` and `g_C009 in [0.5,1]`. At all-zero confidence the calibrated weights are zero; C015 fails closed before a degenerate weight vector is installed. `max_l c_l` uses only the current boundary's stored old-class statistics, with no task index, protocol label, future state, replay, or held-out information.

## Mechanism design and activation

- `src/approach/h6_invariant_ops.py`: retain C014's `use_apg_support_refresh` and device-safe `apg_support_confidence`; add `apg_pold_protection_weights(confidence)` implementing `c/max(c)` with finite/zero guards.
- `src/approach/apg_geometry.py`: retain C014's optional support prior and raw-confidence `S F S` refresh contraction unchanged.
- `src/approach/bicyc_lebt_apg.py`: at each boundary compute raw `c` as before, install raw `c` into APG for the free-gain contraction, derive calibrated `w`, store it on `_h6_apg_pold_weights`, and use it only in `_current_operator` for `P_old`. Boundary/task-end telemetry adds `pold_weight_mean/std/min/max/nonzero/argmax` and keeps C014's raw-confidence and `support_events` fields. Fail closed if raw confidence is all-zero/non-finite or calibrated weights are malformed/zero.
- `src/approach/glia61/config.py`: retain `use_apg_support_refresh=True` on `H6-AR` only; C009's separability gate, QMC-GC, C003 basis, APG schedule, and all frozen hyperparameters stay intact.
- `tests/test_h6_c015_support_pold_calibration.py`: CPU regressions for max-calibrated ordering, C014 confidence geometry/device co-location, bounded raw-confidence refresh, malformed prior rejection, `_current_operator` use of calibrated rather than raw weights, and H6-AR-only enablement.

## Predicted effects

- **P0:** keep terminal coverage at >=8/10; all three signed deltas stay strictly positive. Restoring some protection should support `A_last`/`F_last`; `A_inc` may move slightly toward C014's parent but should remain positive given C014's +0.459 buffer.
- **P3:** lift terminal coverage from 15/20 to at least 16/20 by recovering one borderline task (especially the erased task 10 retention margin) while keeping `d_A_last`, `d_A_inc`, and the thin but positive `d_F_last=+0.490` strictly positive.
- **Long horizon:** only a 10ep claim is made here. Because `w_j` is a bounded relative allocation derived from current stored statistics, it should avoid C008's chain-length-growing exposure collapse; future 30ep/200ep runs must verify per-seed coverage >=80% and two-seed positive mean deltas.

## Falsification conditions

1. Dispatch/calibration: any `t>0` boundary lacks `h6_apg_support_refresh` with `support_installed=1`; or `pold_weight_max != 1` whenever `support_conf_max < 1`; or `pold_weight_mean <= support_conf_mean`; or `pold_weight_std == 0`; or after APG onset `support_events` stops increasing; or generic `diag_counts` loses `pgq`/`pgq_eval`/`lebt`/`apg`. Missing calibration counters or a raw-confidence-equivalent run is an invalid test, not a falsification.
2. 10ep seed0 v3_strict fails: any of the six P0/P3 signed deltas <= 0, P0 coverage <8/10, or P3 coverage <16/20.
3. 30ep seed0 fails any of the six signed deltas or either coverage threshold.
4. 200ep two-seed mean has any of six signed deltas <=0, or either seed has terminal coverage <80% on P0 or P3.

## Verification plan

Controller runs standard v3_strict 10ep seed0 (P0/P3), then 30ep seed0 confirmation, then 200ep seeds 0+1 final acceptance. Before reading accuracy, inspect `apg_s0.jsonl` boundary records at every `t>0`: require `support_installed=1`, finite non-constant `support_conf_*`, `pold_weight_max=1`, `pold_weight_mean > support_conf_mean` and `<1`, `pold_weight_std>0`, and task-end `support_events` increasing. Confirm `free_gain_removed_total` remains non-zero as in C014, proving the raw-confidence free-gain channel was retained; the calibrated P_old channel is evidenced by `pold_weight_*` and the changed `_current_operator`. Run CPU unit tests in the remote training environment, including the CUDA regression branch if available.

## Knowledge contribution

C014 supplied clean causal evidence that the per-direction support-confidence mechanism is active and can recover a P0 task (7/10 -> 8/10), but that its absolute Fisher scale collapses P_old's protection budget and misses P3 by one task. C015 tests the separable fix: keep raw confidence for the small free-gain contraction and allocate the old-class protection budget by relative confidence normalized to the best-supported direction. This distinguishes confidence ordering from confidence amplitude and avoids reopening the already-closed global scalar/mask families.

## Research notes

Built on C009 parent `5fac8b01e595`; C014's working dispatch code is retained because C014 failed the gate, not because it was inert. The only new algorithmic change relative to C014 is max-normalization of the `P_old` weights and its fail-closed telemetry; no scalar search, protocol branch, or task-index rule is introduced. Expected mechanism-specific difference: `pold_weight_mean` should be roughly 0.3-0.5 (the C014 observed `mean(c)/max(c)` range), about 2-3x the raw `support_conf_mean` of 0.15-0.19, while `pold_weight_max=1`.
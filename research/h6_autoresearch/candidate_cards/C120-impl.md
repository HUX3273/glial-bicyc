# C120 VPL — candidate implementation card (variant B)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The boundary adapter refit is optimization-limited at the fixed SGD step budget (C116 +1 epoch lifts all six 10ep deltas). The output layer is linear in the hidden features, so replacing the SGD-endpoint last layer by the exact ridge least-squares (variable-projection) solution given the SGD-trained hidden features attains the exact linear-block optimum in zero extra steps (applied only if pair-MSE does not increase).", "falsifier": "vpl_active==0 or vpl_applied==0 on every cell/boundary; or active telemetry with vpl_rel_improve~0 and metrics identical to C074; or any 10ep signed delta <= 0 / coverage P0 < 8/10 / P3 < 16/20 with active telemetry; or refit MSE drops while d_F_last / P3 t8,t13 deteriorate.", "activation_counts": ["lebt", "apg"], "effect_counters": {"vpl_active": 1.0, "vpl_applied": 1.0, "vpl_samples": 1.0}} -->

## Hypothesis

The H6-AR boundary transport refit fits the 64 -> 2048 -> 64 GELU adapter
on current-task pairs for `nepochs // 2` epochs of clipped SGD (45 steps at
P3 / 95 at P0 at 10ep; LR milestones never fire at 10/30ep).  C116 showed
that one extra refit epoch improves all six 10ep signed deltas while its
plateau rule never fired: the refit is optimization-limited.  Because the
adapter's output layer is linear in its hidden features, the pair-MSE is a
convex quadratic in that layer; VPL replaces the SGD-endpoint last `Linear`
layer by the exact ridge least-squares (variable-projection) solution in
float64 from one deterministic streamed pass of normal equations over the
boundary pairs, with a scale-free ridge (`lam = 1e-3 * tr(HH)/(H+1)`) and a
monotone guard (apply only if pair-MSE does not increase).  Trunk, pairs,
losses, epochs, optimizer, masks, state write and readout are unchanged.

## Code changes

- `src/approach/h6_c120_vpl.py` (new): `flag_enabled`, `last_linear`,
  `accumulate_normal_equations`, `solve_ridge_last_layer`,
  `mse_from_normal_equations`, `mse_before`, `apply_last_layer`,
  `varpro_close_last_layer`, `telemetry_record`.
- `src/approach/h6_invariant_ops.py`: appended-last
  `use_refit_last_layer_varpro: bool = False`.
- `src/approach/glia61/config.py`: enabled on `H6-AR` only.
- `src/approach/bicyc_lebt.py`: call before `adapter.eval()` in both
  `_adapt_unrouted_quadrature` and `_adapt_routed` under the flag; emit one
  `h6_c120_vpl` record per boundary.
- `tests/test_h6_c120_vpl.py` (new): 7 CPU contract tests V1-V8.

## Telemetry

`h6_c120_vpl` per boundary: `vpl_active`, `vpl_applied`, `vpl_fallback`,
`vpl_reason`, `vpl_samples`, `vpl_dim`, `vpl_hidden`, `vpl_ridge`,
`vpl_mse_before`, `vpl_mse_after`, `vpl_rel_improve`, `vpl_delta_w_norm`,
`vpl_w_norm_before`, `vpl_w_norm_after`.

## Invariants

Flag off -> parent arithmetic bit-identical, no extra pass, no parameter
change.  On: only the last `Linear` layer can change; `MSE_after <=
MSE_before` on the same pairs; float64 solve; deterministic; fail-closed on
unsupported architecture / empty data / non-finite values / non-monotone step.

## Falsifier

Inert telemetry (`vpl_applied==0` everywhere or `vpl_rel_improve~0` with
identical metrics), any 10ep delta <= 0, coverage P0 < 8/10 or P3 < 16/20 with
active telemetry, or refit MSE dropping while old-class retention
(`d_F_last`, P3 t8/t13) deteriorates.

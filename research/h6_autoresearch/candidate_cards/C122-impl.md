# C122 AVP — candidate implementation card (variant B)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "C120's exact linear closure failed at 30ep because it forced the 2049 x 64 linear block to absorb the residual of an underfit nonlinear trunk on low-variance hidden directions (weight norm 3-4x), and that high-norm map extrapolates badly to the stored old-class support. Alternating variable projection on the routed refit objective (exact routed ridge solves interleaved with trunk-only SGD epochs, last layer frozen at the current solve) moves the fit into the smooth hidden features and keeps the linear map low-norm without any support constraint.", "falsifier": "avp_active==0 or avp_applied==0 on every cell; or avp_trunk_steps==0 everywhere; or avp_pair_mse_final not below the single-shot closure level and/or avp_w_norm_final >= 2 * avp_w_norm_before; or any 10ep signed delta <= 0 / coverage P0 < 8/10 / P3 < 16/20; or retention (d_F_last) below C074; or 30ep/200ep reversal.", "activation_counts": ["lebt", "apg"], "effect_counters": {"avp_active": 1.0, "avp_applied": 1.0, "avp_trunk_steps": 1.0}} -->

## Hypothesis

C120 (VPL) failed at 30ep as a formal gate failure (P0 3/10, `d_A_last
-0.82`, `d_F_last -4.39`; P3 15/20, `d_F_last -1.68`) with the closure active
at every boundary: pair MSE dropped 96-99% but the last-layer weight norm
grew 3-4x (6.5 -> 19.5/27.9), while the residual pair MSE after the exact
linear solve stayed non-zero (0.034/0.033) — the nonlinear trunk is underfit
at the fixed refit budget.  The closure asked the linear block to absorb that
residual on low-variance hidden directions; the resulting high-norm map
extrapolates badly to the stored old-class Gaussian support.

AVP changes the optimisation allocation across the two blocks: after the
parent SGD refit it alternates exact routed ridge least-squares solves of the
last `Linear` layer (routed targets `U* = x + (y - x) P_A^{-1}` plus the
quadratic routed support-anchor term) with `R = 2` epochs of clipped SGD on
the nonlinear trunk only, with the last layer frozen at the current solve.
The fit is absorbed by the smooth hidden features instead of a high-norm
linear layer.  The final adapter is kept only if the routed refit objective
does not exceed the SGD endpoint's (snapshot restore otherwise).

## Code changes

- `src/approach/h6_c122_avp.py` (new): `flag_enabled`, `rounds_of`,
  `last_linear`, `accumulate_objective_equations`, `combine_equations`,
  `solve_ridge`, `routed_objective`, `apply_last_layer`, `_trunk_epoch`,
  `alternating_varpro_close`, `telemetry_record`.
- `src/approach/h6_invariant_ops.py`: appended-last
  `use_alternating_varpro: bool = False`, `varpro_alt_rounds: int = 2`.
- `src/approach/glia61/config.py`: enabled on `H6-AR` only.
- `src/approach/bicyc_lebt.py`: call before `adapter.eval()` in both
  `_adapt_unrouted_quadrature` (P = None) and `_adapt_routed` (P = ctl.P_A)
  under the flag; AVP branch precedes the C120 VPL branch; emit one
  `h6_c122_avp` record per boundary.
- `tests/test_h6_c122_avp.py` (new): 7 CPU contract tests T1-T7.

## Telemetry

`h6_c122_avp` per boundary: `avp_active`, `avp_applied`, `avp_fallback`,
`avp_reason`, `avp_samples`, `avp_centres`, `avp_dim`, `avp_hidden`,
`avp_rounds`, `avp_trunk_epochs`, `avp_trunk_steps`, `avp_ridge`,
`avp_pair_mse_before`, `avp_pair_mse_final`, `avp_pair_rel_improve`,
`avp_anchor_mse_before`, `avp_anchor_mse_after`, `avp_w_norm_before`,
`avp_w_norm_final`, `avp_w_norm_max`, `avp_delta_w_norm`, `avp_mse_s0`,
`avp_mse_t0`, `avp_mse_s1`, `avp_mse_t1`, `avp_mse_s2`, `avp_w_norm_s0`,
`avp_w_norm_s1`, `avp_w_norm_s2`.

## Invariants

Flag off -> parent arithmetic bit-identical, no extra pass, no parameter
change.  On: only the adapter's parameters change; final routed refit
objective <= SGD endpoint's (snapshot restore otherwise); float64
accumulation/solve; deterministic trunk loader (private generator, fixed
seed) so the global RNG is untouched; fail-closed on unsupported architecture
/ empty data / non-finite values.

## Falsifier

Inert telemetry (`avp_applied==0` everywhere or `avp_trunk_steps==0`), trunk
steps not reducing the residual with `avp_w_norm_final >= 2 * w_norm_before`,
any 10ep delta <= 0 or coverage P0 < 8/10 / P3 < 16/20 with active telemetry,
retention below C074, or 30ep/200ep reversal.

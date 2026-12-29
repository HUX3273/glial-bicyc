# C121 STVP — candidate implementation card (variant A)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "C120's exact linear closure failed at 30ep because it solved the un-routed pair objective and displaced the deployed transport map without bound on the stored old-class support (weight norm 3-4x). Restricting the closure to the routed refit objective (routed targets U* = x + (y-x) P_A^{-1} plus the quadratic routed support-anchor term) and to a proximal spectral family whose displacement on deterministic probes of the stored old-class Gaussians is at most tau = 0.25 times the parent transport amplitude recovers the refit optimisation gain without the old-support distortion.", "falsifier": "stvp_active==0 or stvp_applied==0 on every cell; or stvp_probes==0 everywhere; or active telemetry with stvp_nu==0 on every boundary and metrics identical to C074/C120; or any 10ep signed delta <= 0 / coverage P0 < 8/10 / P3 < 16/20; or bounded support displacement but d_F_last below C074; or 30ep/200ep reversal.", "activation_counts": ["lebt", "apg"], "effect_counters": {"stvp_active": 1.0, "stvp_applied": 1.0, "stvp_probes": 1.0}} -->

## Hypothesis

C120 (VPL) failed at 30ep as a formal gate failure (P0 3/10, `d_A_last
-0.82`, `d_F_last -4.39`; P3 15/20, `d_F_last -1.68`) with the mechanism
active at every boundary: pair MSE dropped 96-99% and the last-layer weight
norm grew 3-4x (6.5 -> 19.5/27.9).  Two defects explain it: the closure solved
the un-routed pair objective instead of the routed refit objective
`A_g(x) = x + (adapter(x) - x) P_A` (and ignored the quadratic routed
support-anchor term), and it was unconstrained on the deployment support (the
stored old-class Gaussians) where the map is actually applied.

STVP keeps the variable-projection closure but (1) solves the routed refit
objective through routed targets `U* = x + (y - x) P_A^{-1}` (the routed pair
loss equals ordinary least squares with this target; `P^2` cancels from the
normal equations), and (2) restricts the solution to the proximal spectral
family `W(nu) = W0 + V diag((e + lam0)/(e + lam0 + nu)) V^T (W_LS - W0)` with
the smallest `nu >= 0` whose displacement of the deployed map on deterministic
quadrature probes of the stored old-class Gaussians is at most `tau = 0.25`
times the parent map's own transport amplitude on the same probes.  The
routed refit objective is never increased (monotone guard); trunk, pairs,
epochs, optimizer, masks, state write and readout are unchanged.

## Code changes

- `src/approach/h6_c121_stvp.py` (new): `flag_enabled`, `trust_rel`,
  `last_linear`, `accumulate_objective_equations`, `combine_equations`,
  `solve_ridge`, `routed_objective`, `build_support_probes`,
  `support_geometry`, `trust_region_solve`, `apply_last_layer`,
  `support_trust_close_last_layer`, `telemetry_record`.
- `src/approach/h6_invariant_ops.py`: appended-last
  `use_support_trust_varpro: bool = False`, `varpro_trust_rel: float = 0.25`.
- `src/approach/glia61/config.py`: enabled on `H6-AR` only.
- `src/approach/bicyc_lebt.py`: call before `adapter.eval()` in both
  `_adapt_unrouted_quadrature` (P = None) and `_adapt_routed` (P = ctl.P_A)
  under the flag; STVP branch precedes the C120 VPL branch; emit one
  `h6_c121_stvp` record per boundary.
- `tests/test_h6_c121_stvp.py` (new): 8 CPU contract tests T1-T8.

## Telemetry

`h6_c121_stvp` per boundary: `stvp_active`, `stvp_applied`, `stvp_fallback`,
`stvp_reason`, `stvp_samples`, `stvp_centres`, `stvp_dim`, `stvp_hidden`,
`stvp_probes`, `stvp_old_classes`, `stvp_ridge`, `stvp_nu`, `stvp_tau`,
`stvp_filter_rank`, `stvp_filter_dof`, `stvp_support_disp_rel`,
`stvp_support_disp_rel_unconstrained`, `stvp_etr`, `stvp_pair_mse_before`,
`stvp_pair_mse_after`, `stvp_pair_rel_improve`, `stvp_anchor_mse_before`,
`stvp_anchor_mse_after`, `stvp_delta_w_norm`, `stvp_w_norm_before`,
`stvp_w_norm_after`.

## Invariants

Flag off -> parent arithmetic bit-identical, no extra pass, no parameter
change.  On: only the last `Linear` layer can change; routed refit objective
non-increasing; realised support displacement `<= tau * sqrt(E_tr)`; float64
accumulation/eigendecomposition/solve; deterministic probes (private seed) and
passes; fail-closed on unsupported architecture / empty data / non-finite
values / non-monotone step.

## Falsifier

Inert telemetry (`stvp_applied==0` everywhere or `stvp_probes==0`), constraint
never binding with identical metrics, any 10ep delta <= 0 or coverage P0 <
8/10 / P3 < 16/20 with active telemetry, bounded support displacement with
`d_F_last` still below C074, or 30ep/200ep reversal.

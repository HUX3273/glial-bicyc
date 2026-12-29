# C119 RHA — candidate implementation card (variant A)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The backbone-reaching anchor L_new2old has a linear MSE influence in the residual norm; a heavy tail of large-residual acquisition-conflict samples dominates its gradient. A concave, monotone, scale-free Huberized surrogate (kappa=4, detached batch scale) keeps the parent dose on the bulk (w>=0.894 for r<=mean) and caps the tail influence at 2*sqrt(kappa)*RMS, reducing the acquisition tax on LEBT-active tasks while preserving retention.", "falsifier": "rha_active==0 or rha_calls==0 or rha_samples==0 on any cell; or active telemetry with rha_weight_mean~1 and rha_tail_frac_mean~0 and metrics identical to C074; or any 10ep signed delta <= 0 / coverage P0 < 8/10 / P3 < 16/20 with active telemetry.", "activation_counts": ["lebt", "apg"], "effect_counters": {"rha_active": 1.0, "rha_calls": 1.0, "rha_samples": 1.0, "rha_weight_mean": 0.05}} -->

## Hypothesis

On LEBT-active tasks the backbone feature gradient has two channels: APG-routed
CE + anti-collapse, and the anchor `L_new2old = mean_i ||D_g(z_new_i) -
z_old_i||^2` (the only KD term reaching `z_new`).  Its per-sample influence is
linear in the residual norm, so a heavy tail of large-residual samples — the
acquisition-conflict samples whose new-model features deviate most from the
frozen old frame — dominates the batch anchor gradient.  RHA replaces that
linear influence with the concave, monotone, scale-free Huberized surrogate
`rho(r) = 2 kappa s^2 (sqrt(1 + r/(kappa s^2)) - 1)`, `s^2 = mean_i r_i`
detached, `kappa = 4`: bulk samples (`r <= s^2`) keep gradient weight
`>= 0.894` (parent dose preserved within ~11%), while the per-sample gradient
norm saturates at `2 sqrt(kappa) * RMS` instead of growing linearly.  This
targets the 200ep diagonal collapse on LEBT-active tasks (and the recurring
LEBT-active thin cells at 10ep) without touching retention channels.

## Code changes

- `src/approach/h6_c119_rha.py` (new): `flag_enabled`, `huber_anchor_loss`,
  `Stats` telemetry accumulator.
- `src/approach/h6_invariant_ops.py`: appended-last
  `use_robust_huber_anchor: bool = False`.
- `src/approach/glia61/config.py`: enabled on `H6-AR` only.
- `src/approach/bicyc_lebt.py`: default `L_new2old` branch in
  `_distill_routed` uses `huber_anchor_loss` when the flag is on (flag off =
  parent `F.mse_loss` bit-identical).
- `src/approach/bicyc_lebt_apg.py`: emits one `h6_c119_rha` record per task.
- `tests/test_h6_c119_rha.py` (new): 10 CPU contract tests V1-V9.

## Telemetry

`h6_c119_rha` per task: `rha_active`, `rha_calls`, `rha_calls_total`,
`rha_samples`, `rha_res_mean`, `rha_scale_mean`, `rha_weight_mean`,
`rha_tail_frac_mean`, `rha_grad_tail_frac_mean`, `rha_res_max`,
`rha_fallback_calls`, `rha_kappa`.

## Invariants

Flag off -> parent arithmetic bit-identical, no allocation, no telemetry.  On:
scale detached, no RNG, no state mutation, no new parameter, no task/protocol
or class-count dependence, fail-closed to parent MSE on degenerate residuals.

## Falsifier

Inert telemetry, active-but-identical metrics, any 10ep delta <= 0, coverage
P0 < 8/10 or P3 < 16/20 with active telemetry, or a long-horizon reversal at
30ep/200ep.

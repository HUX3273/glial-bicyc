<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The LEBT new-space cycle residual A_g(D_g(z_new)) - z_new is forward-computed on live backbone features but its inner map D_g(z_new) is detached, so its gradient reaches only outer adapter A while backbone features and inner D receive zero cycle gradient; removing only that inner detach keeps forward loss values and hyperparameters bit-identical while closing the cycle gradient on z_new and D via (J_Ag J_Dg - I), pulling features onto fixed points of A_g o D_g (which include forward-transported old prototypes A_g(u) whenever D_g(A_g(u)) = u) and adding no force where the cycle is consistent.", "falsifier": "If any LEBT-active task lacks c056_ccfg/c056_ccfg_probe records with closed=1, calls>0, probes>0, cycle_feat_grad_norm_mean>0, or forward cycle_loss differs from parent, or active closed gradient fails to reduce detached round-trip relative residual and improve LEBT-era diag/terminal coverage vs C015, or 10ep seed0 fails any of six signed deltas or coverage (P0<8/10, P3<16/20), or 30ep seed0 or 200ep seeds [0,1] fail any gate threshold, the hypothesis is falsified.", "activation_counts": ["pgq", "lebt", "apg"], "effect_counters": {}} -->

# C056 — CCFG: Cycle-Closed Feature Gradient (implementation card)

- **Candidate ID:** C056 (variant B)  **Parent:** C015 / H6-AR  **Base:** `d10a9abf20be8a63d05796aac8dc50b07b78c916`
- **Status:** IMPLEMENTATION_READY (formal gates are Controller-owned)

## Hypothesis (short)

`bicyc_lebt._distill_routed` computes `r_new = A_g(z_old_hat.detach()) - z_new.detach()` with
`z_old_hat = D_g(z_new)` and `L_cycle_new = mean(((r_new @ U_new)**2) * W_cyc_new)`. Parent
gradients w.r.t. `[z_new, inner D weights, outer A weights]` are `[None, None, non-None]`: the
backbone and inner distiller receive zero gradient from this cycle term, so live features can
drift off the fixed-point manifold of `A_g o D_g` while stored prototypes are placed at
`A_g(u)`. CCFG replaces only `z_old_hat.detach()` by `z_old_hat` when `H6-AR` enables the flag:
forward loss value is bit-identical, `g_A` is identical, and `g_z = (2/(BS))(r M_w)(J_Ag J_Dg - I)`,
`g_D = (2/(BS))(r M_w) J_Ag (dD_g/dtheta_D)` become active. At any exact cycle fixed point
`A_g(D_g(z)) = z`, residual and all gradients vanish (no spurious coordinate pull, unlike
`L_new2old`), and whenever `D_g(A_g(u)) = u`, the forward-transported old prototype `A_g(u)` is a
fixed point, aligning live features with transported prototype locations.

## Code map

- `src/approach/h6_c056_ccfg.py` (new): `ccfg_enabled`, `new_space_cycle_residual`,
  `new_space_cycle_loss`, `cycle_relative_residual`.
- `src/approach/h6_invariant_ops.py`: appended `use_cycle_closed_feature_grad=False` at end of
  `H6InvariantConfig`.
- `src/approach/glia61/config.py`: `"H6-AR"` sets `use_cycle_closed_feature_grad=True` only.
- `src/approach/bicyc_lebt.py` `_distill_routed`: computes `r_new`/`L_cycle_new` through helpers
  with `close_inner=ccfg_enabled(self._h6_cfg)`; accumulates per-task stats and per-epoch exact
  backbone cycle-gradient probes (`autograd.grad(L_cycle_new, z_new, retain_graph=True)`), emits
  `c056_ccfg` and `c056_ccfg_probe` records into `apg_s0.jsonl` via `_apg_emit` (guarded).
- `tests/test_h6_c056_ccfg.py`: 8 CPU contract tests.

## Invariants

Flag off / pre-LEBT path uses `z_old_hat.detach()` exactly as parent (bit-identical).
Flag on keeps forward `L_cycle_new`, `total_loss`, `kd` bit-identical and outer-A gradient equal
to parent. `L_new2old`, `L_old2new`, `L_cycle_old`, `L_pair`, LEBT masks, QMC transport, adapter
fit, `loss_ac`, readout state and evaluator are untouched. No task-index or protocol-literal
branch; no new hyperparameter (reuses `lambda_cycle=2.0`); no extra RNG draws.

## Verification (server CPU, independent copy)

Fresh per-candidate temp dir; payload SHA256 verified; AST rc=0; `tests/test_h6_c056_ccfg.py`
plus 13-module targeted regression; remote temp dir removed. No GPU/formal training by Worker.

## Formal experiment plan (Controller-owned)

10ep seed0 v3_strict P0/P3 -> 30ep seed0 -> 200ep seeds [0,1]. Audit `diag/apg_s0.jsonl` for
`c056_ccfg` task summaries with `closed=1`, `calls>0`, `probes>0`,
`cycle_feat_grad_norm_mean>0`, `round_trip_rel_err_mean>0`, and per-epoch `c056_ccfg_probe`
records; compare per-task terminal/diagonal deltas and coverage with C015.

## Falsifiers

Missing/inert telemetry or forward mismatch; active closed gradient without reduced round-trip
relative residual or improved LEBT-era diag/coverage; 10ep seed0 fails any of six signed deltas
or coverage (P0<8/10, P3<16/20); 30ep seed0 or 200ep seeds [0,1] fail any gate threshold.

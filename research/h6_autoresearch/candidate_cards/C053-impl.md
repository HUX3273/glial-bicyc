<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Equalising training features to the batch mean norm before the affine CE head turns acquisition into a cosine classifier with the data-determined temperature r_bar, removing per-sample radial gradients and norm-growth-driven anchor inflation, and lifts LEBT-era newest-task acquisition without touching retention terms.", "falsifier": "If any LEBT-active task lacks a c053_rah record with calls>0 and nonunit_fraction_mean>0, the mechanism is an empty op; if 10ep seed0 fails any of the six signed deltas or coverage (P0<8/10, P3<16/20), or 30ep seed0 fails any signed delta/coverage threshold, or the newest-task diag deficit does not shrink, the hypothesis is falsified.", "activation_counts": ["apg", "lebt"], "effect_counters": {}} -->

# C053 — RAH: Readout-Aligned Radial-Equalized Acquisition Head (implementation card)

- **Candidate ID:** C053 (variant A)  **Parent:** C015 / H6-AR lineage  **Base:** `260a091d6aa1f1492e16eefa0aeb4b1cc9184f03`
- **Direction:** autonomous open_direction; training-objective geometry
- **Status:** IMPLEMENTATION_READY (formal gates are Controller-owned)

## Hypothesis (short)

The canonical readout compares `normalize(x)` with `normalize(mu_c)` under a normalised Mahalanobis metric,
while the CE head is affine on raw features `W f + b`. Raw-feature CE can separate classes through
per-sample radial scale that the readout discards, and rewards norm growth that inflates the quadratic
new->old anchor (`lambda_bi=2.95`) as feature second moment grows 3.4x (T10) / 6x (T20). RAH feeds the head
radially equalised features `f~_i = f_i * r_bar / ||f_i||` (cosine classifier with batch-mean-norm
temperature) on the LEBT routed path only.

## Exact gradient

`dL/df_i = (r_bar/r_i)(g_i - (g_i.f^_i) f^_i) + (1/B)(sum_j g_j.f^_j) f^_i` with `g_i = dL/df~_i`,
`f^_i = f_i/r_i`: tangential angular gradient scaled by `r_bar/r_i`, per-sample radial derivative replaced by
one batch-shared scale mode; `B=1` reproduces the parent logits exactly.

## Code map

- `src/approach/h6_c053_rah.py` (new): `rah_enabled`, `radial_equalize_features`, stats accumulator.
- `src/approach/criterions/ce.py`: `CE(..., radial_equalize=False)` + `rah_stats()`; default path bit-identical.
- `src/approach/bicyc_apg.py`: `train_backbone` builds the criterion with `radial_equalize=_c053_rah_active`.
- `src/approach/bicyc_lebt_apg.py`: `pre_train_process` sets `_c053_rah_active = rah_enabled(cfg, lebt_active)`
  (state gate, no task index); `post_train_process` emits `c053_rah` records into `apg_s*.jsonl`.
- `src/approach/h6_invariant_ops.py`: appended `use_readout_aligned_ce: bool = False`.
- `src/approach/glia61/config.py`: `H6-AR` sets `use_readout_aligned_ce=True` only.
- `tests/test_h6_c053_rah.py`: 8 CPU contract tests.

## Invariants

Pre-LEBT tasks (`lebt_active=False`) keep `radial_equalize=False` -> rows 0..4 bit-identical to the parent.
Eval, `means/covs/covs_inverted`, QMC transport, LEBT masks `P_A/P_D`, APG operator, `L_new2old`,
`L_old2new`, cycles, SCC and `loss_ac` are untouched.

## Verification (server CPU, independent copy)

7 payload files SHA256-verified (0 mismatches); AST rc=0; `tests/test_h6_c053_rah.py` 8/8 OK;
13-module related regression 95/95 OK; remote temp dir removed. No GPU/training run by Worker.

## Formal experiment plan (Controller-owned)

10ep seed0 v3_strict (P0/P3) -> 30ep seed0 -> 200ep seeds [0,1]; audit `diag/apg_s0.jsonl` for one
`c053_rah` record per routed task with `calls>0`, `batches>0`, `nonunit_fraction_mean>0`, finite
`scale_min<=1<=scale_max`, `zero_rows==0`.

## Falsifiers

Dispatch invalid (no `c053_rah` record with `calls>0` on a routed task, or `nonunit_fraction_mean==0`
everywhere, or pre-LEBT rows changed); 10ep seed0 fails any signed delta or coverage (P0<8/10, P3<16/20);
newest-task diag deltas (P0 t9, P3 t19) do not improve while active; 30ep seed0 fails any delta or coverage
threshold; 200ep seeds [0,1] mean deltas not all >0 or per-seed coverage <80%.

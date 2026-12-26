# C051 — SRWA: support-relevance-weighted LEBT new→old anchor

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The LEBT new->old anchor spends an equal plasticity budget on every current-task sample even though its retention value is concentrated on samples whose frozen old-frame feature is aligned with a stored old-class prototype direction; re-allocating the same total anchor dose by old-support relevance preserves old-class readout geometry where it is exposed and frees plasticity on unsupported directions, improving LEBT-era terminal coverage without changing the anchor's mean strength.", "falsifier": "With c051_srwa_anchor records verified on every routed task (anchored_batches > 0, weight_mean ~ 1, weight_std_mean > 0, degenerate_batches == 0), 10ep seed0 v3_strict still fails coverage (P0 < 8/10 or P3 < 16/20) or any signed delta <= 0, or P3 d_F_last degrades below the C015 parent.", "activation_counts": ["apg", "lebt"], "effect_counters": {}} -->

## One-paragraph summary

C051 keeps every frozen H6-AR component (LEBT masks, QMC-GC transport, APG
projector, adapter fit, readout) and changes one object: the per-sample dose of
the new→old distillation anchor inside `bicyc_lebt.Appr._distill_routed`.
Each sample's residual is weighted by its frozen old-frame feature's maximum
cosine alignment with the stored old-class prototypes (the prototypes and
`z_old = old_model(x)` share the old frame during task `t`), with the weights
renormalised to exact mean 1 so the aggregate anchor dose is unchanged.
Uniform support reduces the weights to 1.0 and the loss to the parent MSE.

## Files changed

- `src/approach/h6_c051_srwa.py` (new): `support_relevance_weights`, `weighted_anchor_loss`.
- `src/approach/h6_invariant_ops.py`: appended `H6InvariantConfig.use_support_relevance_anchor = False`.
- `src/approach/glia61/config.py`: H6-AR enables `use_support_relevance_anchor=True`.
- `src/approach/bicyc_lebt.py`: weighted anchor in `_distill_routed` default branch + `_c051_accumulate`.
- `src/approach/bicyc_lebt_apg.py`: reset accumulator in `pre_train_process`; emit `c051_srwa_anchor` in `post_train_process`.
- `tests/test_h6_c051_srwa.py` (new): 9 CPU contract tests.

## Differentiation from nearest historical candidates

- C015 (parent, P0 support calibration): per-direction weights on the APG
  `P_old`/refresh, one vector per task; C051 is per-sample in the loss.
- C008/C009: one global scalar gate on APG old-class suppression per boundary.
- C030/C040: one global scalar per call / per task on the A-map objective and
  APG blend. C041: global separation term on new features.
- C047: global change of the anchor target (affine frame quotient) with known
  retention blow-up. C051 changes only the per-sample allocation, not the
  target or the total dose.

## Verification status

Local CPU (with torchmetrics stub) 9/9 new tests pass; server independent-copy
CPU verification recorded in the round evidence (`server_test_C051_g1_r1.json`).
Formal 10ep/30ep/200ep gate results are Controller-owned and pending.

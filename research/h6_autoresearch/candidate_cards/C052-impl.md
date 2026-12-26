# C052 — live-frame rotation of the APG old-class protection basis

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "During a routed task the dominant component of the APG plastic-channel operator is the old-class projector built from the stored old-class prototypes in the previous (old_model) feature frame, while the CE feature gradient it preconditions lives in the moving live frame; rotating the stored protection basis into the live frame by the orthogonal Procrustes rotation of paired (old_model, live) features keeps the protection aligned with old-class directions as the backbone drifts, improving acquisition and retention of LEBT-era tasks.", "falsifier": "With detected c052_live_frame_basis records on every routed task (rotation_events > 0, basis_subspace_shift > 0 at the end of the task) the 10ep seed0 v3_strict gate still fails (any signed delta <= 0, P0 coverage < 8/10 or P3 coverage < 16/20), or the rotation is near-identity on every batch so the mechanism is an empty op (rotation_events > 0 but frob_dev_max < 1e-3 and basis_subspace_shift < 1e-3 on every task).", "activation_counts": ["apg", "lebt"], "effect_counters": {}} -->

## One-paragraph summary

C052 leaves every loss, mask, transport and readout object untouched and
re-aims one object: the rank-16 old-class projector `Q diag(w) Q^T` inside
`bicyc_lebt_apg.Appr._current_operator` (the dominant 0.75 × 0.5 component of
the plastic-channel preconditioner).  `Q` is built at task start from stored
old-class means in the previous backbone frame; during task training the
backbone moves to a live frame.  Each routed minibatch supplies paired
features `(z_old = old_model(x), z_new = features(x))`; the orthogonal
Procrustes rotation `R = U V^T` of their centred cross-covariance maps the old
frame to the live frame, and the projector uses `Q_live = R^T Q`.  `R = I`
before any drift, the estimator is orthogonal by construction, and the
composite operator keeps the parent spectral bounds.

## Files changed

- `src/approach/h6_c052_frame_basis.py` (new): `procrustes_rotation`, `rotate_basis`, `basis_subspace_distance`.
- `src/approach/h6_invariant_ops.py`: appended `H6InvariantConfig.use_live_frame_protection_basis = False`.
- `src/approach/glia61/config.py`: H6-AR enables `use_live_frame_protection_basis=True`.
- `src/approach/bicyc_lebt.py`: rotation update in `_distill_routed` + `_c052_update_frame_rotation`.
- `src/approach/bicyc_lebt_apg.py`: rotation state init/reset, rotated `Q` in `_current_operator`, `c052_live_frame_basis` telemetry in `post_train_process`.
- `tests/test_h6_c052_frame_basis.py` (new): 10 CPU contract tests.

## Differentiation from nearest historical candidates

- C018 (APG event covariance K transported by a local Jacobian): different
  object (`K`, 2.5 % channel) and different estimator (8-point Jacobian).
- C023 (reset K/P at boundary): different object and no frame estimation.
- C024 (static protection matrix freed from the new-task class span): static
  in the same old frame; C052 tracks the frame dynamically.
- C049/C050 (profile / polarity of masks and D_g branches): no frame tracking.
- C015 (support prior weights on P_old): weights only, fixed old-frame basis.

## Verification status

Local CPU (with torchmetrics stub) 10/10 new tests pass; server independent-copy
CPU verification recorded in the round evidence (`server_test_C052_g1_r1.json`).
Formal 10ep/30ep/200ep gate results are Controller-owned and pending.

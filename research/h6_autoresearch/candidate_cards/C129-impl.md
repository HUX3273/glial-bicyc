# C129 MGBR — candidate implementation card (variant A)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "After the task-local CE saturates, the LEBT-routed anchor L_new2old = mean ||D_g(z_new) - z_old||^2 with D_g(x) = x + (D(x)-x) P_D pins the newborn features to the old coordinate frame through its identity-bypass Jacobian (I - P_D) on ~52 of 64 dimensions; at 200ep the post-saturation phase is ~170 epochs long and the newborn diagonal delta collapses from the LEBT onset on (positive on t<5, negative from t5), while 30ep (short post-saturation phase) is healthy. Releasing only the bypass Jacobian by a mastery-gated straight-through factor m(D) (dead zone D <= 8 mastery-epochs, quadratic decay to floor 0.2) keeps acquisition intact and removes the pin only after mastery.", "falsifier": "mgbr_active == 0 or mgbr_batches_delta == 0 anywhere; or mgbr_release_frac_delta == 0 on every 200ep LEBT-active task; or dose active (mgbr_dose_mean_delta < 0.6) without newborn diagonal improvement relative to the C122/C128 base; or any 10ep signed delta <= 0 / coverage P0 < 8/10 / P3 < 16/20; or retention collapse at 30ep/200ep.", "activation_counts": ["lebt", "apg"], "effect_counters": {"mgbr_active": 1.0, "mgbr_batches": 1.0, "mgbr_bypass_dim": 1.0}} -->

## Hypothesis

On the LEBT-active tasks the backbone-reaching distillation anchor is
`L_new2old = mean ||D_g(z_new) - z_old||^2` with the routed map
`D_g(x) = x + (D(x) - x) P_D` (`P_D = U_old diag(M_D) U_old^T`, `M_D` in
[0.15, 1]).  Its input Jacobian is `(I - P_D) + J_D P_D`: outside the 8-12
dimensional old-class discriminative subspace the map is 85% identity, so the
anchor directly pins `z_new` to `z_old` there with stiffness
~(1-0.15)*2.95 ~ 2.5.  The task-local CE head (5 or 10 classes) saturates
early in a task; after saturation the CE feature gradient decays while the
anchor gradient does not.  At 200ep the backbone spends ~170 epochs per task
in that anchor-dominated regime and the newborn features are pulled back into
the old frame; at 30ep the task ends near saturation.  Evidence: C128 200ep
P0 s0 diagonal delta is +0.1/+2.5/+1.1/+1.9/+2.3 on the pre-LEBT tasks
(t0..t4, free MLP distiller) and -0.4/-3.6/-3.3/-4.5/-3.3 from the LEBT onset
(t5..t9); P3 s0 falls to -18.4 at t18; the same candidate at 30ep has
positive late-task diagonal deltas.

## Mechanism

Track the task's own CE mastery and release *only the identity-bypass
Jacobian* after a dead zone:

    l_ref = mean CE of the task's first epoch (frozen after B batches)
    l_ema <- 0.95 l_ema + 0.05 l_b
    mu_b  = clamp(1 - l_ema / l_ref, 0, 1)
    D     = sum_b mu_b / B                    (mastery-integrated epochs)
    m     = 1                                        if D <= 8
          = clamp(1/(1 + ((D-8)/20)^2), 0.2, 1)      otherwise
    D_g^m(x) = D_g(x) + (m - 1)(x - detach(x))(I - P_D)

Forward value is bit-identical to `D_g`; input Jacobian becomes
`m(I - P_D) + J_D P_D`; distiller parameter gradients are unchanged; at
`m == 1` the parent object is used directly.

## Code changes

- `src/approach/h6_c129_mgbr.py` (new): `flag_enabled`, `reset_task`,
  `dose_from_mastery`, `update`, `GatedBypassMap`, `bypass_dimension`,
  `gate_map`, `telemetry_delta`, `telemetry_record`.
- `src/approach/bicyc_lebt.py`: import; reset in `pre_train_process`; update
  + gate in `_distill_routed`; `h6_c129_mgbr` telemetry emission in
  `create_distributions`.
- `src/approach/h6_invariant_ops.py`: `use_mastery_gated_bypass_release`
  (appended last, default False).
- `src/approach/glia61/config.py`: H6-AR enables the flag.
- `tests/test_h6_c129_mgbr.py` (new): T1-T7 contract tests.
- C122 AVP ported verbatim as the documented development-parent base
  (`h6_c122_avp.py`, its two call sites, `use_alternating_varpro` /
  `varpro_alt_rounds`, H6-AR entry, `tests/test_h6_c122_avp.py`).

## Telemetry

`h6_c129_mgbr` records at task end: `mgbr_active`, `mgbr_batches`,
`mgbr_mastery_epochs`, `mgbr_bypass_dim`, `mgbr_batches_delta`,
`mgbr_dose_mean_delta`, `mgbr_dose_min_delta`, `mgbr_dose_last_delta`,
`mgbr_release_frac_delta`, `mgbr_mastery_epochs_delta`, `mgbr_ref_delta`.
Expected: dose 1.0 at 10ep (dead zone), ~0.5-0.6 late at 30ep, ~0.2 late at
200ep.

## Verification

CPU tests `tests/test_h6_c129_mgbr.py` (8 tests): flag gating, dose law,
10ep-like schedule stays exactly 1.0, 200ep-like schedule reaches the floor,
gated map forward bit-identity and Jacobian `m(I-P_D) + J_D P_D` via autograd,
identical parameter gradients, `gate_map` identity/selection,
`bypass_dimension`, telemetry numeric fields, source wiring.

# C131 MGO — candidate implementation card (variant A)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "On LEBT-active tasks the routed new->old anchor L_new2old = mean ||D_g(z_new) - z_old||^2 with D_g(x) = x + (D(x)-x) P_D pins the backbone through the distiller gate P_D (floor 0.15), not only through the identity bypass (I-P_D): with the bypass released (C129: release active in 93% of batches, dose floor 0.2) the residual must still be absorbed by the 0.15-weighted branch, forcing D ~ 6.7x residual and J_D ~ 6.7x, so 0.15 J_D^T (D_g - z_old) stays O(1). Opening the gate itself after CE mastery, P_D^(m) = (1-m) P_D + m I, makes D_g the official free-MLP distiller at m = 1 (backbone gradient J_D^T residual -> 0 as D fits) and is an exact no-op while D <= 10 mastery-epochs (10ep).", "falsifier": "mgo_active == 0 or mgo_batches_delta == 0 anywhere; or mgo_open_frac_delta == 0 on every 200ep LEBT-active task; or gate opened (mgo_open_frac_delta > 0.5 and mgo_m_last_delta >= 0.5) without newborn diagonal improvement relative to C129 200ep; or any 10ep signed delta <= 0 / coverage P0 < 8/10 / P3 < 16/20; or retention collapse (d_F_last <= 0) at 30ep/200ep.", "activation_counts": ["lebt", "apg"], "effect_counters": {"mgo_active": 1.0, "mgo_batches": 1.0, "mgo_bypass_dim": 1.0}} -->

## Hypothesis

Evolve round after C129 (MGBR) and C130 (SCTW) both failed the 200ep gate on
coverage (C129: all six deltas positive, coverage P0 `[8,7]/10`, P3
`[10,10]/20`; C130 worse on P3).  C129 released the identity-bypass Jacobian
`(I - P_D)` of the routed new->old distiller `D_g(x) = x + (D(x)-x) P_D`
through a straight-through mastery gate and its 200ep telemetry shows the
release was active (`mgbr_release_frac_delta = 0.93`, `mgbr_mastery_epochs =
174.6`, `mgbr_bypass_dim ~ 32`), yet the late-hop newborn diagonal stayed
10-23 pp below B0.

Reason: on the ~52 non-discriminative modes the gate is `M_D ~ 0.15`, so
`D_g(x) = 0.85 x + 0.15 D(x)`.  With the bypass released the entire anchor
residual `(z_old - 0.85 z_new)` must be absorbed by the 0.15-weighted branch,
which forces `D(z_new) ~ (z_old - 0.85 z_new) / 0.15 ~ 6.7 x residual`; the
distiller's input Jacobian grows by the same factor and the backbone gradient
`0.15 J_D^T (D_g(z_new) - z_old)` stays O(1).  The pin has moved into the
learned map.  **Opening the gate itself after CE mastery**
(`P_D^(m) = (1-m) P_D + m I`) turns `D_g` into the official free-MLP
distiller at `m = 1`, whose backbone gradient `J_D^T (D(z_new) - z_old)` decays
to zero as D fits — the BiCyC mechanism that stays plastic at 200ep.

## Mechanism

```
l_ref = mean CE of the task's first epoch (frozen after B batches)
l_ema <- 0.95 l_ema + 0.05 l_b
mu_b  = clamp(1 - l_ema / l_ref, 0, 1)
D     = sum_b mu_b / B                       (mastery-integrated epochs)
m(D)  = clamp((D - 10) / 20, 0, 1)^2         (dead zone D <= 10, full at 30)
P_D^(m) = (1 - m) P_D + m I
D_g^(m)(x) = x + (D(x) - x) P_D^(m)
```

`m == 0` returns the parent cached wrapper object (bit-identical); a 10ep
task accumulates at most 9 mastery-epochs, so 10ep is an exact no-op.  At
200ep `m` reaches 1 around epoch ~37 and stays 1 for ~82% of the batched steps.

## Code changes

- `src/approach/h6_c131_mgo.py` (new): `flag_enabled`, `reset_task`,
  `open_fraction`, `bypass_dimension`, `gate_trace_delta`, `update`,
  `GateOpenedTransport`, `open_gate_map`, `telemetry_delta`,
  `telemetry_record`.
- `src/approach/bicyc_lebt.py`: import; `pre_train_process` resets the mastery
  state (`B = len(dataset)//batch_size`); `_distill_routed` updates mastery
  from `base_loss` and wraps `D_g` with `open_gate_map` when `m > 0`;
  `create_distributions` emits `h6_c131_mgo` telemetry.
- `src/approach/h6_invariant_ops.py`: `use_mastery_gated_distiller_gate`
  (appended last, default False).
- `src/approach/glia61/config.py`: enabled on H6-AR only.
- `tests/test_h6_c131_mgo.py` (new): T1-T7.
- C122 AVP ported verbatim as the documented development-parent base
  (`h6_c122_avp.py`, two call sites, `use_alternating_varpro` /
  `varpro_alt_rounds`, H6-AR entry, `tests/test_h6_c122_avp.py`).

## Telemetry

`h6_c131_mgo` per task: `mgo_active`, `mgo_batches`, `mgo_mastery_epochs`,
`mgo_bypass_dim`, `mgo_batches_delta`, `mgo_m_mean_delta`, `mgo_m_last_delta`,
`mgo_open_frac_delta`, `mgo_gate_trace_delta`, `mgo_gate_trace_last_delta`,
`mgo_mastery_epochs_delta`, `mgo_ref_delta`.  Expected: `open_frac = 0` at
10ep, ~0.5 at 30ep, ~0.94 at 200ep; `m_last = 1.0` at 200ep.

## Verification

CPU contract tests `tests/test_h6_c131_mgo.py` (8 tests): flag on H6-AR only,
open-fraction law, exact 10ep no-op, 200ep full opening, forward/Jacobian/
parameter-gradient identities of the gate-opened map, `open_gate_map`
selection and trace identity, telemetry numerics/delta reset, source wiring.
Server CPU verification runs the new tests plus the related regression
modules in a fresh isolated directory; formal 10ep/30ep/200ep stages are
scheduled by the Controller.

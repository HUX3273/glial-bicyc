# C136 ARPR-A — candidate implementation card (variant B)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The APG old-class projection removes up to 32% of the CE+loss_ac feature gradient along the top-16 old-class discriminative directions (P_eff = 0.975 I + 0.025 P_APG - 0.375 Q_eff Q_eff^T) while the anchor gradient grad_z[lambda_bi L_new2old] reaches the backbone unrouted; the measured KD/CE force ratio is 0.38 (t6) -> 1.14 (t19) at 200ep and already ~0.98 at 10ep. Scaling the projection by s = clamp(1 - g(D)(1 - rho(r)), 0.25, 1) with rho(r) = 1/(1+r^2) and g(D) = min(1, (D/20)^2) (no dead zone) releases the redundant protection only in proportion to the measured anchor dominance and the task's own mastery, never removing it completely.", "falsifier": "arpr_active == 0 or arpr_batches_delta == 0 or arpr_r_n_delta == 0 or arpr_release_frac_delta == 0 anywhere; or arpr_proj_trace_delta_mean_delta <= 0 on every cell; or at 200ep arpr_release_frac_delta == 0 / arpr_r_ema_delta < 0.3 on every LEBT-active task; or release active (arpr_s_mean_delta < 0.75) without newborn diagonal improvement relative to C122/C131 200ep; or any 10ep signed delta <= 0 / coverage P0 < 8/10 / P3 < 16/20; or d_F_last <= 0 at 30ep/200ep without a coverage gain.", "activation_counts": ["apg", "lebt"], "effect_counters": {"arpr_active": 1.0, "arpr_batches_delta": 1.0, "arpr_r_n_delta": 1.0, "arpr_release_frac_delta": 0.01, "arpr_proj_trace_delta_mean_delta": 0.0001}} -->

## Hypothesis

Evolve round after the failed reference **C133** (LCT, sha
`b9e037fc78bf`, 10ep `GUARD_FAILED`, `mechanism_evidence`) and sibling
**C134** (ARPR, sha `43683b4154e3`, 10ep `GUARD_FAILED`: `P0 s0 effect counter
arpr_r_ema_delta=0.977 < 1 (mechanism is an empty op)`). C134's mastery dead
zone `g = clamp((D - 10)/20, 0, 1)^2` kept `s == 1` on every batch of a
10-epoch task, so `arpr_s_mean_delta = 1.0`, `arpr_release_frac_delta = 0.0`,
`arpr_proj_trace_delta_mean_delta = 0.0`; its metrics are the C122 AVP
parent's. **The hypothesis was never tested.** The guard record also shows
the measured KD/CE force ratio at 10ep P0 is ~0.98 — the anchor already
dominates the acquisition gradient at the screen stage.

With the anchor gate opened by C131 the late-hop newborn diagonal still
collapses (P3 s0 t14..t19 `-16.2/-16.0/-12.6/-22.0/-23.2/-20.6` pp), so the
remaining training-side channel on LEBT-active tasks is the acquisition
operator itself:

```
P_eff = 0.975 I + 0.025 P_APG - 0.375 Q_eff Q_eff^T
```

The CE + `loss_ac` feature gradient is suppressed by up to 32% along the
top-16 stored old-class between-class directions (`grad_cls_after/before`
0.81-0.89 in C074 200ep telemetry) while the only backbone-reaching KD term
(`L_new2old`) is routed by the identity view. When the anchor dominates
(KD/CE ratio 0.38 at t6 -> 1.14 at t19), the old-class projection is
redundant double protection: it biases the new-task equilibrium away from the
most informative directions.

## Mechanism

```
r        = EMA( ||g_kd|| / ||g_ce|| )        APG feature-gradient probes, EMA 0.05
rho(r)   = 1 / (1 + (r / 1.0)^2)             rho(0)=1, rho(1)=0.5, rho(3)=0.1
g(D)     = min(1, (D / 20)^2)                D = mastery-integrated CE epochs
s        = clamp(1 - g(D) * (1 - rho(r)), 0.25, 1.0)

P_old    = I - (apg_old_proj * exposure_gain * s) Q_eff Q_eff^T
P_eff(s) = 0.975 I + 0.025 P_APG - 0.375 s Q_eff Q_eff^T
```

Unlike C134 there is no dead zone: `g > 0` for any `D > 0`, so at a 10-epoch
task (`D ~ 5-8`, `r ~ 0.98`) `s ~ 0.92-0.97` (active but mild), at 30ep
`s ~ 0.5`, at 200ep `s = max(0.25, rho(r))` (~0.43 at r = 1.14). `s = 1`
before any ratio is measured and at task start (parent operator
bit-identical); the floor 0.25 keeps at least a quarter of the old-class
protection. The activity preconditioner, APG free-gain support prior, anchor
gate `P_D`, losses, state writes, transport and readout are untouched.

## Code changes

- `src/approach/h6_c136_arpr.py` (new): `flag_enabled`, `reset_task`,
  `mastery_gate`, `force_release`, `release_factor`, `observe_batch`,
  `telemetry_record`.
- `src/approach/bicyc_lebt_apg.py`: import; `pre_train_process` resets the
  per-task state; `_current_operator` multiplies `_proj` by
  `release_factor(self)`; `post_train_process` emits the telemetry record.
- `src/approach/bicyc_apg.py`: `train_backbone` calls
  `observe_batch(self, cls_loss, probe_cls, probe_kd)` after backward.
- `src/approach/h6_invariant_ops.py`: appended `use_alternating_varpro`,
  `varpro_alt_rounds`, `use_anchor_redundant_protection_release`.
- `src/approach/glia61/config.py`: H6-AR entry turns all three on.
- Development parent ported verbatim (as in C129-C134): `h6_c122_avp.py`, two
  call sites in `bicyc_lebt.py`, `tests/test_h6_c122_avp.py`.
- `tests/test_h6_c136_arpr.py` (new, 9 tests).

## Telemetry

`h6_c136_arpr` per task via `_apg_emit`: `arpr_active` (1 iff batches were
observed this task), `arpr_batches_delta`, `arpr_r_n_delta`,
`arpr_r_ema_delta`, `arpr_s_mean_delta`, `arpr_s_last_delta`,
`arpr_s_min_delta`, `arpr_release_frac_delta` (fraction of batches with
`s < 1 - 1e-9`), `arpr_proj_trace_delta_mean_delta` (mean of
`0.375 (1 - s) sum(pold_weights)`), `arpr_mastery_epochs_delta`,
`arpr_gate_g_delta`.

## Verification (server CPU, fresh dir `/tmp/h6_c135task_c136_r1`)

- 9 payload files SHA256-verified, 0 mismatches; remote AST rc = 0.
- New tests 9/9 OK; 18-module regression 126/126 OK; remote dir removed.

## Expected behaviour / falsifier

- 10ep: `arpr_active = 1`, `arpr_batches_delta >= 1`, `arpr_r_n_delta >= 1`,
  `arpr_release_frac_delta > 0`, mild `s ~ 0.92-0.97`, metrics near the AVP
  parent (P0 `+0.887/+2.640/+1.470`, coverage 10/10; P3 `+1.364/+2.470/+0.690`,
  coverage 16/20).
- 30ep: `s ~ 0.5` on late tasks. 200ep: `s ~ 0.43-0.5`, CE gradient along
  `Q_eff` restored, late-hop newborn diagonal improves while `F_last` stays
  positive.
- Falsified if inert (`arpr_release_frac_delta == 0`), untestable
  (`arpr_r_ema_delta < 0.3` / no release at 200ep), active without newborn
  diagonal improvement, or if any 10ep delta <= 0 / coverage fails / retention
  collapses.

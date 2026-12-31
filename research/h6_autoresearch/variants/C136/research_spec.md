# C136 ARPR-A — anchor-redundant protection release, active

Task: `evolve_C135_01_aa946dc4` (generation 1, variant B, candidate `C136`).
Base: `worktree_base_sha = 5bfe64f68421e8ba3c315359fc67912d7df783db`
(= C120 `98630fa47` + harness sync `dc70f647`). Failed reference: **C133**
(sha `b9e037fc78bfb655c2971eb7f00ecb0121d6a272`). Sibling failure: **C134**
(sha `43683b4154e3674137d4e8196b6feb0c11d4b7f1`).

## 1. Problem and hypothesis

### 1.1 What actually happened in the sibling failure C134

C134 (ARPR) was rejected at the 10ep compliance guard, not by a performance
gate and not by a runtime crash: `gate_verdict = GUARD_FAILED`,
`gate_reasons = ["mechanism_evidence"]`, detail `P0 s0 effect counter
arpr_r_ema_delta=0.977 < 1 (mechanism is an empty op)` with
`arpr_s_mean_delta = 1.0` and `arpr_release_frac_delta = 0.0` (available
counters: `arpr_active, arpr_batches_delta, arpr_gate_g_delta,
arpr_mastery_epochs_delta, arpr_proj_trace_delta_mean_delta, arpr_r_ema_delta,
arpr_r_n_delta, arpr_release_frac_delta, arpr_s_last_delta, arpr_s_mean_delta,
arpr_s_min_delta`). The candidate's own dead zone `g(D) = clamp((D-10)/20, 0,
1)^2` kept `s == 1` on every batch of a 10-epoch task. Two facts follow:

1. the hypothesis was **never tested** (the release never fired);
2. the measured KD/CE feature-gradient force ratio at 10ep P0 is
   `~0.98` — the anchor already dominates the acquisition gradient at 10ep,
   so the mechanism's premise is already met at the screen stage.

### 1.2 Hypothesis (unchanged from C134, now actually exercised)

On H6-AR's LEBT-active tasks the backbone feature tensor receives two
gradient channels:

```
acquisition  g_ce = grad_z [ CE + alpha * loss_ac ]      (APG-routed)
stability    g_kd = grad_z [ lambda_bi * L_new2old ]     (NOT APG-routed)
```

The APG plastic-channel operator routes the acquisition gradient as

```
P_eff = 0.975 I + 0.025 P_APG - 0.375 Q_eff Q_eff^T
```

(`apg_blend 0.10`, `apg_old_proj 0.5`, `apg_old_mix 0.75` from FROZEN_H6_EFF,
times the separability exposure gain). The old-class projection term removes up
to 32% of the CE+AC feature gradient along the top-16 stored old-class
discriminative directions, on top of the anchor which already pulls the
backbone toward the old frame. C074 200ep telemetry: KD/CE ratio 0.38 (t6) ->
1.14 (t19), `grad_cls_after/before` 0.81-0.89, `clip_scale` 0.524 -> 0.090;
even after C131 opened the anchor gate `P_D` itself, late-hop newborn
diagonals stayed -16..-23pp (P3 s0 t14..t19). **Hypothesis C136:** at large
anchor/acquisition force ratio the APG old-class projection is redundant
double protection that biases the new-task equilibrium away from the most
informative directions.

### 1.3 What C136 changes relative to C134

Only the activation schedule of the same release:

```
C134:  g(D) = clamp((D - 10) / 20, 0, 1)^2      (dead zone D <= 10 -> empty op at 10ep)
C136:  g(D) = min(1, (D / 20)^2)               (no dead zone; g > 0 for any D > 0)
```

Everything else is unchanged: `rho(r) = 1/(1+(r/r0)^2)` with `r0 = 1`,
`r = EMA(||g_kd|| / ||g_ce||)` (EMA 0.05) from the existing APG gradient
probes, `s = clamp(1 - g(D)(1 - rho(r)), 0.25, 1.0)`, and the projection
coefficient multiplied by `s`. `D` is the task's own mastery-integrated CE
time (`D = sum_b mu_b / B`, `B = len(trn_loader)`). With `D_RAMP = 20`:

* 10ep: `D ~ 5-8`, `g ~ 0.06-0.16`, `r ~ 0.98 -> rho ~ 0.51` -> `s ~ 0.92-0.97`
  (mild but strictly < 1 on every measured batch: the mechanism is exercised);
* 30ep: `g ~ 0.9-1.0` -> `s ~ 0.5`;
* 200ep: `g = 1` from ~epoch 21 -> `s = max(0.25, rho(r))`, ~0.43 at r = 1.14.

The activity preconditioner, APG support prior, anchor gate `P_D`, losses,
state writes, transport and readout are untouched.

## 2. Mathematical derivation

Per batch b at the feature tensor (pre-routing):

```
g_ce_b = ||grad_z (CE + alpha loss_ac)||,   g_kd_b = ||grad_z (lambda_bi L_new2old)||
r_b    = g_kd_b / g_ce_b                   (only when both finite and > 0)
r_ema <- (1 - 0.05) r_ema + 0.05 r_b
rho(r) = 1 / (1 + (r / r0)^2),  r0 = 1     (rho(0)=1, rho(1)=0.5, rho(3)=0.1)
mu_b   = clamp(1 - CE_ema_b / CE_ref, 0, 1), CE_ema <- 0.95 CE_ema + 0.05 CE_b
D     <- D + mu_b / B
g(D)   = min(1, (D/20)^2)
s      = clamp(1 - g(D) (1 - rho(r_ema)), 0.25, 1.0)
P_old(s) = I - (apg_old_proj * exposure_gain * s) Q_eff Q_eff^T
P_eff(s) = 0.25 (0.9 I + 0.1 P_APG) + 0.75 P_old(s)
         = 0.975 I + 0.025 P_APG - 0.375 s Q_eff Q_eff^T   (exposure_gain = 1)
```

Bounds: `s in [0.25, 1]`; `s = 1` whenever `D = 0` (task start, unmeasured
mastery) or `r_ema` is unmeasured or `r = 0`; `P_eff(1)` is bit-identical to
the parent operator; `P_eff(0.25)` keeps at least 25% of the projection so
the old-class protection is never removed. Since `apg_old_proj > 0` and
`Q_eff != 0` after the APG onset, `s < 1` changes the operator non-trivially.

## 3. Mechanism path and code mapping

New module `src/approach/h6_c136_arpr.py`:
`flag_enabled(cfg)` (`H6InvariantConfig.use_anchor_redundant_protection_
release`, `GLIA_H6_C136_ARPR=0` kill switch), `reset_task(owner, B)`,
`mastery_gate(D)`, `force_release(r_ema)`, `release_factor(owner)`,
`observe_batch(owner, base_loss, probe_cls, probe_kd)`,
`telemetry_record(owner, task)`.

Wiring (all flag-gated):

* `src/approach/bicyc_lebt_apg.py`
  * import `h6_c136_arpr`;
  * `pre_train_process`: after `super().pre_train_process(...)`,
    `reset_task(self, B)` with `B = len(trn_loader)`;
  * `_current_operator`: `_proj *= release_factor(self)` right after the
    separability exposure gain;
  * `post_train_process`: emit `telemetry_record(self, t)` via `_apg_emit`.
* `src/approach/bicyc_apg.py`: `train_backbone` calls
  `observe_batch(self, cls_loss, probe_cls, probe_kd)` after
  `total_loss.backward()` (the probes are the norms recorded by
  `_route_features` during backward).
* `src/approach/h6_invariant_ops.py`: appended `use_alternating_varpro`,
  `varpro_alt_rounds`, `use_anchor_redundant_protection_release`.
* `src/approach/glia61/config.py`: H6-AR entry turns them on.
* Development parent `src/approach/h6_c122_avp.py` (+ call sites in
  `bicyc_lebt.py`, `tests/test_h6_c122_avp.py`) ported verbatim as in
  C129-C134 (base C120 VPL alone collapses at 200ep: P0
  `-1.920/-11.465/-16.315`, P3 `-9.216/-11.300/-15.645`).
* `tests/test_h6_c136_arpr.py`: 9 contract tests.

## 4. Invariants

1. Flag off or `s = 1` -> parent operator bit-identical.
2. `s in [0.25, 1]`; `s = 1` when unmeasured (no probes, task start).
3. No task id, task count, protocol literal or future information: `r` comes
   from the current batch's own gradient probes (previous batch feeds the next
   operator, exactly like the rest of APG), `D` from the task's own CE
   trajectory.
4. Fail-closed on missing / non-finite probe or loss values.
5. Telemetry is write-only and never raises.
6. `B = batches per epoch` bounds `D` by the task's epochs (protocol-generic).

## 5. Verification Contract

Unit tests (`tests/test_h6_c136_arpr.py`):

* flag gating (env kill switch, None config);
* `mastery_gate`: 0 at D=0, `(10/20)^2 = 0.25` at D=10, 1.0 at D>=20, NaN/neg
  safe, strictly positive for any D>0;
* `force_release`: 1 at None/0, 0.5 at r=1, 0.1 at r=3, NaN -> 1;
* `release_factor`: 1 when unmeasured, 1 at D=0, exact formula at D=9 /
  r=0.98 in (0.8, 1), 0.5 at D>=20 / r=1, floor `S_MIN` at r=10, monotone
  decreasing in r;
* `observe_batch`: 10-epoch task -> `0 < D < 10`, `r_ema ~ 1`, `s < 1`,
  `release_n > 0`, telemetry `arpr_active >= 1`, `arpr_batches_delta >= 1`,
  `arpr_r_n_delta >= 1`, `arpr_s_mean_delta < 1`,
  `arpr_release_frac_delta > 0`, `arpr_proj_trace_delta_mean_delta > 0`;
  long 60-epoch sequence reaches `D >= 20`, `s <= 0.75`; missing probes keep
  the parent operator; NaN/Inf inputs fail closed; reset clears task state.

Server CPU verification (fresh precisely named remote dir per candidate, base
`git archive 5bfe64f6`, payload SHA256 verified, remote AST, new tests +
18-module regression, remote dir deleted): recorded in
`_evidence_evolve_C135_01_aa946dc4/server_test_C136_r1.json`.

## 6. Failure / falsification conditions

1. Inert / miswired: `arpr_active == 0` or `arpr_batches_delta == 0` or
   `arpr_r_n_delta == 0` or `arpr_release_frac_delta == 0` on any cell, or the
   `s == 1` path differs from the parent operator.
2. Untestable: at 200ep `arpr_r_ema_delta < 0.3` or
   `arpr_release_frac_delta == 0` on every LEBT-active task.
3. Premise false: release active (`arpr_s_mean_delta < 0.75` on late tasks)
   without late-hop newborn diagonal improvement relative to C122/C131 200ep,
   or without the expected CE-gradient restoration.
4. Harmful: any of the six 10ep signed deltas <= 0, or 10ep coverage
   P0 < 8/10 / P3 < 16/20; or `d_F_last <= 0` at 30ep/200ep without a coverage
   gain.

## 7. Experimental plan (Controller-scheduled; Worker runs no GPU training)

* 10ep seed 0 (P0, P3) — screen: guard requires `arpr_active >= 1`,
  `arpr_batches_delta >= 1`, `arpr_r_n_delta >= 1`,
  `arpr_release_frac_delta >= 0.01`, `arpr_proj_trace_delta_mean_delta >=
  0.0001`; performance gate requires six signed deltas > 0 and coverage
  P0 >= 8/10, P3 >= 16/20.
* 30ep seed 0 — confirmation: `g ~ 1`, `s ~ 0.5` on late tasks.
* 200ep seeds [0,1] — final: all six 2-seed mean deltas > 0 and per-seed
  terminal coverage P0 >= 8/10, P3 >= 16/20; read `arpr_r_ema_delta`,
  `arpr_s_mean_delta`, `arpr_release_frac_delta`,
  `arpr_proj_trace_delta_mean_delta` against the APG grad_cls/grad_distill
  norms and the per-task diagonal profile (P3 t14..t19).
* Stop conditions: guard failure, any 10ep delta <= 0, coverage shortfall.

## 8. Independence from C135 (delivered in the sibling worktree)

C136 intervenes on the **acquisition-channel gradient routing** (the APG
old-class projector coefficient; no state write change), C135 on the **state
side** (the boundary second-moment write; no gradient change). Different
causal explanations (redundant double protection once the anchor dominates vs
hop-cumulative curvature blur of the stored covariance), different
mathematical objects (`P_eff(s)` vs `Sigma_lin` blend), different activation
paths (per-batch feature-gradient operator vs boundary moment write) and
different falsifiers (`arpr_*` force ratio / release telemetry vs `lct_*`
geometry telemetry). The two candidates do not depend on each other and are
not combined before independent formal experiments.

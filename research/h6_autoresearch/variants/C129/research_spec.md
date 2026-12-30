# C129 MGBR — mastery-gated release of the routed anchor's raw-coordinate bypass

## 0. Task context and scope

- Task: `evolve_C129_01_a9a7d379` (dual-variant bundle, variant A = `C129`,
  variant B = `C130`), generation 1, claim-time base tree
  `1777e158cfc149dffdb0fcc2ee85b1e460b0f959` (= C120 `98630fa47059` + harness
  sync).
- Failed reference: C128 SRDH (`443217c7f49f`, 200ep two-seed
  ALGORITHM_GATE_FAILED, coverage 6/10, 5/10 P0 and 10/20, 11/20 P3 with all
  six signed deltas positive: P0 +0.285/+1.081/+0.830, P3 +0.790/+0.487/+4.175).
  Sibling C127 R2V (`d28ebcdc2423`) failed the 10ep compliance guard
  (GUARD_FAILED, `mechanism_evidence`): its declared counters `r2v_active`,
  `r2v_queries_delta` were absent from `diag_counts` and its 10ep canonical
  metrics are bit-identical to C122 -> the mechanism never executed.
- Base re-instatement (documented, not part of this candidate's scientific
  claim): the worktree base is C120 + harness because the task's
  `worktree_base_ref` excludes `stage200_failed` checkpoints, while the
  development lineage is C122 (AVP, `4befe30fe9cf`, 10ep formal pass P0 10/10,
  P3 16/20; 30ep Channel-B pass P0 9/10, P3 12/20; 200ep fail) and C128
  (C122 + SRDH).  C122's AVP (`h6_c122_avp.py`, its two `bicyc_lebt.py` call
  sites, `use_alternating_varpro` / `varpro_alt_rounds`, the H6-AR config
  entry and `tests/test_h6_c122_avp.py`) is ported verbatim from
  `ar/C122-10ep` so that C129 is evaluated on the C122 10ep/30ep-passing
  lineage; the new mechanism below is the only difference claimed as C129's
  contribution.
- Manual research requirements: none (`task.manual_research` absent).
- Suggested direction clue: direction A (`a_map_continuity`, binding: false).
  This candidate is training-side (routed anchor gradient) and does not follow
  the clue; the direction is chosen from the 200ep failure evidence.

## 1. Problem and source-level facts

The C122/C128 lineage passes 10ep (P0 10/10, P3 16/20) and 30ep (Channel B)
and fails the 200ep gate on a *hop-growing newborn acquisition deficit*: the
per-task diagonal delta `I_t = diag_cand[t] - diag_B0[t]` is positive on the
pre-LEBT tasks and turns negative exactly at the LEBT onset, deepening with
the task index:

- C128 200ep P0 s0 `I_t`: t0..t4 = +0.1, +2.5, +1.1, +1.9, +2.3 (pre-LEBT),
  t5..t9 = -0.4, -3.6, -3.3, -4.5, -3.3 (LEBT-active).
- C128 200ep P3 s0 `I_t`: +0.6, +0.8, -4.4, +0.8, +1.8, then -2.0 (t5), -5.0,
  ..., -8.8 (t13), -9.6 (t14), -14.0 (t15), -12.6, -11.8, -18.4, -13.0 (t19).
- C128 30ep P3 s0 `I_t`: late tasks are +3.0 (t14), +6.0, +6.4, +1.0, +7.4,
  +3.2 (t19) - the collapse has no 30ep analogue.
- The same runs have a large retention surplus: C128 200ep mean_R P0 +1.03,
  P3 +8.05 (F_last +0.83 P0, +4.18 P3).

Source facts (base `1777e158c`, read directly):

1. **Deployed readout.** `fsccl74/run_h6_reset.py:patch_eval_official()`
   replaces `bicyc_lebt.Appr.eval` with a wrapper that calls
   `super(bicyc_lebt.Appr, self).eval` (-> `bicyc.Appr.eval`) whenever
   `lebt_active` is true.  The deployed readout on all tasks is therefore the
   official L2-normalised Mahalanobis discriminant with C074 TTFC two-view
   averaging; `bicyc_lebt.Appr._evaluate_raw_gate` is dead code in the official
   runner (this also explains C127's empty op: its hook sat in the bypassed
   method).
2. **Routed anchor.** On LEBT-active tasks `_distill_routed` builds
   `D_g = ctl.wrap(distiller, "D")` with
   `LEBTSpectralTransport.forward(x) = x + (net(x) - x) @ P_D`
   (`lebt_controller.py:433-448`), `P_D = (U_old * M_D) @ U_old^T`,
   `M_D = floor_D + (1-floor_D)*core + bridge_D*bridge` with `floor_D=0.15`,
   `bridge_D=0.55` (`lebt_controller.py:1017-1031`).  Its input Jacobian is
   `dD_g/dx = (I - P_D) + J_D P_D`: on the complement of the 8-12-dimensional
   old-class discriminative subspace (`M_D ~ 0.15`) the map is 85% identity and
   the anchor `L_new2old = mean ||D_g(z_new) - z_old||^2` (weight
   `lambda_bi = 2.95`) directly pins `z_new` to `z_old` with stiffness
   ~(1-0.15)*2.95 ~ 2.5.
3. **Pre-LEBT contrast.** For t < 5 `_distill_bidirectional_raw` uses the
   official `distill_bidirectional`: `D` is a free MLP without the spectral
   bypass, and the pre-LEBT diagonal deltas are positive at 200ep.
4. **CE saturation.** `criterion = CE(local_C, S, device)` is a task-local
   `Linear(64, local_C)` head (5 or 10 outputs) trained on the current task
   only; with `lr = 0.01` (t>0), batch 256 and `nepochs` in {10, 30, 200} the
   task-local CE saturates early, after which the CE feature gradient decays
   while the raw-coordinate anchor gradient (which grows with feature scale)
   does not.
5. **Budget scaling.** 200ep gives 6.7x more optimizer steps per task than
   30ep; the only budget-dependent quantity that grows monotonically with
   `nepochs` in this direction is the *post-saturation* training duration.

## 2. Hypothesis (falsifiable)

**H_MGBR.** The hop-growing newborn acquisition collapse at long budgets is
driven by the *post-saturation dominance of the routed anchor's raw-coordinate
identity bypass*.  After the task-local CE saturates, the backbone's only
non-vanishing objective on LEBT-active tasks is `L_new2old`, whose routed map
`D_g` has the explicit bypass Jacobian `(I - P_D)` pinning `z_new` to `z_old`
on ~52 of 64 dimensions.  The longer the budget, the longer the backbone sits
in this anchor-dominated regime and the more the newborn task's features are
pulled back into the old coordinate frame, so its prototypes crowd the
(old-class saturated) discriminative subspace and newborn test queries are
captured by old prototypes.  Releasing *only the bypass Jacobian* progressively
as a function of the task's own *mastery-integrated* training time
`D = sum_b mu_b / B` (a pure function of the observed CE loss) keeps the pin
at full strength during acquisition (where C045/C083 show it is load-bearing)
and removes it only in the post-saturation phase; the dose is exactly 1 while
`D <= D_start = 8` (dead zone), so the short-budget regime is a bit-identical
no-op.

**Why this is not C045 / C083 / C064 / C128.**

- C045 detached the bypass gradient at *all* times (`D_g^bd` with gradient
  `P_D` only) and failed the 10ep screen (P0 9/10, P3 14/20, P3 d_F_last
  -1.00): removing the pin during acquisition is harmful.
- C083 (DSR) added the current task's online discriminant subspace `Q` to
  `P_D` at all times and failed 10ep (P0 8/10, P3 13/20).
- C064 ramped the KD dose *up* over the task (0.5 -> 1.0) and failed 10ep
  (P0 6/10, P3 15/20); C129 is the opposite temporal profile and is gated by
  a *state* variable (CE mastery), not by an epoch fraction.
- C128 SRDH scaled the whole KD block by `clip(sqrt(E_ref/E_ema), 0.1, 1.0)`
  at all times as a function of the feature-scale drift; at 30ep its dose was
  *smaller* (P0 ~0.56, P3 ~0.28) than at 200ep (P0 ~0.80, P3 ~0.44) yet 30ep
  was healthy and 200ep collapsed, so the feature-scale dose is not the
  binding channel.  C129 touches neither the loss value nor the P_D part of
  the anchor, and its signal is CE mastery, not feature scale.

## 3. Mathematics

Let `l_b` be the task-local CE loss of batch `b` (detached scalar), `B` the
number of batches per epoch (`len(dataset) // batch_size`, matching the
`drop_last=True` training loader), and

    l_ema <- 0.95 * l_ema + 0.05 * l_b        (initialised at the first batch)
    l_ref  = mean_{b in epoch 0} l_b          (frozen after B batches)
    mu_b   = clamp(1 - l_ema / l_ref, 0, 1)   (task mastery in [0, 1])
    D      = sum_b mu_b / B                   (mastery-integrated epochs)
    m(D)   = 1                                         if D <= D_start
           = clamp(1 / (1 + ((D - D_start)/D_scale)^2), m_min, 1)  otherwise

with `D_start = 8`, `D_scale = 20`, `m_min = 0.2`.

The routed distiller is replaced by the straight-through gated map

    D_g^m(x) = D_g(x) + (m - 1) * (x - detach(x)) @ (I - P_D) ,

so `D_g^m(x) = D_g(x)` exactly in the forward pass (`x - detach(x) = 0`) and

    dD_g^m/dx = [(I - P_D) + J_D P_D] + (m - 1)(I - P_D) = m (I - P_D) + J_D P_D .

Parameter gradients `dD_g^m/dtheta_D = J_D P_D` are unchanged (the
straight-through term carries no parameters).  The anchor gradient reaching
the backbone is therefore

    d/dz_new [ lam_bi * mean ||D_g^m(z_new) - z_old||^2 ]
      = (2 lam_bi / N) * [ m (I - P_D) + P_D J_D^T ] (D_g(z_new) - z_old) ,

i.e. the raw-coordinate pin is scaled by `m` while the learned
discriminative-subspace anchor (`P_D` part) and every other term (CE, loss_ac,
angular SCC `lambda_pair`, cycles, boundary refit, state write, readout) are
untouched.  Properties:

1. `D <= D_start => m = 1` and `gate_map` returns the parent object itself:
   the 10ep path is bit-identical to the C122 parent.
2. `m` is monotone non-increasing in `D`, bounded below by `m_min = 0.2`.
3. No task index, class count, protocol literal, future information or label
   enters beyond the training CE loss already computed; `l_ref` is the task's
   own first-epoch loss, so the dose is defined identically for any task
   granularity and any budget.
4. Budget behaviour: at 10ep `D ~ 6-8` (dead zone, `m = 1`; even if `D`
   overshoots by 1-2 epochs, `m > 0.99`); at 30ep `D ~ 22-27` (`m ~ 0.5-0.6`
   late in the task); at 200ep `D ~ 150-190` (`m -> 0.2` for the last ~85% of
   the task).

## 4. Mechanism path and code mapping

New module `src/approach/h6_c129_mgbr.py`:

- `flag_enabled(cfg)` (`use_mastery_gated_bypass_release`, `GLIA_H6_MGBR=0`
  kill switch), `reset_task(owner, B)`, `update(owner, base_loss, bypass_dim)`,
  `dose_from_mastery(D)`, `bypass_dimension(P_D) = S - tr(P_D)`,
  `GatedBypassMap`, `gate_map(base, P_D, m)`, `telemetry_delta`,
  `telemetry_record`.

Wiring in `src/approach/bicyc_lebt.py`:

- `from approach import h6_c129_mgbr`.
- `pre_train_process`: after the LEBT build, reset the per-task mastery state
  with `B = len(dataset) // batch_size` (flag-gated, try/except).
- `_distill_routed`: after the `t == 0 or P_A is None` early return and
  before `D_g` is built, call `update(self, base_loss, bypass_dimension(P_D))`
  and wrap `D_g = gate_map(D_g, ctl.P_D, m)` when `m < 1` (flag-gated).
- `create_distributions`: emit one `h6_c129_mgbr` telemetry record per task
  through `self._apg_emit` (flag-gated, try/except).

Config: `H6InvariantConfig.use_mastery_gated_bypass_release: bool = False`
(appended last); `glia61/config.py` H6-AR entry sets it `True` (H6-AR only).

## 5. Invariants

- Forward value of `D_g^m` equals `D_g` bit-for-bit for every `m`; at `m = 1`
  the parent object is used directly.
- No new parameters, buffers or state written into the stored Gaussians; no
  readout, boundary refit or transport change.
- The pre-LEBT path (`t < 5`), legacy variants and every non-H6-AR config are
  untouched (flag default False).
- Telemetry is diagnostic only; failures are caught and printed, never raised.

## 6. Verification Contract (CPU, tests/test_h6_c129_mgbr.py)

- T1 flag gating (H6-AR only; env kill switch; None/other variants False).
- T2 dose law: exact 1 in the dead zone; 0.5 at `D = D_start + D_scale`; floor
  `m_min`; monotone non-increasing.
- T3 mastery update: first-epoch reference capture over B batches; 10ep-like
  schedule stays exactly `m = 1`; 200ep-like schedule reaches the floor and
  emits `release_frac > 0.5`.
- T4 gated map: forward bit-identical; input Jacobian `m(I-P_D) + J_D P_D`
  (autograd vs closed form); difference to parent is exactly `(1-m)(I-P_D)`;
  distiller parameter gradients identical to parent.
- T5 `gate_map` identity at `m = 1`, wrap at `m < 1`, `bypass_dimension`.
- T6 telemetry numeric fields and delta reset.
- T7 source wiring (import, reset, update, gate, emit, config, dataclass).

## 7. Falsification and failure conditions

- Inert/miswired: `mgbr_active == 0` or `mgbr_batches == 0` on any cell, or
  the flag-off path differs from the parent.
- Untestable: at 200ep `mgbr_release_frac_delta == 0` on every LEBT-active
  task (mastery-integrated epochs never exceeded the dead zone).
- Premise false: at 200ep `mgbr_dose_mean_delta < 0.6` (release active) while
  the late-hop newborn diagonal delta profile does not improve relative to the
  C122/C128 base.
- Harmful: any of the six 10ep signed deltas <= 0, or 10ep coverage P0 < 8/10
  / P3 < 16/20; or retention collapse at 30ep/200ep (`d_F_last` strongly
  negative); or the 30ep Channel-B tail condition lost without a coverage gain.

## 8. Experiment plan (Controller-scheduled; Worker runs no GPU training)

- Stages: 10ep seed 0 (screen), 30ep seed 0 (confirmation), 200ep seeds
  [0,1] (final acceptance), H6-AR variant, gates as in `task.gates`.
- Read first: `mgbr_active`, `mgbr_batches_delta`, `mgbr_mastery_epochs`,
  `mgbr_dose_mean_delta`, `mgbr_dose_min_delta`, `mgbr_release_frac_delta`,
  `mgbr_bypass_dim`.
- Success signature at 200ep: `mgbr_release_frac_delta > 0.5` on the late
  tasks and the per-task diagonal delta `I_t` on LEBT-active late tasks moving
  toward zero, lifting terminal coverage toward P0 >= 8/10 and P3 >= 16/20
  while keeping all six signed deltas positive.
- Stop/fail: any 10ep/30ep gate failure, or no newborn diagonal change with an
  active dose.

## 9. Risks and side effects

- Releasing the bypass could reduce retention; the release is bounded
  (`m_min = 0.2`) and only late in long tasks; the P_D anchor, the angular
  SCC term, the boundary transport and the readout remain untouched.
- If the C122 10ep screen is sensitive to any change, the dead zone
  (`D_start = 8`, quadratic onset) keeps the 10ep dose within 1% of 1.
- The mechanism relies on the LEBT-routed path being active from t >= 5
  (`GLIA_LEBT_START_TASK = 5` in FROZEN_H6_EFF); it is inert before that.

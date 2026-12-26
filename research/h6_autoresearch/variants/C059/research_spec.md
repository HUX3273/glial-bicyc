# C059 — PGST: Gauge-Free Prototype-Gram Shape-Consistent Boundary Transport

- Candidate ID: C059 (Candidate A of task `evolve_C059_01_0ad8ebff`, variant_index 0)
- Parent lineage: C015 (`7dfec3241f237c271ae61f773497d01d52c36b6f`); worktree base `2e38e36b2b41ec43a246f3e96da3530edc20f2a2` (`src/`, `tests/`, `fsccl74/` byte-identical to C015).
- Status: IMPLEMENTATION_READY (formal Gate adjudication belongs exclusively to Controller).

## 1. Problem and mechanism-level failure evidence

### 1.1 New canonical decomposition: cross-task interference, not within-task features, eats C015's gains

Canonical `acc_tag` is computed by `OfficialAppr.eval` (`src/approach/bicyc.py:681-714`), because
`fsccl74/run_h6_reset.py:81-101` (`patch_eval_official`) replaces `bicyc_lebt.Appr.eval` on
`lebt_active=True` stages with `super(lebt_mod.Appr, self).eval`, which resolves in MRO
`bicyc_lebt_apg.Appr(LEBTAppr, APGAppr)` to `bicyc.Appr.eval` (APG does not override `eval`).
That readout is `d_c(u) = (u_hat - v_c)^T P_c (u_hat - v_c)` with `u_hat = L2norm(f(x))`,
`v_c = L2norm(mu_c)`, `P_c = inv(norm_cov(shrink_cov(self.covs[c], 3)))`, `argmin_c d_c`.

Pairing `acc_tag-*.txt` with `acc_taw-*.txt` (task-aware `argmin` restricted to task `u`'s classes)
from the immutable run directories on the server and B0 reference `b0_10ep.json` / `b0_30ep.json`:

- P0 10ep seed0 (C015 `7dfec324` vs official B0 seed0 `73c97176`):
  `dtag = +1.44` decomposes as `mean dtaw = +2.35` plus `mean dgap = -0.91`, where
  `dgap = (tag_cand - taw_cand) - (tag_B0 - taw_B0)` is cross-task interference improvement.
  `dtaw > 0` on all 10 tasks, yet `dgap` is negative on 8 tasks; the thin/negative coverage tasks
  are exactly those whose within-task gain is cancelled by cross-task interference:
  t9 `dtaw=+0.9, dgap=-2.9 -> dtag=-2.0`; t8 `+2.8, -2.4 -> +0.4`; t7 `+2.0, -1.8 -> +0.2`;
  t5 `+1.6, -1.9 -> -0.3`; t1 `+1.2, -1.2 -> 0.0` (exact tie counts for coverage under
  `h6_rules.py:188` `count(matrix[-1][i] >= B0[-1][i])`, but leaves zero margin).
- P3 10ep seed0: `dtag = +1.94 = dtaw (+3.98) + dgap (-2.04)`. The four negative terminal tasks
  are all cross-task-interference casualties with strongly positive `dtaw`:
  t8 `dtaw=+13.6, dgap=-14.4 -> dtag=-0.8`; t19 `+11.0, -13.6 -> -2.6`;
  t13 `+0.4, -2.4 -> -2.0`; t14 `+3.0, -5.4 -> -2.4`. Thin tasks t5 (`+7.8, -7.6 -> +0.2`) and
  t11 (`+8.8, -8.4 -> +0.4`) survive by <0.5 pp.
- 30ep seed0: P0 `dtag=+0.02 = dtaw(+0.14) + dgap(-0.12)` (t6 `dtaw=+2.0, dgap=-4.2 -> -2.2`;
  t5 `+0.9, -2.1 -> -1.2`); P3 early pre-onset tasks t1..t5 have
  `dtaw = [-0.2, 0.0, +2.2, -0.6, -0.6]` (within-task separability not degraded) yet
  `dgap = [-3.2, -4.0, -2.4, -1.4, -1.0]` (`dtag = -3.4, -4.0, -0.2, -2.0, -1.6`, coverage 13/20).

### 1.2 Sibling failures C057 and C058 (task postmortem inputs) explained in one mechanism picture

- C057 (`123d95c8bcf1`, HRS, boundary LR milestones `(30,60,90)` -> fractional `0.3/0.6/0.9 * (nepochs//2)`):
  10ep seed0 failed badly: P0 `d_A_last=+0.13, d_A_inc=-0.5522, d_F_last=-1.23`, coverage 5/10;
  P3 `-1.29/-2.7465/-11.02`, coverage 8/20.
  - Its P3 `taw` stayed moderate (task 0 terminal `taw=55.2%` vs C015 `64.4%`, task 1 `51.6%` vs `56.2%`),
    while `tag` collapsed to `0.0%` and `0.6%` (`tag - taw` gap went from `-44.0` to `-55.2` on task 0).
  - Its `lebt_s0.jsonl` shows between-class scatter of stored means collapsing: `btr` at t=5 dropped to
    `185.8` (C015 `321.0`, identical pre-onset `wp=19.27`), and by t=19 `btr=110.6` (C015 `873.8`),
    SNR `0.3043` vs `0.4325`, `lebt_old_sig_trace_per_class=3.83` vs `21.27`.
  - Therefore C057's premise ("boundary refit is over-driven, so shrink its LR") is falsified: the boundary
    refit is actively **separating** stored prototype clouds in the new frame; starving its LR collapses
    between-cohort prototype geometry and produces cross-task crowding.
- C058 (`b7739d2f85a8`, OSCC, old-support frozen-D cycle penalty `w = 2.0/2.95 = 0.678`): 10ep
  deterministic `CANDIDATE_RUNTIME_ERROR` on all 9 infra attempts before the fast-fail fix (and attempt 9
  under uncapped retry): `torch.linalg_cholesky: input is not positive-definite` inside
  `safe_cholesky_pgq` line 152 (`pgq_state.py`) called from `_pgq.map_class` -> `_adapt_routed` line 1587
  at P3 task 7 (`leading minor of order 45`; P0 leading minor 48). Read-only forensic logs show:
  - `c058_support_cycle` penalty DID reduce its own residual (`cycle_res_final` 2–3x below warm every
    boundary: P3 t1 `4.485 -> 2.093`, t5 `37.716 -> 6.122`), so this is not an inert mechanism.
  - Yet warm residual exploded exponentially across boundaries: P3 `4.485 (t=1), 5.481, 8.806, 19.959,
    37.716 (t=5), 290.751 (t=6), 2749.178 (t=7)`. Between-scatter `btr` already at t=5 (after only four
    pre-LEBT unrouted refits!) jumped to `2410.7` on P3 (C015 `321.0`, 7.5x) and `741.0` on P0 (C015 `186.9`).
    By P0 t=8 `lebt_old_sig_trace` reached `330,923.8` vs C015 `761.9` (434x), so float32 `cov_spd` from
    `eigh` with `clamp_min(1e-6)` became numerically indefinite (`leading minor` failed at `cholesky`).
  - C058 began destroying pre-onset statistics from t=1: P3 task 3 eval telemetry already reported
    non-PD covariance (leading minor 26 of 64), TAg accuracy fell to 7.0% at task 4 (`forg=28.0%`), and
    kd loss surged from `26` to `299.8` at task 7 (`kd` epoch 0 on t7).
  - Root cause: penalizing unnormalized `||D_g(A(u)) - u||^2` with weight 0.678 on 4 fixed probes per old
    class fights the map's radial/scale gauge; the penalty is not scale- or translation-invariant, so
    reaching `D(A(u)) ≈ u` off current-task pair support inflates `A` and prototype/covariance scales.

## 2. Core hypothesis (C059 PGST)

**The boundary transport map `A_g` is constrained pointwise only on narrow current-task pairs, so its
off-support Jacobian warps the relative shape of the stored old-prototype constellation unevenly across
birth cohorts. This shape distortion (compression/folding of inter-prototype relations off pair support)
increases cross-task prototype interference (`dgap < 0`) in the unit-sphere readout even while `taw`
improves. Constraining ONLY the gauge-free internal Gram shape of `A_g(M_old)` toward `G(M_old)` —
invariant to global translation, global rotation and global scale — prevents off-support constellation
collapse/warping without opposing legitimate frame motion, reducing cross-task interference and lifting
terminal coverage on both protocols with one fixed weight.**

Why gauge-free invariance is the essential difference from failed anchors:
- Frame tracking requires `A_g` to translate (`+b`), rotate (`Q`) and anisotropically follow the live
  backbone. A pointwise anchor to `M_old` or to an external target forbids some of those motions.
- `G(Y) = Yc Yc^T / sum(Yc^2)` is exactly invariant under `Y -> s Q Y^T + t` (any nonzero scalar `s`,
  orthogonal `Q`, translation `t`). Hence PGST penalizes **only anisotropic shape distortion** of the
  prototype cloud and is mathematically blind to global translation, rotation and scale.

## 3. Mathematical variables and derivation

Let `M = old_means = self.means.clone()` at refit start, `M ∈ R^{n_old × S}` (`S=64`, `n_old >= 5` at `t>=1`).
`M` is detached. Define:
- `M_c = M - (1/n) 1 1^T M`, `E_M = sum_{i,j} M_{c,ij}^2` (= `tr(M_c M_c^T)`).
- `G_M = (M_c M_c^T) / E_M` (`n × n`, symmetric, `tr(G_M)=1`, `||G_M||_F^2 = D_G > 0` for non-collinear `M`).
- Map under refit: in `_adapt_unrouted_quadrature`, `map_fn = adapter` (unwrapped, identical to the map
  passed to `_pgq.map_class`); in `_adapt_routed`, `map_fn = A_g = ctl.wrap(adapter, "A")` (identical to
  `_pgq.map_class(..., A_g, ...)` and `L_old2new`'s map).
- At each refit step compute `Y = map_fn(M)` (row batch), `Y_c = Y - mean_rows(Y)`,
  `E_Y = sum(Y_c^2).clamp_min(1e-8)`, `G_Y = (Y_c Y_c^T) / E_Y`.

Loss added before `loss.backward()`:
```
L_PGST = w * L_shape,   L_shape = || G_Y - G_M ||_F^2 / D_G,   w = 2.0 (fixed for all protocols).
```
Properties (proved and unit-tested):
1. Non-negativity & finiteness: `L_shape >= 0`, zero iff `G_Y == G_M` (e.g. `Y = M`); no Cholesky, no
   matrix inverse, denominator `D_G` is a precomputed Python float constant (`>0`), `E_Y` clamped below.
2. Gauge invariance: `Y = s (M Q^T) + t` gives `Y_c = s M_c Q^T`, `G_Y = G_M` exactly for `s != 0`, `Q Q^T = I`.
3. Gradient null directions: by degree-0 homogeneity `G_Y(λ Y_c) = G_Y(Y_c)` and translation invariance,
   `<∇_Y L_shape, Y_c> = 0` and `Σ_n ∇_{Y_n} L_shape = 0` (verified to `<1e-4` relative in tests). The loss
   therefore exerts **pure shape-deformation torque** and cannot push global norm inflation (unlike C058).
4. Gradient direction w.r.t. map parameters: `∇_θ L_shape = 2 Σ_{i,j} (G_Y - G_M)_{ij} * ∂(G_Y)_{ij}/∂θ`
   (exact chain rule through `Y_c Y_c^T / E_Y`; entries of `G_Y - G_M` are signed, so pairs whose relative
   similarity dropped get pulled closer and pairs over-compressed in specific eigen-directions get spread).
   Total loss `L_refit = MSE(Y_pair, z_new) + α loss_ac + w_s L_aff + w L_shape` retains parent's pair fit,
   anti-collapse and affine anchor; only an additional relational constraint on `map_fn(M)` is added.

## 4. Cross-protocol stability argument

- No task index, protocol label, class count literal or seed-specific branch enters `L_shape`; it is a
  function of the set of stored prototype vectors `M` and the deployed map `map_fn`.
- The weight `w = 2.0` is a single dimensionless constant for P0 (10 classes/task, 9 boundaries), P3
  (5 classes/task, 19 boundaries) and 30/200ep. It was selected on **synthetic CPU toy chains only**
  (64-D synthetic Gaussians, no CIFAR data, no GPU): at `w=2.0` cross-task gap improved on both P3-like
  (`-14.69 -> -11.25 pp`, terminal tag `71.41% -> 79.81%`) and P0-like (`-8.39 -> -6.71 pp`, terminal tag
  `82.35% -> 82.65%`) settings, while `w=0.5` (noisy) and `w=8, 32` (over-constrains shape and impedes
  new-frame adaptation) were worse on both.
- Why P3 may benefit more from fewer per-hop shape folds: P3 transports more classes per hop cumulatively
  (up to 95 old classes by t=19) from narrow 5-class pair supports; `L_shape` applies over all `n_old(n_old-1)/2`
  prototype pairs (all cross-cohort pairs automatically included, with no cohort labels used).

## 5. Mechanism design and code map

- `src/approach/h6_c059_pgst.py` (new, pure helpers + context):
  `pgst_enabled`, `pgst_weight`, `gram_normalize`, `build_pgst_context`, `pgst_raw_loss`,
  `snapshot_params`, `pgst_add_loss` (adds `weight * L_shape`, on first call per boundary computes
  `torch.autograd.grad(weight*L_shape, param_list, retain_graph=True)` norm as `first_shape_grad_norm`,
  accumulates detached losses without per-step host sync), `pgst_finalize`.
- `src/approach/bicyc_lebt.py`:
  - `Appr._c059_start_boundary` (build ctx; under no_grad/eval compute `shape_loss_warm`; snapshot param
    list and initial parameter tensors; restore original training flag).
  - `Appr._c059_emit_boundary` (compute `pgst_finalize` and emit one JSON dict via `self._apg_emit` into
    `diag/apg_s0.jsonl`, event `"c059_pgst"`, fallback to `GLIA_DIAG_PATH` if `_apg_emit` absent; also stored
    in `self._c059_last_record`; wrapped in try/except so diagnostics never break training).
  - `_adapt_unrouted_quadrature`: ctx built after `_affine_support`; `pgst_add_loss(loss, adapter, ctx)`
    immediately before `loss.backward()`; `steps += 1` after `optimizer.step()`; emit after `adapter.eval()`.
  - `_adapt_routed`: ctx built right after `A_g = ctl.wrap(adapter, "A")` with `map_fn = A_g`;
    `pgst_add_loss(loss, A_g, ctx)` before `loss.backward()`; `steps += 1` after `optimizer.step()`;
    emit after `adapter.eval()` with `A_g`.
- `src/approach/h6_invariant_ops.py`: `H6InvariantConfig` appends
  `use_prototype_gram_shape_transport: bool = False` and `prototype_gram_shape_weight: float = 2.0`.
- `src/approach/glia61/config.py`: only `"H6-AR"` sets `use_prototype_gram_shape_transport=True`.
- `tests/test_h6_c059_pgst.py`: 10 CPU tests covering Verification Contract.
- Candidate card: `research/h6_autoresearch/candidate_cards/C059-impl.md`.

## 6. Invariants (what PGST never changes)

- `self.means`, `self.covs`, `self.covs_raw` update formulas and `_pgq.map_class` calls are untouched:
  after refit, QMC pushforward `mu_new = mean(A_g(X))`, `cov_new = shrink_cov(cov(A_g(X)), self.shrink)`
  executes parent code bit-for-bit; PGST affects state ONLY through the fitted `adapter` weights.
- Backbone training (`train_backbone`, `_distill_routed`, `L_new2old`, `L_cycle_*`, `L_pair`, `loss_ac`),
  LEBT masks `P_A`/`P_D` and `C_slow`, APG operator `P` / `P_old` / `exposure_gain` / `pold_w`, readout
  `covs_inverted` computation, `bicyc.py`, `official_metrics.py`, B0, optimizer/scheduler hyperparameters,
  `FROZEN_H6_EFF` (`2d93f81d...b287`) and all protected/pinned files are untouched.
- Flag off or non-H6-AR variant: `build_pgst_context` returns `None` before any forward/eval/RNG call;
  no extra forward, no mode change, no loss term -> bit-identical to parent (tested).

## 7. Verification Contract

CPU unit tests (`tests/test_h6_c059_pgst.py`, 10 tests) verify:
1. Gram unit trace, symmetry and invariance under `s, Q, t` (multiple `s` including negative).
2. Zero loss on identity and similarity maps; positive loss on anisotropic stretch and rank-1 collapse.
3. Gradient gauge nulls: `||Σ_n ∇_{Y_n} L||` and `|<∇_Y L, Y_c>| / (||∇_Y L|| ||Y_c||)` both `< 1e-4`.
4. H6-AR-only flag gating, default False on other variants/configs, `FROZEN_H6_EFF` sha256 unchanged,
   fail-safe `None` on zero/negative weight or `<2` prototypes.
5. `pgst_add_loss` activates parameter gradients (`first_shape_grad_norm > 0`) and reduces shape loss
   under 31 SGD steps on a non-trivial fixture.
6. PGST refit lowers off-support Gram shape distortion relative to `w=0` refit on the same narrow-support
   fixture while pair MSE remains bounded.
7. Full `_adapt_unrouted_quadrature` loop (real `QuadratureState`, real ridge affine teacher): exactly one
   `c059_pgst` record, `calls == steps == 8`, `first_shape_grad_norm > 0`, finite `means/covs`.
8. Full `_adapt_routed` loop with non-identity spectral `A_g` wrapper: `calls == steps == 8`, finite
   `shape_loss_final_eval` and `covs_raw` updated finitely.
9. Flag-off (`cfg=None` or flag False) bit-identity of `means`, `covs`, `covs_raw`, `_pgq.state_sha256()`.
10. Flag-on transport differs non-trivially from flag-off (`||Δ means|| > 1e-6`) on non-degenerate input.

Server independent-copy CPU verification: fresh remote dir per candidate/round, `git archive` of base
`2e38e36b...` + candidate payload only, SHA256 match on every payload file, local and remote AST parse,
10 new tests + 13 related regression modules (`test_h6_c015_support_pold_calibration`,
`test_h6_invariant_ops`, `test_r341_pgq`, `test_scope_inert`, `test_h6_affine_support`,
`test_h6_c009_separability_apg_exposure`, `test_r346_capsules`, `test_r342_1_readout_parity`,
`test_r352_readout_scope`, `test_official_metrics`, `test_apg_onset`, `test_apg_refresh_cadence`,
`test_r343_stage1_wiring` — 95 tests at base). No GPU and no formal training by Worker.

## 8. Falsification conditions

1. Mechanism inert or broken: missing `c059_pgst` record on any post-task-0 boundary in `diag/apg_s0.jsonl`,
   `calls != steps` or `calls == 0`, non-finite shape losses, `first_shape_grad_norm <= 0` (gradient not
   flowing into adapter), or non-H6-AR/flag-off runs emitting `c059_pgst` or deviating from parent.
2. Mechanism active (`calls>0`, finite losses, `first_shape_grad_norm>0`) yet off-support shape error
   `shape_loss_final_eval` stays large/unbounded or grows across hops, or `proto_rel_rms_shift` explodes.
3. Canonical 10ep seed0 (`task.gates`, v3_strict): any of six P0/P3 signed deltas `<= 0`, or P0 terminal
   coverage `< 8/10`, or P3 terminal coverage `< 16/20` (any tie with B0 in `A_last/A_inc/F_last` fails the
   strict `> 0` delta rule; coverage ties with B0 count). Specific margin watch: P0 t1/t7/t8 must stay
   `>= B0` (ideally `>= +0.3` pp margin) and t5/t9 improve or hold; P3 t5/t11 stay `>= B0` and t8/t13/t14
   should lift toward `>= B0`.
4. Cross-task causal prediction fails: candidate's `tag - taw` gap relative to B0 (`dgap`) does not improve
   (become less negative) on average on P0/P3 while `dtaw` gains are retained; or improvements come only
   from `taw` while `dgap` worsens further (same pattern as C015).
5. Long-horizon: if 10ep passes, 30ep seed0 must beat parent coverage (P0 > 5/10, P3 > 13/20) with all six
   signed deltas `> 0` and P0/P3 coverage `>= 8/10` and `>= 16/20` per real gate; 200ep seeds `[0,1]` mean
   deltas all `> 0` and each seed coverage `>= 80%`.

## 9. Formal experiment plan (Controller-owned; Worker never schedules or runs training)

- Identity: one candidate commit on top of worktree base `2e38e36b...` created by Controller from
  `variant_worktrees[0]`, `GLIA_H6_VARIANT=H6-AR`, `frozen_base_hash=2d93f81d...b287`, matched official
  B0 (`b0_10ep.json`, `b0_30ep.json`, `b0_200ep.json`, seed 0 for 10/30ep; seeds `[0,1]` for 200ep).
- `task.gates` / `stage_config.json` (live config read-only verified; matches prompt summary, no difference):
  - 10ep seed 0 `v3_strict`: P0/P3 all six signed deltas strictly > 0, terminal coverage P0 >= 8/10 and
    P3 >= 16/20 (`coverage = count(cand[-1] >= B0[-1])`), integrity OK.
  - 30ep seed 0 `v3_strict`: same criteria.
  - 200ep seeds `[0, 1]` `v3_strict`: six 2-seed mean signed deltas strictly > 0 and each seed coverage
    P0 >= 8/10, P3 >= 16/20.
- Mechanism diagnostics to audit per stage: `diag/apg_s0.jsonl` `event="c059_pgst"` count == number of
  boundaries (9 P0 / 19 P3 at 10ep/30ep), `pgst_applied=1`, `first_shape_grad_norm > 0`,
  `shape_loss_final_eval` trajectory vs `shape_loss_warm`, `proto_rel_rms_shift`; `diag/lebt_s0.jsonl`
  `lebt_old_between_trace` and SNR trajectories (must not collapse as in C057); canonical `acc_tag` and
  `acc_taw` decomposition `dtag = dtaw + dgap` to test the cross-task interference mechanism directly.

## 10. Candidate card marker

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Boundary refit constrains A_g only on narrow current-task pairs, warping the relative Gram shape of stored old prototypes off pair support and raising cross-task interference; adding a gauge-free (translation/rotation/scale invariant) centered trace-normalized Gram shape loss w*||G(A_map(M))-G(M)||_F^2/||G(M)||_F^2 with fixed w=2.0 to boundary refit preserves inter-prototype shape while leaving global frame motion free, reducing cross-task interference and improving terminal coverage on P0 and P3.", "falsifier": "If diag/apg_s0.jsonl lacks one c059_pgst record per boundary with enabled=1, calls==steps>0 and first_shape_grad_norm>0, or if 10ep seed0 fails any of the six signed deltas or coverage (P0<8/10, P3<16/20), or dgap (cross-task tag-taw gap change vs B0) does not improve, or 30ep coverage does not exceed parent (P0>5/10, P3>13/20), the hypothesis is falsified.", "activation_counts": ["apg", "lebt"], "effect_counters": {}} -->

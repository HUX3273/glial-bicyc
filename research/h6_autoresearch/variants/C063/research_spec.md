# C063 — Drift-Ratio Parameter Anchor (DRA) on the H6-AR backbone

Candidate A (`variant_candidates[0]` = C063, variant worktree `evolve_C063_01_e8315433_g1`,
base `8a1d211fdce9fe8b9b499ee66bae377091875ed4` = C015 `7dfec324` + harness sync).
Direction: autonomous (stability-channel audit of H6-AR); `task.candidate.direction_id=E`
is a non-binding clue and is not followed literally.

## 1. Problem and hypothesis

**Problem.** H6-AR (C015) passes the 10ep v3_strict screen (P0 +1.44/+0.469/+1.73,
coverage 8/10; P3 +1.94/+0.909/+0.74, coverage 16/20) and fails 30ep confirmation
(P0 +0.02/+0.268/-0.43, coverage 5/10; P3 +1.35/+0.346/+0.28, coverage 13/20).
The canonical decomposition over the whole lineage (C057-C062, C060 postmortems)
shows the recurring failure is cross-task interference: positive within-task
`taw` gains are cancelled by negative `dgap` on a small set of terminal tasks
(P0 t5/t9; P3 t8/t13/t14/t19), and the failure grows with per-task training
steps: at 30ep every LEBT-era task of C051 has a negative peak delta.

**Source-level gap.** Every stability mechanism in H6-AR lives in *feature or
state space*:

- the routed bidirectional distillation anchor `MSE(D_g(z_new), z_old)` and its
  cycles (`bicyc_lebt._distill_routed`);
- the LEBT spectral gates `P_A`, `P_D` (`lebt_controller.build`);
- the APG plastic-channel projector `P = 0.25(0.9I + 0.1 P_APG) + 0.75 P_old`
  (`bicyc_lebt_apg._current_operator`);
- the QMC-GC Gaussian state transport at each boundary
  (`bicyc_lebt._adapt_routed`, `pgq_state`).

No component bounds the **parameter-space displacement of the backbone between
two task boundaries**. Yet that displacement is exactly what the boundary map
`A_g` must model when it transports every stored old-class Gaussian into the new
frame, and what is re-estimated from a nonlinear pushforward at every one of the
5 (P0) or 15 (P3) hops. Because the backbone receives 190 steps/task at 10ep but
570 steps/task at 30ep under the same LR schedule, an unconstrained backbone can
drift 3x further per task at 30ep; the transport map is fitted on the current
task's paired features only and must extrapolate to the old-class support, so
its extrapolation error grows with the drift it has to model, and that error
compounds across hops.

**Hypothesis (DRA).** Cross-task degradation in H6-AR is driven by *compounding
backbone parameter drift*: each task's displacement `||theta_t - theta_{t-1}||`
is not bounded relative to the previous task's displacement, so a longer budget
(30ep/200ep) produces a larger frame change per boundary, larger off-support
error of `A_g`, and larger terminal coverage loss. Adding a **self-calibrated
quadratic anchor in parameter space** whose reference radius is the *observed*
relative drift of the immediately preceding task bounds the drift-growth ratio
`||Δtheta_t|| / ||Δtheta_{t-1}||` without any absolute radius, step-size or
task-index constant: sub-reference drift pays a proportionally small restoring
gradient, super-reference drift pays a restoring gradient comparable to the
clipped data gradient. This should shrink the per-boundary frame change, reduce
the transport's off-support extrapolation error and lift terminal coverage at
30ep while leaving 10ep behavior close to the parent.

## 2. Mathematical derivation

Notation. Let `theta in R^P` be the flattened backbone parameters
(`self.model.parameters()`, the ResNet-18 encoder). At the start of task `t`
write `theta^(t)` for the weights then in memory (`theta^(0)` is the random
initialization; `theta^(t)` for `t>=1` is the end-of-task `t-1` backbone, which
is also `old_model`'s backbone). Define the relative per-task drift

    r_t = || theta^(t) - theta^(t-1) ||_2 / || theta^(t-1) ||_2 ,   t >= 1

and the absolute reference displacement `d_t = r_t * || theta^(t) ||_2`
(computed at the start of task `t` from the stored `theta^(t-1)` and `theta^(t)`,
so `r_t` is the drift of the *just finished* task `t-1`; at `t = 1` this is the
drift from initialization to the end of task 0).

The candidate adds, only while the LEBT transport is active
(`self.lebt_active`), the penalty

    L_DRA(theta) = (rho / 2) * || theta - theta^(t) ||_2^2 / d_t

with the dimensionless stiffness `rho = 0.5`. The gradient is

    grad_theta L_DRA = rho * (theta - theta^(t)) / d_t .

Its norm at the reference displacement `||theta - theta^(t)|| = d_t` is exactly
`rho = 0.5`, i.e. half of the clipped data-gradient norm (`clip_grad_norm_`
clips the full `flat_params` gradient to 1.0), so the anchor is:
- **scale-free**: `rho` is a pure ratio to the optimizer's own gradient-clip
  scale; no absolute weight-space constant appears;
- **horizon-adaptive**: `d_t` is the observed drift of the previous task, so a
  budget that naturally drifts more gets a proportionally larger radius, while
  any *growth* of the drift ratio above 1 pays a restoring force proportional to
  `rho * (ratio - 1)`;
- **variance-reducing for the transport**: in the quadratic approximation
  around `theta^(t)` with data gradient `g`, the stationary displacement under
  the anchor is `d* = d_t * ||g|| / rho` (capped by the loss geometry), so
  super-reference displacement is compressed by roughly `1/(1 + rho/r)` at
  drift ratio `r`.

Why `rho = 0.5`: at the parent's own drift scale the anchor contributes half of
the (clipped) data-gradient magnitude, which is strong enough to change the
trajectory but cannot freeze the backbone (a task that would drift 2x the
reference faces a restoring gradient of ~1.0, comparable to the data term). The
value is fixed once, used identically on P0/P3 and all budgets; no sweep is
performed by the Worker.

Everything else is untouched: feature-space KD/cycle/pair losses, `loss_ac`,
LEBT masks `P_A/P_D`, APG operator and support prior, QMC-GC transport, readout
state and evaluator.

## 3. Mechanism path and code mapping

- `src/approach/h6_c063_drift_anchor.py` (new): `DriftRatioAnchor` with
  `observe_task_start(model, task)` (measures `r_t`, sets `d_t`, snapshots
  `theta^(t)`, resets counters), `penalty(model, active)` returning
  `0.5*rho*||theta-theta_prev||^2 / d_t` (None when inactive / no reference),
  and `state()` for telemetry. Pure PyTorch, no RNG, no data, no labels.
- `src/approach/h6_invariant_ops.py`: append `use_drift_ratio_anchor: bool =
  False` and `drift_anchor_rho: float = 0.5` to `H6InvariantConfig` (end of
  dataclass; legacy default off -> parent bit-identical).
- `src/approach/glia61/config.py`: enable `use_drift_ratio_anchor=True,
  drift_anchor_rho=0.5` on the `H6-AR` entry only (FROZEN_H6_EFF untouched,
  hash `2d93f81d...b287` unchanged).
- `src/approach/bicyc_lebt_apg.py`: construct the anchor in `__init__` when the
  flag is on; call `observe_task_start(self.model, t)` at the start of
  `pre_train_process` (after `super().pre_train_process`) and emit a
  `h6_c063_drift_anchor` record through `_apg_emit` with `task`, `drift`,
  `radius`, `prev_norm2`, `rho`; in `post_train_process` emit a task-end record
  with `penalty_calls`, `last_penalty`.
- `src/approach/bicyc_apg.py`: inside `train_backbone`'s batch loop, right
  before `total_loss.backward()`, add
  `total_loss = total_loss + anchor.penalty(self.model, active=lebt_active)`
  when the anchor exists. Guarded by `getattr(self, "_h6_drift_anchor", None)`
  so all other variants stay bit-identical.

Invariants:
- flag off (all non-H6-AR variants and legacy) -> attribute absent -> zero new
  ops, bit-identical arithmetic;
- the anchor never touches `criterion`, `distiller` or `adapter` parameters and
  never enters the feature gradient; it is added once per batch before clipping;
- `theta_prev` is a detached clone; no gradient flows through the reference;
- no task index, protocol label, future state, replay, labels, or held-out data
  enters `r_t` or `L_DRA`; `t` is used only for telemetry and to decide whether
  a reference exists.

## 4. Verification contract

1. Unit: `observe_task_start` measures the exact relative drift on a synthetic
   two-parameter model; `penalty` equals `0.5*rho*||Δθ||²/d_t` and its gradient
   equals `rho*Δθ/d_t`; `penalty` returns None when `active=False`, when no
   reference exists, or when `rho<=0`; reference is detached (`requires_grad`
   False) and parameter count change fails closed; `rho` gradient ratio at
   `||Δθ|| = d_t` is `rho` (checked numerically).
2. Wiring: with the H6-AR config flag on, `candidate_h6_config("H6-AR")` has
   `use_drift_ratio_anchor=True, drift_anchor_rho=0.5`; with flag off, all
   other configs (legacy, C015 etc.) have it False; `DriftRatioAnchor` exists on
   a stub object mimicking `bicyc_lebt_apg.Appr.__init__` construction path and
   the `bicyc_apg.train_backbone` hook calls `penalty(..., active=lebt_active)`.
3. CPU integration: a minimal fake `Appr` with the real methods (anchor
   observe + penalty) over 3 synthetic tasks shows non-zero `drift` at task 2,
   `radius == drift`, `penalty_calls > 0` only when active, and
   `last_penalty > 0`.
4. Remote CPU (server, fresh per-candidate dir, SHA256 manifest): AST of all
   changed Python files rc=0; new tests pass; 13 related regression modules
   pass.

## 5. Falsification conditions

1. Inert/telemetry: on every LEBT-active task the `h6_c063_drift_anchor`
   task-end record has `penalty_calls == 0`, or `radius` is None/<=0 at t>=2, or
   `last_penalty == 0` on all routed tasks; or `drift` is not strictly positive.
2. 10ep seed0 v3_strict fails any of the six signed deltas (P0/P3 x
   A_last, A_inc, F_last) or either coverage threshold (P0 <8/10, P3 <16/20).
3. 30ep seed0 fails any of the six signed deltas or either coverage threshold,
   or the candidate does not improve terminal coverage over the C015 parent
   (5/10 P0, 13/20 P3) while reducing `drift`/`radius`.
4. 200ep two-seed mean has any of the six signed deltas <=0 or either seed has
   terminal coverage <80% on P0/P3.
5. If the anchor is active and the measured per-task `drift` is *not* reduced
   relative to the parent's trajectory (i.e. the parameter-space displacement is
   unchanged), the mechanism did not execute as declared (invalid test).

## 6. Experimental plan (Controller-scheduled; Worker never runs training)

- Stage 1: 10ep seed0 v3_strict on P0 and P3 against matched B0-H6WEIGHT.
- Stage 2: 30ep seed0 confirmation.
- Stage 3: 200ep seeds [0,1] final acceptance.
- Mechanism diagnostics to read before accuracy: `apg_s0.jsonl` records with
  `event == "h6_c063_drift_anchor"` (per task: `drift`, `radius`,
  `prev_norm2`, `penalty_calls`, `last_penalty`); expect `penalty_calls > 0` on
  every routed task, `drift` finite positive, `last_penalty` finite positive.
  `lebt`/`apg`/`pgq` counters must remain non-zero (activation counters).
- Expected canonical pattern: terminal deltas on LEBT-era tasks (P0 t5..t9,
  P3 t5..t19) improve at 30ep relative to C015; newest-task diag should not
  drop below parent by more than noise; F_last must stay strictly better than
  B0 (positive signed delta).
- Stop/fail rule: any falsification condition above stops the candidate at that
  stage; no seed/budget/gate change is allowed.

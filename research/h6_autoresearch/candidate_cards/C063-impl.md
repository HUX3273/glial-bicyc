<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "H6-AR's stability mechanisms are all feature/state-space; a self-calibrated quadratic parameter-space drift-ratio anchor on the backbone (L_DRA = rho/2 * ||theta - theta^(t)||^2 / d_t, d_t = r_t ||theta^(t)||, r_t = ||theta^(t)-theta^(t-1)||/||theta^(t-1)||, rho = 0.5), active only while LEBT transport is active, bounds compounding per-task backbone drift relative to the observed previous-task drift and reduces boundary transport extrapolation error and 30ep terminal coverage loss.", "activation_counts": ["lebt", "apg", "pgq"], "effect_counters": {}, "falsifier": "If every LEBT-active task emits h6_c063_drift_anchor task_start/task_end records with finite positive drift and radius, penalty_calls > 0 and last_penalty > 0, yet 10ep seed0 v3_strict fails any of the six P0/P3 signed deltas or terminal coverage (P0 < 8/10, P3 < 16/20), or 30ep seed0 fails any gate or terminal coverage does not exceed the C015 parent (P0 5/10, P3 13/20), the hypothesis is falsified. Missing or zero candidate telemetry means the mechanism did not execute (invalid test)."} -->

# C063 — Drift-Ratio Parameter Anchor (DRA) on the H6-AR backbone

- **Candidate:** `C063` (variant A, `variant_candidates[0]`), worktree
  `evolve_C063_01_e8315433_g1`, base `8a1d211fdce9fe8b9b499ee66bae377091875ed4`
  (C015 `7dfec324` + harness sync).
- **Kind:** evolve (parent C015; failed siblings C061, C062).
- **Direction:** autonomous stability-channel audit; the `direction_id=E` clue
  ("APG long-horizon readout exposure and interaction with the A-map") is
  non-binding and not followed literally.

## 1. Failure context (C061 / C062) and the gap this candidate targets

C061 (reciprocal A/D routing basis `U_new := U_old`) and C062 (unit-sphere
class-centre scatter for `U_old`) both failed the 10ep v3_strict screen
(C061: P3 d_F_last -1.29, P0 5/10, P3 13/20; C062: P3 12/20, P0 9/10). Both
were spatial basis edits on the LEBT old-space geometry. Across the whole
C016-C062 lineage every candidate touched a feature-space mask, readout
covariance, anchor geometry or boundary-adapter optimizer; the recurring
failure is a cross-task terminal-coverage deficit that grows with budget
(C015 10ep pass -> 30ep P0 5/10, P3 13/20; C051 30ep P0 LEBT-era diag deltas
all negative).

Source audit of H6-AR shows a structural gap: **no component bounds the
backbone's parameter-space displacement between task boundaries.** All
stability lives in feature/state space (routed bidirectional distillation
`bicyc_lebt._distill_routed`, LEBT masks `P_A/P_D`, APG projector, QMC-GC
transport). Yet the boundary map `A_g` is fitted on the current task's paired
features and must extrapolate to the stored old-class Gaussian support; the
larger the per-task backbone drift, the larger the extrapolation error, and it
is re-estimated at every hop (5 on P0, 15 on P3; 570 steps/task at 30ep vs 190
at 10ep). No prior candidate (C001-C062) added a parameter-space anchor.

## 2. Hypothesis and mathematical derivation

Let `theta` be the flattened backbone parameters and `theta^(t)` the weights at
the start of task `t` (`theta^(0)` init; `theta^(t)` is also `old_model`'s
backbone for task `t`). Define the relative drift of the just-finished task and
its absolute reference displacement

```
r_t = ||theta^(t) - theta^(t-1)||_2 / ||theta^(t-1)||_2 ,
d_t = r_t * ||theta^(t)||_2 .
```

During task `t`, only while `lebt_active`, add to the training loss

```
L_DRA(theta) = (rho / 2) * ||theta - theta^(t)||_2^2 / d_t ,   rho = 0.5 .
```

Gradient: `grad_theta L_DRA = rho * (theta - theta^(t)) / d_t`. At the
reference displacement `||theta - theta^(t)|| = d_t` its norm is exactly `rho
= 0.5`, i.e. half of the clipped data-gradient norm (`clip_grad_norm_(flat_params,
1.0)` clips the full parameter gradient to 1.0). So `rho` is a pure ratio to
the optimizer's own clip scale (scale-free in weight space), and the radius
`d_t` is the observed drift of the previous task (horizon-adaptive, no
absolute constant). In the quadratic model with data gradient `g`, the
stationary displacement is `d_t ||g|| / rho`, so drift above the reference is
compressed by roughly `1/(1 + rho/r)` at ratio `r = ||Δtheta||/d_t`, while
sub-reference drift pays only `rho * r`.

The anchor is added once per mini-batch before `total_loss.backward()` and
before clipping; it never touches criterion/distiller/adapter parameters, the
feature-space losses, masks, transport or readout.

## 3. Mechanism design and code mapping

- `src/approach/h6_c063_drift_anchor.py` (new): `DriftRatioAnchor`
  (`observe_task_start`, `penalty`, `state`). Pure PyTorch, no RNG, no data.
- `src/approach/h6_invariant_ops.py`: appended `use_drift_ratio_anchor: bool =
  False`, `drift_anchor_rho: float = 0.5` to `H6InvariantConfig`.
- `src/approach/glia61/config.py`: `H6-AR` entry enables
  `use_drift_ratio_anchor=True, drift_anchor_rho=0.5` only
  (`FROZEN_H6_EFF` untouched).
- `src/approach/bicyc_lebt_apg.py`: construct the anchor in `__init__`;
  `observe_task_start(self.model, t)` and a `h6_c063_drift_anchor`
  (`phase="task_start"`) record in `pre_train_process`; a `task_end` record
  (`penalty_calls`, `last_penalty`) in `post_train_process`.
- `src/approach/bicyc_apg.py`: in `train_backbone`, guarded
  `total_loss = total_loss + anchor.penalty(self.model, active=lebt_active)`
  right before `total_loss.backward()`.
- `tests/test_h6_c063_drift_anchor.py`: 8 CPU tests (exact drift measurement,
  penalty value/gradient, gradient norm = rho at reference displacement,
  inactive paths, detached reference and fail-closed parameter count, 3-task
  loop, H6-AR-only config, `post_train_process` emit, source wiring).

## 4. Invariants

- flag off -> `_h6_drift_anchor is None` -> hooks are no-ops -> parent
  arithmetic bit-identical for legacy/other variants;
- reference `theta^(t)` is detached; no gradient through the reference;
- anchor uses only stored parameter snapshots and `lebt_active`; no task
  index, protocol label, future information, replay, labels or held-out data;
- parameter-count mismatch raises `RuntimeError` (fail closed).

## 5. Verification contract and results

- Local AST: all 6 changed Python files parse (rc=0); `scientific_fields.json`
  parses.
- Local CPU math subset (8 tests, torch 2.15 cpu): 8/8 OK.
- Server CPU round `r1` (independent fresh dir `/tmp/h6_c063_e8315433_c063_r1`,
  base `git archive 8a1d211f`, 11 payload files, per-file SHA256 mismatches =
  0): AST rc=0; new tests `tests.test_h6_c063_drift_anchor` 8/8 OK (rc=0);
  13-module related regression 95/95 OK (rc=0); remote dir removed (rc=0).
  Evidence: `_evidence_evolve_C063_01_e8315433/server_test_C063_r1.json`.
- Final round re-verified after this card update (`server_test_C063_final.json`).

## 6. Predicted effects

- **P0:** LEBT-era terminal deltas (t5 -0.3, t7 +0.2, t8 +0.4, t9 -2.0) improve
  while all six signed deltas stay > 0 and coverage stays >= 8/10; newest-task
  diag must not drop.
- **P3:** 15 hops compound more; weak terminal tasks (t8 -0.8, t13 -2.0,
  t14 -2.4, t19 -2.6) move toward zero with coverage >= 16/20.
- **Long horizon:** the drift ratio is re-measured every task, so the anchor
  binds more at 30ep (3x steps/task); expect 30ep coverage above the C015
  parent (5/10, 13/20) with F_last still strictly better than B0.

## 7. Falsification conditions

1. Any LEBT-active task lacks `h6_c063_drift_anchor` records, or has
   `penalty_calls == 0` / `last_penalty == 0`, or `drift`/`radius` missing or
   non-positive at t >= 2 (invalid test, not a falsification).
2. 10ep seed0 v3_strict fails any of the six signed deltas or coverage
   (P0 < 8/10, P3 < 16/20).
3. 30ep seed0 fails any gate or coverage does not exceed the C015 parent
   (P0 5/10, P3 13/20) while drift is reduced.
4. 200ep two-seed mean has any signed delta <= 0 or either seed coverage < 80%.
5. Anchor active but measured drift not reduced relative to the parent.

## 8. Research notes

No historical candidate measured parameter-space drift; the radius is
self-calibrated from the observed trajectory rather than a literature constant.
`rho = 0.5` is fixed once for both protocols and all budgets (no sweep).
Claimed scope is the LEBT-active regime (t >= 5); pre-LEBT tasks remain
bit-identical to C015. Formal experiments (10ep/30ep/200ep) are scheduled only
by the Controller; nothing here is a Gate claim.

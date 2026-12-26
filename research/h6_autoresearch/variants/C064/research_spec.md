# C064 — Within-task temporal separation of the LEBT distillation anchor (KD ramp)

Candidate B (`variant_candidates[1]` = C064, variant worktree `evolve_C063_01_e8315433_v2_g1`,
base `8a1d211fdce9fe8b9b499ee66bae377091875ed4` = C015 `7dfec324` + harness sync).
Direction: autonomous (stability-plasticity temporal allocation audit); the
`direction_id=E` clue is non-binding and not followed literally.

## 1. Problem and hypothesis

**Problem.** H6-AR (C015) passes the 10ep v3_strict screen (P0 8/10, P3 16/20,
six deltas positive) and fails 30ep (P0 5/10, P3 13/20, P0 d_F_last -0.43).
The canonical decomposition over C015-C062 shows that the recurring deficit is
a *peak* (acquisition) deficit on LEBT-era tasks: H6-AR buys retention but
pays it back in plasticity where the old-class set is large (R115/R116/R123
legacy analyses: the entire remaining per-task gap is the negative peak
deficit; the transport trades retention on early tasks for peak on late tasks;
C051 30ep P0 diag deltas on t5..t9 are all negative: -0.4, -3.3, -0.4, -1.4,
-1.2). The newest task has no forgetting component, so its terminal deficit
(P0 t9 -2.0, P3 t19 -2.6 at 10ep) is purely acquisition.

**Source-level observation.** In `bicyc_lebt._distill_routed` the routed
bidirectional distillation term (`lam_bi*(L_new2old+L_old2new) +
lambda_cycle*(cycles) + lambda_pair*pair`) is applied at constant relative
strength from the very first optimizer step of every LEBT-active task. At that
moment the backbone still equals `old_model`, the distiller and adapter MLPs
are freshly initialised (random), and the learning rate is at its largest
(0.01 for t>0, decaying 10x at 0.3/0.6/0.9 of the epochs). The KD feature
gradient therefore competes with the new-task CE gradient exactly during the
high-LR acquisition phase, even though the boundary adapter `A_g` is refitted
from scratch after training and the stored prototypes are transported after
training. Conversely, in the late low-LR phase the relative KD/CE weight is
still the same constant.

**Hypothesis (KDR).** The acquisition cost of the LEBT stability anchor is a
*within-task temporal allocation* problem: the anchor should be weak while the
new task forms its own discriminative directions (early high-LR epochs) and
full strength when the representation is consolidated before the boundary
(late epochs). Scaling the whole routed KD term by a parameter-free linear
epoch ramp `m(e) = 0.5 + 0.5 * e/(N-1)` (half strength at epoch 0, full
strength at the final epoch) separates acquisition and consolidation in *time*
rather than in *space* (the spatial-subspace release family C010/C024/C040/
C052/C061/C062 has failed repeatedly), keeps the end-of-task state anchored
exactly as the parent (so the boundary transport sees the same consolidation),
and is protocol-generic because it is defined on the epoch fraction (the same
fraction convention the backbone LR schedule already uses).

## 2. Mathematical derivation

Let `e in {0, ..., N-1}` be the current epoch index within task `t` and `N =
self.nepochs`. Define

    m(e) = floor + (1 - floor) * e / (N - 1),   floor = 0.5  (m = 1 if N <= 1)

and replace the routed KD term by

    kd_eff(e) = m(e) * [ lam_bi (L_new2old + L_old2new)
                         + lambda_cycle (L_cycle_new + L_cycle_old)
                         + lambda_pair L_pair ] .

Properties:
- `m(0) = 0.5`, `m(N-1) = 1.0`, strictly increasing, bounded in `[0.5, 1]`.
- The per-step *relative* weight of the stability gradient to the CE gradient
  is `m(e) * lam_bi` (the optimizer learning rate multiplies both terms
  identically and cancels in the ratio), so the ramp changes only the balance
  between acquisition and consolidation across epochs, not the overall step
  scale. In the early high-LR phase the KD force is halved; in the final phase
  it is exactly the parent's.
- Because `m` is a function of the epoch fraction, P0 (10 tasks x 10 classes,
  half the steps per task) and P3 (20 tasks x 5 classes) see the same schedule
  at the same fraction of their task; 10ep/30ep/200ep differ only through the
  epoch grid resolution (1/(N-1)).
- At `t < 5` (LEBT inactive) the official BiCyC distillation path is used and
  is untouched; at `t = 0` there is no KD term.

## 3. Mechanism path and code mapping

- `src/approach/h6_c064_kd_ramp.py` (new): pure helper
  `kd_ramp_multiplier(epoch, nepochs, floor=0.5)` and `KDRampTracker`
  (`reset`, `observe`, `summary`) for per-task telemetry. No RNG, no data.
- `src/approach/h6_invariant_ops.py`: append `use_kd_within_task_ramp: bool =
  False` and `kd_ramp_floor: float = 0.5` to `H6InvariantConfig` (end of
  dataclass; legacy default off -> bit-identical parent).
- `src/approach/glia61/config.py`: enable `use_kd_within_task_ramp=True,
  kd_ramp_floor=0.5` on the `H6-AR` entry only (FROZEN_H6_EFF untouched, hash
  `2d93f81d...b287` unchanged).
- `src/approach/bicyc_lebt.py`: in `_distill_routed`, right before `kd = ...`,
  compute `m` from `self._h6_hooks.cfg` and `self._apg_epoch` (set per epoch
  by `bicyc_apg.train_backbone`) and `self.nepochs`; multiply the whole
  `kd` expression (lam_bi + lambda_cycle + lambda_pair terms) by `m`; record
  the value in `self._h6_kd_ramp` tracker when present.
- `src/approach/bicyc_lebt_apg.py`: build `KDRampTracker` in `__init__` when
  the flag is on; reset it in `pre_train_process`; emit a
  `h6_c064_kd_ramp` record in `post_train_process` with `calls`, `min`,
  `max`, `mean`, `last`, `floor`, `nepochs`, `lebt_active`.

Invariants:
- flag off -> `_h6_kd_ramp` is None and `m == 1.0` -> bit-identical parent;
- only the scalar weight of the existing routed KD term changes; the loss
  composition, masks, state writes, transport, APG operator, readout and
  evaluator are untouched;
- no task index, protocol label, future information, replay, or held-out data
  enters `m(e)` (only epoch and nepochs, both already used by the LR schedule).

## 4. Verification contract

1. Unit: `kd_ramp_multiplier` is exactly 0.5 at e=0, 1.0 at e=N-1, linear and
   bounded for all e in [0,N-1], clamps out-of-range epochs, returns 1.0 for
   N<=1, rejects negative floor >1? (floor in [0,1] enforced), and is
   invariant to N scaling in epoch-fraction terms (m(round(f*(N-1))) equals
   floor+(1-floor)*f within rounding).
2. Wiring: `candidate_h6_config("H6-AR")` has `use_kd_within_task_ramp=True`,
   `kd_ramp_floor=0.5`; other configs and `H6InvariantConfig()` have it False.
3. CPU integration: a minimal object exposing the real `_distill_routed` KD
   formula is not needed; instead a stub `Appr.__new__` with `_h6_hooks` cfg
   and tracker is driven through the same multiplier call and the
   `post_train_process` emit path (real method, stubbed dependencies) to show
   a task-end `h6_c064_kd_ramp` record with `calls>0`, `min==0.5`, `max==1.0`,
   `mean<1`.
4. Source contract: `_distill_routed` source contains the ramp multiplier
   applied to `kd`; the guard requires `cfg.use_kd_within_task_ramp`.
5. Remote CPU (server, fresh per-candidate dir, SHA256 manifest): AST rc=0;
   new tests pass; 13 related regression modules pass.

## 5. Falsification conditions

1. Inert/telemetry: on any LEBT-active task the `h6_c064_kd_ramp` task-end
   record has `calls == 0`, or `min` is not ~0.5, or `max` is not ~1.0, or
   `mean` is not strictly below 1.0; missing telemetry invalidates the test.
2. 10ep seed0 v3_strict fails any of the six signed deltas (P0/P3 x
   A_last, A_inc, F_last) or either coverage threshold (P0 <8/10, P3 <16/20).
3. 30ep seed0 fails any of the six signed deltas or either coverage threshold,
   or terminal coverage does not improve over the C015 parent (5/10 P0,
   13/20 P3) while LEBT-era peak (diag) deficits shrink.
4. 200ep two-seed mean has any of the six signed deltas <=0 or either seed has
   terminal coverage <80% on P0/P3.
5. If the ramp is active but LEBT-era diag deltas (P0 t5..t9, P3 t5..t19) do
   not improve and terminal coverage does not improve, the temporal
   allocation hypothesis is falsified.

## 6. Experimental plan (Controller-scheduled; Worker never runs training)

- Stage 1: 10ep seed0 v3_strict on P0 and P3 vs matched B0-H6WEIGHT.
- Stage 2: 30ep seed0 confirmation.
- Stage 3: 200ep seeds [0,1] final acceptance.
- Mechanism diagnostics first: `apg_s0.jsonl` records with
  `event == "h6_c064_kd_ramp"` (per task: `calls`, `min`, `max`, `mean`,
  `last`, `floor`, `nepochs`, `lebt_active`); expect calls > 0 on routed tasks,
  min ≈ 0.5, max ≈ 1.0, mean ≈ 0.75. `lebt`/`apg`/`pgq` diag counters must
  stay non-zero.
- Expected canonical pattern: LEBT-era peak (diag) deltas improve over C015
  (P0 t5..t9; P3 t5..t19), newest-task terminal deltas move toward zero,
  F_last stays strictly better than B0 (positive signed delta).
- Stop/fail rule: any falsification condition stops the candidate at that
  stage; no seed/budget/gate change is allowed.

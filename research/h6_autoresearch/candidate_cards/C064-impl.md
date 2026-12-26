<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "H6-AR's LEBT-era peak (acquisition) deficit is a within-task temporal allocation problem: the routed bidirectional distillation anchor is applied at full relative strength from the first optimizer step of each task, competing with the new-task CE gradient during the high-LR acquisition phase. Scaling the whole routed KD term by a parameter-free linear epoch ramp m(e) = 0.5 + 0.5*e/(N-1) (half strength at epoch 0, full strength at the final epoch) separates acquisition from consolidation in time, leaves the consolidated end-of-task state identical to the parent, and is protocol-generic via the epoch fraction.", "activation_counts": ["lebt", "apg", "pgq"], "effect_counters": {}, "falsifier": "If every LEBT-active task emits h6_c064_kd_ramp task_end records with calls > 0, min ~ 0.5, max ~ 1.0 and mean < 1.0, yet 10ep seed0 v3_strict fails any of the six P0/P3 signed deltas or terminal coverage (P0 < 8/10, P3 < 16/20), or 30ep seed0 fails any gate or terminal coverage does not exceed the C015 parent (P0 5/10, P3 13/20), the hypothesis is falsified. Missing or zero telemetry means the mechanism did not execute (invalid test)."} -->

# C064 — Within-task temporal separation of the LEBT distillation anchor (KD ramp)

- **Candidate:** `C064` (variant B, `variant_candidates[1]`), worktree
  `evolve_C063_01_e8315433_v2_g1`, base `8a1d211fdce9fe8b9b499ee66bae377091875ed4`
  (C015 `7dfec324` + harness sync).
- **Kind:** evolve (parent C015; failed siblings C061, C062).
- **Direction:** autonomous stability-plasticity temporal allocation audit; the
  `direction_id=E` clue is non-binding and not followed literally.

## 1. Failure context and the gap this candidate targets

C061/C062 failed 10ep v3_strict (C061: P3 d_F_last -1.29, P0 5/10, P3 13/20;
C062: P3 12/20). Both were spatial edits of the LEBT old-space basis. Across
C016-C062 the recurring residual is the **peak (acquisition) deficit on
LEBT-era tasks**: legacy analyses R115/R116/R123 show the entire remaining
per-task gap is the negative peak deficit on late tasks (the transport trades
early-task retention for late-task peak); C051 30ep P0 diag deltas on t5..t9
are all negative (-0.4, -3.3, -0.4, -1.4, -1.2); the newest task has no
forgetting component, so C015's P0 t9 -2.0 and P3 t19 -2.6 at 10ep are purely
acquisition. C053 (radial-equalised CE head) and C054 (tangent readout
covariance) failed 10ep coverage, leaving the training-time anchor as the
remaining dominant channel.

Source audit: in `bicyc_lebt._distill_routed` the routed KD term
(`lam_bi*(L_new2old+L_old2new) + lambda_cycle*(cycles) + lambda_pair*pair`) is
applied at constant relative strength from the first optimizer step of every
LEBT-active task. At that moment the backbone still equals `old_model`, the
distiller and adapter MLPs are freshly random, and the learning rate is at its
largest (0.01 for t>0, 10x decay at 0.3/0.6/0.9 of the epochs). The stability
gradient therefore competes with the CE gradient exactly during the high-LR
acquisition phase; no candidate has changed the *within-task temporal*
allocation of this anchor (C030/C031/C040/C051/C057 changed across-task dose,
anchor allocation or boundary LR; C010/C024/C040/C052/C061/C062 changed the
spatial subspace).

## 2. Hypothesis and mathematical derivation

Let `e in {0,...,N-1}` be the epoch index inside task `t`, `N = self.nepochs`.
Define

```
m(e) = floor + (1 - floor) * e / (N - 1),   floor = 0.5  (m = 1 if N <= 1)
kd_eff(e) = m(e) * [ lam_bi (L_new2old + L_old2new)
                     + lambda_cycle (L_cycle_new + L_cycle_old)
                     + lambda_pair L_pair ] .
```

Properties: `m(0) = 0.5`, `m(N-1) = 1.0`, strictly increasing, bounded in
[0.5, 1]; the per-step relative weight of the stability gradient to the CE
gradient is `m(e) * lam_bi` because the optimizer learning rate multiplies both
terms identically and cancels; the final epoch is exactly the parent's KD
weight, so the pre-boundary state is consolidated as in the parent; `m` depends
only on the epoch fraction, the same convention as the backbone `MultiStepLR`
milestones `(0.3, 0.6, 0.9)*nepochs`, so P0 (10 tasks x 10 classes) and P3 (20
tasks x 5 classes) and all budgets see the same schedule shape. At `t < 5`
(LEBT inactive) the official BiCyC distillation path is used untouched; at
`t = 0` there is no KD term.

## 3. Mechanism design and code mapping

- `src/approach/h6_c064_kd_ramp.py` (new): `kd_ramp_multiplier(epoch, nepochs,
  floor=0.5)` and `KDRampTracker` (reset/observe/summary). Pure Python, no RNG.
- `src/approach/h6_invariant_ops.py`: appended `use_kd_within_task_ramp: bool =
  False`, `kd_ramp_floor: float = 0.5` to `H6InvariantConfig`.
- `src/approach/glia61/config.py`: `H6-AR` enables
  `use_kd_within_task_ramp=True, kd_ramp_floor=0.5` only.
- `src/approach/bicyc_lebt.py`: in `_distill_routed` compute `m` from the H6
  config, `self._apg_epoch` (set per epoch in `bicyc_apg.train_backbone`) and
  `self.nepochs`; multiply the whole `kd` expression by `m`; observe in
  `self._h6_kd_ramp` when present.
- `src/approach/bicyc_lebt_apg.py`: build the tracker in `__init__`, reset in
  `pre_train_process`, emit `h6_c064_kd_ramp` task-end record
  (`calls`, `min`, `max`, `mean`, `last`, `floor`, `nepochs`, `lebt_active`).
- `tests/test_h6_c064_kd_ramp.py`: 6 CPU tests (endpoints/linearity/clamping,
  epoch-fraction invariance across 5/10/30/200 epochs, tracker, H6-AR-only
  config, `post_train_process` emit, source wiring).

## 4. Invariants

- flag off -> `_h6_kd_ramp is None` and `m == 1.0` -> `kd` bit-identical to
  parent for legacy/other variants;
- only the scalar weight of the existing routed KD term changes; loss
  composition, masks, state writes, transport, APG operator, readout and
  evaluator untouched;
- `m(e)` uses only epoch and nepochs (both already used by the LR schedule);
  no task index, protocol label, future information, replay or held-out data.

## 5. Verification contract and results

- Local AST: all 6 changed Python files parse (rc=0); `scientific_fields.json`
  parses.
- Local CPU math subset (6 tests, torch 2.15 cpu): 6/6 OK.
- Server CPU round `r1` (independent fresh dir `/tmp/h6_c063_e8315433_c064_r1`,
  base `git archive 8a1d211f`, 11 payload files, per-file SHA256 mismatches =
  0): AST rc=0; new tests `tests.test_h6_c064_kd_ramp` 6/6 OK (rc=0);
  13-module related regression 95/95 OK (rc=0); remote dir removed (rc=0).
  Evidence: `_evidence_evolve_C063_01_e8315433/server_test_C064_r1.json`.
- Final round re-verified after this card update (`server_test_C064_final.json`).

## 6. Predicted effects

- **P0:** LEBT-era peak (diag) deltas improve, lifting newest-task t9 (-2.0)
  and the razor-thin tasks t5 (-0.3), t7 (+0.2), t8 (+0.4) while all six
  signed deltas stay > 0 and coverage stays >= 8/10; F_last stays positive.
- **P3:** with 15 LEBT-active tasks the temporal separation covers 75% of the
  chain; weak terminal tasks (t8 -0.8, t13 -2.0, t14 -2.4, t19 -2.6) improve
  with coverage >= 16/20 and all six deltas > 0.
- **Long horizon:** the ramp is defined on the epoch fraction, so the benefit
  should persist at 30ep/200ep where the acquisition tax grows; the 30ep
  LEBT-era peak deficits (all five P0 diag deltas negative in C051) should
  shrink while F_last stays strictly better than B0.

## 7. Falsification conditions

1. Any LEBT-active task lacks `h6_c064_kd_ramp` task-end records, or has
   `calls == 0`, or `min` not ~0.5, or `max` not ~1.0, or `mean` not < 1.0
   (invalid test, not a falsification).
2. 10ep seed0 v3_strict fails any of the six signed deltas or coverage
   (P0 < 8/10, P3 < 16/20).
3. 30ep seed0 fails any gate or coverage does not exceed the C015 parent
   (P0 5/10, P3 13/20) while LEBT-era peak deficits shrink.
4. 200ep two-seed mean has any signed delta <= 0 or either seed coverage < 80%.
5. Ramp active but LEBT-era diag deltas and terminal coverage do not improve.

## 8. Research notes

The mechanism changes no geometry, state, mask or readout; it is the temporal
dual of the failed spatial-subspace release family (C010/C024/C040/C052/C061/
C062). `floor = 0.5` is fixed once for both protocols and all budgets (no
sweep). Claimed scope is the LEBT-active routed KD path (t >= 5); pre-LEBT
tasks and t = 0 remain bit-identical to C015. Formal experiments are
Controller-scheduled; nothing here is a Gate claim.

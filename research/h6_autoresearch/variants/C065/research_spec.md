# C065 — Feature-level gradient-conflict projection for the routed stability anchor (FGC)

Candidate A (`variant_candidates[0]` = C065, variant worktree
`evolve_C065_01_1147eb8d_g1`, base `7df2590834f9ed894ed06ebef75013c4375adb70`
= C015 `7dfec324` + harness sync).
Direction: autonomous (open direction F); direction clue is non-binding and
not followed literally.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "At LEBT-active tasks the routed stability anchor kd and the acquisition objective (CE + alpha*L_ac on the APG-routed feature view) both send gradients into the shared 64-d feature tensor z; on samples where d(kd)/dz opposes d(acq)/dz the anchor undoes new-task learning, so a parameter-free per-sample PCGrad-style projection removing only the conflicting component of the stability gradient restores acquisition while keeping retention.", "falsifier": "If every LEBT-routed task emits an h6_c065_fgc task_end record with calls > 0 and conflict_batches > 0 (non-degenerate cosine/removed-fraction telemetry) and diag_counts keep lebt/apg/pgq non-zero, yet 10ep seed0 v3_strict fails any of the six P0/P3 signed deltas or terminal coverage (P0 < 8/10, P3 < 16/20), or 30ep seed0 fails any gate or does not improve coverage over the C015 parent (P0 5/10, P3 13/20), the hypothesis is falsified. Missing or zero telemetry means the mechanism did not execute (invalid test).", "activation_counts": ["lebt", "apg", "pgq"], "effect_counters": {}} -->

## 1. Failure context, problem and hypothesis

**Failure context (parent C064 + sibling C063).** Both C063 (drift-ratio
anchor, DRA) and C064 (within-task KD epoch ramp, KDR) ended
`ALGORITHM_GATE_FAILED` at 10ep seed0 with the same gate reasons, coverage
P0 6/10 < 8/10 and P3 15/20 < 16/20, while all six signed deltas stayed
strictly positive:

- C063: P0 d_A_inc +0.4465, d_A_last +1.36, d_F_last +1.69; P3 +0.8919 /
  +1.66 / +0.44; P0 terminal deltas `[3.3, 0.6, 3.2, 1.5, 2.8, -0.6, 5.3,
  -0.7, -0.2, -1.6]`; P3 terminal deltas `[2.6, 1.6, 1.2, 2.0, 5.0, 0.4, 6.4,
  1.6, -0.4, 3.2, -0.4, 0.2, 8.8, -2.6, -2.6, 2.2, 2.0, 1.0, 4.4, -3.4]`.
- C064: P0 +0.4310 / +1.38 / +1.67; P3 +0.8626 / +1.70 / +0.59; P0 terminal
  deltas `[3.4, 0.5, 3.0, 1.2, 2.5, -0.6, 6.1, -0.1, -0.2, -2.0]`; P3
  `[2.2, 1.2, 1.4, 2.0, 5.2, -0.6, 6.8, 1.2, -0.6, 3.6, 0.0, 0.4, 9.0, -2.0,
  -2.8, 2.0, 2.8, 1.8, 4.4, -4.0]`.

Neither is a crash: both produced valid canonical acc_tag matrices. The
deltas of both siblings are slightly *weaker* than the C015 parent on all six
cells (C015: P0 +0.469/+1.44/+1.73, P3 +0.909/+1.94/+0.74), and the coverage
loss is concentrated on the same razor-thin task set: P0 t5 (-0.6), t7/t8
(about 0), t9 (-1.6..-2.0); P3 t8, t13 (-2.0..-2.6), t14 (-2.6..-2.8), t19
(-3.4..-4.0). The newest task has no forgetting component, so the negative
newest-task deltas (P0 t9, P3 t19) are pure acquisition deficits; the P0
t6 (+5.3..+6.1) and P3 t12 (+8.8..+9.0) cells show the transport still buys
large retention gains where it does not conflict.

**Source-level observation.** At a LEBT-active task the backbone feature
tensor `z` (shape `[B, 64]`, `bicyc_apg.py:917`) receives the sum of two
gradients:

1. the *acquisition* gradient `g_acq = d/dz [ CE(features_cls) +
   alpha*L_ac(features_cls) ]`, where `features_cls` is the APG-routed view
   (`bicyc_apg.py:921-922, 925, 950-952`; `GradientPrecondition` at
   `apg_geometry.py:325-346` is identity-forward with backward `g P^T`, so
   `g_acq = P_APG^T (g_CE + alpha g_AC)`);
2. the *stability* gradient `g_stab = d(kd)/dz`, where `kd` is the routed
   bidirectional distillation term (`bicyc_lebt.py:1216-1218`); inside `kd`
   only `L_new2old` through `D_g(z_new)` and the pair term through
   `z_old_hat = D_g(z_new)` depend on `z` (`L_old2new`, `L_cycle_new`,
   `L_cycle_old` use `z_new.detach()` or do not touch `z`).

Across C016-C064 the acquisition tax was only ever addressed by rescaling
*weights* (C051 per-sample anchor dose, C064 epoch-fraction ramp), by
changing the *spatial* subspace (LEBT basis/mask edits, APG projector
edits), by *dose geometry* (C053/C054/C055) or by bounding *parameters*
(C063). None of them touched the **direction conflict between the two
gradients at the shared representation**: a global scalar can only weaken or
strengthen the whole anchor, while the conflict is per sample and
sign-dependent.

**Hypothesis (FGC).** The persistence of the LEBT-era acquisition deficit
and the razor-thin coverage margin is caused by destructive gradient
interference at the shared feature tensor: on a subset of samples the anchor
gradient opposes the acquisition gradient, so the optimizer spends step length
cancelling the two objectives instead of learning the new task, while the
retention gain is bought against the same samples. Removing the conflicting
component of `g_stab` per sample (PCGrad-style orthogonal projection, no new
scalar, no RNG, no task/protocol branch) keeps the anchor exactly where it is
aligned or orthogonal to acquisition and switches it off only where it
conflicts: `||g_stab + c|| <= ||g_stab||` always, with equality iff no
conflict. This should raise peak/newest-task accuracy (P0 t5/t9, P3 t10/t14/
t19) and lift terminal coverage on both protocols while leaving the
consolidated end-of-task anchor and retention intact.

## 2. Mathematical derivation

Let `z in R^{B x S}` (S = 64) be the batch feature tensor of the current
SGD step in a routed task, `L_acq(z) = CE(Phi(z)) + alpha L_ac(Phi(z))` with
`Phi` the APG gradient routing (identity forward), and `K(z)` the routed KD
term. The parent update reads `g = g_acq + g_stab`, `g_acq = dL_acq/dz`,
`g_stab = dK/dz`.

Define per row `i in {1..B}` the conflict indicator
`m_i = 1[<g_stab,i, g_acq,i> < 0]` and the correction

```
c_i = - m_i * ( <g_stab,i, g_acq,i> / max(||g_acq,i||^2, eps) ) * g_acq,i
```

Properties:

1. **Orthogonality on conflict rows.** For `m_i = 1`:
   `<g_stab,i + c_i, g_acq,i> = <g_stab,i, g_acq,i>
   - (<g_stab,i, g_acq,i>/||g_acq,i||^2) ||g_acq,i||^2 = 0`.
2. **Non-amplification.** `||g_stab,i + c_i||^2 = ||g_stab,i||^2 -
   <g_stab,i, g_acq,i>^2/||g_acq,i||^2 = ||g_stab,i||^2 (1 - cos_i^2) <=
   ||g_stab,i||^2`; equality iff `m_i = 0`.
3. **No-op conditions.** `c_i = 0` when `<g_stab,i, g_acq,i> >= 0` (aligned
   or orthogonal) or when `||g_acq,i||^2 <= eps`; the parent path is then
   recovered bit-for-bit on that row.
4. **Scale invariance.** Replacing `g_acq,i` by `lambda g_acq,i`
   (`lambda > 0`) leaves `c_i` unchanged because the coefficient cancels
   `lambda^2`; only the relative direction matters (the APG operator scale and
   the loss magnitude do not enter).
5. **Linear-term realisation.** Since `c = stopgrad(c)` is a constant,
   `d/dz <c, z> = c`. Adding the scalar term `<c, z>` to the loss therefore
   shifts the feature gradient to `g_stab + c` while every gradient that does
   not flow through `z` (distiller `D_g`, adapter `A_g`, prototype state) is
   unchanged. No custom autograd Function is needed; `autograd.grad` is used
   only to *read* `g_acq` and `g_stab` with `retain_graph=True`.
6. **Batch equivariance.** `c_i` depends only on row `i`, so the map is
   equivariant to row permutations; a batch is just B independent 64-d
   projections.
7. **Relation to PCGrad.** PCGrad symmetrically projects both task
   gradients. Here the acquisition objective is the primary task and the
   anchor is the auxiliary stability regulariser, so only the anchor is
   projected; the retention signal on every non-conflicting row is preserved
   exactly, unlike a global rescale (C064) which weakens both conflicting and
   agreeing rows together.

## 3. Mechanism path and code mapping

- `src/approach/h6_c065_fgc.py` (new):
  `feature_conflict_projection(g_stab, g_acq, eps=1e-12) -> (corr, stats)`
  (pure tensor function, float32 math, no RNG),
  `apply_feature_conflict_projection(base_loss, kd, z_new, raw_features,
  features_cls, alpha, beta, loss_ac_fn) -> (correction_term, stats)` (reads
  `g_acq = autograd.grad(base_loss + alpha*L_ac(features_cls), raw_features)`
  and `g_stab = autograd.grad(kd, z_new)` with `retain_graph=True`, returns
  `None` on detached/unused graphs), and `FGCTracker` (reset / observe /
  note_skip / summary for per-task telemetry).
- `src/approach/h6_invariant_ops.py`: append
  `use_feature_grad_conflict_projection: bool = False` to
  `H6InvariantConfig` (end of dataclass; other variants bit-identical).
- `src/approach/glia61/config.py`: enable
  `use_feature_grad_conflict_projection=True` on the `H6-AR` entry only
  (`FROZEN_H6_EFF` untouched, hash `2d93f81d...b287` unchanged).
- `src/approach/bicyc_lebt.py`: import `apply_feature_conflict_projection`;
  at the end of `_distill_routed` (after `ctl.log_cycle(r_new, r_old)`)
  compute `_fgc_total = base_loss + kd` and, when the flag is on, add the
  linear correction returned by the helper, observe stats in
  `self._h6_fgc_tracker`, clear the stashed references, and return
  `(_fgc_total, kd)` (the reported scalar `kd` stays the parent value).
- `src/approach/bicyc_lebt_apg.py`: import `FGCTracker`; build
  `self._h6_fgc_tracker` in `__init__` only when the flag is on; override
  `_route_features` to stash `self._h6_fgc_raw_features = features` and
  `self._h6_fgc_features_cls = features_cls` (the parent call is unchanged;
  only two reference assignments); reset the tracker in `pre_train_process`;
  emit an `h6_c065_fgc` task-end record in `post_train_process` (`calls`,
  `samples`, `conflict_samples`, `conflict_batches`, fractions, mean cosine,
  conflict cosine, removed-fraction, gradient norms, `skipped`,
  `lebt_active`).

Invariants:
- flag off -> tracker None, no `autograd.grad` calls, `_fgc_total ==
  base_loss + kd` -> parent path bit-identical;
- only the gradient *direction* of the existing routed KD term at the feature
  tensor changes; the loss value reported for `kd`, the loss composition,
  masks, state writes, transport, APG operator, readout and evaluator are
  untouched;
- only applies where the routed path exists (`t > 0 and ctl.P_A is not None`);
  the pre-LEBT official BiCyC path and `t = 0` are untouched;
- no task index, no protocol literal, no future information, no replay, no
  held-out data; both gradients are deterministic functions of the current
  batch's graph;
- `g_acq` and `g_stab` are read with `autograd.grad(..., retain_graph=True)`,
  which does not populate `.grad`; the real `backward()` later in
  `train_backbone` sees the retained graph plus the linear term.

## 4. Verification contract

1. **Projection math.** Aligned/orthogonal rows give exactly zero
   correction; conflicting rows satisfy `<g_stab+c, g_acq> = 0` (atol 1e-5)
   and `||g_stab+c|| <= ||g_stab||`; exact per-row formula; invariance to
   positive rescaling of `g_acq`; zero-`g_acq` rows and non-finite guards;
   shape errors raise `ValueError`; row permutation equivariance.
2. **Autograd identity.** On a small linear model, adding the linear term
   `<c, z>` to the loss yields parameter gradients equal to
   `J^T (g_acq + g_stab + c)` and different from the parent `J^T (g_acq +
   g_stab)` when conflicts exist.
3. **Integration helper.** `apply_feature_conflict_projection` returns a
   differentiable correction whose gradient w.r.t. the raw feature tensor
   equals `g_acq + g_stab + c_ref` (atol 1e-5), handles the `alpha*L_ac` path,
   and returns `(None, None)` for detached `kd` or detached raw features.
4. **Tracker / emit.** `FGCTracker` fields and fractions; a stub `Appr`
   (via `__new__`) driven through the real `post_train_process` emits one
   `h6_c065_fgc` task-end record with `calls > 0`, `conflict_samples > 0`,
   negative `cosine_conflict_mean`, `removed_frac_conflict_mean > 0.9`.
5. **Config isolation.** `candidate_h6_config("H6-AR")` has the flag True;
   `H6InvariantConfig()` and C015/C014/QMC-GC-C003/C009 are False.
6. **Source contract.** `_distill_routed` source contains the helper call and
   the flag guard; `_route_features` stashes the raw/feature_cls references;
   `post_train_process` contains `h6_c065_fgc`; `pre_train_process` resets
   the tracker.
7. **Server CPU (Controller-style).** Fresh per-candidate remote directory
   from `git archive <base>`, payload SHA256 verified file-by-file, AST
   rc=0, new tests pass, 13 related regression modules pass, remote dir
   removed.

## 5. Falsification conditions

1. **Inert / invalid test.** On any LEBT-routed task the `h6_c065_fgc`
   task-end record is missing, or `calls == 0`, or `conflict_batches == 0`
   across all routed tasks (the anchor never conflicts, so the hypothesis has
   no object), or `cosine_conflict_mean` is not strictly negative; missing
   telemetry invalidates the test rather than falsifying the hypothesis.
2. **10ep seed0 v3_strict fails**: any of the six P0/P3 signed deltas
   (d_A_last, d_A_inc, d_F_last) <= 0, or P0 terminal coverage < 8/10, or P3
   terminal coverage < 16/20.
3. **30ep seed0 fails** any of the six signed deltas or either coverage
   threshold, or terminal coverage does not improve over the C015 parent
   (P0 5/10, P3 13/20) while conflict telemetry is active.
4. **200ep two-seed mean has** any of the six signed deltas <= 0, or either
   seed has terminal coverage < 80% on P0 or P3.
5. **Mechanism-level falsifier.** If the projection is active
   (`conflict_batches > 0`, `removed_frac_conflict_mean > 0`) yet the LEBT-era
   newest-task diag/terminal deltas (P0 t5/t8/t9, P3 t10/t14/t19) do not
   improve and terminal coverage does not improve over C064 (P0 6/10, P3
   15/20), the gradient-interference explanation is falsified.

## 6. Experimental plan (Controller-scheduled; Worker never runs training)

- Stage 1: 10ep seed0 v3_strict on P0 and P3 vs matched official B0.
- Stage 2: 30ep seed0 confirmation.
- Stage 3: 200ep seeds [0, 1] final acceptance.
- Mechanism diagnostics first: `diag/apg_s0.jsonl` records with
  `event == "h6_c065_fgc"`; expect `calls > 0` and `conflict_batches > 0` on
  every routed task (t >= 5), `cosine_conflict_mean < 0`,
  `removed_frac_conflict_mean` in (0, 1]; `diag_counts` must keep non-zero
  `lebt`, `apg`, `pgq`.
- Expected canonical pattern: LEBT-era peak (diag) deltas and the newest-task
  terminal deltas (P0 t9, P3 t19) move toward/above zero; all six signed
  deltas stay positive; coverage reaches >= 8/10 (P0) and >= 16/20 (P3).
- Stop/fail rule: any falsification condition stops the candidate at that
  stage; no seed/budget/gate change is allowed.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "At LEBT-active tasks the routed stability anchor kd and the acquisition objective (CE + alpha*L_ac on the APG-routed feature view) both send gradients into the shared 64-d feature tensor z; on samples where d(kd)/dz opposes d(acq)/dz the anchor undoes new-task learning, so a parameter-free per-sample PCGrad-style projection removing only the conflicting component of the stability gradient restores acquisition while keeping retention.", "activation_counts": ["lebt", "apg", "pgq"], "effect_counters": {}, "falsifier": "If every LEBT-routed task emits an h6_c065_fgc task_end record with calls > 0 and conflict_batches > 0 (non-degenerate cosine/removed-fraction telemetry) and diag_counts keep lebt/apg/pgq non-zero, yet 10ep seed0 v3_strict fails any of the six P0/P3 signed deltas or terminal coverage (P0 < 8/10, P3 < 16/20), or 30ep seed0 fails any gate or does not improve coverage over the C015 parent (P0 5/10, P3 13/20), the hypothesis is falsified. Missing or zero telemetry means the mechanism did not execute (invalid test)."} -->

# C065 — Feature-level gradient-conflict projection for the routed stability anchor (FGC)

- **Candidate:** `C065` (variant A, `variant_candidates[0]`), worktree
  `evolve_C065_01_1147eb8d_g1`, base `7df2590834f9ed894ed06ebef75013c4375adb70`
  (C015 `7dfec324` + harness sync).
- **Kind:** evolve (failed parent C064; sibling failure C063).
- **Direction:** autonomous (open direction F); the direction clue is
  non-binding and not followed literally.

## 1. Failure context and the gap this candidate targets

C064 (KD epoch ramp, KDR) and its sibling C063 (drift-ratio parameter anchor,
DRA) both ended `ALGORITHM_GATE_FAILED` at 10ep seed0 with six strictly
positive signed deltas and the same coverage gate reasons (P0 6/10 < 8/10,
P3 15/20 < 16/20):

- C064: P0 d_A_inc +0.4310, d_A_last +1.38, d_F_last +1.67; P3 +0.8626 /
  +1.70 / +0.59; P0 terminal deltas `[3.4, 0.5, 3.0, 1.2, 2.5, -0.6, 6.1,
  -0.1, -0.2, -2.0]`; P3 `[2.2, 1.2, 1.4, 2.0, 5.2, -0.6, 6.8, 1.2, -0.6,
  3.6, 0.0, 0.4, 9.0, -2.0, -2.8, 2.0, 2.8, 1.8, 4.4, -4.0]`.
- C063: P0 +0.4465 / +1.36 / +1.69; P3 +0.8919 / +1.66 / +0.44; P0 terminal
  `[3.3, 0.6, 3.2, 1.5, 2.8, -0.6, 5.3, -0.7, -0.2, -1.6]`; P3 `[2.6, 1.6,
  1.2, 2.0, 5.0, 0.4, 6.4, 1.6, -0.4, 3.2, -0.4, 0.2, 8.8, -2.6, -2.6, 2.2,
  2.0, 1.0, 4.4, -3.4]`.

Both are slightly weaker than the C015 parent on all six cells (P0
+0.469/+1.44/+1.73, P3 +0.909/+1.94/+0.74). The failing cells are the same
razor-thin set that has failed across the lineage: P0 t5 (-0.6), t7/t8
(about 0), t9 (-1.6..-2.0); P3 t8, t13 (-2.0..-2.6), t14 (-2.6..-2.8), t19
(-3.4..-4.0). The newest tasks have no forgetting component, so their
negative deltas are pure acquisition deficits. C051 (per-sample `L_new2old`
support weights) and C064 (epoch ramp) both acted on *scalar weights* of the
anchor; C063 acted on backbone parameters; the spatial basis/transport/readout
families C016-C062 are exhausted. None of them examined the **direction
conflict between the acquisition gradient and the stability gradient at the
shared feature tensor**.

## 2. Hypothesis and mathematical derivation

Let `z in R^{B x S}` (S=64) be the batch feature tensor. In
`bicyc_apg.train_backbone` the acquisition loss is computed on the
APG-routed view `Phi(z)` (`GradientPrecondition`: identity forward, backward
`g P^T`) and the routed KD term `kd` is built in `_distill_routed`; inside
`kd` only `L_new2old` (via `D_g(z_new)`) and the pair term (via
`z_old_hat = D_g(z_new)`) depend on `z`. The parent gradient at the feature
tensor is `g = g_acq + g_stab` with `g_acq = d(CE + alpha L_ac)/dz`,
`g_stab = d(kd)/dz`.

Per row `i`:

```
m_i = 1[<g_stab,i, g_acq,i> < 0]
c_i = - m_i * ( <g_stab,i, g_acq,i> / max(||g_acq,i||^2, eps) ) * g_acq,i
g_stab,i <- g_stab,i + c_i
```

Properties: conflict rows become orthogonal to `g_acq` (`<g_stab+c,
g_acq>=0`); `||g_stab+c|| = ||g_stab|| sqrt(1-cos^2) <= ||g_stab||`;
aligned/orthogonal rows and zero-`g_acq` rows are unchanged; `c_i` is
invariant to positive rescaling of `g_acq`; the correction is realised as the
linear loss term `<stopgrad(c), z>` whose `z`-gradient is exactly `c`, leaving
all gradients not flowing through `z` untouched. The mechanism is exactly
zero on the non-routed path (`t < 5`), has no new scalar, no RNG and no
task/protocol dependence.

## 3. Mechanism design and code mapping

- `src/approach/h6_c065_fgc.py` (new): `feature_conflict_projection`,
  `apply_feature_conflict_projection`, `FGCTracker`.
- `src/approach/h6_invariant_ops.py`: appended
  `use_feature_grad_conflict_projection: bool = False`.
- `src/approach/glia61/config.py`: enabled on `H6-AR` only.
- `src/approach/bicyc_lebt.py`: in `_distill_routed` (after `log_cycle`) add
  the correction term and observe telemetry; return `(_fgc_total, kd)`.
- `src/approach/bicyc_lebt_apg.py`: build/reset tracker, override
  `_route_features` to stash raw and routed feature tensors, emit
  `h6_c065_fgc` task-end records.
- `tests/test_h6_c065_fgc.py`: 9 CPU tests (projection algebra, autograd
  identity, helper guards, tracker, config isolation, emit path, source
  wiring).

## 4. Verification contract

Covered by the 9 local CPU tests and the server CPU run (fresh per-candidate
directory, SHA256 payload verification, AST, 13 related regression modules).
Projection orthogonality atol 1e-5; gradient identity atol 1e-5; pooled
telemetry `calls > 0`, `conflict_samples > 0`, `cosine_conflict_mean < 0`,
`removed_frac_conflict_mean > 0.9` on a synthetic conflicting batch.

## 5. Falsification conditions

Telemetry missing or `conflict_batches == 0` on routed tasks (invalid test);
10ep seed0 fails any of the six signed deltas or coverage (P0 < 8/10, P3 <
16/20); 30ep fails any gate or does not improve coverage over C015 (P0 5/10,
P3 13/20); 200ep two-seed mean has any signed delta <= 0 or per-seed coverage
< 80%; or the projection is active yet the acquisition-deficient cells do not
improve and coverage does not exceed C064 (P0 6/10, P3 15/20).

## 6. Predicted effects and experimental plan (Controller-scheduled)

- P0: newest-task t9 (-2.0) and thin cells t1/t7/t8/t5 move up; retention
  cells t0/t2/t4/t6 preserved; six deltas > 0; coverage >= 8/10.
- P3: acquisition-bound cells t19 (-2.6), t14 (-2.4), t10, t13 (-2.0), t8
  (-0.8) improve; retention cells t6 (+6.6), t12 (+8.8), t18 (+5.0)
  preserved; coverage >= 16/20.
- Long horizon: state-dependent, epoch/task-independent projection; expect
  persistent or growing benefit at 30ep/200ep; validate `h6_c065_fgc` records
  before reading accuracy. Formal 10ep -> 30ep -> 200ep stages are owned by
  the Controller.

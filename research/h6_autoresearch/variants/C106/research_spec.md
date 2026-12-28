# C106 — 2VBR: Two-View Pooled Boundary-Refit Pairs (research spec)

- **cid**: C106 (variant B, `variant_worktrees[1]`, branch `ar/C106-10ep`)
- **base**: `e30d8bdc75926b524aefbd245f71f5954c25def4` (parent lineage C074 `3e2b536147e6`, C015 `7dfec324`)
- **task**: `evolve_C105_01_59f11882` (generation 1), postmortem target C104, sibling C103
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## 1. Problem and hypothesis

### 1.1 Source-level facts (verified in this worktree)

Every stored prototype is a **two-view pooled** statistic.  The newborn
prototypes (`bicyc.Appr.create_distributions`) are computed from the
concatenation of `f(x)` and `f(flip(x))` for the task's images: the stored
mean is the pooled two-view mean and the stored covariance is the pooled
covariance (C060's exact ANOVA: `cov_pool = [2(n-1)/(2n-1)] Cov_within +
[n/(2(2n-1))] d d^T`, `d = E[f(flip x)] - E[f(x)]`).  The transported old
prototypes are pushed through the boundary A-map, whose regression target
`z_new` is likewise the new model's feature of the same view convention.

The boundary A-map is fitted in `bicyc_lebt.Appr._adapt_routed` (and in the
pre-onset copy `_adapt_unrouted_quadrature`) on **single-view pairs**

```
A* = argmin_A E_{x ~ D_t} || A(f_old(x)) - f_t(x) ||^2
```

and the paired ridge-affine teacher `_h6_affine_support_teacher` that anchors
the fit on the stored class centres is fitted on the same single-view rows.
The regression's source/target functionals are single-view features while the
objects the map is applied to (the stored pooled prototypes) are two-view
functionals.

### 1.2 Hypothesis (C106)

Pool both sides of every boundary-refit pair over the two views used by the
prototype estimator:

```
z_old^2v = 0.5 [ f_old(x) + f_old(flip x) ],
z_new^2v = 0.5 [ f_t(x)   + f_t(flip x)   ].
```

Then the fitted A-map is estimated between the **same functional** (the
two-view pooled feature map) that the transported prototypes represent, and
the view-specific component `η(x) = ½(f(x) - f(flip x))` of each paired
covariate no longer acts as covariate noise for the regression
(errors-in-variables attenuation: the single-view pair is `z ± η`, its view
noise variance is roughly halved by pooling, so the fitted map is less
attenuated / less contaminated by view-specific fluctuations while the mean
relationship — the one the pooled prototypes encode — is preserved exactly
because the pooling operator is linear and unbiased for the mean).

### 1.3 Relation to the cross-protocol problem

The boundary transport runs once per boundary (9 in P0, 19 in P3) and its
refit is short at the screening budget (`nepochs//2` epochs, ~0.5× the P0
optimiser steps per boundary in P3).  A noisier / mis-specified regression
target is exactly the regime where the estimator's variance matters, and the
flip displacement of CIFAR-100 ResNet-18 features is a first-order component
of every covariate row (C074 telemetry measures it directly).  The mechanism
is protocol-generic: it uses only the current view pair of each training
image, no task index, no class count, no protocol literal, no new scalar
parameter.

## 2. Mathematical construction

Let `Φ(x) = 0.5(f(x) + f(flip x))` be the pooled feature map (the estimator
that produced every stored prototype mean), and `z_±(x) = f(x), f(flip x)`.
Define the two-view covariance of a view-noise model `z_± = m(x) ± η(x)` with
`E[η|x] = 0`: `Φ(x) = m(x) + ½(η_1 + η_2)` has view-noise variance
`½²(σ² + σ²) = ½σ²` (for independent views) versus `σ²` for the single view
`f(x) = m(x) + η_1`, while `E[Φ(x)] = m(x)` is unchanged.  Consequently the
paired regression `E[ ||A(Φ_old(x)) - Φ_new(x)||² ]` has the same population
optimum as the single-view one but a strictly smaller covariate-noise term
(in the linear case the attenuation factor is `λ_min(Σ_Φ)/ (λ_min(Σ_Φ) +
½σ²)` vs `λ_min(Σ_f)/(λ_min(Σ_f) + σ²)`), and the fitted map is the function
relating pooled prototypes to pooled prototypes.

The mechanism changes only the pair construction inside the boundary refit:

```
parent:  z_new = f_t(x),          z_old = f_old(x)
C106:    z_new = 0.5(f_t(x)+f_t(flip x)),  z_old = 0.5(f_old(x)+f_old(flip x))
```

with the identical `torch.flip(images, dims=(3,))` used by
`create_distributions`; the loss (`F.mse_loss(A_g(z_old), z_new)`), the
anti-collapse term, the affine support anchor, the optimiser, the clip, the
nepochs//2 schedule and the QMC-GC transport are unchanged.  The paired rows
of the ridge-affine teacher use the same pooled features so that the teacher
and the refit share one covariate functional.

Observables (emitted per boundary as `h6_c106_2vbr`):

- `c106_pooled_batches`, `c106_pooled_samples`: number of refit batches /
  samples whose pairs were computed in the two-view pooled convention;
- `c106_view_gap_old`, `c106_view_gap_new`: mean relative flip displacement
  `mean_b ||f(x_b) - f(flip x_b)|| / (mean_b ||f(x_b)|| + 1e-8)` of the two
  models on the refit batches — direct evidence that the two views differ;
- `c106_refit_epochs`: `nepochs//2` of that boundary.

Properties:
1. For a flip-invariant model (`f(x) = f(flip x)`) the pooled pair equals the
   parent pair bit-for-bit.
2. Flag off calls the parent single-view forward exactly once per model and
   consumes no extra RNG (bit-for-bit parent, also for determinism tests).
3. No new parameter; the refit objective keeps its frozen form; no labels
   beyond the existing refit loop; no task index/protocol literal.

## 3. Mechanism path and code mapping

| element | file / symbol |
|---|---|
| pooled pair + gap telemetry | `src/approach/h6_c106_2vbr.py: two_view_pooled(model, images)` |
| single entry point for the refit pair | `refit_pair_features(model, old_model, images, enabled, stats=None)` |
| accumulator + record | `RefitPairStats.update / record` (`event: h6_c106_2vbr`) |
| flag | `H6InvariantConfig.use_boundary_refit_two_view_pairs = False` (appended last) |
| H6-AR enable | `src/approach/glia61/config.py` (`H6-AR` dict) |
| routed boundary refit | `bicyc_lebt.Appr._adapt_routed` epoch loop |
| pre-onset boundary refit | `bicyc_lebt.Appr._adapt_unrouted_quadrature` epoch loop |
| paired affine teacher | `bicyc_lebt.Appr._h6_affine_support_teacher` pair loop |
| telemetry channel | `_apg_emit` → `diag/apg_s*.jsonl` (numeric `h6_*` fields) |
| env kill switch | `GLIA_H6_C106=0` |

## 4. Invariants

- **I1 (flag-off parity)**: with the flag off `refit_pair_features` evaluates
  `model(images), old_model(images)` and performs no flip forward, no extra
  RNG draw, and no telemetry record; arithmetic is the parent's bit-for-bit.
- **I2 (loss/scenario invariance)**: the refit loss, its weights
  (`alpha`, `beta`, affine anchor weight), optimizer, scheduler, clip and the
  transport write are unchanged; only the paired feature values change.
- **I3 (determinism)**: the flip is `torch.flip(images, dims=(3,))`; no
  randomness is added.
- **I4 (coverage of both boundary paths)**: the mechanism applies to the
  routed and pre-onset refits and to the paired rows of the affine teacher;
  nothing else reads the paired features.
- **I5 (fail-closed telemetry)**: stats accumulate only when the flag is on;
  the record contains finite numeric fields.

## 5. Verification Contract

CPU contract tests `tests/test_h6_c106_2vbr.py` (7 tests): V1 flag only on
H6-AR and env kill switch; V2 `two_view_pooled` exact (mean of the two view
forwards, exact relative flip gap, zero gap and identity for a flip-invariant
model); V3 flag-off path is the parent single-view pair and performs no flip
forward (forward counter = 1 per model), flag-on performs 2 flips forward per
model; V4 flag-on equals flag-off for flip-invariant models and satisfies the
linear pooled-mean identity; V5 `RefitPairStats` aggregation and
`h6_c106_2vbr` record schema; V6 source wiring (2 refit call sites + teacher
call site + record emission + config flag).

Server CPU (independent exact-named directory, base `e30d8bdc` archive,
payload SHA256 verified): new tests + 16 related regression modules.

## 6. Falsification conditions and experiment plan

Predicted effects:
- **P0**: `c106_pooled_batches > 0` and `c106_view_gap_new > 0` at every
  boundary refit (t=1..9); the fitted A-map tracks the pooled-prototype
  functional so the boundary transport is less view-noise attenuated; six
  signed deltas > 0 and P0 coverage ≥ 8/10 (parent 10ep baseline).
- **P3**: the shorter P3 refit (half the steps per boundary) is the more
  variance-limited regime and the 19-boundary chain accumulates transport
  error; thin cells t8/t13 (retention) and t14/t19 (acquisition) and P3
  coverage ≥ 16/20.
- **long_horizon**: if transport error compounds through the 19-boundary
  chain, a less attenuated boundary map should reduce the 30ep/200ep
  acquisition-tail degradation of the parent.

Falsifiers:
1. `c106_view_gap_new` ≈ 0 on real batches (views coincide → pooling is the
   parent);
2. flag-off parity or determinism broken;
3. all six deltas positive but coverage below the parent 10ep baseline
   (P0 < 8/10 or P3 < 16/20), or any negative signed delta;
4. no long-horizon benefit at 30ep/200ep vs parent.

Formal plan (Controller-scheduled only): 10ep seed0 P0/P3 `v3_strict` screen
(six signed deltas > 0, coverage P0 ≥ 8/10, P3 ≥ 16/20 vs matched B0); 30ep
seed0 and 200ep seeds [0,1] only after the prior stage passes.  Read
`c106_view_gap_old/new` and per-task terminal matrices first.  No scalar
tuning after a gate failure.

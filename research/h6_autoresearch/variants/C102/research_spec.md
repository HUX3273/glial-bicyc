# C102 — WCA: Whitened Current-Batch Anchor for the Backbone-Reaching KD Term

- **candidate_id**: `C102` (variant_key **B**, `variant_worktrees[1]`)
- **base commit**: `4ec168c2c4ebd968e782191fa9a85cae0dc082bf` (C074 `3e2b5361` + harness sync `b54ff770`)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)
- **kind**: evolve (failed reference C100; sibling failure C099)

---

## 1. Scientific question and hypothesis

On LEBT-active tasks the only distillation term whose gradient reaches the
shared 64-D backbone is the new->old anchor

```
L_new2old = mean_b || D_g(z_new_b) - z_old_b ||^2        (bicyc_lebt.py:1139)
```

weighted by the frozen `lambda_bi = 2.95`.  Here `z_old = old_model(images)`
is the frozen teacher's response on the current task's (augmented) training
batch, and `D_g(x) = x + (D(x) - x) P_D` is the LEBT-routed residual
distiller.  The residual `r = D_g(z_new) - z_old` is measured with the
**isotropic Euclidean metric I**; it weights every feature coordinate
strictly in proportion to its raw variance.

Two measured facts about H6-AR make this metric a cross-protocol problem:

1. **The teacher batch distribution is strongly anisotropic and its scale
   grows along the chain.**  C100 diagnostics (evidence `816064d0`,
   `diag_counts`): `c100_parent_mse_mean` = 2.10 (P0) vs 38.36 (P3),
   `c100_feature_power_mean` = 16.38 (P0) vs 121.34 (P3) on LEBT tasks;
   C097 telemetry: feature power grows 2.16x on P0 and 4.13x on P3 from
   first onset.  The current task's own between-class variation occupies a
   few high-variance directions while the remaining ~55-60 directions have
   much smaller variance.
2. **Coordinate MSE therefore spends the largest anchor penalty exactly on
   the broad current-task directions where the native CE needs to move**,
   and the least on the narrow directions where the canonical normalized
   readout's precision is relatively highest.  The recurring P3 thin cells
   split into acquisition-shaped (t14/t19) and retention-shaped (t8/t13)
   losses; C100 showed that replacing the paired anchor by a batch moment
   functional destroys P3 (deltas -1.45/-0.66/-2.25, coverage 8/20),
   indicating the *paired* per-sample anchor is load-bearing and must be
   kept.

**Hypothesis (WCA).**  Keep the paired residual `r_b` unchanged and measure
it in the Mahalanobis metric of the frozen teacher batch distribution,
built with the canonical readout's own covariance preprocessing (shrinkage
multiple 3, correlation normalisation) and trace-normalised to mean
eigenvalue 1:

```
Sigma_o = (1/B) sum_b (z_old_b - mu_o)(z_old_b - mu_o)^T     (detached)
M = Sigma_o + 3 * (tr Sigma_o / S) I + 1e-8 I
C = diag(M)^{-1/2} M diag(M)^{-1/2}                           (correlation)
P = S * C^{-1} / tr(C^{-1})                                   (tr P = S)
L_WCA = (1/(B S)) sum_b r_b^T P r_b
```

This is a purely geometric re-statement of the same anchor: no new
coefficient, no schedule, no task index, no protocol literal, teacher side
detached.  It is invariant to a global dilation of the teacher covariance
(shape-wise) and keeps the parent's exact degree-2 homogeneity in feature
scale, so `lambda_bi = 2.95` keeps its meaning (unlike a scalar
renormalisation).

**Why this is not an already-falsified family.**
- C100 MSKD replaced the paired MSE by the *permutation-invariant
  Bures–Wasserstein moment distance*, removing the per-sample pairing.  WCA
  keeps the paired residual exactly; only the inner product (metric)
  changes.  C100's P3 collapse is evidence that pairing itself is
  load-bearing, motivating a metric change instead of a functional change.
- C097 SGNA scaled the anchor by a *scalar* feature-power gauge
  (`min(1, ref^2/s^2)`, mean factor 0.98 → near-inert).  WCA is a
  matrix-valued, per-batch, anisotropic metric with fixed mean eigenvalue
  1; it does not renormalise the overall dose.
- C081 SPMA used the stored-old-class LEBT mask `P_D` as the anchor metric
  (a fixed old-basis projector).  WCA uses the *current batch teacher
  distribution precision* built with the canonical readout transform — a
  data-dependent object that is recalculated every batch.
- C018-era readout-metric transport used a global predictive-Fisher metric
  built from stored old-class readout statistics.  WCA's metric depends on
  the current feature distribution's empirical precision; the causal claim
  is about which directions the current feature frame actually resolves.
- C094 MRAA / C092 CMG added readout-geometry terms; WCA changes no term
  list, only the metric of the existing anchor.

**Cross-protocol argument.**  The teacher feature distribution is 7x more
anisotropic/large-scale on P3 than P0 (C100 telemetry), so the mechanism
should bind more strongly on P3 (the binding protocol for coverage) while
being weakly active on P0.  The metric is built from the model's own batch
statistics every step: identical rule for any task count, class split,
boundary frequency and training budget.

---

## 2. Historical evidence basis (facts, numbers, references)

- Parent C074 10ep seed0 v3_strict PASS: P0 `+1.990/+0.767/+1.740` cov
  8/10 (uncovered t5 -0.4, t9 -1.7); P3 `+1.780/+0.924/+0.680` cov 16/20
  (uncovered t8 -0.8, t13 -2.6, t14 -1.0, t19 -3.0; t11 0.0 tie). 30ep
  FAILED: P0 `+1.36/+1.198/-0.23` cov 7/10, P3 `+2.41/+1.192/+0.52` cov
  14/20. 200ep FAILED: P0 A_last -0.16 cov 6/10; P3 F_last +5.19, cov 9-10/20,
  T11–T19 immediate deficit ≈ -16 pp (`dbb76175` analysis).
- Failed sibling C099 Pareto feature merge 10ep: P0 +1.54/+0.196/+1.95 cov
  6/10; P3 +1.91/+0.912/+0.34 cov 15/20 (all six deltas positive; coverage
  shortfall).  It showed the CE/KD feature-gradient conflict exists but a
  norm-preserving merge does not restore coverage.
- Failed reference C100 MSKD 10ep: P0 +1.02/+0.541/+0.98 cov 6/10; P3
  -1.45/-0.66/-2.25 cov 8/20; `c100_parent_mse_mean` 2.104 / 38.36,
  `c100_feature_power_mean` 16.38 / 121.34, `c100_w2_ratio_mean` 0.712 /
  0.773 (evidence `816064d0`).  Batch-moment functional change collapsed P3:
  keeping per-instance pairing is required; only the metric can be changed.
- C097 SGNA 10ep: factor_mean 0.976/0.980 (near-inert), coverage 7/10,
  15/20 (evidence `be8cde39`): scalar feature-power gauge does not move the
  anchor meaningfully.
- C081 SPMA, C018 readout-metric, C092 CMG, C094 MRAA, C093 DABC all failed
  10ep coverage (see `mechanism_fingerprints.json`); none of them changed the
  inner product of the paired anchor to the current teacher distribution
  precision.
- Source facts (base `4ec168c2`):
  - `bicyc_lebt.py:1024-1224` `_distill_routed`: default `L_new2old =
    F.mse_loss(z_old_hat, z_old)` at line 1139; `z_old = self.old_model(images)`
    under `no_grad`; `D_g = ctl.wrap(distiller, "D")`; `lam_bi = 2.95`.
  - `bicyc.py:360-366` `train_loop`: canonical readout precision pipeline
    `covs[i] = sym(shrink_cov(covs[i], 3))`, `norm_cov`, `inv`.
  - `bicyc_lebt_apg.py:173-180` H6 config/hooks construction;
    `post_train_process` task-end telemetry site.
  - `glia61/config.py:354-362` H6-AR entry.

---

## 3. Mathematical derivation

Let `Z_o in R^{B x S}` be the detached teacher batch, `mu_o = mean_b z_o,b`,
`Sigma_o = (1/B) sum_b (z_o,b - mu_o)(z_o,b - mu_o)^T`, `r_b = D_g(z_new_b)
- z_o,b`.

Readout covariance transform (frozen constants `shrink = 3`, `eps = 1e-8`,
reused from `bicyc.Appr.train_loop`):

```
M = Sigma_o + (shrink / S) tr(Sigma_o) I + eps I
d_i = M_ii,   C_ij = M_ij / sqrt(d_i d_j)          (correlation form)
P = S C^{-1} / tr(C^{-1})                          (symmetric PD, tr P = S)
L_WCA = (1/(B S)) sum_b r_b^T P r_b
```

Properties (all unit-tested):

1. **Dose calibration.**  `tr(P) = S` ⇒ mean eigenvalue 1.  If `Sigma_o =
   sigma^2 I` then `C = I`, `P = I`, and `L_WCA = (1/(BS)) sum ||r_b||^2 =
   F.mse_loss(D_g(z_new), z_old)` exactly.
2. **Shape invariance & degree-2 homogeneity.**  `Sigma_o -> k Sigma_o`
   (`k > 0`) leaves `C` and `P` unchanged (`M` scales by k, diagonal
   normalisation cancels it), and `L_WCA(k z_new, k z_old) = k^2 L_WCA`
   (same homogeneity as the parent MSE) — `lambda_bi = 2.95` is unchanged
   in meaning, no scalar gauge.
3. **Direction weighting.**  `P = S C^{-1}/tr(C^{-1})`: directions with
   large teacher-batch variance have small `P` eigenvalues (anchor pressure
   released where the current task's feature distribution is broad);
   narrow directions have large `P` eigenvalues (anchor pressure increased
   where the feature distribution resolves fine structure, i.e. the
   high-precision directions of the canonical readout).  `cond(P) =
   lambda_max(C)/lambda_min(C)` is bounded because `shrink = 3` keeps `C`
   well-conditioned (diagonal 1, ridge 3).
4. **Gradient.**  Teacher statistics and `z_old` are detached, so
   `dL/dz_new = (2/(B S)) (D_g(z_new) - z_old) P`; no gradient flows to the
   teacher or to `P` itself (fail-safe: metric cannot follow the residual).
5. **No new parameters.**  No tuning constant is introduced: `shrink = 3`
   and `eps = 1e-8` are the canonical readout covariance constants; no task
   index, class count, protocol literal or schedule enters.
6. **Fail-closed.**  Shape mismatch, `B < 2`, device mismatch, non-finite
   inputs, non-positive diagonal or an inversion failure raise rather than
   silently skipping.

Expected mechanism path: on late P3 tasks the anchor residual MSE is
dominated by a handful of high-variance (current-task between-class) feature
directions (C100: parent MSE 38.4 vs feature power 121).  Whitening by the
teacher batch precision down-weights those directions (freeing backbone
capacity for CE, targeting acquisition-shaped cells t14/t19 and P0 t9) and
up-weights the narrow complement (strengthening paired per-instance
protection where old-class discriminative structure and the normalized
readout live, targeting retention-shaped cells t8/t13 and F_last).  The
effect is predicted to be larger on P3 (larger anisotropy/scale) than P0.

---

## 4. Mechanism path and code mapping

- New `src/approach/h6_c102_wca.py`:
  - `flag_enabled(cfg)` (`use_whitened_batch_anchor` + `GLIA_H6_WCA=0` kill
    switch).
  - `whitened_anchor(z_hat, z_old, *, shrink=3.0, eps=1e-8)` ->
    `(loss, stats)`; stats: `c102_wca_loss`, `c102_wca_parent_mse`,
    `c102_wca_ratio`, `c102_wca_feature_power`, `c102_wca_p_min`,
    `c102_wca_p_max`, `c102_wca_cond`, `c102_wca_frob_dev`.
  - `WCAStats`: per-task accumulator, `task_record(task)` returns the
    `h6_c102_wca` JSONL record (`c102_wca_active`, `c102_wca_batches`,
    `*_mean`, extreme keys `*_min`/`*_max`).
- `src/approach/bicyc_lebt.py`: import module; in `_distill_routed` default
  D-anchor branch (`elif _w is None:`) replace
  `L_new2old = F.mse_loss(z_old_hat, z_old)` by
  `whitened_anchor(z_old_hat, z_old)` when the flag is enabled and update
  `self._c102_acc`; all other branches and loss terms unchanged.
- `src/approach/h6_invariant_ops.py`: appended-last
  `use_whitened_batch_anchor: bool = False`.
- `src/approach/glia61/config.py`: `use_whitened_batch_anchor=True` on
  `H6-AR` only (`FROZEN_H6_EFF` hash unchanged).
- `src/approach/bicyc_lebt_apg.py`: import module; `__init__` creates
  `self._c102_acc = h6_c102_wca.WCAStats()` when the flag is active;
  `post_train_process` emits one `h6_c102_wca` record per LEBT-active task
  via `_apg_emit` and resets.
- `tests/test_h6_c102_wca.py`: 10 CPU tests (V1–V10 contract).

---

## 5. Verification Contract

- V1 flag: only H6-AR; default `H6InvariantConfig` False; `GLIA_H6_WCA=0`
  disables; `FROZEN_H6_EFF` hash equals `2d93f81d...b287`.
- V2 isotropic teacher batch covariance (whitened construction) ⇒ `P = I`,
  `L_WCA == F.mse_loss` (allclose 1e-6), ratio 1, frob_dev 0.
- V3 independent float64 reference of Sigma_o, shrink 3, correlation norm,
  trace-normalised precision and loss on random tensors.
- V4 shape invariance (`Sigma -> k Sigma`: P eigenvalues unchanged) and
  degree-2 scaling (`L(k z_hat, k z_old) = k^2 L`).
- V5 anisotropy: symmetric PD, `tr(P) = S`, positive eigenvalues; for a
  rank-one teacher variance along `v`, `v^T P v < 1` and mean weight on the
  orthogonal complement > 1.
- V6 gradient: only `z_hat` gets grad; equals `(2/(B S)) r P`; `z_old.grad`
  is None; matched teacher gives zero loss/grad.
- V7 fail-closed on `B < 2`, shape mismatch, NaN input.
- V8 differentiable through a companion linear map `z_hat = z_new W + b`.
- V9 `WCAStats` accumulation and record fields.
- V10 source wiring assertions.
- Server CPU: fresh exact-named dir `/tmp/h6_c102_task_c102_r1`, base
  `git archive 4ec168c2`, overlay of changed files, SHA256 verified per
  file, remote AST rc=0, new tests + 15-module related regression; dir
  removed afterwards; results recorded in `research_evidence.md`.

---

## 6. Predicted effects, failure and falsification conditions

- **P0**: Parent C074 `+1.990/+0.767/+1.740`, cov 8/10.  P0's teacher
  feature power is ~7x smaller than P3's so WCA should be weakly active
  (frob_dev smaller); target preserve six positive deltas ≥ parent profile
  and coverage ≥ 8/10, with `c102_wca_ratio_mean` and `c102_wca_frob_dev`
  telemetry showing the metric is non-trivial.
- **P3**: Parent `+1.780/+0.924/+0.680`, cov 16/20 (t8/t13/t14/t19
  uncovered).  WCA should bind strongly: releasing the broad current-task
  directions targets acquisition-shaped t14/t19 while up-weighting the
  narrow complement targets retention-shaped t8/t13 and F_last; target six
  positive deltas and coverage ≥ 16/20.  Main risk: if the large anchor
  MSE on P3 is dominated by genuine class-shift error in high-variance
  directions that old-class decisions actually depend on, down-weighting
  them could worsen retention (as C100's P3 collapse warned).
- **Long horizon**: WCA is stateless beyond the batch and scale-homogeneous
  of degree 2 equal to the parent, so it should not introduce scale drift
  across 30ep/200ep; its directional reweighting tracks the evolving
  anisotropy (`c102_wca_cond_max`, `c102_wca_p_min_min`).  If late-task
  collapse at 200ep is driven by high-variance anchor domination, the
  effect should grow with budget; if coverage collapses, the anisotropy
  hypothesis is falsified for the anchor channel.
- **Falsification conditions**:
  1. Inert: `c102_wca_frob_dev_mean == 0` and `c102_wca_ratio_mean == 1`
     on all LEBT tasks (teacher covariance isotropic / metric is identity).
  2. Active but non-binding: `frob_dev > 0` yet any of the six P0/P3
     10ep/30ep seed0 signed deltas ≤ 0 or terminal coverage < 8/10 (P0) /
     < 16/20 (P3).
  3. Opposite-direction effect: P3 retention/forgetting degrades (t8/t13
     or d_F_last worse than parent) while acquisition cells improve, or
     vice versa — showing high-variance anchor pressure is protection, not
     over-constraint.
  4. Long-horizon reversal or P0/P3 opposite-sign deltas not attributable
     to observed `c102_wca_cond`/`feature_power` telemetry.
  5. Fail-closed numeric error in production (must raise; never skip).

---

## 7. Experiment plan (Controller-owned)

- 10ep seed0 P0/P3 canonical screen against matched B0 (live
  `stage_config.json`/`task.gates` authority).  Read `diag_counts` first:
  `c102_wca_active`, `c102_wca_batches`, `c102_wca_frob_dev_mean`,
  `c102_wca_cond_mean`, `c102_wca_ratio_mean`, `c102_wca_p_min_mean`,
  `c102_wca_p_max_mean`, `c102_wca_feature_power_mean`; then the per-task
  terminal delta vector (thin cells P0 t5/t9, P3 t8/t11/t13/t14/t19).
- 30ep seed0 confirmation and 200ep seeds [0,1] only if Controller promotes;
  expect `c102_wca_cond`/`frob_dev` to grow with task index/long budget if
  the anisotropy hypothesis is right.
- Stop/reject on any falsification condition above.

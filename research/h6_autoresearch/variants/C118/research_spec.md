# C118 — CSWR: old-support covariate-shift weighting of the boundary A-map refit

- candidate_id: C118 (variant index 1, variant key B)
- base: `9d4ac14e` (C074 `3e2b5361` + Executor harness sync `33ac4806`, worktree_base_sha)
- parent: C074 `3e2b536147e670a70c746673df5307fc30363518`
- status: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## 1. Problem and core hypothesis

At every task boundary `t > 0`, H6-AR fits the boundary transport map `A_g`
(64 -> 2048 -> 64 GELU MLP routed by `P_A`) by minimizing the empirical pair
risk on the current task's paired features

```
q_t :  (z_old(x_i), z_new(x_i)),   x_i ~ current-task training distribution,
loss_cur = (1/B) sum_i || A_g(z_old,i) - z_new,i ||^2
```

inside `bicyc_lebt.Appr._adapt_unrouted_quadrature` and `_adapt_routed`
(plus unchanged affine-support anchor, `alpha * loss_ac`, etc.).  The fitted
map is **not** used on current-task pairs at test time: it is applied to the
stored old-class Gaussians (through the QMC-GC cloud pushforward) so that old
class memory moves from the old feature frame into the new one:

```
p_old(z) = (1/C) sum_c N(z; mu_c, Sigma_c),   (mu_c, Sigma_c) = stored old-class state.
```

`p_old` and `q_t` are different distributions: the current-task pairs live in
the region the new task occupies, while the stored old-class Gaussians live in
the old-class support region (which after many boundaries may be weakly
represented in `q_t`).  Minimizing unweighted MSE on `q_t` optimizes `A_g`
where it is trained, not where it is deployed; the mismatch is the covariate
shift / support-extrapolation error of the boundary transport.

**Hypothesis (CSWR).**  Reweighting each refit pair by the bounded density-ratio
responsibility

```
w(z) = p_old(z) / (p_old(z) + q_t(z)) = sigmoid(log p_old(z) - log q_t(z)) in (0, 1)
```

turns the pair loss into a self-normalized importance-weighted estimator of
the transport risk under the overlap/fidelity distribution
`r(z) ∝ p_old(z) q_t(z) / (p_old(z) + q_t(z))`, concentrating the map fit on
the common support of old memory and current-task pairs while keeping every
weight bounded (finite variance, no unbounded `p/q` explosion).  The map should
therefore extrapolate better to the stored old-class support, reducing
per-boundary old-class state drift that compounds across 19 P3 boundaries
(vs 9 P0), and improving retention/coverage without changing any loss term,
optimizer, schedule, prototype write or readout.  No label, task index,
protocol literal or replay sample enters: the weight uses only stored
statistics and the current-task old features.

## 2. Historical basis (checked after the hypothesis was formed)

- **Parent C074 10ep/30ep/200ep**: 10ep passes (P0 8/10 +0.767/+1.990/+1.740,
  P3 16/20 +0.924/+1.780/+0.680); 30ep fails (P0 +1.198/+1.360/-0.230 cov 7/10,
  P3 +1.192/+2.410/+0.520 cov 14/20); 200ep fails (P0 cov 6/10, P3 cov 9-10/20).
  C074 archive states the residual deficit is accumulated boundary
  feature-state/transport drift concentrated in early/mid tasks while late
  tasks improve.
- **Boundary-refit objective edits (all failed 10ep)**: C073 clean-view pairs
  (P3 13/20), C106 two-view pooled pairs (P3 14/20), C090 support SNR penalty
  (P3 14/20), C070 angular cycle closure (P0 6/10, P3 14/20), C042 removing
  `loss_ac` (P0 7/10, P3 15/20).  They altered the pair distribution's *view*,
  added synthetic Gaussian probes/penalties, or removed a loss term.  None
  reweighted the real current-task pairs by a density ratio to the stored
  old-class support distribution.
- **C001–C004 affine support anchor family**: repeatedly re-parameterizing
  ridge-affine teacher anchors did not survive 30ep; the current parent already
  contains one support anchor term on class centres.  CSWR does not change the
  anchor or its teacher; it changes the sample weights of the primary pair MSE.
- **C116 HIBR raw canonical artifact**: at 10ep the gate active with
  `c116_refit_epochs_run=6`, `stopped_early=0` (5 -> 6 epochs, +20 % boundary
  optimization at the same objective) shows the raw 10ep metrics move into
  STAGE_PASSED (P0 +1.000/+2.040/+1.860, P3 +1.016/+1.870/+0.770, coverage
  8/10, 16/20); boundary objective/optimization changes can produce an
  all-positive shift at 10ep without collapsing coverage.
- No entry of `mechanism_fingerprints.json` (C001..C116) implements
  covariate-shift / density-ratio importance weighting of the boundary-refit
  pairs; keyword searches for covariate/density ratio/importance weight return
  no boundary-refit candidate.

## 3. Mathematical formulation

Stored old-support mixture (all in the boundary old frame):

```
p_old(z) = (1/C) sum_{c=1}^{C} N(z; mu_c, Sigma_c)
log p_old(z) = logsumexp_c [ -0.5 (S log 2pi + logdet Sigma_c + (z-mu_c)^T Sigma_c^{-1} (z-mu_c)) ] - log C
```

Cholesky precisions `Sigma_c^{-1}` and `logdet Sigma_c` are precomputed once
per boundary from `old_means`, `old_covs` with the repository's numerical
jitter convention (`1e-4 * mean_diag + 1e-8`, eigh fallback), fail-closed.

Current-task pair density (batch plug-in):

```
q_t(z) = N(z; m_q, S_q),  m_q = mean_batch(z_old),
S_q = (z_c^T z_c)/(B-1) + (1e-4 mean_diag + 1e-8) I.
```

Bounded responsibility weight and weighted pair risk:

```
w(z_i) = sigmoid(log p_old(z_i) - log q_t(z_i)) in (0,1)
L_w(theta) = sum_i w_i ||A_theta(z_old,i) - z_new,i||^2 / sum_i w_i .
```

Estimand: define the overlap/fidelity distribution
`r(z) = p_old(z) q_t(z) / (p_old(z)+q_t(z)) / Z_r`, where
`Z_r = ∫ p_old q_t/(p_old+q_t) dz`.  Since `r(z)/q_t(z) = w(z)/Z_r`, the
self-normalized weighted risk is a consistent importance-sampling estimator
`E_q[w l]/E_q[w] = E_r[l]`; `w` is bounded in `(0,1)`, unlike the raw
likelihood ratio `p/q`, so its variance is controlled.  Effective sample size
`ESS/B = (Σw)^2/(B Σw^2)` is logged; if `Σw <= 1e-6 B` or any non-finite value
appears, the batch falls back to uniform weights (parent arithmetic) and the
fallback is counted.  Only the pair MSE term is weighted; the affine support
anchor, `alpha * loss_ac`, epoch budget, optimizer, LR schedule and QMC
transport are untouched.

## 4. Mechanism path and code mapping

- New module `src/approach/h6_c118_cswr.py`:
  - `flag_enabled(cfg)` (`H6InvariantConfig.use_old_support_weighted_refit`,
    True on H6-AR only; `GLIA_H6_C118=0` kill switch);
  - `_precision_logdet(cov)` Cholesky + eigh fallback;
  - `OldSupportModel(means, covs)` precomputes per-class precision/logdet and
    `weights(z_old)` returns `(w (B,), stats)` with weight mean/max/ESS/fallback;
  - `build_old_support_model(means, covs)` fail-closed `None`;
  - `weighted_mse(pred, target, weights)` self-normalized weighted MSE;
  - `WeightStatsAccumulator`, `telemetry_record(acc, task)`.
- `src/approach/bicyc_lebt.py`:
  - import; in both `_adapt_unrouted_quadrature` and `_adapt_routed`, build
    the support model once per boundary from `old_means`/`old_covs` (cloned
    before transport, old classes only);
  - in the refit loop replace `loss_cur = F.mse_loss(z_old_to_new, z_new)` by
    `w, st = model.weights(z_old); loss_cur = weighted_mse(z_old_to_new, z_new, w)`
    when active, original `F.mse_loss` otherwise;
  - after the loop emit one `h6_c118_cswr` record per boundary via `_apg_emit`.
- `src/approach/h6_invariant_ops.py`: appended-last field
  `use_old_support_weighted_refit: bool = False`.
- `src/approach/glia61/config.py`: `use_old_support_weighted_refit=True` on
  the `H6-AR` entry only.
- `tests/test_h6_c118_cswr.py`: Verification Contract V1–V7.

## 5. Invariants

- Flag off: no model build, no weight computation, no telemetry; parent
  arithmetic bit-identical.
- No protected files, no task-index/protocol/class-count branch, no labels,
  no replay/exemplars, no synthetic probe points, no new tunable hyperparameter
  (only the fixed numerical jitter `1e-4 mean_diag + 1e-8` matching existing
  covariance code).
- Only the primary pair MSE term in the boundary refit is reweighted; epoch
  count, optimizer, LR schedule, support anchor, `loss_ac`, QMC transport,
  prototype write and readout unchanged.
- Weights bounded in (0,1); fail-closed to uniform on degenerate/non-finite.

## 6. Verification Contract

- V1 flag only on H6-AR config, default False, honours `GLIA_H6_C118=0`.
- V2 weights equal the exact `p/(p+q)` responsibility computed with
  `torch.distributions.MultivariateNormal` densities; strictly in (0,1); ~0.5
  when mixture and batch model coincide.
- V3 `weighted_mse` equals `F.mse_loss` under uniform weights and the manual
  self-normalized weighted mean otherwise.
- V4 covariate-shift synthetic: weighted refit regression has lower target
  (old-support) MSE than unweighted regression on the same current-task pairs.
- V5 degenerate weights fail closed to uniform with `fallback=True`; malformed
  support models return None.
- V6 accumulator/telemetry numeric fields with `h6_c118` event prefix.
- V7 source wiring in both refit loops, H6-AR config and default-off field.

## 7. Predicted effects and falsification

- **P0 10ep**: all six signed deltas > 0, coverage >= 8/10; weights nondegenerate
  (`c118_weight_ess_frac` in ~[0.05, 1], `c118_weight_mean` > 0, fallback
  batches 0 in normal operation); expected small positive shift on retention
  cells (t5/t9).
- **P3 10ep**: all six deltas > 0, coverage >= 16/20; old-support reweighting
  should act more strongly on the 19-boundary P3 chain; expected lift of thin
  cells t8/t13/t14/t19 via lower old-class transport drift.
- **Long horizon**: as feature drift grows with boundaries, `q_t` departs more
  from `p_old`, so the covariate-shift correction becomes more consequential;
  predicted F_last/coverage improvement at 30ep/200ep relative to C074.

Falsification conditions:
1. Inert/miswired: `c118_active == 0` or `c118_batches == 0` on any cell; or
   weights degenerate (ESS -> 1 with mean weight uniform across all batches,
   i.e. model sees p_old == q_t everywhere) and metrics identical to parent.
2. Variance collapse: `c118_weight_ess_frac` < 0.05 on all boundaries (weights
   concentrate on a handful of pairs, making the refit noisy) without metric
   improvement.
3. Harmful: any of six 10ep signed deltas <= 0, or coverage P0 < 8/10 /
   P3 < 16/20, or P3 d_F_last/d_A_inc degrades vs C074.
4. Causal test failure: in the synthetic covariate-shift test (V4) weighted
   regression fails to improve target MSE, or on real telemetry
   `c118_logp_gap_mean` is indistinguishable from 0 on every boundary.

## 8. Experiment plan (Controller-owned)

Formal 10ep seed0 P0/P3 screening under live `task.gates` (six signed deltas
> 0 and coverage P0 >= 8/10, P3 >= 16/20), matched B0-H6WEIGHT; only on pass
-> 30ep seed0 -> 200ep seeds [0,1].  Canonical metrics: six signed deltas,
terminal coverage vector, per-task terminal deltas.  Mechanism diagnostics:
per-boundary `h6_c118_cswr` records (`c118_batches`, `c118_fallback_batches`,
`c118_weight_mean`, `c118_weight_max`, `c118_weight_ess_frac`,
`c118_logp_gap_mean`, `c118_weighted_loss_mean`).  Worker starts no GPU training.

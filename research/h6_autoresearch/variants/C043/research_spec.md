# C043 — Cross-Class Pooled Correlation-Shape Shrinkage of Transported Class Gaussians

## Research Problem and Core Hypothesis

**Problem.** H6 stores each class as a diagonal-loaded Gaussian `(mu_c, Sigma_c)`. The
frozen BiCyc readout L2-normalises features and means, diagonal-loads each covariance by
`shrink_cov(Sigma_c, 3)`, applies `norm_cov`, and takes the argmin Mahalanobis distance.
Old-class Gaussians are transported at every task boundary through the boundary-fitted
nonlinear `A_g` via deterministic QMC clouds. Two facts make the off-diagonal correlation
shape of a transported class covariance a high-variance, heterogeneous object: (i) each
class supplies only its own feature sample and then an independent sequence of nonlinear
pushforwards, and (ii) the readout's fixed diagonal loading reduces but does not remove
class-specific correlation noise. C015 already saturates the 10ep coverage boundary
(P0 8/10, P3 16/20) with P0 terminal deficits concentrated on old tasks (t5 = -0.3,
t9 = -2.0; t1 tie) and P3 on t8 = -0.8, t13 = -2.0, t14 = -2.4, t19 = -2.6. Both
recent task-objective candidates that perturbed acquisition changed the razor-thin
coverage set (C041 XPAS and C042 pure-transport adapter fit both fell to 7/10, 15/20).

**Core hypothesis (C043).** Part of the terminal old-class loss in H6 comes from
*class-specific correlation-shape estimation and transport noise*, not from class-mean
transport itself. Each old class's Pearson correlation matrix `R_c` is an independent,
increasingly distorted estimate of a shared feature-space covariance geometry. Replacing
only the off-diagonal correlation shape of every transported old-class covariance by a
convex combination toward the equal-weight cross-class pooled correlation

`R~_c = (1-rho) R_c + rho R_pool`, `R_pool = (1/C) sum_c R_c`, `rho = 0.5`,

while preserving each class's diagonal variance profile and trace exactly, is a
scale-invariant James-Stein/hierarchical shrinkage step. It lowers metric-estimation
variance without moving class means, without changing newborn prototypes, and without
changing the backbone or adapter objectives. We expect this to stabilize old-class
readout decisions on the thin coverage tasks, raising terminal coverage above the strict
gates while retaining all six positive canonical deltas.

## Historical Evidence Basis

- Parent C015 (`7dfec3241f23`) passed 10ep v3_strict with P0 deltas
  `+1.440/+0.469/+1.730` (coverage 8/10) and P3 `+1.940/+0.909/+0.740` (16/20), then
  failed 30ep confirmation (`P0 A_last=+0.02, F_last=-0.43, coverage 5/10; P3 13/20`).
- C042 (`63e18f45e3e7`) removed `loss_ac` only from boundary adapter fitting: P0 deltas
  `+1.070/+0.260/+2.010`, P3 `+1.790/+0.879/+0.600`, coverage 7/10 and 15/20
  (`ALGORITHM_GATE_FAILED`). It lowered P0 A_last by 0.37 relative to C015 while improving
  F_last, showing that perturbing the transport map/objective alone trades A_last for F_last.
- C041 (`505a1652de79`) added cross-prototype angular potential XPAS: deltas
  `+1.210/+0.569/+1.270` and `+1.730/+0.924/+0.420`, coverage 7/10 and 15/20; it raised
  several P3 peaks but also raised forgetting on early tasks and lost the same coverage
  count.
- C016 scalar gauge, C019 affine `W Sigma W^T`, C021 Jacobian congruence, C032 raw
  covariance sync, C033/C039 `C_slow`, C038 residual closure all changed covariance/moment
  state globally and failed 10ep coverage. C036's self-distance gauge modified only the
  auxiliary raw readout buffer and was inert on canonical `acc_tag`; it is not evidence
  about covariance pooling.
- Unlike those candidates, C043 (a) acts on the *stored `self.covs` slice actually
  consumed by the canonical normalized readout and next QMC cloud*, (b) changes only
  correlations (never trace, per-coordinate variance, means, or `covs_raw`), and (c) uses a
  cross-class hierarchical pooled target rather than an identity/Jacobian/global scalar.

## Mathematical Derivation

Let `Sigma_c in R^{D x D}` be the stored covariance of old class `c = 1..C` after a
boundary transport (`C >= 2`), symmetric positive definite with diagonal
`v_c = diag(Sigma_c) > 0`, standard deviation vector `s_c = sqrt(v_c)`, and Pearson
correlation matrix

`R_c = diag(s_c)^{-1} Sigma_c diag(s_c)^{-1}` with `diag(R_c) = 1`.

Define the equal-weight pooled correlation `R_pool = (1/C) sum_{j=1}^C R_j`. Under the
hierarchical model `R_c = R_0 + E_c` with shared population `R_0` and class-specific
deviation `E_c`, `R_pool` is an unbiased estimate of `R_0` whose noise vanishes as `C`
grows, while each `R_c` is an independent noisy realization further distorted by transport.
The convex James-Stein-style update with universal `rho in [0,1]` is

`R~_c = (1-rho) R_c + rho R_pool`,
`Sigma~_c = diag(s_c) R~_c diag(s_c)`.

**Properties.**

1. *Exact diagonal/trace preservation.* `diag(R~_c) = (1-rho)*1 + rho*1 = 1`, hence
   `diag(Sigma~_c) = v_c` and `tr(Sigma~_c) = tr(Sigma_c)` for every class. This isolates
   correlation shape from the scalar covariance gauge (C016) and from feature-scale drift.
2. *Positive semidefiniteness.* Each `R_c` is PSD; a convex combination of PSD matrices
   `R~_c` is PSD; diagonal congruence preserves PSD, so every pooled covariance remains a
   valid Gaussian covariance.
3. *Scale and protocol invariance.* `R_c` is invariant to any positive scalar rescaling
   of `Sigma_c`, and `rho = 0.5` does not depend on task index, protocol label, class count
   or budget; no task-specific parameter is introduced.
4. *Exact effect on the canonical readout.* `train_loop` forms
   `S_c = sym(shrink_cov(Sigma_c, 3))` then `norm_cov(S_c)`. Because `shrink_cov` adds
   `3 * mean(diag(Sigma_c)) * I`, for `Sigma_c = diag(s_c) R_c diag(s_c)` we have
   `shrink_cov(Sigma_c, 3) = diag(s_c) (R_c + 3 I) diag(s_c)` (the diagonal mean is
   `tr(Sigma_c)/D = mean(v_c)`), and `norm_cov` cancels the diagonal congruence. Thus the
   readout metric is exactly the normalised correlation of `R_c + 3I`; pooling replaces
   `R_c` by `R~_c` inside this metric while leaving its diagonal loading unchanged and
   keeping class means fixed.
5. *Effect size.* With `rho = 0.5` a heterogeneous correlation direction moves halfway
   toward the cross-class mean at each boundary. Because the same operator is applied at
   each boundary to the whole old-class slice, class-specific correlation deviations are
   progressively averaged while shared global feature correlation is retained.

## Mechanism Path and Code Mapping

- `src/approach/h6_invariant_ops.py`:
  - add inert-by-default `H6InvariantConfig.use_transported_cov_pooling = False` and
    `transported_cov_pool_rho = 0.5`;
  - add `pool_correlation_shapes(covs, rho=0.5, eps=1e-8)` implementing the formula with
    finite/positive-diagonal/shape validation, exact diagonal restoration, symmetry
    enforcement, and telemetry (`mean_abs_corr_shift`, `mean_rel_fro_change`,
    `max_rel_fro_change`, `trace_preserved_max_abs`, ...).
- `src/approach/glia61/config.py`: enable `use_transported_cov_pooling=True` and
  `transported_cov_pool_rho=0.5` only for `H6-AR`. All other registered variants remain
  bit-identical to their pre-C043 path.
- `src/approach/bicyc_lebt.py`: add `_c043_cfg`, `_c043_cov_pool_enabled`, and
  `_c043_apply_transported_cov_pooling(t, phase, n_old)`. Call it inside
  `_adapt_unrouted_quadrature` (pre-onset QMC-GC path) and `_adapt_routed` (LEBT-active
  path) after all old classes have been transported and written to `self.covs`, before the
  PGQ task record and before `create_distributions` adds new classes.
  It rewrites only `self.covs[:n_old]`; `self.means`, `self.covs_raw`, LEBT/APG bases,
  support weights and `covs_inverted` recomputation are untouched. Each active boundary
  emits `c043_transported_cov_pooling` through the existing APG JSONL emitter.

## Invariants and Scope

- No task index / task-position / protocol-label / future-information branch: the helper
  receives only the current stored old-class covariances and a universal `rho`.
- No sample replay, exemplars, extra parameters, or evaluator/B0/pin changes.
- Default-off flag: with `use_transported_cov_pooling=False` no covariance is changed and
  no C043 record is emitted, so all non-`H6-AR` paths and legacy tests are bit-identical.
- `self.covs_raw` stays the transported raw covariance; only the Gaussian memory `self.covs`
  used by the readout and next QMC cloud is pooled.
- Invalid covariance / non-finite values fail safe without mutating state and emit an
  `active=0` error record.

## Verification Contract

- Unit-level: exact preservation of diagonal/trace, symmetry, PSD, halfway pooling formula,
  scale invariance, validation errors, rho=0 identity, fail-safe invalid path, and boundary
  telemetry (`active=1`, `c043_boundaries_active`, `c043_total_classes_pooled`,
  `mean_abs_corr_shift > 0`, `mean_rel_fro_change > 0`).
- Path-level: AST parse of modified files; source-level assertion that both
  `_adapt_unrouted_quadrature` and `_adapt_routed` invoke `_c043_apply_transported_cov_pooling`;
  config gate checks that only `H6-AR` enables the flag; targeted regression tests on the
  affected modules (`test_h6_c015_support_pold_calibration`, `test_r341_pgq`, invariant-ops
  suite, scope-inertness tests).
- Controller-scheduled formal test (Worker never runs training): 10ep seed0 `v3_strict`
  with P0/P3 canonical deltas, coverage, and mechanism diagnostics. Promotion to 30ep
  seed0 and 200ep seeds `[0,1]` only after formal 10ep pass.

## Failure and Falsification Conditions

- `active=0` on any old-class boundary with `n_old >= 2`, or covariance diagonal/trace not
  preserved, or non-PSD output: implementation invalid.
- On Controller 10ep seed0, any of the six signed canonical deltas `<= 0`, or coverage
  P0 `< 8/10`, or P3 `< 16/20`: C043 hypothesis falsified at screening.
- Mechanism-channel falsifier: C043 records show active pooling with non-trivial
  `mean_abs_corr_shift`, yet canonical per-task coverage and old-class forgetting are
  unchanged relative to C015 and/or old-class covariance metrics show no shift; then
  correlation-shape noise is not a material bottleneck.
- Long-horizon falsifier (if promoted): 30ep P0 `d_F_last <= 0` or coverage `< 8/10` /
  `< 16/20`, or 200ep two-seed acceptance fails.

## Experimental Plan (Controller-scheduled)

| Stage | Protocol | Budget | Seed(s) | Gate / matched B0 |
|---|---|---|---|---|
| Screen | P0 (T10), P3 (T20) | 10ep | 0 | v3_strict: all six signed deltas > 0; coverage >=8/10, >=16/20; B0 matched by protocol/budget/seed |
| Confirm | P0, P3 | 30ep | 0 | v3_strict confirmation, same canonical metrics and coverage >=80% |
| Final | P0, P3 | 200ep | [0, 1] | v3_strict two-seed mean six deltas > 0 and per-seed coverage >=80% |

Observe canonical `A_last`, `A_inc`, `F_last` signed deltas, terminal per-task delta matrix,
coverage, and C043 telemetry (`active`, `mean_abs_corr_shift`, `mean_rel_fro_change`,
`n_old`). Success requires formal Gate pass; failure stops at the first failing stage and
is returned to research for postmortem. Real-time `task.gates` / `stage_config.json`
override the summary table if they differ.

<!-- C043_RESEARCH_SPEC_END -->

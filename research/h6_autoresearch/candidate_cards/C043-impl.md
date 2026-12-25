# C043 — Cross-Class Pooled Correlation-Shape Shrinkage of Transported Class Gaussians (CCP)

## Scientific Hypothesis

H6 stores each class as a Gaussian `(mu_c, Sigma_c)` and, after each task boundary,
transports every old-class Gaussian through the boundary-fitted nonlinear `A_g` via QMC
clouds. The frozen canonical readout (`is_normalization=True`) compares L2-normalised
features and means under the correlation matrix obtained from `shrink_cov(Sigma_c, 3)`
followed by `norm_cov`. Each old class's off-diagonal Pearson correlation `R_c` is an
independent noisy estimate that is further distorted by repeated nonlinear transport. The
fixed diagonal loading damps every off-diagonal uniformly but cannot borrow statistical
strength across classes. C015 saturates the 10ep coverage threshold (P0 8/10, P3 16/20)
with old-task terminal deficits (P0 t5=-0.3; P3 t8=-0.8 despite +3.2 peak and +4.0 excess
forgetting, t13=-2.0). I hypothesise that cross-class hierarchical shrinkage of the
correlation shape of transported old-class covariances toward the equal-weight pooled
correlation `R_pool`, while preserving each class's diagonal variances and trace exactly,
is a scale- and protocol-invariant variance-reduction step that stabilises old-class
readout decisions and improves terminal coverage across P0/P3.

## Mechanism and Mathematics

For `C >= 2` old classes with symmetric positive covariances `Sigma_c`, let
`s_c = sqrt(diag(Sigma_c))` and `R_c = diag(s_c)^-1 Sigma_c diag(s_c)^-1`. Define
`R_pool = (1/C) sum_j R_j` and

`R~_c = (1-rho) R_c + rho R_pool`, `Sigma~_c = diag(s_c) R~_c diag(s_c)`, `rho = 0.5`.

Then `diag(Sigma~_c) = diag(Sigma_c)` and `tr(Sigma~_c) = tr(Sigma_c)` exactly; PSD is
preserved because `R~_c` is a convex combination of PSD correlation matrices and diagonal
congruence preserves PSD. `R_c` is invariant to per-class scalar covariance scale, and the
pooled target uses equal class weights. `shrink_cov(Sigma_c,3)` equals
`diag(s_c)(R_c+3I)diag(s_c)` and `norm_cov` cancels the congruence, so the canonical
readout metric depends exactly on the correlation of `R_c+3I`; C043 substitutes `R~_c`
there while leaving class means, diagonal loading, newborn prototypes, and every protected
file untouched. `self.covs_raw` is deliberately not modified.

## Difference from Closed Historical Mechanisms

- Not C016 scalar covariance gauge: trace is preserved exactly; only correlation shape is
  regularized.
- Not C019 affine covariance replacement, C021 Jacobian congruence, C032 raw sync, C038
  residual closure, C039/C033 `C_slow`: no transport-map algebra or moment closure is
  replaced; C043 pools across classes and acts only on `self.covs[:n_old]` after the
  parent moment write.
- Not C036 self-distance gauge: C036 modified an auxiliary buffer not consumed by canonical
  `acc_tag`; C043 changes `self.covs` before `train_loop` rebuilds `covs_inverted`.
- Not C041/C042 acquisition/objective changes: C043 does not touch backbone features,
  adapter loss or newborn classes; it targets old-class covariance-shape noise.

## Boundary Telemetry

Every active boundary emits `c043_transported_cov_pooling` into `apg_s<seed>.jsonl` via
`_apg_emit` with `phase` (`unrouted`/`routed`), `n_old`, `rho`,
`mean_abs_corr_shift`, `mean_offdiag_before`, `mean_offdiag_after`,
`mean_rel_fro_change`, `max_rel_fro_change`, `trace_preserved_max_abs`,
`c043_boundaries_active` and `c043_total_classes_pooled`. Invalid covariance fails safe
with `active=0` and an `error` field without mutating state.

## Changed Files

- `src/approach/h6_invariant_ops.py` (config fields + `pool_correlation_shapes`)
- `src/approach/bicyc_lebt.py` (boundary helpers, calls in both adaptation paths)
- `src/approach/glia61/config.py` (`H6-AR` enablement, rho 0.5)
- `tests/test_h6_c043_cov_pooling.py` (9 verification-contract tests)
- `research/h6_autoresearch/variants/C043/` (four research files)
- `research/h6_autoresearch/candidate_cards/C043-impl.md`

## Readout and Gate Predictions (Controller-scheduled)

- 10ep seed0 `v3_strict`: all six signed canonical deltas > 0; coverage P0 >= 8/10 and
  P3 >= 16/20; old-class terminal tasks benefit without weakening parent A_last/F_last.
- 30ep seed0 and 200ep seeds `[0,1]` only if promoted: sustained correlation-shape
  regularization with positive deltas and per-seed coverage >=80%.
- Falsified by any 10ep signed delta <= 0, coverage below threshold, or active pooling
  records with non-trivial shifts but no canonical movement. Formal experiments are
  Controller-owned; no GPU training was run by Worker.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Old-class correlation-shape estimation and nonlinear-transport noise is a material retention bottleneck in H6; pooling each transported old-class Pearson correlation halfway toward the equal-weight cross-class pooled correlation while preserving diagonal variances and trace exactly reduces class-conditional metric variance and improves terminal coverage on P0/P3 without moving means or newborn prototypes.", "falsifier": "Active boundary pooling with mean_abs_corr_shift > 0 and exact diagonal/trace preservation, but 10ep coverage stays below P0 8/10 or P3 16/20 or any signed canonical delta is non-positive.", "activation_counts": ["apg", "pgq"], "effect_counters": {}} -->

## Engineering Verification Summary

- Local AST parse OK for all modified Python files; `scientific_fields.json` validated.
- Local CPU dry-run (torch 2.15 with only a `torchmetrics` import stub): 9/9 new tests OK.
- Server CPU verification (fresh candidate-specific remote directory, independent base
  archive + payload SHA256 manifest, `jittor_env`, `CUDA_VISIBLE_DEVICES=''`) is logged in
  `_evidence_evolve_C043_01_bbe3977b/server_test_C043_*.json`; no formal training/GPU use
  or protected-file edits occurred.

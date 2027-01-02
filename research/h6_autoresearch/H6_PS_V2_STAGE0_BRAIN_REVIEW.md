# H6-PS v2 Stage 0 — Brain Review (Conditional Rejection)

**Reviewed implementation:** `executor/h6-ps-v2` @ `800065b1d3eec4995339fe8592461b12ab633ed8`  
**Reviewed report:** `H6_PS_V2_STAGE0_REPORT.md` on `evidence/H6-PS-GATE-FORENSICS`  
**Decision:** **Stage 0 is NOT signed off yet. No GPU authorization.**  
**Reason:** two semantic issues were found by source review despite 27/27 reported tests passing.

## 1. Confirmed positive results

The report's engineering achievements are accepted provisionally:
- official runner's patched paths reach `bicyc.Appr.eval` and the guarded SidecarBank hook;
- the hook is after official Bayes distance construction and before both predictions;
- flag-off preserves the legacy `argmin(dist)` branch;
- v1 raw-gate injection was removed;
- per-owned-class gate state and schema v2 are implemented;
- reported identity pins and frozen H6 hash match the authorized base;
- no GPU run or candidate allocation occurred.

These establish integration reachability and legacy isolation, but do not establish correctness of the synthetic calibration distribution or non-interference with H6 training RNG.

## 2. Blocking issue A — Gaussian samples are drawn from the inverse covariance

In `src/approach/h6_plasticity_sidecar.py::SidecarBank.recalibrate_official`, the current code assigns:

```python
mu = means.detach().float().cpu()
P = covs_inverted.detach().float().cpu()
...
zs = _safe_sample_gaussian(mu[j], P[j], N_DRAWS_PER_CLASS, gen)
dist = official_distance(zs, mu, P, self.is_normalization)
```

The second line of the sample call is mathematically wrong: `P[j]` is the **precision matrix** used by the deployed quadratic form, not the class feature covariance. A sample from `N(mu_j, covs_inverted[j])` is not a sample from the stored H6 class Gaussian `N(mu_j, covs[j])`. For a well-conditioned covariance, this reverses the variance spectrum; for P3's ill-conditioned matrices it can radically distort the synthetic distribution.

The implementation already receives `covs` and `covs_raw` from `bicyc_lebt_apg.py`. The intended generator is the stored covariance in the raw H6 feature space, i.e. the post-adaptation class covariance `self.covs[j]` passed as `covs[j]`; the official distance must still be evaluated with `covs_inverted`. Do not sample from `covs_raw` unless a separate source audit proves that it is in the same adapted feature frame as `means`. If `covs` is absent, fail closed and mark calibration unavailable; never silently use precision as covariance.

Required correction:
- keep separate variables `sample_covs` and `precision`;
- sample `zs ~ N(means[j], sample_covs[j])`;
- score those samples with `official_distance(zs, means, precision, is_normalization)`;
- keep the official evaluation distance arithmetic unchanged;
- report the exact covariance source and any sampling-only numerical stabilization (e.g. jitter), without modifying deployed H6 covariance or precision.

Why current tests missed it:
- test group 7 checks determinism and metadata but never checks the generated sample covariance against the supplied `covs`;
- test group 8 uses identity matrices for both covariance and precision, so the inversion error is invisible;
- consequently the claimed calibration exactness only proves deterministic reuse of the same wrong generator.

Required tests:
1. Non-isotropic diagonal covariance with clearly distinct variances (e.g. diag([0.1, 0.5, 2.0, ...])) and precision inverse. Verify a large seeded sample's empirical covariance is close to the supplied sample covariance, not its inverse.
2. A full SPD non-diagonal covariance test.
3. A regression assertion that the distance calculation uses precision while sampling uses covariance.
4. Missing covariance input fails closed and cannot fall back to precision.
5. Recompute alpha, per-class gamma and A with corrected sampling; ensure deterministic results and unchanged global RNG.

## 3. Blocking issue B — Sidecar training consumes the global RNG stream

In `TaskSidecar.train_task`, the `seed` argument is recorded in `train_meta` but is not used to seed model initialization, prototype initialization or data iteration:
- `TinySidecarCNN()` initializes parameters using global PyTorch RNG before `train_task` is called;
- `proto_head = nn.Parameter(torch.randn(...))` consumes global PyTorch RNG;
- iterating the supplied `trn_loader` may consume its sampler/DataLoader generator and stochastic dataset-transform RNG.

This training occurs from `bicyc_lebt_apg.Appr._h6ps_train_task_sidecar` after each task. Therefore Sidecar creation/training can advance random streams that the next H6 task uses. That violates the invariant that adding H6-PS must not perturb the stable H6 learner's training trajectory except through the intended readout residual. The current RNG test only covers calibration sampling, not Sidecar construction/training.

Required correction:
- make Sidecar initialization and training deterministic from the passed per-task seed;
- isolate and restore Python, NumPy, CPU PyTorch and relevant CUDA RNG states around Sidecar-only work, or use explicit private generators/samplers and a deterministic augmentation path;
- ensure the current-task data-loader iteration does not leave the shared H6 loader/sampler RNG advanced;
- do not globally reseed the process as a shortcut.

Required tests:
1. Snapshot Python `random`, NumPy, CPU torch and all relevant CUDA RNG states before Sidecar construction + complete `train_task`; assert byte-identical states afterward.
2. Run two independent Sidecar training calls with same seed and fixed data; assert identical initial/final state dict, prototypes, margins and metadata.
3. Run with different seeds and show the seed actually changes initialization/training (unless the deterministic data/model happen to make it provably invariant).
4. Verify H6's next-task RNG draws and loader order are identical with Sidecar work enabled vs skipped, holding all else fixed.
5. Include validation-loader calibration and prototype extraction in the RNG-isolation test, not just optimizer training.

## 4. Stage 0 re-certification requirements

Do not launch GPU work. Do not create a candidate ID. Do not modify v1, the evidence branch, official runner, LEBT onset, H6 covariance estimation, or the fixed fusion coefficient.

Executor should make a focused correction on a new follow-up commit/branch from the current v2 implementation, then rerun:
- all 27 H6-PS v2 tests (expanded with the required cases);
- full 230-test suite and report no new failures;
- exact flag-off parity;
- official-distance parity;
- identity/source-manifest checks;
- parameter/FLOP limits;
- deterministic calibration and Sidecar RNG non-interference.

Return a concise delta report with corrected source lines, test evidence, new manifest hash and exact commit. Preserve the current v2 Stage 0 report and commit as historical evidence; append a review/addendum rather than rewriting it.

## 5. Authorization state

**GPU authorization remains withheld.** Controller resource ownership is independent and must be rechecked after CPU re-certification. Passing these fixes only makes v2 eligible for a new Brain review; it does not automatically authorize 10ep. After review, Brain will explicitly decide whether to release GPUs for the official 10ep P0/P3 seed0 screen.

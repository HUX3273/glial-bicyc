# R375 — QMC-GC-C016-RMT: readout-aligned moment transport

**Branch:** `brain/r375-qmc-gc-c016-radial-moment-transport`  
**Algorithm implementation checkpoint:** `ec171e3776b08060f08c7b625975267d586301c3` (subsequent commits add task-local telemetry, tests and wording fixes; use the PR head SHA as the final execution identity)  
**Base:** `executor/h6-autoresearch` at R374 final report commit `a957776de15ec069ed71364f390dd3b782b725fe`  
**Candidate ID:** `QMC-GC-C016-RMT`  
**Status:** Brain implementation complete; not yet tested or trained by Executor.  
**Scope:** H6-internal coordinated algorithm change; no external controller, replay buffer, new trainable module, or evaluator change.

## 1. Why this candidate

R374's 30ep three-arm experiment showed that changing only the plastic-channel route (native APG / identity / SGCP) produced small differences. Identity was modestly better on diagonal and peak, but none of the arms repaired P0's acquisition/coverage deficit. R371's 200ep SGCP results were strongly F-favourable but accuracy-negative; the SGCP branch is not retained.

Historical evidence gives a more useful joint design target:

- R336/C022's angular-only D anchor produced large 30ep acquisition gains, but F_last worsened sharply and task gains were concentrated late.
- R332/C018's predictive-Fisher metric for the coordinate D loss improved 30ep accuracy/F directions but at 200ep collapsed to near-zero A_last/A_inc gain; its F improvement came from a lower peak.
- R335/C021 showed that replacing coordinate D regression with old-posterior KL—even after dose matching—lost both accuracy and the H6 retention effect.
- R340 established that repeated Gaussian closure creates real multi-hop distributional divergence, but did not establish that reducing that divergence alone improves terminal accuracy.
- R371 established that global conflict suppression is not a reliable way to preserve late-task acquisition.
- R374 indicates that the APG route alone is not the dominant short/medium-budget bottleneck.

The candidate therefore does not revisit APG thresholds, SGCP, posterior-KL replacement, or Gaussian persistence. It combines three compatible H6-internal changes aimed at the observed acquisition/retention exchange.

## 2. Candidate algorithm

### 2.1 QMC-GC state transport

Keep the established deterministic QMC Gaussian-closure state path unchanged:
- same whitened Sobol design and run-seed-derived identity;
- same Cholesky convention, sample count, moment estimator, covariance processing, and state write;
- no persistent particle cloud.

### 2.2 Exact predictive-Fisher old basis (C016 geometry)

Replace the C003 class-centre proxy basis with the already implemented C016 predictive Fisher of the exact normalized Mahalanobis readout. The basis is computed from stored old-class means and the current official `covs_inverted`, with the exact L2-normalization Jacobian when the official normalized readout is active.

Use the existing PR-adaptive rank (2–12) and soft spectral mask. This is not empirical-logit EFM; it is the stored-statistics predictive Fisher already implemented and tested in C016. It targets the functional sensitivity of the deployed readout rather than treating between-class mean offsets as a sufficient proxy.

### 2.3 Readout-aligned angular + distributional radial-moment D anchor (new RMT objective)

Let (x=z_{old}) be the detached old-model feature and (y=D_g(z_{new})) the routed new-to-old feature. Define radii and unit directions:
[
r_x=|x|,quad r_y=|y|,quad u_x=x/r_x,quad u_y=y/r_y.
]

The exact pointwise Euclidean identity is:
[
|y-x|^2=(r_y-r_x)^2+r_xr_y|u_y-u_x|^2.
]

The frozen H6 objective constrains both terms pointwise. C022 removed the radial term entirely, which freed acquisition but allowed retention to deteriorate. R375 preserves the readout-consumed angular term and replaces samplewise radial correspondence with batch radial-distribution calibration.

Angular candidate component:
[
L_{ang}=\frac{1}{S}\mathbb E\|u_y-u_x\|^2.
]
Its dose reference is the exact tangential component of the original coordinate MSE:
[
R_{ang}=\frac{1}{S}\mathbb E[r_xr_y\|u_y-u_x\|^2].
]

Radial candidate component:
[
L_{rad}=\frac{1}{S}\left[
(\bar r_y-\bar r_x)^2+
\frac{(\operatorname{Var}(r_y)-\operatorname{Var}(r_x))^2}
{\bar r_x^2+\epsilon}
\right].
]
Its dose reference is the radial component of the original coordinate MSE:
[
R_{rad}=\frac{1}{S}\mathbb E[(r_y-r_x)^2].
]

Each component has its own detached EMA dose ratio:
[
\alpha_{ang}=\operatorname{EMA}(R_{ang})/
               \max(\operatorname{EMA}(L_{ang}),\epsilon),
\quad
\alpha_{rad}=\operatorname{EMA}(R_{rad})/
               \max(\operatorname{EMA}(L_{rad}),\epsilon),
]
with the existing conservative numerical cap (10^4). The new D objective is:
[
L_{RMT}=\alpha_{ang}L_{ang}+\alpha_{rad}L_{rad}.
]

Thus the total scalar loss dose tracks the two corresponding components of the original coordinate MSE, while the gradient geometry changes: angular directions are trained in the readout's normalized feature geometry, and radial calibration preserves only the batch first two moments rather than pinning every sample's radius. No manually tuned mixture coefficient is introduced.

### 2.4 Retained H6 mechanisms

- Native H6 APG plastic/KD split remains enabled and unchanged.
- Existing LEBT (P_A/P_D), A/D adapters, cycle and pair losses remain unchanged.
- (lambda_{bi}=2.95), optimizer, backbone, schedule, official readout and evaluator remain unchanged.
- No SGCP/SBGCP, C019 identity route, C020/C021 posterior target, C022 angle-only target, C023 dose-only angle target, or new readout is active.

## 3. Why the combination may resolve the three pathologies

- **Metric conflict:** angular acquisition and radial retention are represented as separate geometric components. F is no longer expected to be inferred from a single coordinate MSE or from angle-only loss.
- **Task bias:** the Fisher basis follows actual old-readout sensitivity; the radial moments are computed over the current batch and have no task-position schedule. Both mechanisms respond to the stored state, not a fixed task index.
- **Long-chain degradation:** the new objective avoids samplewise radial overconstraint while retaining low-order radial calibration; QMC-GC remains unchanged. This is intended to prevent both excessive radial freedom and the late-task plasticity tax of a static coordinate anchor.

These are design hypotheses, not claimed results. The first experiment should judge the candidate by canonical accuracy/retention and task coverage, not by telemetry aesthetics.

## 4. Source changes made by Brain

- Added `src/approach/h6_readout_moment.py`: pure differentiable angular/radial-moment objective plus detached EMA dose matching.
- Added `H6InvariantConfig.use_readout_moment_transport`.
- Registered `QMC-GC-C016-RMT`: QMC-GC + C016 predictive-Fisher basis + adaptive rank/soft mask + RMT D objective.
- Registered the candidate in `pgq_state.VARIANT_TO_MODE` and the runner's QMC seed/diagnostic allowlists.
- Wired the objective into the existing H6 `_distill_routed` D-anchor selection.
- Added fail-closed runtime checks for candidate activation, predictive-Fisher basis, QMC-GC state mode, and native APG retention.
- Added per-task RMT activation and finite-loss/dose telemetry; task-local probes are reset at each eligible build and fail closed if any required objective/dose field is missing.
- Added `tests/test_h6_readout_moment.py` with geometry, dose, gradient, config and QMC identity tests.

No tests were executed by Brain. No training or GPU experiment was run.

## 5. Executor taskbook — short candidate-first ladder

### Stage 0 — implementation validity, no training

On the exact HEAD above:
1. `python -m py_compile src/approach/h6_readout_moment.py src/approach/lebt_controller.py src/approach/bicyc_lebt.py src/approach/glia61/config.py src/approach/pgq_state.py fsccl74/run_h6_reset.py`
2. `PYTHONPATH=src python -m unittest tests.test_h6_readout_moment tests.test_h6_invariant_ops -v`
3. `PYTHONPATH=src python -m unittest discover -s tests -v`
4. Verify candidate config has QMC-GC closure, predictive-Fisher basis, adaptive rank/soft mask, RMT on, APG routing on, SGCP off; verify no other candidate-only objective is active.
5. Run one zero-epoch identity probe for P0 seed0. Confirm `GLIA_H6_VARIANT=QMC-GC-C016-RMT`, `GLIA_H6_RUN_SEED=0`, `lambda_bi=2.95`, and both `pgq_s0.jsonl` and `pgq_eval_s0.jsonl` are created.
6. Verify the eligible task build records `old_basis_src=mahalanobis_predictive_fisher`, `r375_readout_moment_transport=true`; after one real training batch, `r375_diag_complete=true` and all required loss/dose probes are finite.
7. Confirm gradients flow through the existing routed D_g map to the distiller and current feature path exactly as the frozen D anchor does; the old-model target is detached and receives no gradient, and neither the QMC cloud nor stored Gaussian state is updated.

Stage 0 failure stops the candidate; do not launch training with a silent fallback.

### Stage 1 — 10ep seed0 screen

Run only:
- P0, seed0, 10ep/task;
- P3, seed0, 10ep/task.

Reuse exact protocol/budget/seed-matched B0-H6WEIGHT baselines. Do not rerun B0. This is a screen, not promotion proof. Continue to Stage 2 if the implementation is live/finite and neither protocol shows a catastrophic collapse (both ΔA_last and ΔA_inc below −2pp). Do not gate on 10ep F_last, task coverage, or small metric sign changes; record them as context only. The point is to avoid spending time on a broken candidate, not to demand a premature win.

### Stage 2 — 30ep × 3 seeds

If Stage 1 passes the no-collapse screen, run P0/P3 × seeds 0/1/2 at 30ep/task (six runs). Reuse exact matched B0-H6WEIGHT 30ep baselines. This is the main candidate decision budget; no 200ep is authorized or required in this taskbook.

Report canonical `A_last`, `A_inc`, `F_last`, `P_w), paired seed deltas, 80%-coverage (P0 8/10, P3 16/20), per-task diagonal/terminal margins, and the identity:
[
\Delta F_{last}=\Delta P_w-\Delta A_{last}.
]
Keep P0 and P3 separate. Do not average protocols together.

### Stop boundary

No 200ep, no further mechanism, no coefficient sweep, and no automatic next candidate. Return the complete Stage 1/2 metrics and source identity to Brain for the next algorithm decision. Preserve all failed attempts and logs.

## 6. Main falsifier

If RMT preserves F but again produces no A_last/A_inc gain, the radial-moment relaxation did not recover useful plasticity. If it produces C022-like accuracy gains while F deteriorates, the two radial moments are insufficient to preserve old readout function. If it improves both aggregate accuracy metrics and coverage while keeping F below B0 on both P0/P3, advance it as a promising candidate; defer causal ablation until after a candidate has demonstrated that performance.

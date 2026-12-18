# R346 — Decision-sufficient H6: exact boundary capsules and teacher correction

**Status:** Brain research decision + Executor implementation/smoke-test handoff.
**Parent:** executor/h6-autoresearch at 0fe362c1a6a8efcd757da9d8485c75914b42676c (R345 Stage 0 complete).
**Scope:** behavior-preserving diagnostic instrumentation only. No DSP loss implementation, no optimizer change, no benchmark run authorized in this PR.

## 0. Brain ruling

R345 returns BLOCKED_MISSING_ARTIFACTS, not a negative result for decision-sufficient preservation. Its score-helper parity passed exactly (32 cases, max score difference 0.0), and production class_ca_states is permanently zero in the inspected source, so the active LEBT score is raw-feature Mahalanobis with an identity Ca factor. The only blocker was missing exact R344 task-local state.

The correct next move is not to search indefinitely for old snapshots or substitute R330/R340 state. It is to repair the experiment's observability: capture a compact, provenance-bound H6 boundary capsule during a future diagnostic run, without changing any training decision.

### Mathematical correction to R345

R345 proposed constructing current-class old-space teacher moments by applying learned D_g to current features. That is unnecessarily indirect. In the actual H6 adapter-training loop, the frozen previous model is already evaluated on every current-task minibatch:

\[z_i^- = f_{t-1}(x_i), \qquad z_i^+ = f_t(x_i).\]

The code uses these exact paired features to train A_g(z_i^-) approximately equal to z_i^+. Therefore current classes' old-coordinate proxy moments can be estimated directly from z_i^-, with no D_g extrapolation. D_g is not the teacher and must not enter the DSP reference construction.

This removes an avoidable teacher-error source. It does not prove that the resulting old-space teacher is accurate on old Gaussian support; that remains an empirical kill test.

## 1. Source facts grounding the correction

At R345 source identity c708c38 (same 45-file source manifest as R344; Stage-0 documentation commits do not alter the algorithm):

- src/approach/bicyc_lebt.py::_adapt_routed constructs A_g = ctl.wrap(adapter, A).
- In each adapter minibatch, under no_grad, it computes z_new = self.model(images) and z_old = self.old_model(images).
- It optimizes F.mse_loss(A_g(z_old), z_new), plus the existing anti-collapse term and already-enabled pre-existing terms, if any.
- Before adapter fitting, old_means = self.means.clone() and old_covs = self.covs.clone() preserve the old Gaussian state.
- The routed adapter is a fresh MLP warm-started from adapter_module; the actual deployed map is the wrapped A_g, not the bare MLP.
- LEBTController.wrap(adapter, A) applies the current P_A router. Reproduction requires adapter weights plus the exact router matrix and relevant controller/basis state.
- Production class_ca_states has only the zero initialization writer. Do not create or infer nonzero Ca values.

These are direct source facts, not inferred from function names.

## 2. Corrected DSP reference/student construction

Let C_o be old classes and C_t current classes at a boundary.

### 2.1 Old-coordinate reference G_t^-

For old classes, use the exact pre-adaptation stored Gaussian (mu_c^-, Sigma_c^-), c in C_o.

For current classes, use paired previous-model features already produced by H6:

\[Z_{t,j}^- = \{f_{t-1}(x_i): y_i=j, x_i\in D_t\},\]
\[\mu_j^- = \operatorname{mean}(Z_{t,j}^-),\qquad \Sigma_j^- = \operatorname{Cov}(Z_{t,j}^-),\quad j\in C_t.\]

This is a genuine previous-coordinate representation of current-task examples, not a learned D_g reconstruction. It remains a proxy distribution based on finite current-task samples and augmentation, not ground truth.

### 2.2 New-coordinate student G_t^+

For current classes, use exact current-task Gaussian statistics already computed by H6 in the new coordinate system.

For old classes, map independent synthetic support from each stored old Gaussian through the exact deployed A_g:

\[u_{c,n}=\mu_c^-+L_c z_n,\qquad y_{c,n}=A_g(u_{c,n}),\]
\[\mu_c^+=N^{-1}\sum_n y_{c,n},\qquad \Sigma_c^+=\operatorname{Cov}(y_{c,1:N}).\]

Use the exact QMC-GC deterministic z_n, seed, Cholesky/fallback policy and covariance processing if the diagnostic arm is QMC-GC. Save its seed/hash and map identity. Do not substitute Monte Carlo or a different sample design. Student scores must use the same mu, Sigma, Pi conventions as deployed evaluation.

### 2.3 Actual score profile

Use the exact R345 parity-tested readout:
- before LEBT / scope=train: official normalized Mahalanobis when configured;
- active LEBT: raw-feature Mahalanobis, with production Ca vector (all zero, hence gate=1);
- optional hybrid only if the resolved run config activates it.

No log-determinant, class prior, softmax conversion, textbook Gaussian Bayes replacement, or inferred Ca gate.

For score vector s in R^C:

\[H_C=I-C^{-1}\mathbf1\mathbf1^\top,\qquad q(s)=\frac{H_Cs}{\sqrt{C^{-1}\|H_Cs\|_2^2+\epsilon}}.\]

The proposed DSP loss remains:

\[L_{DSP}=\frac1{|C_o|K}\sum_{c\in C_o}\sum_{k=1}^K\|q(s_t^+(A_g(u_{ck});G_t^+))-\operatorname{stopgrad}q(s_t^-(u_{ck});G_t^-)\|_2^2.\]

It is not implemented or authorized in R346. Evaluate teacher top-1 against each synthetic old-Gaussian query's generating class. Also report old-to-new takeover, top-1 agreement, centered-profile error, pairwise-margin sign agreement and the pointwise gamma/2 condition. A reference worse than the student is not a valid target.

## 3. R346 Boundary Capsule — exact content contract

The capsule is a diagnostic sidecar emitted at a task boundary. It must not be read by the trainer, alter any branch, or affect RNG state. Write atomically and accompany it with a SHA256 manifest.

Required fields:

1. **Identity:** repo commit, source-manifest hash, resolved-config hash, protocol, seed, epoch budget, task index, class order/task offsets, run ID, Python/Jittor/PyTorch/CUDA versions and device.
2. **Old/new class statistics:** old_means, old_covs, current-task means/covs, post-transport means/covs, exact covs_inverted, covariance mode/shrinkage/normalization flags and numerical fallback/jitter metadata.
3. **A transport:** bare adapter state dict, P_A, U_new, router/controller version and all scalar configuration required to reproduce ctl.wrap(adapter,A). Store a wrapped-map parity fingerprint on fixed probe vectors.
4. **D transport (diagnostic only):** bare distiller state and P_D/U_old if already available; do not use it to construct the corrected teacher.
5. **Paired current features:** z_old, z_new, labels and sample count captured from the existing first adapter epoch. Save feature vectors only; never save images, paths, filenames or old examples. Record complete coverage versus drop_last truncation.
6. **Quadrature identity:** QMC-GC Z seed/hash, N, S, Cholesky policy and per-class map hashes. Do not save a persistent cloud to training state.
7. **Readout:** exact Ca state (expected all zeros), LEBT active/scope, normalization/hybrid settings, class order, covariance inverse and canonical score parity fingerprints.
8. **Integrity:** file hashes, tensor shapes/dtypes, finite checks, no NaN/Inf and explicit capsule_complete boolean. Partial capsules are never complete.

Paired feature vectors are current-task features already computed during adapter fitting. They are not old image replay and are not fed back into training. Do not persist raw images or labels beyond the paired feature labels needed for class statistics.

## 4. Instrumentation invariants

- Default-off; no change to default H6 behavior.
- Under capture flag: no extra forward/backward pass, optimizer call, data-loader iteration, RNG draw, tensor mutation, or model/buffer mutation.
- Capture z_old/z_new from existing first adapter epoch only; detach and copy to CPU after existing forward calls. Do not retain autograd graphs.
- Capture old Gaussian state before adaptation and post-transport state after adaptation. Capture exact A/router state only after adapter training.
- Optimizer state is not required for frozen-snapshot gradient feasibility; if captured, mark nonessential and never use it to resume training.
- Compare capture-off/on in deterministic CPU synthetic harness: identical loss scalars, gradients, parameter/buffer hashes and RNG states. A CUDA smoke may check serialization and memory overhead but is not a benchmark.
- Store sidecar outside model/checkpoint directory so resume logic cannot discover it.
- Failure to write capsule logs an error but must not alter or abort training. Report missing/incomplete capsule.
- No Ca repair, DSP loss, adapter warm-start changes, sampling or covariance changes.

## 5. Executor handoff — authorized Stage 0 only

### Stage 0A: implementation and tests

1. Pin Executor branch. Expected parent is 0fe362c1a6a8efcd757da9d8485c75914b42676c. If moved, report and stop before editing.
2. Implement opt-in boundary capsule under research/r346_capsules/ plus the smallest necessary instrumentation hook in src/approach/bicyc_lebt.py. No other algorithm-path edits.
3. Add tests for capture-off/on equality of RNG, model parameters/buffers, losses and gradients; feature capture shapes/class coverage/no graph retention; wrapped A reconstruction from adapter+P_A (max abs error <=1e-6); covariance/score helper parity with R345 (<=1e-6 and exact argmax); manifest hashes/atomic write/partial-write failure; and absence of raw images or filesystem paths.
4. Validate serialization against existing R330/R340 bundles only as a format/loader smoke test. Historical data must not be used for R345 teacher or DSP-gradient conclusions.
5. Run full test suite. No benchmark training in Stage 0A.

### Stage 0B: two short live capture smoke jobs, only after Stage 0A passes

Run exactly two diagnostic jobs, each 10ep, seed 0:
- P0 / QMC-GC / seed 0
- P3 / QMC-GC / seed 0

Use R344 resolved algorithm settings (N=10000, S=64, full covariance, Bayes, normalize on, lambda_bi=2.95; no other changes). The only difference is the default-off capture flag and capsule output path. This is a diagnostic capture smoke, not a candidate performance test, not a reproduction claim and not eligible for benchmark gates.

Stop after these two jobs. Verify all task boundaries have complete capsules (or list exact missing boundaries), paired features cover expected current classes, reconstructed A maps and score paths match live execution, capsule writes do not mutate training state/RNG, and resource cost/capsule sizes are acceptable.

Do not run 30ep or 200ep. Do not run B0. Do not implement DSP. Return to Brain.

### Stop codes

- PASS_CAPSULE_PIPELINE: tests pass and both smoke jobs yield complete identity-bound capsules.
- FAIL_BEHAVIORAL_INVARIANCE: any capture-on/off change to RNG, loss, gradient, model/buffer or canonical metric.
- FAIL_RECONSTRUCTION_PARITY: A wrapper, covariance or score reconstruction fails tolerance.
- BLOCKED_MISSING_BOUNDARIES: required boundary state cannot be captured.
- BLOCKED_RESOURCE_COST: sidecar overhead is too large or unsafe.
- INCONCLUSIVE: partial evidence that does not support a clear verdict.

No 30ep/200ep, DSP training or automatic promotion follows Stage 0B.

## 6. Conditional research sequence — not authorized

If R346 passes, Brain will use only the new exact P0/P3 capsules for offline teacher reliability, support convergence, score-profile and A-only gradient analysis. The corrected teacher uses z_old pairs, not D_g(z_new).

Only if those analyses pass will Brain write a separate DSP implementation PR. Any later training comparison will isolate DSP from QMC-GC and all other H6 settings, use the canonical evaluator, and follow 10ep -> 30ep with P0/P3 independently passing all three official metrics plus the frozen task-coverage gate. No 200ep is automatic.

## 7. Brain bet and falsification

**Bet:** the main unresolved issue remains a support mismatch: A_g is optimized on current-task paired features but applied to synthetic old Gaussian support. The corrected old-coordinate teacher can be built from the frozen old model's actual current-task features, avoiding the unnecessary D_g teacher approximation.

**Falsification:** close DSP before implementation if (a) corrected old-space teacher is less reliable than current student on held-out old Gaussian support, (b) transported student profile is already at numerical floor, (c) A-only gradient is zero/non-finite or held-out directional derivative is not negative, or (d) score preservation merely reproduces an incorrect teacher and worsens generating-class top-1.

**Evidence status:** R344 per-task deltas and R345 artifact gap are verified. Availability of paired z_old/z_new is directly visible in source training loop. Corrected teacher reliability and causal link to terminal accuracy remain untested.
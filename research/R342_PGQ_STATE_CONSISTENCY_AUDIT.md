# R342 — PGQ State-Consistency Audit and Next-Generation Design Notes

**Status:** Brain-only research note. Does not modify R341, Executor code, active runs, or experimental authorization.  
**Purpose:** identify hidden confounds in Persistent Gaussian Quadrature (PGQ), derive a mathematically cleaner state update, and define follow-up alternatives without interrupting R341.

## 0. Executive conclusions

1. **R341 remains a justified falsifiable experiment.** AdaGauss independently confirms the exact baseline pattern: it resamples from the currently stored Gaussian at every task boundary, maps samples through a current-task adapter, and refits Gaussian moments. It does not retain particles across tasks [Ryp24]. PGQ tests a specific change to this sequential Gaussian approximation.
2. **A state-consistency caveat exists in the generic PGQ definition.** H6 stores covariance after applying shrink_cov, optional diagonalization, and optionally an H6 covariance hook. R341 says to retain the mapped cloud itself. If those operations materially change covariance, the persistent cloud no longer has the same first two moments as the Gaussian state H6 stores. The next PGQ transport then starts from a different covariance than QMC-GC. With registered default shrink=0 and no covariance hook, the mismatch is only the 1e-8 I floor; this is negligible but must be verified from the resolved run config.
3. **The general solution is moment-consistent PGQ (MC-PGQ):** after the existing H6 covariance processing, apply a deterministic affine reconditioning to the mapped cloud so its empirical mean and covariance exactly equal the mean and covariance written into H6 state. This retains higher-order non-Gaussian structure (up to an orthogonal rotation after standardization) without making covariance shrinkage a second experimental factor.
4. **Do not hot-patch R341 while it is running.** First inspect Stage-0 config and tests. If shrink=0, adaptation_strategy=full, and all covariance hooks are disabled, R341's original update is effectively moment-consistent to numerical precision. If any nontrivial covariance transform is active, mark the mismatch and have Brain decide whether a separate revised candidate is needed before Stage 1. Do not silently alter the in-flight candidate.
5. **A memory/constitution issue must be explicit:** PGQ stores about 244 MiB of synthetic feature-space quadrature state at 100 classes. It is not image replay and does not enter any loss or optimizer, but it is persistent non-parametric class-state memory. If "no old replay" prohibits any persistent old feature-space samples, PGQ would violate that stricter interpretation. R341 currently interprets the ban as no old images/exemplars and no replay into training; that interpretation must be stated.

## 1. Exact source audit

Verified on Executor HEAD df4a865674f4e839f3251ed3bc43925a60f36481.

### 1.1 Task order

src/approach/bicyc.py::train_loop performs:
1. train current-task backbone;
2. for t>0, call adapt_distributions;
3. create new-class distributions;
4. construct covs_inverted for the unchanged readout.

The H6 override _adapt_routed performs the task-local adapter fit, builds A_g=ctl.wrap(adapter,"A"), maps each old-class state, writes means/covariances, and updates covs_raw. New-class PGQ initialization must therefore occur after inherited create_distributions, while old-class cloud transport occurs inside _adapt_routed.

### 1.2 Covariance state versus readout covariance

src/approach/bicyc.py::shrink_cov is:
\[
S(C)=C+\alpha_1\operatorname{mean}(\operatorname{diag}C)I
+\alpha_2\operatorname{mean}(C_{ij}:i\ne j)(\mathbf 1-I)+10^{-8}I.
\]
With self.shrink=0, shrink_cov(C,0) is C+1e-8 I.

The H6 state write in _adapt_routed is:
- cov_raw_new = torch.cov(samples_new.t());
- cov_new = self.shrink_cov(cov_raw_new, self.shrink);
- optional diagonalization;
- optional H6 shrink_covs hook;
- self.covs[c] = cov_new;
- self.covs_raw[c] = cov_raw_new.

The readout later applies a separate shrink_cov(covs[i],3) before inversion in train_loop. That is readout-only regularization, not the covariance state used as the next task's transport source. Do not use this extra readout ridge as PGQ's target covariance.

The optional H6 covariance hook transport_and_shrink_covariances can materially change covariance:
\[
C^\star=(1-\beta)C+\beta\,\sigma^2 I+10^{-4}I
\]
when enabled, with beta depending on class hop count and sample count. It is disabled by default, but R341 must inspect resolved flags. The hook is not equivalent to the tiny 1e-8 I floor.

### 1.3 Precise caveat

R341 currently describes:
\[
X^{raw}_{k}=A_{g,k}(X_{k-1}),\quad
\mu_k=\operatorname{mean}(X^{raw}_k),\quad
C^{raw}_k=\operatorname{Cov}(X^{raw}_k),
\]
then stores Xraw as the persistent cloud while storing Cstar=S(Craw) as H6 covariance.

Thus Cov(XPGQ_k)=Craw_k != Cstar_k whenever state processing is nontrivial. QMC-GC instead regenerates from Cstar. The arms then differ in both higher-order closure and covariance regularization applied to the next transport input.

For the registered baseline, if self.shrink=0, adaptation_strategy=full, the H6 covariance hook is disabled, and no additional state covariance transform is active, the only discrepancy is 1e-8 I. In that case do not delay R341 for a generic edge case; log the exact maximum covariance mismatch.

## 2. Moment-consistent PGQ: exact affine correction

Let X in R^(N x S) be the mapped cloud after applying the exact task-local A_g. Compute unbiased empirical moments:
\[
\hat\mu=\frac1N\sum_i X_i,\qquad
\hat C=\frac1{N-1}(X-\hat\mu)^T(X-\hat\mu).
\]
Apply the exact existing H6 state-write logic to obtain:
\[
\mu^\star=\hat\mu,\qquad C^\star=\operatorname{H6CovProcess}(\hat C).
\]

If hatC and Cstar are positive definite, define the symmetric positive-definite Bures/Gaussian optimal-transport map:
\[
T=\hat C^{-1/2}
\left(\hat C^{1/2}C^\star\hat C^{1/2}\right)^{1/2}
\hat C^{-1/2}.
\]
Then T hatC T=Cstar. For row-vector samples, set:
\[
\widetilde X=(X-\hat\mu)T+\mu^\star.
\]
Therefore:
\[
\operatorname{mean}(\widetilde X)=\mu^\star,\qquad
\operatorname{Cov}(\widetilde X)=T^T\hat C T=C^\star.
\]

This is a deterministic affine recoloring of the mapped cloud. It does not Gaussianize it. Its standardized cloud is preserved up to an orthogonal rotation:
\[
(\widetilde X-\mu^\star)(C^\star)^{-1/2}
=
(X-\hat\mu)\hat C^{-1/2}Q
\]
for an orthogonal Q. Every centered p-th cumulant transforms by T tensor-powered p; non-Gaussian skewness, kurtosis, and multimodality are retained in transformed coordinates rather than set to Gaussian values.

### 2.1 Why Bures map rather than arbitrary Cholesky recoloring?

A Cholesky map can also enforce the target covariance, but it is basis/order dependent. The symmetric Bures map is the unique positive-definite Gaussian optimal transport map between the two SPD Gaussian moment surrogates and minimizes quadratic displacement among Gaussian affine transports. Its use here is only a deterministic moment-reconditioning operator; the source cloud itself is non-Gaussian, so do not claim it is optimal transport for the full non-Gaussian particle distribution.

The formula is described in Ho & Zemel (2025), an arXiv preprint [Ho25], and follows Bures-Wasserstein geometry. The preprint distinguishes SPD and degenerate cases. For this project require SPD rather than invoking non-unique singular extensions.

### 2.2 Numerical contract

- Compute hatC, Cstar, and matrix square roots in float64; cast corrected X back to persistent float32 only after checking achieved moments.
- Symmetrize covariance matrices before eigendecomposition.
- Require finite eigenvalues and strictly positive minimum eigenvalues under a predeclared numerical threshold.
- Do not silently add arbitrary jitter or clip eigenvalues beyond existing H6 policy.
- If hatC is rank deficient, a deterministic invertible affine map cannot increase its rank to match a full-rank Cstar. Fail closed and report rank/eigen-spectrum; do not conceal collapse by injecting random noise.
- Keep covs_raw[c]=hatC to preserve H6 semantics. Keep covs[c]=Cstar. The corrected cloud is the next transport input.
- For QMC-GC, regenerate from (mu*,C*) using the same fixed Z. Both arms then have identical first two moments at every boundary; only standardized higher-order shape differs.

### 2.3 Required tests if MC-PGQ is adopted

1. Exact moment match: after correction, mean and covariance errors meet a strict float32 tolerance.
2. Identity: if Cstar=hatC, then T≈I and corrected X≈X.
3. Gaussian source/target: test known SPD pairs and compare with analytic Bures distance/map.
4. Higher-order retention: on a skewed/multimodal cloud, correction must preserve standardized sliced skew/kurtosis and sliced Wasserstein up to expected orthogonal rotation; it must not collapse them to zero.
5. Affine invariance: rotate feature coordinates and verify Bures-corrected cloud transforms equivariantly within tolerance.
6. Degenerate failure: singular hatC must fail closed; no hidden jitter, Gaussian fallback, or random noise.
7. State parity: after every boundary, PGQ cloud empirical first two moments must match self.means/self.covs, excluding the separate readout ridge.
8. covs_raw semantics: covs_raw must equal pre-reconditioning raw mapped covariance, not corrected or shrinkage covariance.

## 3. Memory and compute audit

At C=100, N=10,000, S=64, float32 persistent clouds require:
\[
100\cdot10{,}000\cdot64\cdot4=256{,}000{,}000\text{ bytes}=244.14\text{ MiB}.
\]
The shared Z requires another 2.44 MiB. This is a material increase over Gaussian sufficient statistics (means plus covariances are about 1.6 MiB in float32 for 100 classes, excluding auxiliary tensors).

For a two-layer S to 32S to S adapter, one point requires approximately:
\[
S(32S)+(32S)S=262{,}144
\]
multiply-accumulates (MACs), excluding bias and GELU.

- P0/T10: 450 old-class boundary updates × 10,000 points = 4.5 million mapped points, about 1.18e12 MACs per run.
- P3/T20: 950 updates × 10,000 = 9.5 million mapped points, about 2.49e12 MACs per run.

This is the same order of adapter mapping work as existing H6 N=10,000 Gaussian transport; the principal added cost is persistent host memory and CPU↔GPU transfer, not asymptotic adapter compute. Record actual wall-time and peak host/GPU memory.

## 4. Memory-constitution issue: what PGQ is and is not

PGQ is not stored images, not actual old feature exemplars extracted from old images, not a training replay batch, not passed through CE/KD/adapter/backbone optimization, and not a classifier input at inference.

PGQ is nevertheless a persistent set of synthetic feature-space quadrature nodes per old class. At 244 MiB it is materially richer than the Gaussian sufficient statistics used by the original exemplar-free method. It is best described as non-parametric synthetic distribution state, not merely a small diagnostic cache.

Therefore:
- Under the R341 interpretation (no old image/exemplar replay and no replay into training), it is compatible.
- Under a stricter rule (no persistent old feature-space sample state of any kind), it is not compatible.
- This distinction must be explicit in any paper claim about exemplar-free/memory-free learning. Do not claim zero-memory or statistics-only storage for PGQ.

## 5. Literature synthesis and design implications

### 5.1 AdaGauss is the exact repeated-closure precedent

The full AdaGauss paper [Ryp24] explicitly states the update order: train current-task features, fit new Gaussians, train an adapter using only current-task pairs, sample N=10,000 points from each stored old Gaussian, map them through the adapter, and refit means/covariances. At the next task it samples again from the newly fitted Gaussian. It does not retain particles. This confirms that R340's repeated closure pattern is a central design choice in an established EFCIL family, not an implementation accident.

AdaGauss does not use covariance shrinkage in its standard method; it uses an anti-collapse loss during feature and adapter training. Its ablation reports that replacing the anti-collapse term with shrinkage 0.5 lowers performance. This matters because PGQ must match H6's actual covariance state processing, not borrow AdaGauss's shrinkage assumptions.

### 5.2 Gaussian-particle hybrids support a continuum, not a free lunch

The 2026 Augmented Gaussian Sum Filter preprint [Tsa26] formalizes a continuum between particle-like and Gaussian-sum-like representations by splitting Gaussian covariance into sampled-center spread and local Gaussian-kernel covariance. Its adaptive covariance rule responds to estimated local nonlinearity, but its theory is derived for Bayesian filtering, with stated approximations; it does not directly transfer to deterministic class-feature transport.

The 2022 Particle Flow Gaussian Particle Filter [Com22] moves particles through an observation-conditioned flow but then fits a Gaussian posterior and redraws particles at the next time step. It therefore does not solve the persistent higher-order state question. It emphasizes importance correction and warns that high-dimensional particle weights can concentrate.

The scalar power-moment filter [Wu22c] is not a practical direct substitute: its moment-density construction is one-dimensional, and the authors leave the multivariate extension open. A naive full multivariate moment representation at S=64 grows combinatorially.

### 5.3 Decision geometry still limits interpretation

FeCAM [Gos23] finds that class-specific covariance-aware Mahalanobis decisions can outperform a linear classifier trained on Gaussian pseudo-features, even with 20,000 pseudo-features per class in its experiment. This reinforces that quadrature nodes are not themselves a better classifier. PGQ must keep the actual H6 Mahalanobis readout fixed and test old-class margins/accuracy.

The 2026 Geometry-Anchored Transport paper [Xu26] reports gains from jointly learning an analytic Mahalanobis-weighted affine anchor and nonlinear residual under current-task paired features, but the available PDF lacks supplementary material and it does not establish a comparison to PGQ or the project's failed posterior/cycle objectives. It is a separate training-time transport mechanism and should not be mixed into R341.

## 6. Additional R341 interpretation rules

1. PGQ vs QMC-GC is the causal mechanism contrast. If both perform similarly, persistent state is not validated even if both beat B0; the improvement may come from deterministic QMC integration rather than persistence.
2. A positive PGQ-vs-QMC-GC contrast must appear in actual old-class decisions, not only closure diagnostics. Report per-protocol paired seed differences in old-only accuracy and true-class margin distributions.
3. Do not use synthetic-cloud margin as a substitute for validation accuracy. R340 Level C is a surrogate feature-space diagnostic. Actual validation samples are the bridge.
4. Do not conflate per-class state covariance with readout covariance. The extra shrink_cov(cov,3) before inversion is downstream readout regularization; it is not next-task transport covariance.
5. If the cloud collapses or becomes rank-deficient, this is a substantive result about A_g's support map. Do not mask it with extra jitter or unregistered noise.
6. Do not promote based on only A_last/A_inc. Existing F_last and 80% per-task coverage gates remain mandatory separately on P0 and P3.

## 7. Follow-up design ladder — not authorized for implementation now

Keep these as future research choices, not concurrent R341 arms:

- First choice if R341 has a material covariance-state mismatch: moment-consistent PGQ using the Bures affine correction above. It changes only persistent state representation and matches the exact H6 first-two-moment state.
- First choice if PGQ improves but memory is unacceptable: a small fixed/adaptive Gaussian-sum state per class. This is inspired by [Tsa26], but needs a separate design for deterministic nonlinear feature transport, fixed component budget, component merging, and decision-level validation. It is not automatically simpler or better.
- Do not choose full multivariate power-moment density reconstruction for S=64 without new low-rank/sparse theory; [Wu22c] proves only the scalar construction.
- Do not add a posterior, cycle, Fisher, or pairwise-geometry loss as a reaction to a negative PGQ result. Those routes already have negative project evidence or insufficient causal support.

## 8. Brain decision

R341 remains the active test. No mid-run patch is authorized by this note.

The first evidence to request from Executor is:
1. resolved self.shrink, adaptation_strategy, normalization, and every H6 covariance-hook flag;
2. per-boundary norm(Cov(X_PGQ)-self.covs) and norm(Cov(X_QMC)-self.covs), excluding separate readout ridge;
3. confirmation that covs_raw stores pre-shrink raw moments;
4. measured host memory, GPU peak memory, and task-boundary transport time;
5. PGQ-vs-QMC-GC differences in actual old-class margins/accuracy.

If registered covariance processing is identity plus 1e-8 I, proceed with R341 and record the negligible mismatch. If nontrivial covariance processing is enabled, stop before Stage 1 only if the mismatch exceeds the predeclared numerical tolerance; Brain may then issue a separate MC-PGQ revision. Do not edit an in-flight run or silently reinterpret its results.


## 9. QMC design validity and particle-support diagnostics

The R341 Sobol design is a sensible common-random-number integration choice, but its accuracy must be established empirically for this 64-dimensional nonlinear adapter. Do not cite generic randomized-QMC asymptotics as a guarantee.

### 9.1 What the scrambled-net theory actually guarantees

Owen [Owe97] proves unbiasedness and variance results for randomized nested scrambles of specified digital nets. For smooth integrands under the theorem's assumptions, the stated variance rate is \(O(N^{-3}(\log N)^{s-1})\). However:
- the theorem concerns a scrambled \((t,m,s)\)-net with its stated base and balance assumptions;
- the stronger smooth-integrand result is not a finite-N error bound;
- the paper explicitly warns that the asymptotic benefit may not begin until sample size is very large relative to dimension;
- the theorem does not directly establish the same rate for a generic base-2 Sobol sequence with \(t>0\);
- \(N=10,000\) is not a power of two, so the full set is not a single \(2^m\)-point Sobol net;
- dimension \(s=64\) and the adapter moment integrands are not covered by a project-specific error theorem.

Therefore R341 may call Z a scrambled Sobol/QMC design, but must not claim an \(N^{-3/2}\) error rate or guaranteed superior accuracy at 10,000 points.

### 9.2 Single scramble is not an error estimate

A single fixed scrambled design provides one deterministic quadrature estimate after its seed is fixed. It does not provide a scramble-to-scramble variance estimate. Reusing the same Z at later boundaries creates common random numbers, not independent replication.

Before any future claim that QMC integration error is negligible, run an **offline calibration only** on representative stored Gaussian states and saved task-local adapters:
- generate at least 4 independently scrambled designs, with seeds independent of the model-training seed;
- compare N=2,048, 4,096, 8,192, and 10,000 where feasible;
- measure mean/covariance differences and downstream exact Mahalanobis margin differences;
- compare each to a high-N reference design and to the existing Monte Carlo N=10,000 variation;
- report between-scramble SD, max pairwise discrepancy, and convergence curves separately by protocol and hop;
- do not average multiple scrambles into the actual PGQ state unless that becomes a separately registered algorithm change.

This is not a request to rerun the completed R340 audit. It is a calibration requirement for interpreting R341 if its Stage-0 diagnostics do not already provide independent-scramble evidence at N=10,000.

### 9.3 Equal weights do not imply support adequacy

Surace et al. [Sur17] show that importance-weight degeneracy is one specific particle-filter failure mode; equal weights avoid that particular ESS collapse. They do not show that an arbitrary equal-weight cloud has adequate support. Their feedback-particle-filter scaling result relies on observation-driven interacting particle dynamics, not merely equal weights, and cannot be transferred to PGQ.

For PGQ, monitor:
- empirical covariance eigen-spectrum and effective rank of each cloud;
- minimum eigenvalue and condition number before/after each A_g;
- pairwise duplicate/near-duplicate rate and robust radial quantiles;
- sliced skew/kurtosis and sliced Wasserstein under fixed projections;
- cloud-to-Gaussian moment consistency;
- actual old validation margin/accuracy.

A cloud may remain equal-weight while collapsing onto a narrow manifold. Do not use equal weights, finite covariance, or high nominal N as proof that the cloud still covers old-class support.

### 9.4 Lower-point cubature is a future option, not a current replacement

Butler et al. [But25] propose a spherical-radial double-exponential cubature with \(2S N_q\) points. At S=64, Nq=8 gives 1,024 points and Nq=16 gives 2,048 points. Their numerical evidence is for smooth/radially structured integrals and filtering examples in dimensions 2–6, not H6's 64-dimensional GELU adapter. Their rule does not retain the classical polynomial exactness of standard spherical cubature after the radial DE construction. It is therefore a possible future memory/runtime study, not a justified replacement for the registered N=10,000 Sobol cloud.

### 9.5 Gaussian-mixture alternatives

The Gaussian-sum particle-flow paper [Com22b] empirically shows that multiple Gaussian components can improve approximation in some nonlinear filtering simulations. But its component count is fixed, all components continue to be processed, and total particles scale with component count; it does not implement compact adaptive merging. The AGSF preprint [Tsa26] proposes a covariance-controlled continuum between particle-like and Gaussian-sum-like representations, but its theory and evidence are for Bayesian filtering, not deterministic feature transport.

Thus a small Gaussian mixture is a plausible later compression/representation branch only if PGQ validates the need for non-Gaussian state and its memory cost proves unacceptable. It is not a reason to add components to R341.



## 10. Critical Stage-0 telemetry audit: official readout is not always the deployed H6 readout

A second source audit found a material diagnostics mismatch in the merged R341 implementation. This does **not** alter canonical acc_tag or training, but it means the current PGQ per-class margins must not be interpreted as the primary H6 classifier after LEBT activation.

### 10.1 Actual H6 evaluation branch

The frozen run configuration in src/approach/glia61/config.py sets:
- GLIA_VAR=lebt;
- GLIA_LEBT_START_TASK=5;
- GLIA_EVAL_PRIMARY=official;
- GLIA_LEBT_SCOPE is not explicitly set, so src/approach/bicyc_lebt.py defaults it to full.

The actual LEBT eval method in src/approach/bicyc_lebt.py has this branch:
- if LEBT is inactive, or GLIA_LEBT_SCOPE == "train", it returns the official superclass eval;
- otherwise it calls _evaluate_raw_gate as the primary metric and only computes the official superclass eval as secondary history.

For active LEBT, _evaluate_raw_gate explicitly documents that its primary readout differs from official: it uses raw, unnormalized features and class-wise Ca protection:
\[
d_c(z)=(z-\mu_c)^TQ_c(z-\mu_c),\qquad
g_c=\operatorname{clip}\left(1-\beta\,\operatorname{minmax}(Ca_c),\,0.5,\,1.0\right),
\]
\[
s_c^{LEBT}(z)=-d_c(z)g_c,\qquad \beta=0.08\text{ by default}.
\]
If GLIA_EVAL_HYBRID_EARLY_TASKS is set, the first configured task classes are blended with normalized Mahalanobis distances; its default is zero, so no hybrid is active unless explicitly configured.

### 10.2 What the R341 telemetry currently computes

src/approach/pgq_state.py::_collect_eval_telemetry always:
- L2-normalizes query features and means when is_normalization is true;
- computes s_c=-d_c;
- does not apply class_ca_states or ca_protect_gate;
- does not inspect lebt_active, lebt_scope, or the optional early-task hybrid.

The run loop in src/main_incremental.py confirms that each (stage, eval task) gets exactly two calls: train loader first, test loader second. Thus the telemetry's second-call selection is correct. The mismatch is the score function, not the split selection.

Therefore:
- before LEBT onset, current telemetry matches the official primary readout;
- after LEBT onset under the frozen full scope, current telemetry is an **official-normalized counterfactual**, not the deployed H6 primary readout;
- canonical acc_tag remains computed by the unchanged actual H6 eval path and is not corrupted;
- any Stage-1/Stage-2 report must not call the current telemetry "actual deployed old-class margins" for active LEBT tasks.

The presence of GLIA_EVAL_PRIMARY=official in FROZEN_H6_EFF does not change the inspected LEBT.eval branch: that branch uses lebt_active and lebt_scope to choose its primary output.

### 10.3 Required diagnostics-only correction before relying on Stage-1/2 margin telemetry

Add a readout selector to evaluation telemetry, without changing the classifier or canonical eval:

1. If LEBT is inactive or lebt_scope=="train", compute the official normalized Mahalanobis score exactly as current telemetry does.
2. If LEBT is active and scope is full/readout, compute the exact primary LEBT score using raw features, current covs_inverted, class_ca_states, beta from GLIA_ASG_PROT (default 0.08), and the exact optional early-task hybrid rule.
3. Record readout_kind, lebt_active, lebt_scope, beta, hybrid_tasks, and hybrid_weight in every record.
4. Optionally preserve the normalized official score as a separately named official_counterfactual diagnostic. Never mix its margins with the primary H6 margins.
5. Compute per-class margins, old-only/all-seen accuracy and old-vs-new confusion from the selected primary score matrix. The validation/test data remain evaluation-only and are not stored.
6. Add a synthetic unit test for the raw+Ca score and hybrid path, plus an integration parity test proving telemetry predictions exactly match the predictions of the primary eval function on the same fixed batch. Confirm the canonical returned metrics are unchanged.

This is a diagnostics-only correction. It must not change training, stored class state, optimizer, loss, LEBT/APG operators, covariance processing, or classifier output. The active R341 PGQ/QMC-GC transport implementation remains unchanged.

### 10.4 Brain decision for the 10ep release

Stage 0's algorithmic implementation, config identity, baseline reuse, and 66 tests are otherwise positive. However, the taskbook's intended real-decision bridge is not yet measured by the current telemetry after LEBT onset.

Recommended execution sequence:
- do not discard or rewrite the completed Stage 0;
- perform a small Stage-0.1 telemetry-only patch and parity tests before 10ep;
- retain the existing official-normalized diagnostic under an explicit counterfactual label if useful;
- after Stage-0.1 passes, Brain can release the already-planned 10ep PGQ/QMC-GC screen without changing the algorithm candidate.

If a time-critical 10ep screen is started before this correction, canonical accuracy results remain valid, but all active-LEBT PGQ margin telemetry must be treated as counterfactual and cannot support the mechanism conclusion.

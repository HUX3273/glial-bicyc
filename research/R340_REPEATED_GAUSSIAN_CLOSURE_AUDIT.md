# R340 — Repeated Gaussian Closure and Transport Non-associativity Audit

**Research Brain → Executor taskbook | 2026-12-18**  
Research branch: brain/r338-h6-mathematical-reconstruction  
Executor analysis input: the immutable R330 state-trajectory bundles listed in research/r330_evidence/MANIFEST.json  
**Authorization: offline, read-only mechanism audit only. No training, no optimizer, no backward pass, no source-algorithm changes, no candidate, and no 10ep/30ep/200ep runs.**

## 0. Brain ruling and the question that now matters

Do not implement another generic cycle-consistency, W2, or pairwise-Mahalanobis penalty.

The older ECAF-R2 experiment already made a distribution objective on the D∘A composition decrease while old-class retention collapsed: its A-only arm moved A_last from 41.870 to 32.870 and task-0 terminal accuracy from 41.20 to 10.60; at task 9, old-only separability was 0.537 for the same-batch base and 0.246 for R2-A (the base trajectory starts at 0.988 at task 1). Its unit test constructed a family of A maps for which D∘A was unchanged while A could move old prototypes arbitrarily. ECAF-R3 then constrained pairwise old-class Mahalanobis relations directly in A output space; the mechanism was active, but its three 30ep arms all had A_last below the same-batch base by 0.225–0.405 pp and old-class separability remained below base. These are historical 10-task/two-seed mechanism results, not current formal P0/P3 comparisons, but they are strong negative evidence against simply adding another D∘A or pairwise-geometry loss.

R339, at detached commit 4608a255b6ed7c4f89ed8126353dc97c90304972, proposed a Gaussian D∘A cycle audit. That document is not on the current Brain or Executor branch. Its useful pointwise/cycle probes may remain secondary diagnostics, but its D∘A composition must not be the primary hypothesis or an automatic training target.

### New primary hypothesis: repeated Gaussian closure error

The actual BiCyc/H6 old-memory update applies each task-local nonlinear A transport to samples drawn from a stored class Gaussian, re-estimates a mean and covariance, applies the source-defined covariance processing, then stores only that Gaussian state for the next task. The next transport therefore acts on a Gaussian approximation of the preceding pushforward, not on the preceding pushforward distribution itself.

For class c born at boundary b, define the source-faithful update:
\[
G_{c,b}=\mathcal N(\mu_{c,b},\Sigma_{c,b}),\qquad
G^{H}_{c,k}=\mathcal S_k\!\left[\Pi_G\!\left((A_{g,k})_{\#}G^{H}_{c,k-1}\right)\right],\quad k>b.
\]
Here \(\Pi_G\) is moment matching to one Gaussian and \(\mathcal S_k\) is the exact covariance processing performed by the run (shrinkage, optional diagonalization, and any active H6 covariance hook). This is the actual algorithmic state recursion, up to its finite Monte Carlo estimator.

The contrasting, offline counterfactual is to retain a feature-space particle cloud from the class-birth Gaussian and compose the exact same saved task-local maps without intermediate Gaussian projection:
\[
X^{cont}_{c,b}\sim G_{c,b},\qquad
X^{cont}_{c,k}=A_{g,k}(X^{cont}_{c,k-1}).
\]
At every boundary compare the continuous pushforward cloud with the H6 projected-Gaussian chain. Both paths use exactly the same saved A maps; only the intermediate Gaussian projection differs. This isolates a distinct mechanism from “the A map itself is inaccurate”.

For a smooth nonlinear map, the first pushforward of a Gaussian is generally non-Gaussian. If its third and higher cumulants are \(\kappa_3,\kappa_4,\ldots\), then the next nonlinear map g has, schematically,
\[
\mathbb E_{q}[g(Y)]-\mathbb E_{\mathcal N(\mu,\Sigma)}[g(Y)]
\approx \frac{1}{6}D^3g(\mu):\kappa_3
+\frac{1}{24}D^4g(\mu):\Delta m_4+\cdots,
\]
where q is the true prior pushforward and the Gaussian has the same first two moments. The same omitted moments also enter the output covariance. Thus equal mean/covariance after one map does not imply equal mean/covariance after the next nonlinear map. For affine maps, higher derivatives vanish and first two moments are sufficient; repeated Gaussian closure then introduces no such composition error (apart from finite-sample and explicit shrinkage effects).

A useful error recurrence is
\[
e_{k+1}\ \lesssim\ L_{k+1} e_k+\eta_{k+1},
\]
where e is a distributional discrepancy between continuous and projected paths, L is a local pushforward sensitivity of the next A map, and η is the new error introduced by projecting the current pushforward to the source Gaussian state. This is a mathematical motivation, not an empirical claim that the error must grow monotonically.

**This hypothesis is not yet a candidate method.** The audit must establish whether the projection defect is large enough to alter the future class statistics and the exact Gaussian readout, and whether it is associated with real old-task terminal accuracy. Non-Gaussianity by itself is not sufficient evidence of a performance bottleneck.

## 1. Why this is the first bet now

C022's R337 final-row, paired three-seed mean task margins against B0-H6WEIGHT have a strong retrospective association with the number of later transport boundaries each class experiences:
- P0/T10: Pearson r = −0.951 and Spearman r = −0.964 between candidate-minus-B0 terminal task accuracy and remaining transport hops.
- P3/T20: Pearson r = −0.882 and Spearman r = −0.889.

The underlying C022 margins are the full arrays recorded in the Executor R337 entry; do not reconstruct them from a chart. These correlations are descriptive across ordered class groups, not independent-sample causal tests: class identity, class difficulty, and order can confound them. Still, the same direction in T10 and T20 makes class-age/transport accumulation a stronger first test than a generic stability-plasticity story.

Protocol exposure differs structurally: a class born in P0 can experience at most 9 later transports; one born in P3 can experience at most 19. Across a complete run, the number of old-class transport events is 450 in P0 and 950 in P3 (10 and 5 new classes per task respectively). Use these values only to describe retrospective exposure; **task index, remaining hops, or protocol identity must never become an algorithm input**.

R330 contains the reusable state sequence for 18 exact 30ep streams (P0/P3 × B0-H6WEIGHT/C016/C017 × seeds 0/1/2), with 270 complete task-boundary bundles and 14 files per bundle. This is sufficient to test whether a repeated projection defect exists in the actual H6 transport chain without retraining. It does not contain C022. First inventory existing C022 artifacts read-only; if exact task-local A/router/state snapshots do not exist, explicitly state that R330 can test the general H6 mechanism but cannot establish that this mechanism caused C022's particular per-task pattern. Do not start a C022 replay.

## 2. Verified source contract to reproduce exactly

The source path in the current Executor code has the following semantics:

1. At task boundary, the local transport adapter is created, optionally warm-started from the adapter learned during backbone training, and trained on current-task paired features.
2. The task-local transport wrapper is \(A_g(z)=z+(A(z)-z)P_A\) for routed H6. B0 uses its saved unwrapped A map, matching the R330 convention.
3. For each stored old class, samples are drawn from the stored pre-transport \((\mu_c,\Sigma_c)\), transformed by this task's A_g, and used to calculate the new mean and raw covariance.

The audited R330 source builds the A/D MLP as Linear(S, 32S) → GELU → Linear(32S, S) (with per-run multiplier authoritative; S=64 and multiplier=32 in the standard configuration), then composes A with the saved spectral router P_A. GELU is smooth, so the higher-order Taylor expansion in §0 is an appropriate local description of how non-Gaussian cumulants can affect a later map. The router is linear; the routed composition remains nonlinear whenever the underlying MLP is nonlinear on the class support.

4. The stored covariance used for the next task is the result of the run's actual shrinkage and adaptation-strategy path. The code also stores covs_raw separately; do not accidentally use covs_raw as the sampling covariance.
5. The official evaluation path must be reconstructed from the saved normalization flag, means, covariances/inverse covariances, and exact evaluator. Do not substitute Euclidean distance or a newly invented classifier.

Important distinction: the current readout normalizes query features and class means when the run's normalization flag is active, and uses the source-produced class covariance precision. Do not assume every radial perturbation is either harmless or harmful. Report its effect only after the complete normalization → covariance processing → Mahalanobis distance path.

For each run, read the saved configuration and source identity. The R330 global manifest records:
- executor instrumentation source commit: 5e0def1b0e1db2ab74fb47a85d265abbe6028d3a;
- official B0 source commit: 73c9717621cfdb9d47d2a07b74809b1c2156a046;
- H6 candidate commit recorded for C016/C017 bundles: e2e5ef5008a6bd4b7a3d4e08d1c0b2557b1b148e.
These are not interchangeable. Read the per-run manifest fields and use the exact source corresponding to each saved state; do not simply import the latest Executor HEAD. H6's current branch has moved since these R330 runs.

## 3. Scope and required inputs

Use only the 18 R330 runs in:
- research/r330_evidence/MANIFEST.json
- server root and tals bundle paths declared in that manifest.

The manifest currently records 270 complete task bundles, each with 14 files, and per-bundle SHA256 values. Verify the manifest blob SHA256 and every bundle/file checksum before analysis. Existing R330 and R331A files are immutable inputs; hash them before and after.

For every bundle, establish availability and identity of:
- pre-transport class means and the exact covariance used to draw old Gaussian samples;
- post-transport means, covs, covs_raw, and any saved inverse/readout state;
- task-local transport adapter and router P_A;
- exact per-run adaptation strategy, shrinkage parameter, sample count N, normalization/readout flags, class/task offsets;
- task-local source commit, config identity, and bundle manifest;
- saved fixed old-feature probe and existing R330 support/mean/covariance diagnostics;
- canonical task-level accuracy matrix and final-row per-task accuracies.

Do not assume filenames or tensor keys from R339. Discover them from the immutable per-bundle manifest and actual serialized objects; document exact keys and shapes. If a needed object is absent or ambiguous, mark the corresponding run/task NOT_VERIFIABLE rather than filling it from a newer checkpoint.

Read-only inventory of existing C022 stage-30 run directories is permitted, provided it only lists and hashes existing artifacts. Report whether every task has the task-local transport adapter, P_A, pre/post Gaussian states, and full source/config identity. Do not restore, regenerate, modify, or launch any C022 data. If these artifacts are missing, do not claim C022-specific mechanistic confirmation.

## 4. Exact two-path counterfactual

Perform this analysis for every eligible old class at every subsequent task boundary in each of the 18 R330 runs. Keep B0/P0, B0/P3, C016/P0, C016/P3, C017/P0, C017/P3 and all three seeds separately identifiable.

### 4.1 Birth state and continuous path

For class c introduced at task b, initialize from the exact post-birth Gaussian statistics stored for the class after task b. This is the start of the transport chain; do not apply the task-b adapter to a class that is not yet in memory.

Generate a deterministic feature-space particle bank from that Gaussian:
- use a scrambled Sobol-normal design or another documented low-discrepancy Gaussian design;
- default 2048 particles per class; additionally run convergence checks at 512 and 1024 on a pre-registered stratified subset of classes;
- reuse a fixed, hashed base design across paired paths and runs where dimensions agree;
- save the design seed/digital scramble, point count, dtype, and hash.

For each later boundary k=b+1,...,T−1, apply the exact saved A_g,k map to every particle. Keep the same particles through all later maps. Do not project/re-sample this continuous path between boundaries.

This is a deterministic pushforward of a *stored Gaussian surrogate*, not access to the original old images and not an estimate of the real raw-data distribution. State this limitation in every report table.

**Frozen-map scope:** both paths replay the A_g,k and P_A,k sequence saved from the actual run. The continuous path does not recompute later LEBT masks, backbones, or adapters from its counterfactual moments. This is an open-loop decomposition of the direct repeated-projection effect under the observed map sequence, not a fully retrained closed-loop counterfactual. If R340 is positive, Brain must separately reason about the feedback path before designing a candidate.

### 4.2 H6 projected-Gaussian path

Initialize the projected path from exactly the same birth Gaussian and the same base Gaussian design.

At each later boundary k:
1. Apply the same saved A_g,k map.
2. Estimate the transformed mean and raw covariance.
3. Apply the exact run-specific H6/BiCyc covariance processing used by the training source: shrink_cov, optional diag conversion, and any active covariance hook, with the original parameter values and operation order.
4. Regenerate a Gaussian particle bank from the resulting stored mean and stored sampling covariance using the same fixed standard-normal base design.
5. Use this regenerated bank as the input to the next task-local A map.

The projected path is an offline deterministic approximation of the algorithm's repeated Gaussian closure. It must not be called an exact reproduction of the original Monte Carlo training run unless its moments pass the parity checks below.

### 4.3 Finite-sample / source-parity calibration

The actual R330 training path uses the saved per-run N (BiCyc's parser default is 10,000, but the per-run args/config are authoritative). Our QMC bank is a diagnostic approximation, not the original training sampler.

Before interpreting multi-hop differences:
- on a stratified subset spanning early/middle/late class births and both protocols, compare the one-hop projected-QMC mean/covariance with the exact saved post-transport statistics;
- estimate the original Monte Carlo sampling variability by repeating the original N-point Gaussian draw → saved A map → moment calculation for the same selected class states, in a separate read-only process;
- report normalized mean/covariance parity errors relative to that Monte Carlo variability;
- repeat the selected comparison at QMC sizes 512/1024/2048 and verify that the primary closure metrics are numerically stable;
- verify exact A_g wrapper output against the archived R330 fixed-probe output before processing any class bank.

If the one-hop moment parity is poor beyond the calibrated sampling error, first debug source identity, wrapper, covariance choice, and projection order. Do not interpret downstream closure curves until parity is resolved.

## 5. Primary diagnostics

Report one row per protocol × arm × seed × boundary × class, with class birth index and remaining transport hops as retrospective descriptors. The primary metrics are:

### A. Shape/non-Gaussianity introduced by a single pushforward
At each hop, compare the continuous cloud after A_g with a Gaussian having the same empirical mean and covariance. Use a scale-normalized sliced Wasserstein distance (fixed, hashed random projection directions; at least 128 directions) as the primary shape metric. Report standardized skewness and excess kurtosis summaries as supporting metrics. The purpose is to establish whether the nonlinear A map makes the Gaussian family non-closed on the stored support.

A non-Gaussian one-step output is not yet evidence of accumulated readout damage.

### B. Cumulative closure-induced moment discrepancy
At each boundary compare continuous-path and projected-path moments:
\[
d_\mu(c,k)=\frac{\|\mu^{cont}_{c,k}-\mu^{proj}_{c,k}\|_2}
{\sqrt{\operatorname{tr}(\Sigma^{cont}_{c,k})+\epsilon}},
\]
and report a dimension-normalized, covariance-whitened mean discrepancy as a second view.
For covariance, report both relative Frobenius discrepancy and a numerically stable Bures/Wasserstein-2 covariance distance, normalized by the source covariance scale. Keep mean and covariance results separate.

The first mapped distributions may have identical first two moments; the causal test is whether those moments diverge after later nonlinear maps. Plot the divergence from hop 1 onward. Do not force monotonicity.

### C. Exact Gaussian-readout impact

Use the saved post-transport official readout exactly, including feature normalization, covariance normalization/shrinkage, class-specific precision, class offsets, and evaluation scope. Do not use the H6 APG or an alternative readout unless the saved run flags show it was active.

Use the continuous and projected feature-space particle banks as *diagnostic queries* under:
1. the actual H6 stored Gaussian readout at the same final boundary;
2. a counterfactual readout whose class means/covariances are computed from the continuous-path particles for all classes then present, with the same official covariance-processing and normalization code.

For each evaluation, report old-class-only and all-seen-class class-balanced hit rate, per-class score margin (nearest competing class distance minus correct-class distance), and margin quantiles. Include class-wise confusion and class-age/hop stratification.

These are synthetic feature-space diagnostic outcomes, not official validation accuracy and not substitutes for A_last/A_inc/F_last. The main counterfactual is whether removing intermediate Gaussian projection changes the final readout geometry in a direction that would plausibly help or hurt the same pushed-forward class clouds.

### D. Secondary D∘A cycle audit

If the archived D/router states permit exact reconstruction, retain R339's D_g(A_g(z)) residual on the same cubature/particle support as a **secondary** statistic only. It must not replace A-output shape/moment/readout metrics, and it must not be optimized. Explicitly compare whether D∘A cycle error adds information after the closure metrics are known.

## 6. Link to observed task-level forgetting

Join the diagnostic outputs to the original R330 canonical full task-level accuracy matrices by verified run ID, protocol, seed, and class/task index.

For each run and class/task, use final-row terminal accuracy for that task. Preserve every seed-level value. Report:
- within-run relationship between class age/hops and actual terminal accuracy;
- relationship between cumulative closure-induced moment discrepancy and terminal accuracy;
- relationship between final readout-margin change under the continuous-vs-projected counterfactual and terminal accuracy;
- paired C016−B0 and C017−B0 effects for each protocol/seed/task;
- whether closure diagnostics add information beyond the existing R330 A-support error, Gaussian mean error, and Gaussian covariance error.

Use effect sizes, paired seed trajectories, and uncertainty intervals. A pooled correlation across all tasks is not sufficient: tasks within a stream are dependent and task order is a confounder. Keep all P0/P3 and seed-specific plots. Use class-wise bootstrap nested within seed only as uncertainty support; do not treat classes as independent replications of an experiment.

The C022 R337 hop correlations in §1 are an external motivation, not part of the R330 causal test. Do not merge C022 task margins with R330 states unless exact C022 state identity is established.

## 7. Numerical, compute, and integrity safeguards

- Offline CPU/GPU inference only; GPU use is allowed only for batched forward evaluation if it does not contend with active Executor runs. CPU is preferred for the initial manifest and parity audit.
- No optimizer construction, train mode, backward, gradient update, batch-normalization update, model/controller mutation, data-loader iteration, or access to old images.
- All loaded networks are eval-only; all parameters frozen; verify parameters and buffers are byte-identical before/after.
- Work in chunks; do not materialize all class particles for all tasks at once.
- Use float32 for primary analysis; record any fp16 artifact conversion and do not silently change precision.
- Symmetrize covariance only where the source does; record eigenspectrum, condition number, jitter and floors. Do not invent a different covariance regularizer.
- Use deterministic sampling, fixed hashes and a convergence report. No tuning the QMC sample count based on performance outcomes.
- If the exact source map, task offsets, covariance semantics, or class birth state cannot be recovered, stop that cell as NOT_VERIFIABLE.
- Preserve all prior R330/R331A artifacts. Save raw class-level outputs and SHA256 manifests.

## 8. Required deliverables

Create an append-only directory under research/r340_gaussian_closure_audit/ with:
1. analysis script(s), unit tests, exact source/version manifest;
2. per-bundle verified input SHA256 list and explicit missing-artifact table;
3. map-reconstruction parity outputs;
4. QMC design and convergence/calibration report;
5. per-class/per-boundary continuous-path and projected-path moments;
6. shape, cumulative-closure, and readout diagnostic CSV/JSON;
7. canonical terminal-accuracy join table;
8. paired protocol/arm/seed analyses, plots, and a concise report;
9. final output SHA256 manifest.

Append one R340 entry to research/ITERATION_LOG.md on the Executor branch with the taskbook identity, execution commit, analysis-only status, all 18 run cells, exact number of verified/failed bundles, missing artifacts, and the final verdict. Do not edit historical entries. Do not modify source algorithms, official B0, protocol definitions, candidate registries, baseline registries, or previous experiment results.

## 9. Pre-registered decision tree

**Support the repeated-Gaussian-closure hypothesis only when all three levels are present:**

1. **Non-closure:** single A pushforwards are measurably non-Gaussian beyond finite-sample/QMC uncertainty on a meaningful fraction of old classes.
2. **Accumulation with consequence:** the continuous-vs-projected paths diverge in subsequent moments and/or exact readout margins beyond calibrated Monte Carlo error, with the effect increasing or otherwise systematically depending on transport depth.
3. **Performance relevance:** those closure-induced changes associate with actual old-task terminal accuracy and add explanatory information beyond the existing R330 A-support/mean/covariance diagnostics, with compatible direction in P0 and P3 or an explicitly quantified protocol interaction.

Interpretation branches:
- **Non-Gaussianity only, no later moment/readout divergence:** Gaussian family is locally non-closed, but repeated closure is not established as a performance bottleneck. Do not add a correction.
- **Moment divergence, no readout-margin or terminal-accuracy association:** closure exists mathematically but is not shown to explain forgetting. Do not add a correction.
- **Readout divergence but no robust link to terminal accuracy:** mechanism remains suggestive, not validated; Brain decides whether a narrower follow-up is justified.
- **All three levels supported:** Brain derives one H6-internal correction to the Gaussian transport state, with explicit no-old-image/no-replay compliance, memory/compute budget, exact update equation, readout compatibility, gradient/optimizer implications, and a falsifier. Executor does not invent or implement that correction under R340.
- **Weak, noisy, or protocol-opposed evidence:** report INCONCLUSIVE. Do not fit a protocol-specific controller or add a new mechanism family.
- **C022 snapshots absent:** state plainly that R340 tests a general H6 transport bottleneck on B0/C016/C017, not a direct causal account of C022's 30ep task-wise margins.

## 10. Hard stop boundary

R340 authorizes only this bounded offline audit of existing R330 state artifacts plus a read-only inventory of existing C022 outputs. It does not authorize:
- training, retraining, or any optimizer step;
- new 10ep/30ep/200ep runs or new seeds;
- a candidate implementation or loss;
- changes to H6 math, official BiCyc, readout, hyperparameters, or protocols;
- old-image replay, exemplar retrieval, or test-data-driven adaptation;
- an automatic follow-on experiment.

Return the report to Research Brain for a mechanism-level decision. The final research objective remains to improve H6 itself and beat protocol-matched official BiCyc B0-H6WEIGHT on P0 and P3 in A_last, A_inc, and F_last.

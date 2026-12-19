# R355 — Readout-Metric Adapter Regression (RMAR)

**Status:** Brain research decision + Executor implementation and seed-0 screening handoff.  
**Parent branch:** `executor/h6-autoresearch` (branch point recorded by this PR).  
**Candidate family:** H6-internal A-adapter objective change only.  
**Research lineage:** R354 RAPG's useful readout-geometry result; R353/R354 pixel-support-probe implementation remains CLOSED.  
**Authorization:** implement the one objective below, pass Stage 0 tests, then run only the paired 10ep seed-0 P0/P3 screen. No 30ep/200ep or tuning is authorized in this handoff.

---

## 0. Brain ruling

R354 RAPG is **not** a protocol-generalization success and does not establish P0 performance:

- P3 / 10ep / seed 0: (A_{last}=8.650), (A_{inc}=21.875), (F_{last}=11.870), all three better than matched B0-H6WEIGHT (7.420 / 20.947 / 12.780).
- Its terminal per-task coverage is 14/20 = 70%, below the frozen 16/20 gate.
- P0 was not run. There is no P0 RAPG result.
- Therefore R354 is not eligible for 30ep. Do not represent RAPG as passing both protocols.

R354's useful scientific signal is narrower: changing the geometry used by the support-pair construction from Euclidean to the exact deployed Mahalanobis geometry fixed the R353 (F_{last}) failure and changed the terminal task-win pattern (R353 12/20; R354 14/20), but did not make gains uniform. R354's last observed old-class support boundary contained only 55 valid classes out of 95. This is a coverage limitation, not a proven explanation of its six terminal task losses.

**Decision:** retain the *readout-aligned geometry principle*, not the pixel-generation mechanism. R353/R354 image-space support generation is closed and must not be re-enabled, retuned, renamed, or reimplemented. The next candidate moves the geometry into the existing H6 A-adapter pair-regression objective, where it can operate on the paired current-task features already used by H6.

## 1. Source facts (verified in current Executor branch)

1. In `src/approach/bicyc_lebt.py::_adapt_routed`, H6 builds the routed adapter (A_g=\texttt{ctl.wrap(adapter,"A")}). For each current-task minibatch it computes, under `no_grad`,
   \\[
   z_i^- = f_{t-1}(x_i),\qquad z_i^+=f_t(x_i),
   \\]
   then minimizes the isotropic pair loss
   \\[
   L_{A,0}=\operatorname{MSE}(A_g(z_i^-),z_i^+).
   \\]
   This is the exact A objective R355 changes. Backbone, D, router, Gaussian state-write, QMC-GC, APG, and inference code remain unchanged.

2. In `src/approach/bicyc.py::create_distributions`, current-class statistics are estimated from the current task's training images using the validation/evaluation transform, both original and horizontal-flip views, class-wise feature means and `torch.cov`, then the configured `self.shrink` and optional diagonal covariance mode.

3. The deployed Bayes readout is constructed after A adaptation in `train_loop`: for each class it applies evaluation-time `shrink_cov(cov, 3)`, symmetrization, optional `norm_cov` when `is_normalization` is true, and matrix inversion to produce `covs_inverted`. The official readout uses the corresponding feature normalization convention. At A-adaptation time, `self.covs_inverted` still represents the previous state; it must **not** be mistaken for the current-task class precision.

4. R354's `h6_support_probes.py` uses exactly the official Mahalanobis distance
   \\[
   d_c^2(z)=(\nu(z)-\nu(\mu_c))^T P_c(\nu(z)-\nu(\mu_c)),
   \\]
   where (P_c) is the actual class precision and (\nu) is the configured feature normalization. This is the geometry principle to transfer.

5. R346 boundary capsules exist for the QMC-GC reference P0/P3 seed-0 runs, and their capture was verified behavior-preserving. They do **not** contain R354-ON internals. Do not claim that R346 capsules identify the causal mechanism of R354.

## 2. Mathematical proposal

### 2.1 Why isotropic pair MSE is mismatched

The existing A objective minimizes Euclidean residual energy:
\\[
r_i=A_g(z_i^-)-z_i^+,qquad L_{A,0}=\frac{1}{BS}\sum_i\|r_i\|_2^2.
\\]
But the deployed classifier does not treat all feature directions equally. Its class-(c) score is a negative quadratic distance in the readout coordinate:
\\[
d_c^2(z)=(\nu(z)-\nu(\mu_c))^T P_c(\nu(z)-\nu(\mu_c)).
\\]
A residual that is small in Euclidean norm can still be large in a high-precision direction and materially perturb a class score. Conversely, error along a low-precision direction can have little effect on the deployed decision.

For a fixed class (c), let (v_c=\nu(z^+)-\nu(\mu_c)) and let (e=\nu(A_g(z^-))-\nu(z^+)). The change in squared Mahalanobis distance is exactly
\\[
d_c^2(z^++e)-d_c^2(z^+)=2e^TP_cv_c+e^TP_ce.
\\]
By Cauchy-Schwarz in the (P_c) inner product,
\\[
|\Delta d_c^2|\le 2\|e\|_{P_c}\|v_c\|_{P_c}+\|e\|_{P_c}^2.
\\]
Thus a readout-metric residual directly controls a term in a bound on deployed score perturbation. This is a local alignment argument, not a proof that aggregate continual-learning accuracy must improve.

### 2.2 Pairwise readout metric for a labeled current example

For a current-task example with true class (y), a classification decision compares the true-class score with each current-task competitor. Define the average true-vs-competitor precision:
\\[
Q_y=P_y+\\frac{1}{C_t-1}\\sum_{c\\ne y}P_c,
\\]
where (C_t) is the number of current-task classes actually present in the training dataset. Equivalently, (Q_y) is the average of (P_y+P_c) over current-task competitors. It is class-conditioned but uses no task position, protocol identity, class age, or fixed class count.

For the distance margin (m_{yc}=d_c^2-d_y^2), the residual-induced change contains a quadratic term (e^T(P_c+P_y)e). Averaging that quadratic term over all current-task competitors gives exactly (e^TQ_ye). The remaining linear terms are bounded by Cauchy-Schwarz in the same precision metrics. Thus (Q_y) is a principled quadratic envelope for average current-task pairwise score-margin perturbation; it is not an exact margin loss.

**Scope limitation:** at the time A is fitted, valid new-coordinate precisions for the current classes can be computed exactly from the frozen current model. The old-class precisions after transport depend on the A map being learned and are not included in this fixed metric bank. RMAR therefore aligns A residuals to the current-task classifier geometry; it does not claim to directly constrain every old-vs-new margin or the complete all-seen classifier. Whether this proxy transfers to old Gaussian transport is the empirical hypothesis under test.

Normalize only the overall scale:
\\[
\\bar Q_y=\\frac{Q_y}{\\operatorname{tr}(Q_y)/S}.
\\]
The mean eigenvalue of (\\bar Q_y) is one. This makes the metric dimensionless and prevents the loss scale from being dominated simply by the overall precision magnitude. If all class geometries are isotropic and equal, (\\bar Q_y=I).

The R355 candidate objective is:
\\[
\boxed{
L_{A,\mathrm{RMAR}}=
\frac1B\sum_{i=1}^{B}
\frac1S
\,e_i^T\bar Q_{y_i}e_i,
\quad
e_i=\nu(A_g(z_i^-))-\nu(z_i^+).
}
\\]
When `is_normalization=False`, (\nu(z)=z). When true, use the same (L_2)-normalization operation as the deployed readout on both mapped old features and current target features. Do not substitute a different normalization, covariance, or classifier.

The (1/S) factor makes the isotropic limit exactly the ordinary mean-over-features MSE in readout coordinates. In the no-normalization/isotropic-precision unit test, the new loss and gradient must equal `F.mse_loss(A_g(z_old), z_new)` to numerical tolerance.

### 2.3 Building (P_c) without changing the H6 state

Before the A-adapter optimization starts, build a **detached temporary current-task precision bank** from the current task's training images and labels:

1. Use the frozen current `self.model` and the same deterministic transform source as `create_distributions` (`val_loader.dataset.transform`).
2. For each current class, compute features for original images and their horizontal flips exactly as `create_distributions` does.
3. Compute class mean and raw covariance with the same feature dtype and covariance convention.
4. Apply `self.shrink_cov(cov_raw, self.shrink)`; apply the same diagonal handling when `adaptation_strategy == "diag"`.
5. Reproduce the eventual deployed precision path: `_symmetrize(shrink_cov(cov, 3))`; apply `norm_cov` iff `is_normalization`; invert. Use the same `nu) convention as inference.
6. Form (Q_y) and (\bar Q_y) for each actual class label. Cache them detached for the A-adapter loop.

The current backbone is frozen during this phase, so these current-class precisions are the same statistics that the normal post-adaptation `create_distributions` call will later create. Verify this explicitly in tests and in the live run. The helper must not write to `self.means`, `self.covs`, `self.covs_raw`, `self.covs_inverted`, checkpoints, or any training state.

Use the exact train dataset images and their existing labels only. No validation/test examples, old images, future classes, replay, pixel synthesis, or generated images. The current-task dataset is already available to the normal H6 training path.

### 2.4 Gradient and numerical contract

- Gradients flow through (A_g(z^-)) and through the feature-normalization operation (\nu) when enabled.
- Current-model features, class means, covariance estimates, precision matrices, (Q_y), and (\bar Q_y) are detached. Only A-adapter parameters may receive gradients from this objective.
- Do not put the A output or the weighted residual under `no_grad`.
- Do not differentiate through the precision-bank construction. This is a fixed metric for the current task, not a second learned mechanism.
- Check finite values, symmetry, and positive definiteness of all (P_c), (Q_y), and (\bar Q_y). Fail clearly if the same official covariance path itself cannot produce a valid precision; do not silently switch to diagonal, Euclidean, pseudo-inverse, or extra jitter beyond the official path.
- Do not add a free loss coefficient, schedule, task-dependent weight, class-age multiplier, or protocol-specific parameter. Replace the existing A pair-MSE with the boxed objective; leave the existing anti-collapse and other already-active terms untouched.
- Do not change `_adapt_unrouted_quadrature` or any other adapter path in this candidate. R355 is explicitly scoped to the active routed H6/QMC-GC path used by R354. Confirm the intended path is invoked in the run manifest/log.

## 3. Why this is the right next hypothesis (and what it is not)

R354 provides a paired result that Euclidean and readout-aligned geometry do not behave identically. The natural next question is whether the mismatch is present earlier, inside the A fit itself, rather than only in a separate support-pair augmentation path.

RMAR is deliberately smaller than R354:
- It uses the existing paired ((z^-,z^+)) observations already consumed by H6.
- It introduces no new image generation, support selection, acceptance filter, or extra training examples.
- It does not increase the number of adapter training pairs.
- It changes one mathematical object: the metric of the A regression residual.
- It is protocol-general by construction: the actual current classes and actual classifier covariance define the metric; no P0/P3-specific constants are introduced.

**What it does not claim:** it does not directly preserve old Gaussian support, does not guarantee the old transported Gaussians are correct, and does not imply a terminal-accuracy gain from the score-perturbation bound alone. It is a falsifiable candidate, not an established result.

## 4. Literature reviewed for this decision (not repeated older literature)

1. **Wu et al., “Navigating Semantic Drift in Task-Agnostic Class-Incremental Learning,” ICML 2025.** The paper identifies mean and covariance moments as primary drivers of feature-distribution gaps and uses class-specific Mahalanobis constraints for covariance calibration. It supports treating covariance geometry as task-relevant rather than isotropic, but does not validate this exact A-residual objective. [PMLR paper](https://proceedings.mlr.press/v267/wu25f.html); [official code](https://github.com/fwu11/MACIL).
2. **Rypeść et al., “Task-recency bias strikes back: Adapting covariances in Exemplar-Free Class Incremental Learning,” NeurIPS 2024 (AdaGauss).** It highlights that covariance matrices themselves change as the feature extractor is updated and that covariance adaptation matters in Gaussian EFCIL. It motivates using the deployed covariance geometry, while its method is not the proposed weighted A regression. [NeurIPS paper](https://proceedings.neurips.cc/paper_files/paper/2024/hash/73ba81c7b25134a559c8a9c39ec1a4c3-Abstract-Conference.html).
3. **Xu & Krawczyk, “Two-Way Is Better Than One: Bidirectional Alignment with Cycle Consistency for Exemplar-Free Class-Incremental Learning,” ICLR 2026 (BiCyc).** Its theory explicitly relates Mahalanobis mean-transport error and alignment/cycle errors to perturbations of classification log-odds. The relevant bridge is the use of classifier precision to measure transport error; R355 keeps H6's one-way A architecture and changes only the residual metric. It does not copy BiCyc's architecture or add a new D/cycle term. [ICLR paper](https://proceedings.iclr.cc/paper_files/paper/2026/file/c1e16692b361782abafe936bd7ac2d75-Paper-Conference.pdf).
4. **Gomez-Villa et al., “Exemplar-free Continual Representation Learning via Learnable Drift Compensation,” ECCV 2024.** It supports the broader observation that prototype forgetting can be driven by representation drift and that compensation should be evaluated in the evolving feature space. It does not prescribe the proposed covariance-weighted regression. [ECCV paper](https://www.ecva.net/papers/eccv_2024/papers_ECCV/papers/01192.pdf); [official code](https://github.com/alviur/ldc).

These papers are inspiration and context, not evidence that RMAR will work. Do not spend time rereading already reviewed ADC, DPR, FeCAM, BiCyc project background, or the prior R351/R352/R353 literature unless a specific unresolved equation requires it.

## 5. Executor handoff

### Stage 0 — implementation, parity, and tests (authorized)

**Branch:** create/use a candidate branch from the current `executor/h6-autoresearch` HEAD; preserve the Brain taskbook branch unchanged. Before editing, record the exact parent SHA and clean worktree.

1. Implement a default-off R355 metric switch in the routed A-adapter path only. Default-off must preserve the existing `F.mse_loss(z_old_to_new, z_new)` execution exactly (same code path, RNG, tensors, and outputs).
2. Add a small helper (preferred: `src/approach/h6_adapter_metric.py`) to build the detached current-class precision bank and compute (L_{A,\mathrm{RMAR}}). Keep the helper side-effect-free apart from deterministic feature extraction.
3. Do not edit `h6_support_probes.py` or reactivate `GLIA_H6_A_SUPPORT_PROBES`; R354/R353 pixel probes remain off and closed.
4. Add tests:
   - **Official precision parity:** helper class means/raw covariances/shrunk covariances/evaluation precisions match the values produced by the normal `create_distributions` + post-adaptation precision construction on a frozen synthetic/current-task fixture.
   - **Isotropic identity:** if every (P_c=I), then (\bar Q_y=I) and the loss equals feature-mean MSE in the configured readout coordinates.
   - **Normalization parity:** `nu` exactly matches the deployed readout normalization; include both normalize on/off.
   - **Pairwise metric algebra:** (Q_y=P_y+\operatorname{mean}_{c\ne y}P_c), symmetric positive definite, trace-normalized, and invariant to class enumeration permutation when labels and precision bank are permuted together.
   - **Gradient correctness:** A parameters receive finite nonzero gradients; current model, old model, precision bank, and class-statistics tensors receive no gradients. Compare autograd directional derivatives against central finite differences on a small deterministic fixture.
   - **Scale check:** isotropic case matches `F.mse_loss` scale; trace normalization prevents arbitrary covariance magnitude from scaling the loss.
   - **No state/RNG mutation:** building the precision bank must not mutate model parameters/buffers, H6 Gaussian state, optimizer state, data-loader state, or RNG state.
   - **Default-off parity:** existing tests plus an integration smoke demonstrate that flag-off remains bit-identical to the R351 QMC-GC no-margin reference for a deterministic tiny fixture.
   - **No forbidden inputs:** assert no old image paths, validation/test samples, pixel generation, or future class data are read.
5. Run focused tests and the full repository test suite. Record exact source commit, source manifest, test output, and all changed paths.

Stage 0 stop codes:
- `PASS_RMAR_STAGE0`: all parity/gradient/invariance tests and full suite pass.
- `FAIL_PRECISION_PARITY`: helper differs from official covariance/readout path beyond tolerance.
- `FAIL_GRADIENT`: non-finite/zero/unexpected gradient or finite-difference mismatch.
- `FAIL_DEFAULT_OFF_PARITY`: default-off path changes any prior H6 output.
- `FAIL_STATE_OR_RNG_INVARIANCE`: metric-bank construction changes training state or RNG.
- `BLOCKED_NUMERICAL`: official precision path cannot produce valid SPD matrices on the fixture.
- Any failure: stop, preserve artifacts, return to Brain. No training.

### Stage A — 10ep paired protocol screen (authorized only after Stage 0 PASS)

Run the candidate with the RMAR switch ON, QMC-GC/H6 settings frozen to R351/R354, `lambda_bi=2.95`, 10ep per task, seed 0.

Run order:
1. P0 / 10ep / seed 0.
2. If P0 completes cleanly, P3 / 10ep / seed 0.

Use the exact matched B0-H6WEIGHT seed-0 cells already registered for P0/P3; reuse completed baseline runs and do not rerun them. Also retain the R351 QMC-GC no-margin candidate as a diagnostic reference; do not replace B0 with it. No same-source OFF benchmark rerun is required if the default-off parity test is exact.

Required per protocol:
- canonical `A_last`, `A_inc`, `F_last`, and `P_w=A_last+F_last` from `src/official_metrics.py`;
- complete task×task raw accuracy matrix and final-row per-task accuracies;
- strict terminal per-task deltas vs matched B0-H6WEIGHT;
- P0 coverage ≥8/10 and P3 coverage ≥16/20;
- all three aggregate inequalities: candidate (A_{last}>B0), (A_{inc}>B0), (F_{last}<B0);
- exact source commit/manifest, resolved config, metric version, adapter path activation, candidate knob, and seed/budget/protocol;
- precision-bank health by boundary: trace range, minimum eigenvalue, condition number, and per-class covariance validity; these are diagnostics, not extra tuning targets.

**Promotion rule:** both P0 and P3 must independently pass all three aggregate metric inequalities and the strict 80% terminal per-task coverage gate before the candidate can advance to 30ep. P0 must have at least 8/10 strict task wins; P3 at least 16/20. Equality is not a win. If either protocol fails, stop R355; no 30ep/200ep and no parameter sweep.

### Stage A stop codes

- `PASS_RMAR_10EP_BOTH_PROTOCOLS`: both P0 and P3 pass all aggregate and task-coverage gates; return to Brain for 30ep authorization.
- `FAIL_P0_GATE` or `FAIL_P3_GATE`: any metric or coverage failure; stop.
- `FAIL_MECHANISM_INACTIVE`: RMAR flag ON but the routed A loss is not actually used.
- `FAIL_IDENTITY`: candidate/B0 pairing or source/config provenance is not exact.
- `INCOMPLETE`: any required matrix, metric, or task-level record missing.

No 30ep is automatic even after a seed-0 pass. Brain must inspect the result and explicitly authorize the next stage.

## 6. Falsifiable Brain bet

**Bet:** R354's readout-aligned geometry gain is not confined to probe selection/generation. Applying the same classifier-induced metric to the already-existing A regression residual will reduce the portion of A transport error that matters to current-task class scores, and this may improve the stability of transported old Gaussians without introducing a separate support-generation process.

**Predictions:**
1. RMAR will change the A-gradient direction relative to isotropic MSE on non-isotropic class covariance fixtures.
2. It will leave the A objective identical in the isotropic-precision limit.
3. If the geometry mismatch is a material cause of R354's taskwise unevenness, the seed-0 P0/P3 terminal coverage should improve without sacrificing any of the three aggregate metrics.

**Falsification:** reject RMAR if (a) current-task class precision does not match the eventual deployed precision, (b) the candidate's A-gradient is numerically unstable or is not aligned with the intended readout metric, (c) the candidate fails either P0 or P3's frozen 10ep gate, or (d) the metric changes only aggregate averages while taskwise coverage remains below 80%.

**No-go scope:** do not revive pixel probes, DSP, old-support margin losses, a new controller/protector, task-position scaling, covariance hyperparameter sweeps, or any second mechanism in this candidate.

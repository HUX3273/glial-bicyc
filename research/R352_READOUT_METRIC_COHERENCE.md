# R352 — Readout Metric Coherence After LEBT Activation

**Status:** Brain-authored, pre-registered execution taskbook.  
**Base Executor commit:** `1b289a3700f272d413709bf7ca4e4f19c0fc8c3c` (R351 four-material diagnostic handoff synchronized).  
**Pinned algorithm source:** `5b8a1513211a1b791a7f1473d0d38bd848741c04` (R351 source tree; no algorithm-source change in this taskbook).  
**Candidate:** existing `--lebt-scope train` branch, evaluated as a readout-only intervention.  
**Training basis:** QMC-GC/H6, no R351 margin (`--margin-arm off`).  
**Current authorization:** Stage-0 identity/branch verification and two seed-0 10ep P0/P3 screening runs.  
**Not authorized:** 30ep/200ep, any `floor_A`/`k_act`/adapter-step change, covariance rule change, baseline modification, or PR merge.

---

## 0. Brain ruling

R351 is closed. Its M0/M1/M2 one-sided decision-margin add-ons are not to be revived, retuned, or renamed: all three harmed P3 versus matched QMC-GC no-margin at 10ep, and no arm delivered old-support plus canonical improvement on both protocols.

R352 tests a different and narrower hypothesis:

> After LEBT activates, H6's deployed raw-feature score may be using a precision matrix constructed for a normalized/correlation-space readout. Restoring the already-existing official normalized Mahalanobis branch may reduce old-to-new class takeover in P3 without changing how H6 learns or transports its Gaussian state.

This is the highest-value next experiment because the repository already contains an exact single-switch contrast. No new loss, controller, score, covariance estimator, or classifier is proposed.

The primary causal comparison is:

- **R352-RAW control:** existing QMC-GC/H6, `--lebt-scope full`; LEBT routed training, routed Gaussian transport, raw+Ca-gate primary readout after onset.
- **R352-NORM candidate:** identical QMC-GC/H6, `--lebt-scope train`; the same LEBT routed training and routed Gaussian transport, but official normalized Mahalanobis primary readout.

The only intended difference is the primary evaluation/readout branch after LEBT activation.

## 1. Source facts that define the hypothesis

The following were checked against the current Executor branch and the pinned R351 source.

### 1.1 The actual covariance precision is normalized

The H6-RESET runner in `fsccl74/run_h6_reset.py` always passes `--normalize`. The official base therefore has `self.is_normalization=True`.

At every task boundary, the official covariance preparation is:

1. copy the stored class covariances;
2. apply `shrink_cov(cov, 3)`;
3. symmetrize;
4. because `is_normalization=True`, apply `norm_cov`;
5. invert the resulting covariance matrices into `self.covs_inverted`.

For a class covariance \(\Sigma_c\), define

\[
S_c=\operatorname{sym}\!\left(\operatorname{shrink\_cov}(\Sigma_c,3)\right),
\qquad
D_c=\operatorname{diag}(S_c),
\]

\[
R_c=D_c^{-1/2}S_cD_c^{-1/2},
\qquad
\Lambda_c=R_c^{-1}.
\]

Thus the precision used by the frozen H6-RESET run is the inverse of a correlation-normalized covariance. It is not correct to call `covs_inverted` an inverse of the unnormalized raw covariance. The `3 * diag_mean * I` shrinkage happens before correlation normalization; its effects on the final correlation matrix and conditioning must be measured after each operation, not inferred from the pre-normalization covariance alone.

### 1.2 The post-onset raw branch changes the query coordinate but reuses that precision

The official normalized score is:

\[
d_c^{N}(z)=
\left(
\frac{z}{\|z\|_2+\epsilon}
-
\frac{\mu_c}{\|\mu_c\|_2+\epsilon}
\right)^\top
\Lambda_c
\left(
\frac{z}{\|z\|_2+\epsilon}
-
\frac{\mu_c}{\|\mu_c\|_2+\epsilon}
\right).
\]

The LEBT raw branch `_evaluate_raw_gate` instead computes:

\[
d_c^{R}(z)=(z-\mu_c)^\top\Lambda_c(z-\mu_c),
\qquad
s_c^{R}(z)=-d_c^{R}(z)\,g_c.
\]

It uses raw `features` and raw `means` with the same `covs_inverted` built above. The mismatch to test is therefore **raw query/prototype coordinates against correlation-normalized precision**, not “raw covariance precision.”

The optional early-task hybrid defaults to disabled in the frozen runs. The Ca gate is not an active balancing mechanism in the audited configuration: R345 found `class_ca_states` initialized to zeros with no runtime writer, so `ca_protect_gate` evaluates to the identity (gate value 1). R352 must preserve this exact state; do not add a Ca-state writer or a new gate.

### 1.3 The existing `train` scope is the exact readout-only switch

Source branch conditions establish:

- `lebt_scope="train"` makes `Appr.eval` return the official superclass evaluator.
- The runner’s `--normalize` means that evaluator normalizes both features and means and uses the correlation-normalized precision described above.
- In `distill_bidirectional`, only `lebt_scope="readout"` switches the training loss to the official path. Therefore `lebt_scope="train"` continues to execute the routed `_distill_routed` path.
- `adapt_distributions` remains routed through A when LEBT is active; it does not branch on `lebt_scope`.
- The evaluator is called by `main_incremental.py` after the task’s training/transport/boundary-statistic preparation. It does not feed its score back into an optimizer, scheduler, adapter fit, or transport state.

Hence `--lebt-scope train` preserves H6’s routed learning and Gaussian transport and changes only the primary readout branch. Use this flag. **Do not use `--lebt-scope readout`**: that is the old C26 loss-path split, which keeps the raw readout and changes training-time distillation instead.

C26/R104 did not test this proposal. Its `readout` arm used official distillation + routed A transport + raw+Ca evaluation, and was null at P0/30ep. That result cannot reject R352’s readout-only hypothesis.

### 1.4 Two proposed causal explanations are not accepted as facts

- `k_act=8` is used by `_hypergraph_basis` to select the eight strongest active units per sample when constructing the co-recruitment hyperedges. The eigendecomposition still returns a complete 64-dimensional basis. It does **not** mean exactly eight A directions are open and the remaining 56 are all fixed at `floor_A`.
- The actual operator is
  \[
  P_A=U_{\rm new}\operatorname{diag}
  \left(f_A+(1-f_A)c_{\rm new}\right)U_{\rm new}^{\top},
  \]
  with `floor_A` the lower gain bound for every eigenmode and `c_new` the per-mode consolidation profile. Its effect must be read from the complete eigenvalue/gain profile.
- P3 has fewer adapter steps per task because there are half as many examples per task. With 5 classes × 500 examples/class, batch 256 and `drop_last=True`, P3 has 9 adapter minibatches/epoch versus 19 for P0. But there are twice as many P3 transitions. At 10ep, the full-chain total is 19×5×9 = 855 P3 adapter steps versus 9×5×19 = 855 P0 steps. The total is likewise equal at 30ep and 200ep under the same loader semantics. This does not rule out per-boundary underfit, but it does rule out describing P3 as receiving half the total adapter training.
- Do not raise `floor_A`, change `k_act`, or double P3 adapter epochs in R352. Those are different interventions and would confound this readout test.

## 2. Evidence motivating the test

### 2.1 R351 four-material diagnostic handoff

The Executor's latest diagnostic handoff, `research/R351_DIAGNOSTIC_HANDOFF.md`, is now the primary source for the R351 P3 diagnosis. It was generated from the exact R351 source commit `5b8a1513211a1b791a7f1473d0d38bd848741c04` and the ten seed-0/10ep runs.

The raw QMC-GC P3 `pgq_eval` data show that both old-vs-all-seen and old-vs-old discrimination collapse over the chain. Selected matched entries:

| eval task | old classes represented | old-query all-prototype accuracy | old-query old-prototype-only accuracy |
|---:|---:|---:|---:|
| 0 | 5 | 0.672 | 0.766 |
| 0 | 10 | 0.630 | 0.656 |
| 1 | 10 | 0.246 | 0.318 |
| 4 | 25 | 0.198 | 0.260 |
| 0 | 50 | 0.220 | 0.298 |
| 9 | 50 | 0.290 | 0.312 |
| 0 | 75 | 0.186 | 0.224 |
| 14 | 75 | 0.134 | 0.140 |
| 0 | 95 | 0.152 | 0.162 |
| 4 | 95 | 0.034 | 0.034 |
| 15 | 95 | 0.088 | 0.102 |

The R351 `old_vs_new_confusion` table reports P3 old-query takeover fractions from 0.480 at stage 1 through 0.802 at stage 13, 0.856 at stage 17, 0.718 at stage 18 and 0.776 at stage 19. P0 reaches 0.718 at stage 9. Therefore the 77.6–85.6% late-P3 range in the supplied diagnosis is present in the R351 handoff. This is not solely new classes winning: at 95 old classes, old-query old-only accuracy is also only 0.162 in the listed entry. R352 must report both old-vs-all and old-vs-old accuracy.

The R346 capsule table reports the condition numbers of stored `old_covs` **before** the evaluation-time `shrink_cov(cov,3)` and `norm_cov` operations:

| protocol | task | n_old | median condition | median minimum eigenvalue | median maximum eigenvalue |
|---|---:|---:|---:|---:|---:|
| P0 | 2 | 30 | 677.6 | 0.1053 | 77.5 |
| P0 | 5 | 60 | 1,938.5 | 0.0578 | 122.8 |
| P3 | 2 | 15 | 5,106.7 | 0.0280 | 157.3 |
| P3 | 5 | 30 | 25,902.2 | 0.0101 | 258.7 |
| P3 | 10 | 55 | 60,712.6 | 0.0067 | 415.5 |
| P3 | 15 | 80 | 74,170.8 | 0.0077 | 589.6 |
| P3 | 19 | 100 | 94,778.3 | 0.0080 | 810.7 |

These values establish severe stored-covariance ill-conditioning, but they do **not** establish the condition number of the deployed correlation-normalized precision. The staged `Σ_c → S_c → R_c → Λ_c` decomposition is therefore mandatory in R352.

The diagnostic handoff also records per-task forgetting for QMC-GC versus B0. The pattern is mixed rather than a clean “all early tasks good, all late tasks bad”: QMC-GC is better on several early/middle tasks (e.g. tasks 1, 3, 5, 6, 7), but worse on task 0 and task 4 as well as many tasks 8, 10–13 and 15–16. R352 should therefore use the complete matrices and report exact per-task results, not impose an early/late narrative.

No true old-class image features were saved in the R346 capsule; it contains current-task paired features and old Gaussian state. Consequently, an “A error on unseen old-class real features” cannot be inferred from these artifacts. Any future claim about that quantity requires a new frozen feature-collection pass and must be labelled as such.

### 2.2 Existing negative results narrow the search

- R340: non-Gaussian closure deviations were present, but did not robustly predict terminal accuracy. Do not make a new non-Gaussianity penalty.
- R343: PGQ particle persistence changed cloud shape but did not improve old-query decisions over matched QMC-GC. Do not change the sampler in R352.
- R344: QMC-GC 30ep failed the joint two-protocol gate because P0 final-row coverage was 6/10, despite passing aggregate means. R352 is a readout diagnostic, not permission to promote QMC-GC.
- R350: naive score-profile imitation was not a useful standalone add-on.
- R351: all-seen score-margin penalties harmed P3. R352 adds no margin or score-matching term.

## 3. Literature synthesis and transfer limits

The literature supports testing the geometry actually used by the classifier, but does not establish that one readout fixes H6’s protocol gap.

1. **FeCAM (NeurIPS 2023)** shows that class-conditional covariance and correlation normalization materially affect Mahalanobis exemplar-free classification. Its reported CIFAR-100 ablations improve average accuracy when covariance correlation normalization is included, but its main setting freezes the feature extractor and does not solve covariance drift under a moving representation. This motivates consistency of feature and covariance coordinates, not direct adoption of its Tukey transform or classifier. [Gos23]
2. **BiCyc (ICLR 2026)** uses squared Mahalanobis distance as the deployed task-agnostic readout, without log-determinant or prior terms. Its cycle/decision-stability results are conditional on centered/whitened support and small transport/statistic errors; the linear covariance push-forward result does not guarantee that nonlinear A extrapolates correctly outside current-task paired support. H6 should keep the actual BiCyc score semantics in this test. [Xu26b]
3. **EFC++ (IJCV 2026)** reports age-related prototype drift and shows that old-class mean estimation can remain a major limitation. Its EFM and additive mean correction are tied to a softmax feature geometry and do not directly transfer to H6’s nonlinear Gaussian transport. It supports age-stratified diagnostics, not another feature-geometry penalty. [Mag25]
4. **AdaGauss** also trains a deterministic nonlinear adapter on current-task pairs and transports old Gaussian samples, but supplies no uncertainty estimate for the adapter map. It shares the support-extrapolation assumption and is not evidence that extra transport loss is needed. [Ryp24]
5. **DPCR**’s class-conditioned linear projection gives evidence that class-specific feature shifts can matter, but its readout is ridge regression rather than H6’s nonlinear A plus Mahalanobis classifier. It is not the first intervention to test here. [He25b]

The central research question for R352 is consequently narrow: does the P3 failure materially depend on the mismatch between the raw post-LEBT query/mean coordinates and the already correlation-normalized covariance precision?

## 4. Experimental specification

### 4.1 Arms

**R352-RAW (control):** QMC-GC, margin off, `--lebt-scope full` (the existing R351 QMC-GC no-margin condition).

**R352-NORM (candidate):** identical QMC-GC, margin off, but `--lebt-scope train`.

Do not create a third arm. Do not alter A/D, the backbone, `lambda_bi`, `lambda_cycle`, `lambda_pair`, APG, LEBT masks, `floor_A`, `k_act`, covariance transport, shrinkage, QMC nodes, or adapter epochs.

### 4.2 10ep Track A screening

- Protocols: P0 and P3 only.
- Budget: 10ep per task.
- Seed: 0.
- Candidate runs: R352-NORM × P0/P3, two runs total.
- Reuse R351 R352-RAW source/control cells only if Stage 0 confirms the exact source identity. The archived cells are:
  - P0: commit `5b8a1513211a1b791a7f1473d0d38bd848741c04`, source manifest `16aebf95e8a7abe4ab936344e3fe9f0364ce76905bdd60bd0b135c73c477e312`, run-config hash `c161a2f7f5f7d2fc586e7c25712dd31e24c927a25f0fabf9f030aee21782a4b4`, `acc_tag` SHA256 `02338bc1e7d9fdd0d0ad4a9ce3044af3f2e44ba322a49ac4e95f1cae903062eff6`, metrics 19.18 / 30.5834 / 8.93.
  - P3: same commit/manifest/config hash, `acc_tag` SHA256 `083b862491ac5219b6570ad455e8b1c220a6f88eac4fb97f1d3e4b73780acf44`, metrics 8.35 / 21.6376 / 13.57.
- If source-manifest or executable-tree identity does not match exactly, run a fresh R352-RAW control in the same source commit/environment as R352-NORM. Never compare across an unexplained source identity.
- The R351 B0 first-attempt rows have `rc=1`; do not treat them as completed controls. Use the successful retry manifest/run artifacts if their identity and canonical evaluator can be verified. If not, omit B0 from 10ep attribution and obtain valid protocol-matched B0 cells before the 30ep gate.

Candidate CLI semantics:
`--h6-variant QMC-GC --margin-arm off --nepochs 10 --seed 0 --protocol {P0|P3} --lebt-scope train`.

The runner already includes `--normalize`; do not add or remove it.

### 4.3 Stage 0 — bounded correctness checks

1. Confirm the exact source commit and worktree cleanliness; verify the runner-resolved `normalize=True`, `GLIA_VAR=lebt`, `lebt_scope=train`, `GLIA_H6_VARIANT=QMC-GC`, and margin off.
2. Assert in a small test that `scope=train` selects `OfficialAppr.eval`, while `distill_bidirectional` continues to select `_distill_routed` for LEBT-active tasks.
3. Assert that the `adapt_distributions` path remains routed under `scope=train`.
4. Run existing readout parity tests (R342.1/R348 tests); confirm the official normalized predictions match the official superclass path exactly.
5. Demonstrate that no optimizer step, model parameter, A/D parameter, Gaussian mean/covariance, or RNG state is modified by switching only the evaluation scope. Do not launch any 30ep/200ep work.

If the current tests do not expose branch selection, add a small diagnostics-only test. Do not change production readout or training logic.

### 4.4 Required telemetry and attribution

For each protocol and each post-LEBT boundary, report both coordinate pipelines explicitly:

- raw readout: \(d_c^R\);
- normalized official readout: \(d_c^N\);
- feature norm and prototype norm distributions (median and q10/q90);
- per-class and aggregate old-query accuracy against all seen prototypes;
- old-query accuracy restricted to old prototypes;
- new-query accuracy against all seen prototypes;
- old-to-new confusion fraction, with raw counts and denominator;
- true-class margin mean/median/q10;
- \(\lambda_{\min},\lambda_{\max},\operatorname{cond}\) for \(\Sigma_c\), \(S_c\), \(R_c\), and \(\Lambda_c\), summarized by class median and q90;
- canonical task-level accuracy matrix and `A_last/A_inc/F_last/P_w`.

Use the exact deployed formulas. Do not substitute `F9/F10/F19/F20`, old-block win rate, or an alternate Gaussian log-determinant score.

Where a paired checkpoint/state is available, compute raw and normalized scores on the **same frozen features, means, precision matrices, and query samples**. This readout-counterfactual table is the cleanest test of whether a score-coordinate change alone repairs the old-to-new takeover. If only the two run outputs are available, report the limitation and verify the corresponding backbone/A/means/covs identities before calling them a readout-only comparison.

## 5. R352 decision rules

### 5.1 Continue to 30ep only if the readout hypothesis survives

At 10ep, the following must all hold:

1. Stage 0 passes with exact branch and source identity.
2. P3 old-to-new confusion falls under the normalized readout on paired states; report the change by boundary, not just one terminal percentage. A genuine improvement should be visible across more than one late boundary, not an isolated class/task.
3. P3 canonical `A_last` and `A_inc` do not regress versus the matched R352-RAW control, and `F_last` does not worsen.
4. P0 does not show a material three-metric regression versus its R352-RAW control.

A 10ep pass is a screen only. It does not demonstrate protocol generalization and does not authorize 200ep.

### 5.2 Close the readout hypothesis

Close R352 without lambda tuning or an alternative readout search if:

- normalized scoring fails to reduce the paired P3 old-to-new confusion; or
- any reduction is only a score rescaling and does not improve the canonical P3 metrics; or
- it materially degrades P0 while failing to deliver a P3 benefit.

If the hypothesis fails, return to Brain with the per-boundary telemetry. The next question would be whether A transport is underfit at individual boundaries; it is **not** an automatic authorization to raise `floor_A` or double P3 epochs.

### 5.3 30ep gate, only after Brain reviews the 10ep result

If the 10ep screen passes and Brain releases the next rung:

- run P0 and P3, 30ep, seeds 0/1/2;
- candidate and `B0-H6WEIGHT` must be paired by protocol, seed and budget;
- report all canonical task matrices and per-seed deltas;
- require, independently on both P0 and P3:
  \[
  A_{\rm last}^{\rm cand}>A_{\rm last}^{B0},\quad
  A_{\rm inc}^{\rm cand}>A_{\rm inc}^{B0},\quad
  F_{\rm last}^{\rm cand}<F_{\rm last}^{B0};
  \]
- additionally require final-row task coverage \(\ge8/10\) on P0 and \(\ge16/20\) on P3, computed from the three-seed paired mean task-level terminal accuracies.

Only a pass at this 30ep gate permits Brain to consider 200ep. No 200ep is authorized in this taskbook.

## 6. Executor authority and deliverables

Executor may autonomously complete Stage 0 and the two seed-0 10ep R352-NORM jobs once Stage 0 passes. Executor may also run fresh R352-RAW seed-0 controls only when exact archived R351 source identity cannot be established.

Executor may not:
- start 30ep or 200ep without a new Brain decision;
- change `floor_A`, `k_act`, adapter epochs/steps, `lambda_bi`, APG/LEBT mechanics, covariance processing, or Ca state;
- introduce a new loss, log-determinant, prior, temperature, or classifier;
- alter B0, its configuration, the canonical evaluator, or class order;
- merge this PR.

Return:
1. source-tree/manifest/config/evaluator identity report;
2. Stage-0 test log and branch-selection proof;
3. two run manifests, raw logs, task matrices and `acc_tag` hashes;
4. exact comparison with R351 R352-RAW and matched B0 cells (or explicit missing-control status);
5. dual-readout/old-to-new telemetry with raw counts and denominators;
6. condition-number decomposition before shrinkage, after shrinkage, and after `norm_cov`;
7. a direct verdict: `READOUT_MISMATCH_SUPPORTED`, `READOUT_MISMATCH_NOT_SUPPORTED`, or `INCONCLUSIVE_IDENTITY/TELEMETRY`.

No training beyond the two seed-0 10ep screening jobs is authorized here.

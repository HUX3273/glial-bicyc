# C122 Brain Design — Joint-Batch Pooled-View Training on the Frozen C101 PVQ Base

**Candidate:** C122 — JB-PVT (Joint-Batch Pooled-View Training)  
**Exact parent:** C101 PVQ commit \`08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b\`  
**Research branch:** \`brain/C122-JVPT\`  
**Primary question:** preserve PVQ's long-horizon relative-retention advantage while repairing late-task immediate acquisition.  
**Status:** research design; Executor implementation taskbook is in the same branch. No C122 GPU experiment has been run.

## 1. Decision

The next candidate should not be another generic CE/KD gradient surgery. It should be a training-side, estimator-consistent extension of C101 PVQ, with a specific correction to the earlier C114 PVT implementation.

C101 PVQ changes only the evaluation query estimator. It pools two horizontal views at inference, and its stored class means are built from the same pooled estimator. Its training losses and old teacher still use a single view. The strongest untested complementary mechanism is therefore pooled-view training.

C114 already proposed PVT and implemented a CPU-tested prototype, but its training implementation performs two separate train-mode backbone forwards. That is not the same as a joint two-view estimator inside a BatchNorm network: each view is normalized by its own batch statistics, and the BatchNorm running buffers are updated twice in a view-order-dependent sequence. C114's own spec explicitly records the double running-stat update. It has no formal GPU result in the archived evidence.

C122 retains the mathematical core of PVT but replaces the two sequential forwards with one joint paired-batch forward. This makes the view pair share the same per-layer BatchNorm statistics and causes exactly one symmetric running-stat update per optimizer step. It is therefore not a blind rerun of C114.

## 2. Verified C101 phenotype

Sources:
- \`evidence/C101-PVQ-200ep/research/h6_autoresearch/C101_PVQ_200EP_BRAIN_REPORT.md\`
- \`evidence/C101-PVQ-200ep/research/h6_autoresearch/candidates/C101/10ep/report.md\`
- \`evidence/C101-PVQ-200ep/research/h6_autoresearch/candidates/C101/30ep/report.md\`
- \`evidence/C101-PVQ-200ep/research/h6_autoresearch/candidates/C101/200ep_full/matrices/taskwise_report.md\`
- \`evidence/C101-PVQ-200ep/research/h6_autoresearch/candidates/C101/200ep_full/matrices/taskwise_decomposition.json\`

C101 10ep seed0 was an early pass:
- P0: d_A_last +2.06, d_A_inc +0.828, Forget improvement +1.60, coverage 8/10.
- P3: +1.77, +0.965, +0.59, coverage 16/20.

C101 30ep failed:
- P0: d_A_last +1.05, d_A_inc +1.215, Forget delta -0.92, coverage 6/10.
- P3: +2.59, +1.320, Forget delta -0.01, coverage 16/20.

C101 200ep, two seeds:
- P0 mean d_A_inc +1.0538, d_A_last +0.215, Forget improvement +0.970; coverage 6/10 on both seeds.
- P3 mean d_A_inc +0.3424, d_A_last +0.205, Forget improvement +4.765; coverage 9/20 and 10/20.

The decisive taskwise decomposition is:
- P0 mean I = -1.00pp, mean R = +1.22pp.
- P3 mean I = -7.34pp, mean R = +7.55pp.
- P3 t11–t19 have large negative immediate acquisition differences; the terminal task t19 has R=0 by definition and is still about -13.8/-15.4pp.
- P0 t7–t9 are also recurring weak terminal tasks.

Here I is the candidate-minus-baseline diagonal (immediate acquisition); D is the candidate-minus-baseline final row (terminal performance); R = D-I is the relative post-training retention contribution. R is not the official Forget metric.

These historical C101 numbers are explicitly reported against the historical B0-H6WEIGHT reference. They are diagnostic evidence for the mechanism, not a license to replace the currently configured official matched B0 reference or to bypass the current gate.

The key phenotype is not simply "forgetting is low". PVQ can create a positive R large enough to make aggregate A_inc and Forget look favorable, while I is severely negative on later P3 tasks. The next method must raise I without consuming the positive R that makes PVQ worth preserving.

## 3. What the related historical work actually established

### C111 / C113 — FNIR

Sources:
- \`brain/C111-PVQ-FNIR/research/analysis/H6_PVQ_FNIR_BRAIN_DESIGN.md\`
- \`brain/C111-PVQ-FNIR/src/approach/h6_functional_innovation.py\`
- \`evidence/C113-FNIR-30ep/research/h6_autoresearch/C113_FNIR_200EP_BRAIN_REPORT.md\`
- \`evidence/C113-FNIR-30ep/research/h6_autoresearch/candidates/C113/200ep_full/matrices/taskwise_report.md\`
- \`evidence/C113-FNIR-30ep/research/h6_autoresearch/candidates/C113/200ep_full/matrices/result.json\`

FNIR attempts to reinvest the APG-suppressed CE gradient in directions judged less important to old Gaussian Mahalanobis margins. It is a training-side gradient correction, not a view-estimator correction.

Observed:
- C111 10ep had all six signed metric deltas positive but P3 coverage only 15/20, so it failed the then-current strict screen.
- C113 is the exact re-delivery of that FNIR implementation. At 30ep it had an attractive exploratory tail but failed the ordinary performance channel. At 200ep all six protocol-level two-seed means were positive, but coverage was P0 6/10 on both seeds and P3 10/20 on both seeds.
- C113 200ep mean I/R: P0 -0.97/+1.07pp; P3 -7.45/+7.74pp. These are essentially the C101 parent phenotype, not an acquisition repair.
- The archived C113 200ep diagnostics report old-margin Fisher rank 64 in the 64-D feature space. The correction remained small relative to the raw CE gradient (about 3.1–3.4% by the archived task-level mean norms in these cells). Full rank does not rule out low-sensitivity directions, but it does rule out a literal nontrivial exact nullspace under that numerical rank test.

Decision: do not repeat FNIR, expand its gain, or combine it with C122. It did not materially shift the long-run I/R decomposition and would confound the test of estimator consistency.

### C114 — Pooled-View Training (PVT)

Sources:
- \`ar/C114-10ep/research/h6_autoresearch/variants/C114/research_spec.md\`
- \`ar/C114-10ep/research/h6_autoresearch/variants/C114/research_evidence.md\`
- \`ar/C114-10ep/src/approach/h6_c114_pvt.py\`
- \`ar/C114-10ep/tests/test_h6_c114_pvt.py\`

C114 is the closest prior work and must be credited. It correctly identified that PVQ query scoring and stored prototype means consume the pooled statistic
\[
z_p(x)=\tfrac12(f_\theta(x)+f_\theta(Tx)),
\]
while CE/AC/LEBT and the old teacher in the training path consume single-view features. It proposed to train on z_p and use a pooled old teacher.

C114's archived verification status is **Worker Stage 0 CPU only; formal Controller GPU runs pending**. The evidence tree contains no C114 10ep/30ep/200ep result matrices. Therefore PVT is a strong untested hypothesis, not a demonstrated performance improvement.

C114 implementation detail that matters: \`train_backbone\` first runs \`self.model(images)\`, then \`_pvt_pool_features\` runs \`self.model(flip(images))\`. Both calls occur with \`self.model.train()\`. Its spec documents that BatchNorm running statistics update twice per optimizer step. In addition, each view is normalized using its own batch statistics before their features are averaged. This creates a train-time estimator that is not the same as evaluating both views under one shared set of BatchNorm running statistics. The second view also receives the second sequential EMA update, so the running-buffer transition is not exactly view-order symmetric.

Decision: preserve C114's pooled estimator and pooled teacher, but repair the normalization semantics by processing the paired views as one concatenated batch in one backbone forward.

### C104 — UAC

UAC moves anti-collapse regularization from the APG-routed feature to the unrouted feature used by the KD anchor and readout. Its 10ep P0 metrics were positive with 8/10 coverage, but P3 coverage was 15/20. It establishes that the routed-vs-unrouted feature distinction can matter; it does not solve the PVQ view-estimator mismatch. C122 computes CE/AC/LEBT on the same pooled feature object consumed by PVQ and does not add a second regularizer.

### C105 — BRAS

BRAS refreshes the LEBT A-router basis after backbone training, before boundary refit/transport. Its 10ep metrics were positive, but P3 coverage was 14/20. It is a boundary transport basis correction, not a training-time new-class estimator correction. Do not combine it with C122.

### C106 — 2VBR

2VBR pools both views in the boundary adapter refit pairs. Its 10ep metrics were positive, but P3 coverage was 14/20. It proves that two-view alignment confined to boundary refit is insufficient to establish the required acquisition repair. C122 moves the paired statistic into the backbone training losses and frozen old teacher; boundary refit remains unchanged.

### C099/C109 — gradient conflict / Pareto/SCC family

These candidates changed the combination of CE and KD gradients. C109 SCC had positive aggregate deltas but P3 coverage 14/20. C099 also failed coverage. Their results do not justify another generic symmetric gradient merge. C122 does not project or rescale either gradient; it changes the estimator on which the existing objectives are evaluated.

### C110 — RGF

The additive full-rank angular feature regularizer produced a severe collapse: negative metrics and coverage 3/10 P0, 4/20 P3. Do not add another broad full-rank feature penalty.

### C112 — TLGC

TLGC changes the nonlinear Gaussian moment-transport closure at task boundaries. It targets accumulated transport curvature/Jensen error, not the immediate acquisition gap at the current task's diagonal matrix entries. Do not combine it with C122.

## 4. New mathematical formulation: paired-orbit estimator with shared normalization

Let T be the horizontal-flip involution, T(Tx)=x. For a minibatch X={x_i}_{i=1}^B, form the paired orbit batch
\[
X^{pair}=[X;T(X)]\in\mathbb R^{2B\times C\times H\times W}.
\]

Run the current backbone exactly once:
\[
Z^{pair}=f_\theta^{BN_{pair}}(X^{pair}).
\]
Split the output into \(Z^+\) and \(Z^-\), each of shape B×S, and define
\[
Z_p=\tfrac12(Z^+ + Z^-).
\]

All current-task training objectives consume Z_p:
- classification CE;
- anti-collapse AC;
- APG-routed plastic feature view;
- LEBT new-to-old anchor and cycle terms through the shared feature input.

The frozen previous-task teacher is evaluated in eval mode on the same paired orbit and pooled:
\[
Z_{old,p}=\tfrac12(f_{\theta_{old}}(X)+f_{\theta_{old}}(T(X))).
\]
No teacher buffers are updated.

### 4.1 Why joint-batch BatchNorm is the important correction

For any BatchNorm layer receiving the two view batches, let their pre-normalization means and population covariances be \((\mu_+,\Sigma_+)\) and \((\mu_-,\Sigma_-)\). The concatenated 2B batch has
\[
\mu_{pair}=\tfrac12(\mu_++\mu_-),
\]
\[
\Sigma_{pair}=\tfrac12(\Sigma_++\Sigma_-)
+\tfrac14(\mu_+-\mu_-)(\mu_+-\mu_-)^T.
\]

The second term is the between-view chord covariance. A joint batch therefore estimates the actual two-view mixture distribution and applies one shared normalization transform to both views. It is symmetric to swapping X and T(X), and BatchNorm's running buffers update once from the joint mixture.

By contrast, two separate train-mode forwards normalize each view with its own \((\mu_\pm,\Sigma_\pm)\) and update running buffers sequentially. Averaging their already separately normalized features is not equivalent to pooling two views under one shared normalization. It can partially erase the very view displacement that the pooled readout is designed to average, and the sequential EMA update is not exactly view-order symmetric.

This is a training/evaluation estimator-consistency issue, not a claim that BatchNorm is the sole cause of C101's acquisition deficit.

### 4.2 Gradient and objective properties

For any differentiable downstream objective \(L(Z_p)\), at the split feature-output nodes:
\[
\frac{\partial L}{\partial Z^+}
=\frac{\partial L}{\partial Z^-}
=\tfrac12\frac{\partial L}{\partial Z_p}.
\]
The two views therefore receive equal direct feature-output gradients. Backpropagation through the shared joint-batch normalization then correctly accounts for cross-sample normalization coupling; do not replace it with two independent per-view BN backward passes.

The training objective remains the parent H6 objective:
\[
L_{train}=L_{CE}(Z_p)+\alpha L_{AC}(Z_p)
+\lambda_{bi}L_{LEBT}(Z_p,Z_{old,p})+\text{existing cycle/pair terms}.
\]
No new loss, scalar weight, learnable parameter, task schedule, replay, task ID, protocol-specific rule, or readout change is introduced.

C101 PVQ evaluation and pooled prototype construction remain unchanged. The purpose is to optimize the same estimator that PVQ reads and the memory stores.

## 5. Causal predictions and falsifiers

The method is supported only if the joint-view training path is active and the expected acquisition response appears in the canonical task matrices.

Predictions:
1. The view chord and pool shift are nonzero on real data, especially on later P3 tasks.
2. Every BatchNorm module's \`num_batches_tracked\` increments exactly once per successful training batch; running-buffer updates are invariant to swapping the two view halves.
3. Immediate acquisition I_t improves on recurring thin cells (P3 t11–t19, especially t14/t17/t19; P0 t7–t9), while PVQ's positive R_t remains substantially intact.
4. Any improvement is not limited to P3; P0's late-task cells and all six canonical metrics must also satisfy the unchanged gate.
5. PVT's pooled old teacher is active on the same batches as pooled new features; no single-view fallback silently dominates.

Falsifiers:
- Paired view chord/pool shift is negligible: the estimator mismatch is not materially present in the current model.
- The joint-batch path is active and changes the pooled estimator, but I_t remains as negative as C101: view-estimator mismatch is not sufficient to explain acquisition collapse.
- I_t improves but R_t or official F_last degrades enough to fail the current gate: this candidate is a no-go; do not tune it in place.
- Joint BatchNorm stats or view-order symmetry fail: implementation invalid; no GPU run.
- The full performance gate fails: stop promotion under the existing policy. Retain all taskwise and normalization telemetry as a research asset.

## 6. Research conclusion

The best next test is not C121 AAGF and not a blind C114 rerun. It is C122 JB-PVT: C101 PVQ frozen as the parent readout, C114's pooled training estimator retained, and the paired views processed through one shared BatchNorm batch.

This candidate is narrow enough to attribute, but its telemetry is designed to answer more than pass/fail:
- whether the pooled training statistic was genuinely different from single-view training;
- whether joint BN removed the view-order/running-stat discrepancy;
- whether the immediate acquisition gap moved task-by-task;
- whether PVQ's relative-retention contribution survived;
- whether the effect is P0/P3 symmetric or protocol-specific.

No algorithm is claimed to work before the unchanged gates pass.

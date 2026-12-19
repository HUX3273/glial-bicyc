# R351 — All-Seen Decision-Margin Preservation on Old Gaussian Support

**Status:** Brain-authored execution blueprint; no source implementation or training has been performed by Brain.  
**Base Executor HEAD:** \`e4ea5a8b725af232fc3098c747125b528c6b4b48\` (R350 result/log synchronized).  
**Base algorithm:** QMC-GC/H6.  
**Candidate change:** one additional loss inside the existing A-adapter objective.  
**Track:** Track A; static correctness and bounded offline feasibility first, then autonomous seed-0 10ep screening.  
**No authorization:** 30ep, 200ep, baseline changes, mainline merge, or replacement of H6.

---

## 0. Brain ruling and the exact question

R350 repaired the central finite-difference bug and established that the earlier DSP score-profile measurements were not a sound reason to add raw profile imitation. The corrected evidence still leaves a narrower question open:

> Can the existing H6 old-to-new adapter \(A\), while retaining its current-task paired-feature objective, be trained to preserve correct class decisions on old Gaussian support against **all classes seen after the current task**, using the exact deployed Mahalanobis readout?

This is not another score-profile MSE, another Gaussian sampler, or a new protection module. It is one one-sided margin term added to the existing A objective. It does not alter the backbone objective, D, QMC-GC transport at the final state write, APG, readout, covariance rules, or class order.

The primary hypothesis is that the current A objective fits paired features from the current task but does not directly constrain which old-support class decisions survive after the old Gaussians are transported. A one-sided margin floor may prevent a subset of correct old-support decisions from being weakened while allowing margins to grow.

The target is not “beat H6.” The final acceptance baseline remains protocol-matched official \`B0-H6WEIGHT\`; QMC-GC/H6 without margin is the increment-attribution control.

## 1. Evidence and source facts that shape this design

### 1.1 R344/R343/R348/R350

- R343 found that PGQ persistence changes cloud shape but does not improve old-query decisions relative to matched QMC-GC. Do not revive PGQ or turn R351 into another sampler experiment.
- R344 QMC-GC at 30ep passed the three aggregate mean inequalities on both protocols, but P0 terminal task coverage was only 6/10 (required 8/10); P3 was 16/20. QMC-GC therefore did not qualify for 200ep.
- R348 old-only reference top-1 accuracy was modest: P0 reference/student 0.4014/0.3752; P3 0.2679/0.2349. The reference is not ground truth. Never blindly distill incorrect reference decisions.
- R350 corrected the central-difference calculation. Its corrected result rejects the naive DSP profile-imitation loss as a standalone add-on, but does not reject a decision-sensitive constraint. R350 also found positive local A0 curvature at all 26 audited boundaries; this is not a reason to reject a jointly optimized margin objective before training.

### 1.2 Exact source execution order

The repository's \`Appr.train_loop\` in \`src/approach/bicyc.py\` executes:

1. snapshot \`old_model\`;
2. train the current backbone;
3. adapt/transport old prototypes through A;
4. create current-task class prototypes;
5. construct \`covs_inverted\` for the deployed classifier.

Thus current-task prototypes do not yet exist in \`self.means\` while A is being adapted. A margin loss that claims to protect old-vs-new boundaries must explicitly construct the current-task reference/student class statistics before the adapter loop. Comparing only the old-class block would miss old-vs-new competition and would be an incomplete proxy for the actual all-seen classifier.

### 1.3 Exact readout contract

Use the real deployed score path, not a textbook Gaussian likelihood:

- Before LEBT activation (and wherever the official readout branch is selected): reproduce the official normalized Mahalanobis path using the resolved \`is_normalization\` setting.
- After LEBT activation: reproduce the raw-feature Mahalanobis path and the actual class-wise Ca gate. R345 found that the tracked production Ca state was initialized to zeros with no runtime writer, making the gate an identity in the audited runs; verify this in the current resolved run rather than assuming it.
- Reproduce any configured early-task hybrid exactly if enabled.
- Preserve the repository's covariance processing: class covariance state after its existing \`self.shrink\` / diagonal handling, then evaluation-time \`shrink_cov(cov, 3)\`, optional \`norm_cov\`, and inversion.
- Do not add log-determinants, priors, a new classifier, or alternate covariance shrinkage.

The exact score helper/parity logic from R342.1/R348 is the reference for offline and runtime parity.

## 2. Research synthesis and why this is not a literature copy

The full-text literature review gives three useful constraints:

1. **DPR / Decision-Preserving Regularization** [Zhu26] derives an exact centered-logit identity for old-old margins under a frozen linear head. Its implemented penalty is evaluated on current-task inputs, not old Gaussian support; it does not explicitly preserve old-vs-new margins. Its reported CIFAR-100 T10 result exceeds BiCyc, while its T20 result is slightly below BiCyc. This is a warning that old-old invariance alone may not solve protocol generalization.
2. **BiCyc** [Xu26b] and **AdaGauss** [Ryp24] train A from paired current-task features and then transport stored old Gaussians. Neither directly trains A against old-support deployed decisions. Their transport/margin arguments are conditional on the quality of the Gaussian approximation; they do not establish that a score loss improves H6 terminal accuracy.
3. **EFC++** [Mag25] uses a predictive-Fisher feature metric on current-task inputs. It is useful evidence that classifier-sensitive directions differ from isotropic feature drift, but it is not a direct loss on H6's old-Gaussian Mahalanobis decisions.

R351 therefore tests a distinct intervention: the actual all-seen deployed score vector on old Gaussian support, with a one-sided margin floor and an explicit correctness mask. No cited paper directly validates this objective in H6.

## 3. Construct a paired-space all-seen reference and student

At task boundary \(t\), let \(C_o\) be the old classes and \(C_n\) the current-task classes. Let \(C=C_o+C_n\) be all classes seen after the current task.

### 3.1 Reference classifier in the pre-update feature space

- Old classes: use the stored pre-adaptation old-class Gaussian statistics \((\mu_c^-,\Sigma_c^-)\).
- Current-task classes: compute temporary class means/covariances from the frozen \`old_model\` features of the **current task training images**, grouped by their existing class labels.
- Use the same original-image + horizontal-flip feature construction, transform, class ordering, \`self.shrink\`, and diagonal/full-covariance handling as the repository's official \`create_distributions\`.
- These are current-task training examples only. Do not use validation/test images, future classes, or old images.

This creates a reference classifier in the pre-update feature space that contains both old Gaussians and current-task pseudo-Gaussians. It is not the old model's historical classifier and must be called the **reference classifier**, not ground-truth teacher.

### 3.2 Student classifier in the post-update feature space

- Old classes: compute transported old-class moments from fixed QMC-GC support nodes passed through the exact A mapping used by the existing state write (\(A_g\), including the existing P_A route when active).
- Current-task classes: compute temporary class means/covariances once per task boundary from the frozen current \`model\` features of the complete current-task training set, using exactly the official \`create_distributions\` construction. Explicitly detach current-model features and all resulting means/covariances/precisions; the backbone is fixed during A adaptation. Cache these statistics across adapter minibatches. Do not estimate class covariance from an individual minibatch: P3 has only five new classes per task, and batch-level covariance may be singular or unstable.
- The temporary current-class statistics are not written into \`self.means\` during adapter fitting. The normal official \`create_distributions\` call remains in its existing position after adaptation.
- Verify that the temporary current-model means/covariances match the subsequently created official new-class statistics. A mismatch is an implementation error, not an acceptable approximation.

This produces a student all-seen classifier whose old classes depend on A and whose current classes are fixed, matching the actual state that will be evaluated after the task boundary.

### 3.3 Why use old_model features for current-class reference statistics?

The old model is already the frozen source side of the paired features used by the A objective:
\[
z^- = f_{t-1}(x), \qquad z^+ = f_t(x).
\]
Using \(f_{t-1}(x)\) to estimate current-class reference Gaussians keeps the reference in the old coordinate system without introducing another map or a new mechanism. Using \(f_t(x)\) for the student current-class Gaussians reproduces the official current prototypes. This is more directly grounded in the existing paired-feature path than adding a separate D-projection convention.

The reference may still classify some old-support queries incorrectly. The correctness mask below prevents the loss from preserving those incorrect decisions. The reference's all-seen accuracy and coverage must be reported; do not assume its reliability.

## 4. Old Gaussian support and differentiable numerical path

For every old class \(c\), generate feature-space queries
\[
u_{ck}=\mu_c^-+L_c^-z_k,\qquad
z_k\sim \mathcal Q,
\]
where \(L_c^-\) uses the same symmetrization/Cholesky conventions as the QMC-GC state path. Each query carries its generating old class \(y_{ck}=c\). These are synthetic feature-space Gaussian queries, not old images and not image replay.

Use fixed, deterministic, independent QMC streams derived only from run seed, feature dimension, and fixed stream salts (never protocol ID, task ID, task position, or class age):

- \(K_{\mathrm{fit}}=1024\) nodes per old class for differentiable student moment estimation;
- \(K_{\mathrm{query}}=128\) nodes per old class for the online margin objective;
- a disjoint held-out query stream for offline and per-boundary decision evaluation.

The final QMC-GC state write remains unchanged at its existing \(N=10000\). The \(K_{\mathrm{fit}}=1024\) set is only the differentiable training-time approximation. At initial, middle, and final A snapshots, compare its student means/covariances/scores/argmaxes with the exact \(N=10000\) transport. Report the numerical discrepancy; do not silently change \(K_{\mathrm{fit}}\), detach the statistics, or substitute stale cached moments to make the implementation cheaper.

**Critical gradient requirement:** on every margin-loss evaluation, recompute the student transported means, covariances, evaluation shrink/normalization, and precision from the current \(A_g\) and the fixed fit nodes. The student query is also mapped through the current \(A_g\). Gradients must flow through both:
\[
\frac{\partial s^+}{\partial A}
=
\frac{\partial s^+}{\partial A(U)}
\frac{\partial A(U)}{\partial A}
+
\frac{\partial s^+}{\partial(\mu^+,\Sigma^+,\Pi^+)}
\frac{\partial(\mu^+,\Sigma^+,\Pi^+)}{\partial A}.
\]
Teacher/reference statistics, reference scores, current-task student prototypes (including current-model feature tensors, means, covariances, and precision), query labels, and all discrete masks are detached. Only A-adapter parameters may receive gradients. Stage 0 must explicitly assert requires_grad=False for cached current-model features/prototypes and verify no backbone gradient after margin backward.

Do not use cached student precision from a different A state. Do not use \`torch.no_grad()\` around the student statistics path. **Important source-code trap:** the repository's \`shrink_cov\` and \`norm_cov\` methods are decorated with \`@torch.no_grad()\`. Calling them directly in the Student old-Gaussian path would silently sever the covariance-to-A gradient. Implement local differentiable functional equivalents that reproduce their exact algebra (including \`self.shrink\`, diagonal handling, evaluation-time \`alpha1=3\`, symmetrization, \`1e-8 I\`, and optional covariance normalization) without \`no_grad\`; verify value parity against the official methods and gradient parity with finite differences. The detached current-class prototypes may use the official no-grad methods. Do not train the backbone or D from this loss.

## 5. Exact margin objective and three orthogonal arms

For a score vector \(s\in\mathbb R^C\), define the centered, RMS-normalized profile:
\[
q(s)=
\frac{H_Cs}
{\sqrt{\frac1C\|H_Cs\|_2^2+\epsilon}},
\qquad
H_C=I-\frac1C\mathbf1\mathbf1^\top,
\qquad \epsilon=10^{-6}.
\]

For each old-support query \(u_i\), obtain detached reference scores \(q_i^-\) and differentiable student scores \(q_i^+\), both over **all \(C\) seen classes**.

Reference winner and correctness:
\[
k_i=\arg\max_j q^-_{ij},
\qquad
r_i=\mathbf1[k_i=y_i].
\]
Only reference-correct queries are eligible. This is essential: R348 showed that the reference is not ground truth, and a margin loss must not preserve a known-wrong reference decision.

Reference confidence:
\[
c_i=q^-_{i,(1)}-q^-_{i,(2)}.
\]
For each generating old class \(y\), compute its own 75th percentile over that class's full query set:
\[
h_i=\mathbf1[c_i\ge Q_{0.75}(c\mid y_i)],
\qquad
g_i=r_i h_i.
\]
Use the literal \(\ge\) rule when confidence values tie; do not break ties by sample order or a new random draw. Report the actual selected fraction and tie rate. Per-generating-class quantiles prevent globally high-confidence classes from consuming the entire gate. This uses the known source Gaussian class label, not task identity or task position. Report the selected-correct fraction and number of covered old classes; if a class has no eligible query, report it rather than silently changing the quantile.

For \(j\ne k_i\), define:
\[
m^-_{ij}=q^-_{i,k_i}-q^-_{ij},
\qquad
m^+_{ij}=q^+_{i,k_i}-q^+_{ij},
\qquad
\ell_{ij}=[m^-_{ij}-m^+_{ij}]_+^2.
\]
This is a **one-sided margin floor**: it penalizes a student margin only when it falls below the reference margin; increasing a margin is not penalized.

For each old generating class \(c\), define
\[
R_c=\{i:y_i=c,\ r_i=1\},\qquad
G_c=\{i:y_i=c,\ g_i=1\}.
\]
Let \(\mathcal C_r=\{c:|R_c|>0\}\) and \(\mathcal C_g=\{c:|G_c|>0\}\). Average first within each eligible old class and then across eligible classes. This prevents classes with higher reference accuracy from receiving more loss weight simply because they contribute more correct queries.

**M0 — correctness-filtered, all competitors**
\[
L_{\mathrm{M0}}=
\frac1{|\mathcal C_r|}
\sum_{c\in\mathcal C_r}
\frac1{|R_c|}\sum_{i\in R_c}
\left[
\frac1{C-1}\sum_{j\ne k_i}\ell_{ij}
\right].
\]

**M1 — correctness + high-confidence selection, all competitors**
\[
L_{\mathrm{M1}}=
\frac1{|\mathcal C_g|}
\sum_{c\in\mathcal C_g}
\frac1{|G_c|}\sum_{i\in G_c}
\left[
\frac1{C-1}\sum_{j\ne k_i}\ell_{ij}
\right].
\]

**M2 — same selected queries, student top-2 competitors**
\[
\mathcal K_i=\operatorname{Top2}_{j\ne k_i}(q^+_{ij}),
\]
\[
L_{\mathrm{M2}}=
\frac1{|\mathcal C_g|}
\sum_{c\in\mathcal C_g}
\frac1{|G_c|}\sum_{i\in G_c}
\left[
\frac1{C-1}\sum_{j\in\mathcal K_i}\ell_{ij}
\right].
\]

If \(\mathcal C_r\) or \(\mathcal C_g\) is empty, define the corresponding loss as exactly zero and log an empty-eligibility event; never divide by zero or silently substitute another mask.

Use \(\lambda_{\mathrm{margin}}=1\) for every task and both protocols:
\[
J_A=J_{A0}+L_{\mathrm{M}x}.
\]
\(J_{A0}\) is the exact currently resolved A objective (for the audited QMC-GC path: paired MSE plus the existing \(\alpha L_{\mathrm{AC}}\), with all other existing terms left exactly as resolved). Do not tune \(\lambda\) from a gradient probe.

### 5.1 Why M2 is normalized by \(C-1\), not by 2

M1 and M2 must assign the same per-competitor coefficient. M2 sums only the two currently strongest student competitors but retains denominator \(C-1\). Dividing by 2 would create a hidden factor \((C-1)/2\), which approaches 49.5 at \(C=100\), and would confound competitor selection with a large dose increase.

M2's top-2 selection has a useful pointwise property: because these are the two highest-scoring competitors to \(k_i\) under the student, if both selected margins are at least their positive reference margins, every omitted competitor is also below \(k_i\). Thus zero M2 loss on a query is sufficient to preserve that query's reference argmax. This does not make the finite average loss a uniform guarantee.

### 5.2 Why the correctness mask is common to all arms

M0 is not allowed to preserve known-wrong reference decisions. M1 adds the high-confidence selection on top of the same correctness eligibility; M2 changes only the competitor set relative to M1. This keeps the three arms interpretable:

- M0 → M1: confidence-based query selection among correct reference decisions;
- M1 → M2: sparse focus on the student's strongest competing classes.

The confidence gate's usefulness is an empirical question, not an assumption. Report reference generating-class accuracy by confidence decile, top-quartile vs lower-three-quartile, and per class. Also compare M1's gradient with matched-size random subsets of correct queries **within each generating class** as an offline diagnostic only; do not add a fourth training arm. The correctness mask deliberately leaves reference-wrong queries unconstrained: this avoids preserving known errors, but it cannot repair those errors. Report their share and held-out accuracy separately.

## 6. Gradient, clipping, and numerical attribution

The existing adapter loop applies \`clip_grad_norm_(adapter.parameters(), 1.0)\` to the **combined** gradient. Therefore loss magnitudes or pre-clip gradient norms alone do not identify the actual update contribution.

At representative boundaries and during training, log separately:
- \(g_0=\nabla_A J_{A0}\), \(g_m=\nabla_A L_m\), and \(g_{\mathrm{tot}}=g_0+g_m\);
- \(\|g_m\|/\|g_0\|\), \(\cos(g_m,g_0)\), \(\|g_{\mathrm{tot}}\|/\|g_0\|\), and \(\cos(g_{\mathrm{tot}},g_0)\);
- the global clipping coefficient and actual \(\|\Delta A\|\) / update direction after the optimizer step;
- active violation fraction, mean positive margin shortfall, correct-reference query coverage, M1 gate coverage, and M2 selected/active competitor counts.

The \([0.1,10]\) gradient ratio is a diagnostic band only. Outside it, flag a weak-dose or strong-interference risk; **do not** auto-adjust \(\lambda\) to 0.1 or 10. Fixed \(\lambda=1\) is part of this candidate's identity.

**Under-dose adjudication:** report per-boundary and per-epoch ||g_m||/||g_0||, including the fraction of active adapter updates for which the ratio is below 1e-2. If M1 or M2 remains below 1e-2 for at least 80% of active boundary/epoch observations (and the margin path is finite, correctly differentiated, and not clipped away), a null performance result is **UNDER-SCALED / INCONCLUSIVE**, not evidence that decision-margin preservation is false. Do not change lambda inside R351. A separate, explicitly registered follow-up may perform one order-of-magnitude alignment check (lambda=10 for a persistently under-dosed arm, or lambda=0.1 for a persistently over-dosed arm), paired against the same no-margin control. This is a new candidate identity and requires Brain authorization; no automatic follow-up is authorized here. A margin arm with adequate gradient dose and no held-out decision or canonical benefit may be rejected as a null result.

Do not add a broad HVP/Rayleigh screening gate. R350 already showed that frozen-point A0 curvature is positive across the audited boundaries; the relevant question is whether the combined objective can improve held-out decisions during joint adapter optimization.

## 7. Implementation scope and required code paths

For QMC-GC, the adapter is trained in two existing code paths:

- before LEBT activation: \`_adapt_unrouted_quadrature\`;
- after LEBT activation: \`_adapt_routed\`.

The same margin implementation must be called from both paths, using the exact A mapping active in that path. A loss added only to \`_adapt_routed\` would silently leave the pre-onset task boundaries unmodified and would make P0/P3 exposure depend on the existing router onset.

Implementation requirements:

1. Add a shared H6-internal helper for temporary current-task reference/student prototypes, QMC fit/query nodes, deployed scores, and M0/M1/M2 losses. This is a helper for the A objective, not a new controller or stateful module.
2. Build current-task temporary stats once per task boundary from the complete current training set only. Detach and cache current-model features and all temporary current-class statistics across A minibatches. Preserve class order and exactly match official \`create_distributions\` for current-model student prototypes. Use old_model features for the reference current-class prototypes.
3. Preserve model parameters/buffers, adapter initialization, optimizer, scheduler, dataloader order, RNG state, and all pre-existing losses when the margin flag is off. A no-margin run on the modified source must be behaviorally identical to QMC-GC/H6.
4. With margin enabled, add only \(\lambda L_{\mathrm{M}x}\) to the existing A loss. Do not change backbone, D, A architecture, P_A/P_D, APG, Gaussian transport state write, readout, or evaluation.
5. Use the exact \(A_g\) that the final QMC-GC state write uses. The student old means/covariances/precision must be recomputed from the current A every loss evaluation.
6. Verify zero direct gradients to backbone and D; nonzero finite gradient to A through both query and student-statistics paths.
7. Verify current-task temporary student prototypes match the official prototypes after \`create_distributions\`; no writes to \`self.means\`/covariance state before the normal creation call.
8. Keep the candidate default-off and isolate M0/M1/M2 through one resolved configuration field. No task-specific or protocol-specific parameter values.

## 8. Stage 0 — bounded offline feasibility and implementation preflight

This is a finite, decision-relevant preflight, not another broad static perturbation campaign.

Use the 26 valid R346/R348 boundaries (P0 8, P3 18) where the required capsules and exact source identity are available. If a particular boundary lacks the current-task feature pairs or required tensors, record it as unavailable; do not fabricate it or reconstruct it from a different run.

Required outputs:

1. **All-seen reference validity:** reference correct-query fraction, per-class coverage, old-to-new takeover, confidence deciles, and top-quartile reliability. This directly tests whether the reference classifier is useful on old Gaussian support.
2. **M0/M1/M2 objective activity:** loss, active violations, gradient norms, pairwise gradient cosine, and the matched-size random-subset diagnostic.
3. **No-grad utility trap:** explicitly test that the differentiable Student covariance-processing helper matches the official \`shrink_cov\` / \`norm_cov\` outputs numerically while preserving nonzero gradients through covariance shrinkage, normalization, and precision inversion. Calling the official decorated methods on the differentiable Student path is prohibited.
4. **Closed-loop gradient:** demonstrate that the gradient includes both \(A(U)\) and the transported student means/covariances/precision. Compare full gradient with query-only and stats-only diagnostic components; do not train with the decomposed variants.
5. **Finite-difference check:** on one representative P0 and one P3 boundary, recompute all student statistics at \(\theta_0,\theta_0+\epsilon d,\theta_0-\epsilon d\). Both perturbations must be derived from the same frozen \(\theta_0\), using the repaired R350 helper. Report central-vs-analytic discrepancy.
6. **QMC approximation:** compare \(K_{\mathrm{fit}}=1024\) student state against exact \(N=10000\) transport on independent held-out queries at the same A snapshot. Report mean/covariance error, score error, top-1 agreement, and margin rank correlation.
7. **Runtime/memory:** time one full margin forward/backward on representative early and late boundaries. Cache detached current-task new-class prototypes once per boundary; do not rebuild them per minibatch. Recompute differentiable old-class A-transported student means/covariances/precision for each current A state. Chunk score evaluation if needed, but do not detach student old statistics or reuse stale precision. Compare adapter-epoch wall time with matched no-margin QMC-GC: >2x is a profiling warning; >3x is a Stage-0 stop pending optimization or a documented compute-feasibility decision. Record peak GPU memory and projected 10ep wall time on the actual multi-GPU allocation.
8. **Covariance stability:** for temporary new-class prototypes, use exactly official shrink_cov(cov, self.shrink) and diag handling, followed by the exact deployed evaluation-time shrink_cov(cov, 3), optional normalization, and precision construction. Do not estimate new-class covariance from adapter minibatches or add candidate-specific jitter/shrinkage. Nonfinite or non-SPD outputs are fail-closed errors.
9. **Readout parity:** verify the exact active branch, Ca state, covariance shrink/normalization, class ordering, and all-seen score parity against the R342.1/R348 helpers.
10. **Prototype parity:** verify temporary current-model prototypes equal the later official \`create_distributions\` outputs under the same deterministic transforms and two-view construction.
11. **Inertness:** with margin disabled, verify RNG, parameters, buffers, optimizer steps, dataloader sequence, final state, and canonical metrics are unchanged relative to the existing QMC-GC path.

After the finite static checks and the two-boundary gradient/readout correctness checks pass, Track A may proceed directly to the seed-0 10ep matrix below. Do not wait for serial Brain approval. If the score path, current-prototype parity, gradient path, or numerical stability is broken, stop and report the precise failure; do not launch the six candidates.

A poor confidence calibration result does not automatically block all arms: it means M1/M2 must be interpreted as high-confidence query selection, not proven teacher-reliability filtering. A poor 1024-vs-10000 approximation or infeasible compute cost must be reported before training; do not silently change sample counts or detach gradients.

## 9. Control identity and 10ep run matrix

### 9.1 Historical control identity ruling

R343 QMC-GC 10ep controls exist (P0/P3, seed 0), but R351 will not reuse them: the recorded source manifest is \`9b224904f0b83ce250c20cc79b2452355f990f32ff1b9a533e9117aaf6722b9a\`; R344 Stage 0 records \`84030c0e7d4f581fe107576692a8c3cb10e1528bb6ef92e5571c3d0e167d6ddb\`. R346 capture-on/off parity and raw \`acc_tag\` hash equality support behavioral equivalence for the tested path, but they do not make these source-manifest hashes identical. Under the strict identity rule, do not silently reuse R343 as the exact R351 no-margin control.

The current \`BASELINE_REGISTRY.csv\` entries for B0-H6WEIGHT 10ep seed-0 P0/P3 do not carry source-manifest/config/evaluator hashes. R351 will not reuse these historical entries; run fresh controls as specified below.

### 9.2 Controls — run all four fresh in the same batch

Do not spend Track-A time reconciling the legacy R343/R344 manifest mismatch or incomplete B0 registry hashes. Run all four controls fresh, seed 0 and 10ep, in the same batch as the six candidates:

- QMC-GC/H6 no-margin: P0 seed 0, P3 seed 0; margin path fully disabled and inert.
- Official \`B0-H6WEIGHT\`: P0 seed 0, P3 seed 0; use the canonical official runner/evaluator and protocol-matched data split.

All ten jobs must share the exact checked-out source commit/tree, environment/dependency lock, resolved data split/order, and evaluator implementation/version. The algorithm identity necessarily differs between QMC-GC/H6 and official B0; record each algorithm identity plus source-tree, data, evaluator, config, and raw acc_tag hashes. Do not claim the algorithm implementations are identical.

### 9.3 Candidate matrix

After Stage 0 passes:

| Arm | P0 | P3 | Total |
|---|---:|---:|---:|
| M0 | seed 0, 10ep | seed 0, 10ep | 2 |
| M1 | seed 0, 10ep | seed 0, 10ep | 2 |
| M2 | seed 0, 10ep | seed 0, 10ep | 2 |
| **New candidate runs** | | | **6** |

No five-seed runs. No 30ep or 200ep at this stage.

## 10. Required training telemetry and result tables

Per task boundary / epoch:
- \(J_{A0}\), margin loss, MSE and AC components;
- reference correct-query fraction and class coverage;
- confidence top-quartile accuracy vs lower three quartiles, per-class gate coverage;
- reference/student all-seen old-support top-1, old-to-new takeover, agreement, and held-out pairwise margins;
- active violation fraction and M2 top-2 selection/violation counts;
- \(\|g_m\|/\|g_0\|\), gradient cosine, combined gradient, clipping coefficient, actual A update norm/direction;
- 1024-fit vs exact 10000 transport fidelity at the required snapshots;
- any nonfinite covariance, precision, score, gradient, or loss.

Per run:
- complete task-level accuracy matrix and canonical \`A_last\`, \`A_inc\`, \`F_last\` from \`src/official_metrics.py\`;
- final-row per-task deltas vs both QMC-GC no-margin and official B0;
- old-support held-out decision metrics, separated from canonical benchmark metrics;
- source manifest SHA256, code commit, resolved config hash, data split/order, seed, QMC stream hashes, evaluator version, raw \`acc_tag\` hash, run manifest, logs, and tests.

Do not use F9/F10/F19/F20 as substitutes for canonical \(F_{last}\). Do not infer statistical significance from the single seed.

## 11. Interpretation and promotion

The 10ep matrix is a dynamic screen, not proof of protocol generalization. Run all four fresh controls and six candidate jobs as one ten-run batch on the same source tree, environment, split/order and evaluator identity. Report both query-level and class-level coverage; the loss is class-balanced over eligible old classes, while missing classes remain visible in the coverage table.

- M0 vs no-margin tests the base correctness-filtered all-seen margin constraint.
- M1 vs M0 tests whether confidence-selected correct queries are more useful than all correct queries.
- M2 vs M1 tests whether focusing on the two strongest student competitors improves the result beyond query selection.
- If M1 does not have better confidence calibration than the lower-confidence group, do not claim the gate filters unreliable reference decisions.
- If M2's gradient dose differs materially from M1, report the difference and interpret the result as dose-plus-selection unless the matched-size/gradient diagnostics support a selection-specific effect.
- If margin loss falls but held-out old-support decisions do not improve, reject this objective form only when the margin gradient dose was adequate. If M1/M2 meets the under-dose rule in Section 6, classify the null as under-scaled/inconclusive and require a separately authorized dose-alignment follow-up before rejecting the underlying decision-preservation hypothesis.
- If old-support decisions improve but current-task accuracy or canonical forgetting worsens, do not promote; analyze the plasticity/retention tradeoff.
- A result on only one protocol is not evidence of protocol invariance.
- If none of M0/M1/M2 shows a consistent old-support and canonical improvement over QMC-GC no-margin across P0/P3, close this margin formulation rather than adding more gates or coefficients.

Only after Brain reviews the 10ep evidence may one selected candidate proceed to 30ep with paired seeds \([0,1,2]\). The existing 30ep protocol-specific gate remains: both P0 and P3 must independently satisfy all three aggregate inequalities against protocol-matched B0 and the frozen terminal task-coverage gate (P0 at least 8/10, P3 at least 16/20). Only a successful 30ep result can be considered for 200ep. No automatic promotion.

## 12. Stop conditions and ownership

Stop before candidate training if:
- exact deployed score parity cannot be reproduced;
- temporary current-task student prototypes do not match official \`create_distributions\`;
- reference/student class order or covariance processing is inconsistent;
- student statistics are stale/detached or gradients do not flow through both query and statistics paths;
- backbone or D receives gradients;
- loss/score/precision/gradient is nonfinite;
- the fixed 1024-node approximation materially changes held-out decisions relative to exact 10000-node transport;
- no valid control identity can be established.

Executor owns implementation, tests, Stage-0 computation, and the Track-A seed-0 10ep runs. Executor may proceed through the stated Stage-0 checks into the six-run screen without per-candidate Brain approval. Executor must preserve failed attempts and all manifests. Executor must not start 30ep/200ep, change official baselines, or merge the PR. Brain owns the 30ep/200ep promotion and mainline/merge decisions.

**Expected handoff:** return the code commit, tests, Stage-0 report, control identity table, 10ep run manifests, raw task matrices, canonical metric recomputation, held-out decision telemetry, and an explicit M0/M1/M2 attribution verdict.

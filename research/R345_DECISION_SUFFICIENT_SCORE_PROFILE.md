# R345 — Decision-Sufficient Score-Profile Consistency for H6

**Status:** Brain-authored research decision and Executor Stage-0 handoff.  
**Parent:** `executor/h6-autoresearch` at `f0410afc5671876b210b51a1005a86d26a1bdc4b` (R344 Stage-2 completion).  
**Track:** offline feasibility / exact readout audit only.  
**Authorization:** Stage 0 below is authorized. No candidate training, no 10ep/30ep/200ep run, no hyperparameter sweep, and no change to the H6 training path is authorized by this document.

---

## 0. Brain ruling

R344 closes QMC-GC as a protocol-generalization candidate at 30ep:

- P0: `ΔA_last=+0.233`, `ΔA_inc=+0.158`, `ΔF_last=−0.137`, but terminal task coverage is **6/10**, below the frozen 8/10 gate.
- P3: `+1.727 / +0.823 / −0.373`, coverage **16/20**, passes.
- Both protocols must pass independently. QMC-GC is therefore **not eligible for 200ep**. Its P3 result and P0 aggregate gains remain descriptive evidence, not a promotion.
- R343 already showed that PGQ persistence changes cloud shape but does not improve old-query decisions relative to QMC-GC. Do not revive PGQ, increase QMC-GC sample count, tune its design, or pool protocols.

The next hypothesis is not another sampler or a new protector. It is one H6-internal change to the existing old-to-new adapter objective: **make the adapter preserve the relative score profile of the actual deployed classifier on synthetic old-Gaussian support**, while retaining the existing current-task pair objective.

This remains a hypothesis, not an approved candidate. R340 found real repeated-Gaussian-closure and readout-surrogate defects but did not establish a robust terminal-accuracy link. R343 did not establish a cloud-shape-to-decision bridge. R345 must therefore kill the score-preservation idea offline if its teacher, score path, or gradients are not trustworthy.

Primary evidence:
- `research/r344_stage2/R344_STAGE2_REPORT.md`
- `research/r344_stage2/outputs/stage2_gate.json`
- `research/r344_stage2/outputs/analysis/per_task_coverage.csv`
- `research/r344_stage2/outputs/analysis/per_task_terminal.csv`
- `research/r343_stage10/R343_STAGE1_REPORT.md`
- `research/r340_gaussian_closure_audit/R340_REPORT.md`

## 1. What R344 actually tells us

### 1.1 The P0 failure is task-level, not an aggregate-metric failure

P0's paired final-row task deltas (percentage points) are:

`+2.03, −0.43, +1.10, +0.23, +0.30, −1.63, +0.43, +1.73, −0.93, −0.50`.

The negative tasks are 1, 5, 8 and 9; task 5 is the largest loss. P3's negative tasks are 1, 2, 5 and 7; its later-task gains are larger and more numerous. This pattern does **not** identify a causal task-age, class-count, or readout explanation. Do not infer one from these 30ep means.

P0's \(F_{last}\) mean improves only slightly and is seed-mixed: per-seed deltas are \(-0.04,+0.49,-0.86\). P3 is also seed-mixed: \(-1.20,+0.15,-0.07\). The three-seed aggregate directions pass R344's strict mean inequalities, but they are not uniformly positive by seed.

### 1.2 The R344 telemetry is not a B0 comparison

R344 reports candidate-only old-query accuracies for its two readout branches and explicitly has no B0 margin telemetry. It does not support a B0 margin claim or a causal explanation of P0's four losing tasks. Its frozen-map calibration was unavailable because the needed R343 task-local adapter/Gaussian snapshots were absent.

### 1.3 Critical source-level qualification: verify whether the Ca gate is active at runtime

At source `f0410af`, the tracked implementation inspected so far shows:

- `bicyc_lebt.Appr.__init__` initializes `self.class_ca_states = torch.zeros(100)`.
- `_evaluate_raw_gate` calls `ca_protect_gate(dist, self.class_ca_states[:n], beta)`.
- `ca_protect_gate` returns a class-wise factor based on min-max-normalized `class_ca_states`.
- In the tracked runtime/runner files inspected by Brain, no writer to `class_ca_states` has yet been found. The R342.1 parity test uses a `DummyAppr` with manually supplied nonzero values; that test proves formula parity, not that production runs populate the state.

If the runtime vector remains all zero, then `ca_protect_gate` is exactly one for every class and the purported Ca gate is an identity. In that case, R344's `lebt_raw_ca_gate` label describes the code branch, **not a nontrivial gate intervention**. Executor must resolve this explicitly before any score-preservation design is accepted. Do not repair or populate the gate as part of R345.

## 2. Exact H6 score contract to preserve

The loss must use the score produced by the real inference path, not a textbook Gaussian likelihood.

### 2.1 Active LEBT branch

In `src/approach/bicyc_lebt.py:Appr._evaluate_raw_gate`:

\[
d_c(z)=(z-\mu_c)^\top \Pi_c(z-\mu_c),
\qquad
s_c(z)=-g_c\,d_c(z),
\]

where \(\Pi_c\) is the actual `self.covs_inverted[c]` tensor used by evaluation and

\[
g_c=\operatorname{ca\_protect\_gate}
(\texttt{class\_ca\_states},\beta)_c,\qquad
\beta=\texttt{GLIA\_ASG\_PROT}.
\]

The active branch uses raw features (no L2 normalization). It has no log-determinant or class-prior term. If the runtime Ca vector is all zero, \(g_c=1\) and the deployed score reduces to raw-feature Mahalanobis.

### 2.2 Official branch

When LEBT is inactive or `lebt_scope == "train"`, the inherited official readout scores normalized features/means when `is_normalization` is true, using the exact `covs_inverted` state. There is no Ca gate in this branch. If the resolved configuration activates the optional early-task hybrid, the score helper must reproduce the exact per-class blend in `_evaluate_raw_gate`; it must not silently use a simplified score.

### 2.3 Covariance processing

`src/approach/bicyc.py` constructs `covs_inverted` from the existing covariance state using the source's `shrink_cov(cov, 3)` and, when configured, `norm_cov` path. The score-preservation implementation must reuse this exact processing and tensor convention. Do not add log-determinants, priors, alternate shrinkage, covariance normalization, or a new classifier.

## 3. Literature: what is supported and what is not

The literature points to the support mismatch, but it does not already solve H6's problem.

1. **BiCyc** [Xu26b]: bidirectional alignment and cycle consistency (Eqs. 6–8) are trained on paired features of current-task inputs. Old Gaussian samples are used later to transport/refit moments; the paper does not train \(A\) on old Gaussian support or preserve old/new deployed scores. Its CIFAR-100 component ablation supports the combined alignment/cycle system, not the proposed score loss.
2. **Decision-Preserving Regularization (DPR)** [Zhu26, preprint]: its centered-logit identity for a frozen bias-free linear old-class head is exact. More generally, for any class-score vector \(s\), equality of centered score changes preserves pairwise score differences. But DPR's practical feature penalty uses current-task inputs and a fixed linear head; its SVD feature-space implementation does not directly extend to H6's input-dependent quadratic Mahalanobis scores. Its separate Gaussian calibration step is not the same as training \(A_g\) on old support.
3. **Geometry-Anchored Transport** [Xu26, preprint]: its margin-stability theorem is conditional on bounded mean/covariance errors, positive covariance eigenvalue bounds, and sufficient pointwise margin. It does not guarantee that those conditions hold or guarantee terminal old-class accuracy. Its score is ungated Mahalanobis, unlike H6's actual branch.
4. **AdaGauss** [Ryp24] and **LDC** [Gom24]: learn maps from current-task paired features, then transport old Gaussian samples or prototypes. They establish useful empirical transport baselines, not a guarantee that current-task support predicts the map on every old-class region.
5. **EFC++** [Mag25]: EFM is a predictive feature metric evaluated on current-task inputs; prototype drift estimation uses current-task examples; classifier rebalancing later uses synthetic old prototypes. It does not preserve old/new relative scores.
6. **DPCR** [He25b]: its task-wise shift map is linear and learned on current-task paired embeddings; it calibrates stored second moments and reconstructs a ridge classifier. It does not train on synthetic old Gaussian support and does not preserve a nonlinear gated-Mahalanobis score.
7. **FeCAM** [Gos23]: useful evidence for class-conditional Mahalanobis readout with fixed features, shrinkage and covariance normalization. It does not adapt the backbone during incremental tasks or train on old Gaussian support.
8. **SW-EBP** [Che26m, preprint] and **One Adapter, One Pass** [Dop26, under review in the supplied version] are not direct evidence: their representations are fixed or their classifier-statistic correction is not an old-Gaussian-support decision-preservation objective. Do not import their machinery.

The gap is therefore specific: no inspected source establishes that preserving the relative scores of H6's actual deployed readout on old Gaussian support causes higher terminal old-class accuracy in this setting.

## 4. One proposed H6-internal modification (not yet authorized for implementation)

### 4.1 Construct a bidirectional reference and a transported student

At a task boundary \(t>0\), let \(\mathcal C_o\) be old classes, \(\mathcal C_t\) current classes, and \(\mathcal C=\mathcal C_o\cup\mathcal C_t\).

- **Old-space reference \(\mathcal G^-_t\):** retain each stored old Gaussian \((\mu_c^-,\Sigma_c^-)\), \(c\in\mathcal C_o\). For each current class \(j\in\mathcal C_t\), estimate its old-space proxy moments from current-task features passed through the already-trained reverse map \(D_g\):
  \[
  \{D_g(z_i^t):y_i=j,\ x_i\in D_t\}
  \longrightarrow(\mu_j^-,\Sigma_j^-).
  \]
  This uses current-task data only. It is a bidirectionally reconstructed reference, **not ground truth**; the reliability of \(D_g\)'s extrapolation must be measured.
- **Current-space student \(\mathcal G^+_t\):** use the current-task class statistics already computed by H6 for \(j\in\mathcal C_t\). For old classes, estimate transported moments from a differentiable fit support \(U_c^{fit}\sim\mathcal N(\mu_c^-,\Sigma_c^-)\) passed through the existing \(A_g\):
  \[
  \mu_c^+=\frac1K\sum_{u\in U_c^{fit}}A_g(u),\qquad
  \Sigma_c^+=\operatorname{Cov}\{A_g(u):u\in U_c^{fit}\}.
  \]
  Apply the exact existing covariance processing before building \(\Pi_c^+\).

The reference is **not** literally the historical previous-stage all-seen classifier, because the current classes did not yet exist at that boundary. It is the previous boundary's deployed scoring rule extended to current classes using the \(D_g\)-derived current-class proxies. This distinction must remain explicit. If the new-class Ca state or any other required per-class readout state cannot be obtained exactly, block the all-seen reference rather than inventing it.

Use the actual old-space deployed scoring rule from the previous boundary for the reference and the actual current-space deployed scoring rule for the student. This matters at LEBT onset, where the primary readout branch changes. If `class_ca_states` is in fact unpopulated, both branches must use the resulting identity gate; do not invent Ca values.

### 4.2 Normalize the centered score profile

For \(C=|\mathcal C|\), define

\[
H_C=I_C-\frac1C\mathbf1\mathbf1^\top,
\qquad
q(s)=\frac{H_Cs}
{\sqrt{\frac1C\|H_Cs\|_2^2+\epsilon}},
\]

with a fixed numerical \(\epsilon\). This removes a shared score offset and positive global score scale, both of which are irrelevant to class ranking. It retains the relative ordering and normalized pairwise margin profile across all seen classes.

For old support queries \(u_{ck}\sim\mathcal N(\mu_c^-,\Sigma_c^-)\), define the single proposed loss

\[
\boxed{
L_{\mathrm{DSP}}=
\frac1{|\mathcal C_o|K}
\sum_{c\in\mathcal C_o}\sum_{k=1}^{K}
\left\|
q\!\left(s_t^+(A_g(u_{ck});\mathcal G_t^+)\right)
-\operatorname{stopgrad}
q\!\left(s_t^-(u_{ck};\mathcal G_t^-)\right)
\right\|_2^2
}
\]

and the adapter objective

\[
L_A=L_{A,0}+L_{\mathrm{DSP}},
\]

where \(L_{A,0}\) is the exact existing H6 adapter objective (current-task paired-feature MSE plus its existing anti-collapse term). The coefficient is fixed at one for this initial dimensionless formulation; no sweep or per-task/protocol coefficient is permitted.

The teacher is detached. Gradients may flow through \(A_g(u)\) **and through the student transported moments/inverse-covariance path**. They must not update the backbone or \(D_g\). If the real readout's covariance processing cannot be differentiated safely, or if the score path has to be approximated, this candidate is not ready.

### 4.3 What the loss does and does not guarantee

If \(q(s^+)=q(s^-)\) at a support point, the two score vectors differ only by a positive scale and a shared offset; therefore all class rankings and normalized pairwise score ratios at that point agree.

Let the teacher's top-two normalized margin be \(\gamma(u)>0\). If
\[
\|q(s^+)-q(s^-)\|_\infty<\gamma(u)/2,
\]
then the student and teacher have the same top-1 class at that point.

An average squared loss does **not** establish this pointwise bound, does not guarantee that the teacher is correct, and says nothing about inputs outside the stored Gaussian support. The old-space teacher can itself be wrong because new-class statistics are inferred through \(D_g\). Therefore teacher correctness and held-out decision transfer are kill criteria, not assumed benefits.

## 5. R345 Stage 0 — Executor taskbook (authorized now)

**Scope:** offline artifact/readout/gradient feasibility only. Do not start any benchmark training or change any training-path source.

### 5.1 Pin and inventory

1. Confirm `executor/h6-autoresearch` is exactly `f0410afc5671876b210b51a1005a86d26a1bdc4b`, clean tree, and no new commits since the R344 report. If it moved, report the new identity and stop for Brain.
2. Verify the R344 Stage-2 artifact inventory. The GitHub report contains manifests, canonical matrices, per-task deltas, and telemetry, but no task-local model/adapter/Gaussian checkpoint is claimed. Search the server's exact R344 run directories for model, old-model, A/D adapter, router, `class_ca_states`, means/covs/covs_raw, and covariance-inverse snapshots. Record exact paths and hashes. Do not reconstruct missing state.
3. Inspect the R340 270 boundary bundles and their manifests. Determine whether each required old/current model, A/D map, router, old/new Gaussian state, class labels/counts, and current-task paired features are present. R340 bundles are historical H6/B0/C016/C017 evidence, not QMC-GC evidence; keep that provenance distinction.
4. Search the tracked runtime and launch scripts for every write to `class_ca_states`. At runtime, record its min/max/unique values at each available boundary and the resulting gate min/max. If all entries remain zero, report `CA_GATE_IDENTITY`; do not patch it. The existing R342.1 DummyAppr parity test is not evidence of production population.

### 5.2 Exact score parity

Implement an **offline-only** helper under `research/r345_stage0/`; do not edit `src/approach/`.

- Reproduce the official and active LEBT score branches from the exact source, including optional hybrid behavior only when the resolved config activates it.
- Reuse the actual covariance inverse construction/processing and the runtime Ca vector. Do not add logdet/prior terms.
- On frozen features and frozen state, compare helper scores against the canonical `Appr.eval` prediction path for both branches. Require maximum absolute score difference \(\le 10^{-6}\) and identical argmax on the same examples.
- Confirm the helper includes all seen classes in the same order as `means`, `covs_inverted`, and `task_offset`.

If exact parity fails, stop. No score-preservation experiment can proceed on an approximate readout.

### 5.3 Teacher reliability and support diagnostics

Proceed only if the exact artifacts needed to construct both \(\mathcal G_t^-\) and \(\mathcal G_t^+\) exist.

- Generate independent held-out synthetic query nodes from each old stored Gaussian. These are feature-space statistics samples, not old images or replay.
- Construct current-class old-space proxy moments only from current-task examples passed through the exact \(D_g\) path; construct current-space current-class moments from the exact H6 statistics. Do not omit new classes from the all-seen score vector.
- Use separate fit nodes for \(\Sigma_c^+\) and held-out query nodes for score evaluation. Report sample-count convergence of the moment/readout diagnostics; this is numerical calibration, not a hyperparameter search.
- Report, by protocol, seed, boundary, task age and old class:
  1. old-space teacher top-1 accuracy against the generating Gaussian class;
  2. current student top-1 accuracy on the same held-out old support;
  3. teacher/student top-1 agreement;
  4. old-to-new takeover rate;
  5. normalized centered score-profile error;
  6. pairwise-margin sign agreement;
  7. fraction of support points satisfying the pointwise \(\gamma/2\) sufficient condition.
- Resample/stratify by class for uncertainty; do not treat thousands of support points from one Gaussian as independent task seeds.
- If the old-space teacher is less accurate than the current student beyond class-bootstrap uncertainty, it is not a safe target: return `FAIL_TEACHER_UNRELIABLE`. Do not train to imitate a worse teacher.

### 5.4 Gradient feasibility — no optimizer step

If the exact adapter, D map, current-task paired features and Gaussian state are available:

- Compute \(L_{\mathrm{DSP}}\), \(L_{A,0}\), and their gradients on cloned/frozen snapshots. Do not call `optimizer.step()`.
- Verify \(\nabla L_{\mathrm{DSP}}\) is finite and nonzero on \(A_g\), and exactly absent from backbone and \(D_g\) parameters.
- Verify the student-statistics path is differentiable; report the separate gradient contribution through mapped queries and through \((\mu_c^+,\Sigma_c^+,\Pi_c^+)\).
- Compute the directional derivative of the **held-out** score-profile error along \(-\nabla_A L_{\mathrm{DSP}}\). It must predict a reduction in held-out error in at least two of three seeds in each protocol where complete snapshots exist.
- Report \(\|\nabla_A L_{\mathrm{DSP}}\|/\|\nabla_A L_{A,0}\|\) and cosine similarity. Do not tune the coefficient. If the score gradient is numerically negligible, overwhelms the base adapter gradient by orders of magnitude, or systematically conflicts with held-out error/current-pair fit, kill the proposal.

No adapter fitting, no fine-tuning, no optimizer step, and no benchmark training are authorized in Stage 0.

### 5.5 Evidence sufficiency and stop codes

Return exactly one Stage-0 verdict:

- `PASS_OFFLINE_FEASIBILITY`: exact score parity; complete reference/student construction; teacher is not worse than student on held-out old support; score discrepancy is above the numerical floor; gradients are finite, A-only, and predict held-out discrepancy reduction.
- `FAIL_SCORE_PARITY`: the offline helper cannot reproduce the actual deployed readout.
- `FAIL_TEACHER_UNRELIABLE`: the D-derived old-space reference predicts old support worse than the current student.
- `FAIL_GRADIENT_PATH`: no usable A-only gradient, broken student-statistics gradient, or harmful held-out directional derivative.
- `BLOCKED_MISSING_ARTIFACTS`: required exact snapshots/current-task features are absent. Do not substitute another run or reconstruct hidden states.
- `INCONCLUSIVE`: diagnostics are mixed or the available support cannot distinguish the hypothesis.

Commit only the offline script, tests, manifests and report under `research/r345_stage0/`; no source training-path modifications. Preserve all raw inputs and hashes. Return to Brain after Stage 0.

## 6. Conditional next step — not authorized yet

Only if Stage 0 returns `PASS_OFFLINE_FEASIBILITY` will Brain author a separate implementation PR for the single \(L_{\mathrm{DSP}}\) addition. The planned comparison would keep QMC-GC's transport rule and every other H6 setting fixed, so the only candidate/control difference is the new adapter loss. Existing exact R343 10ep B0/QMC-GC controls and R344 30ep B0/QMC-GC controls should be reused where identities match; do not rerun them.

The later ladder would be 10ep \(\rightarrow\) 30ep, with P0/P3 independently required to beat protocol-matched official B0 on all three canonical metrics and meet the frozen 80% final-task coverage gate. No 200ep follows automatically; Brain must separately authorize it after reviewing the 30ep evidence.

## 7. Explicit prohibitions

- No old-image replay, stored old examples, external anchors, new controller, new glial module, task-ID/position rule, fixed epoch schedule, or protocol-specific parameter.
- No QMC-GC sample-count/design tuning, PGQ revival, or MC training-control arm under this stage.
- No replacing the deployed H6 score with textbook Gaussian Bayes logits, softmax logits, linear-head DPR, or ungated score if the runtime gate is populated.
- No treating the D-derived teacher as ground truth without the held-out teacher-reliability test.
- No source training-path changes, adapter fitting, optimizer step, 10ep/30ep/200ep run, or automatic promotion.

---

## 8. Brain's current bet and falsification condition

**Bet:** the remaining promising direction is to make the existing \(A_g\) fit decision-sufficient on the old Gaussian support it already transports. The specific gap is that H6 fits \(A_g\) on current-task paired features, then uses it to move old Gaussian support; current-task MSE/cycle alignment does not directly constrain the deployed all-seen score profile on that old support.

**Falsification:** if the D-derived old-space teacher is not at least as reliable as the current student on held-out old Gaussian support, if exact score parity is impossible, or if the A-only score gradient does not reduce held-out profile error without a severe conflict with the current-pair objective, close this direction before any benchmark training.

**Evidence status:** R344 canonical metrics and per-task coverage are verified report data; score algebra is a direct derivation; the causal link from \(L_{\mathrm{DSP}}\) to terminal accuracy is unproven and must be tested.

# R347 — R346 capsule semantic audit and DSP offline feasibility

**Status:** Brain research ruling + Executor offline-only taskbook.
**Parent:** `executor/h6-autoresearch` at `23c98f20d15928c293f4292b3d56fff9d7fbb028` (R346 Stage 0A/0B PASS).
**No training authorization:** no DSP loss, no optimizer step, no 10ep/30ep/200ep, no B0, no Ca-gate repair, no QMC-GC change.

---

## 0. Brain ruling

R346's capture pipeline passes its **behavioral-invariance** contract: Stage 0A reports 83/83 tests; Stage 0B reports all 9 P0 and 19 P3 capsules complete, all current-task classes present, A-wrapper fingerprint match, finite score reconstruction and exact `acc_tag` SHA256 equality with capture-off R343 seed-0 runs. This establishes that opt-in capture did not alter the two smoke runs' training trajectory.

However, PASS_CAPSULE_PIPELINE does **not** establish semantic completeness of the stored state. Source review found a concrete field-overwrite defect in `src/approach/r346_capsule.py::finish_capture`:

- `_adapt_routed` and `_adapt_unrouted_quadrature` clone the true pre-adaptation Gaussian into `cap['tensors']['old_means']` and `old_covs`.
- `bicyc_lebt_apg.Appr.post_train_process` calls `finish_capture` after `train_loop` has completed adaptation, current-class prototype creation, and `covs_inverted` rebuild.
- `finish_capture` then executes `tensors['old_means'] = appr.means...` and `tensors['old_covs'] = appr.covs...`, overwriting the pre-adaptation tensors with the **post-task all-seen** statistics.
- The manifest's `complete` field checks only finite tensors and `pair_count > 0`; it does not validate semantic roles or expected old/post class dimensions.

Therefore the current capsules' `old_means.pt` / `old_covs.pt` must be treated as **post-task all-seen means/covariances**, not the old Gaussian that was transported. This does not invalidate the capture-invariance result, but it blocks a direct read of the intended old-space reference from the same capsule.

### A salvage route exists for all but the first boundary

The official `BiCyc.Appr.train_loop` order is:

1. append current task offsets;
2. train the backbone;
3. adapt existing class distributions;
4. append current-task class distributions;
5. rebuild `covs_inverted`.

The capsule writer runs after this sequence. In the following task, the stored `means/covs` are not rewritten until that task's own adaptation; `pre_train_process` builds LEBT state from them but does not intentionally transport or replace them. Thus, after source-verifying that no hidden pre-adaptation write exists, **capsule task `t-1`'s post-task Gaussian can serve as task `t`'s pre-adaptation old Gaussian** for `t >= 2`.

The first captured boundary (`task01`) has no `task00` capsule in the R346 inventory. Its true pre-adaptation Gaussian cannot be recovered from its overwritten post-state by inversion of A; do not reverse A or fabricate it. Search exact run artifacts once. If no exact source state exists, mark task01 `PRESTATE_UNAVAILABLE` and exclude it from DSP gradient/teacher claims.

## 1. Confirmed R346 evidence

Verified from Executor branch `executor/h6-autoresearch` at `23c98f20` and tracked files:

- R346 Stage 0A/0B result is recorded in `research/ITERATION_LOG.md` and `research/r346_capsules/outputs/stage0b_verification.json`.
- P0: 9 capsules (`task01`–`task09`), 4,352 paired features each, 10/10 current-task classes represented at every boundary, 48,172,614 bytes total.
- P3: 19 capsules (`task01`–`task19`), 2,048 paired features each, 5/5 current-task classes represented at every boundary, about 76.1 MB total.
- For both protocols, capture-on canonical `A_last/A_inc/F_last` and raw `acc_tag` hash equal the capture-off same-seed reference exactly.
- QMC-GC `Z_sha256` and wrapped-A fingerprints were verified; persistent cloud count is zero.
- `class_ca_states` remains the zero-initialized production state, so the active LEBT gate is identity. Do not infer or add Ca modulation.

R346's verification JSON contains aggregate completeness/invariance evidence, not the actual tensor payloads. The `.pt` capsules live in the run-sidecar directory selected by `GLIA_H6_CAPSULE_DIR`; those payloads are not included in the verification JSON. Numerical DSP results must be computed from the exact sidecars, not inferred from byte counts or argmax smoke probes.

## 2. R345 DSP teacher correction remains valid

Use the paired features that H6 already computes inside the adapter loop:

\[z_i^- = f_{t-1}(x_i),\qquad z_i^+ = f_t(x_i).\]

Current-task examples' old-coordinate proxy statistics come directly from the captured `(z_old_pairs, pair_labels)`, class by class. Do not use `D_g(z_new)` to create the teacher; it adds an unnecessary learned inverse approximation.

For a valid boundary `t >= 2`, define:

**Old-space reference**

\[\mathcal G_t^- = \{(\mu_c^-,\Sigma_c^-):c<o_t\}\ \cup\ \{(\operatorname{mean}Z_{t,j}^-,\operatorname{Cov}Z_{t,j}^-):j\in\mathcal C_t\},\]

where `(mu_c^-, Sigma_c^-)` comes from capsule `task(t-1)`'s post-task all-seen statistics, restricted to old classes, and `Z_{t,j}^-` comes from current capsule `task(t)`'s paired frozen-old-model features. Use sample covariance with the exact source convention and report per-class pair counts.

**New-space student**

\[\mathcal G_t^+ = \{(\mu_c^+,\Sigma_c^+):c\in\mathcal C_o\cup\mathcal C_t\},\]

from current capsule `task(t)`'s post-task all-seen means/covariances. Verify that class order equals `task_offset` and `covs_inverted` order.

Use the actual previous-boundary readout for the teacher and the current deployed readout for the student. The previous branch is obtained from the preceding capsule's `lebt_active/scope`; for the first task boundary, the pre-LEBT teacher is official normalized Mahalanobis. Current LEBT production Ca gate is identity. Use exact source covariance processing (`shrink_cov(cov, 3)`, configured `norm_cov`, and the actual `covs_inverted` convention); no logdet, priors, softmax conversion or textbook Gaussian Bayes substitution.

Important: the teacher's current-class Gaussian is a proxy formed from finite `z_old` pairs, not ground truth. Report split-half mean/covariance stability of those pairs. Teacher reliability on held-out old Gaussian support is the kill test.

## 3. Correct the score-profile loss normalization before evaluating its gradient

R345 defined:

\[q(s)=\frac{H_Cs}{\sqrt{C^{-1}\|H_Cs\|_2^2+\epsilon}},\qquad H_C=I_C-C^{-1}\mathbf1\mathbf1^\top.\]

By construction, `q(s)` has approximately unit RMS per class and therefore squared Euclidean norm of order `C`. The R345 loss averaged over old classes and query points but **did not divide by C**. Its numerical value and gradient scale would therefore grow with the number of seen classes, creating a systematic task/protocol-dependent dose as the chain length progresses.

Use per-coordinate profile MSE:

\[\boxed{L_{DSP}^{profile}=\frac{1}{|\mathcal C_o|KC}\sum_{c\in\mathcal C_o}\sum_{k=1}^{K}\|q(s_t^+(A_g(u_{ck})))-\operatorname{stopgrad}q(s_t^-(u_{ck}))\|_2^2.}\]

Report the unnormalized R345 value too for transparent comparison, but use the `1/C` form for every gradient feasibility calculation. Fix epsilon once, record the centered score RMS, and mark near-constant score vectors as degenerate rather than allowing epsilon to hide them.

Equality of centered normalized score profiles preserves pairwise rankings and relative margins at a support point. If the teacher top-two margin is `gamma(u)` and `||q(s+) - q(s-)||_infinity < gamma(u)/2`, the top-1 decision is preserved at that point. An average squared profile loss does not guarantee this pointwise bound or teacher correctness.

## 4. R347 Executor taskbook — offline only

### Stage 0A: forensic capsule inventory and semantic repair

1. Pin `executor/h6-autoresearch` at `23c98f20d15928c293f4292b3d56fff9d7fbb028`. If the branch moved, stop and report the new identity.
2. Enumerate every R346 sidecar directory for P0/P3 and verify every manifest hash against the exact `.pt` bytes. Preserve raw files; never overwrite original capsules.
3. Confirm the overwrite from each actual manifest: compare `old_means.pt/old_covs.pt` shapes against `task_offset` and the number of seen classes. The expected pre-state class count is `task_offset[t]`; the post-task count is `task_offset[t+1]`.
4. For each task `t >= 2`, reconstruct `pre_means/pre_covs` from capsule `task(t-1)`'s post-task all-seen Gaussian. Source-audit `pre_train_process` and all calls between task boundaries to prove `means/covs` are not modified before the current task's adaptation. If any intervening writer exists, do not claim exact reconstruction.
5. Search exact R346 run directories for task00 state (the initial class means/covs and covariance inverse) or another contemporaneous exact source. If absent, report task01 as `PRESTATE_UNAVAILABLE`; do not invert A or use R330/R340.
6. Add a v2 schema to `src/approach/r346_capsule.py` for future use, without changing training decisions: preserve `pre_adapt_means`, `pre_adapt_covs`, `pre_covs_inverted`, and `pre_class_ca_states`; separately write `post_task_means`, `post_task_covs`, `post_covs_inverted`, and `post_class_ca_states`. Never reuse a key for two semantic states.
7. Store actual run seed from `GLIA_H6_RUN_SEED` (or the canonical resolved config), not `PYTHONHASHSEED`; store protocol and source commit explicitly; preserve source-manifest/config hashes. Keep Python hash seed as a separate optional field.
8. `manifest.complete` must require semantic fields, expected old/post shapes, class ordering, paired labels coverage, finite tensors and per-file hashes—not only finite tensors plus nonzero pair_count.
9. Add tests that prove pre-state tensors are not overwritten by final state, old/post shapes are distinct where expected, seed comes from run config, and semantic-incomplete capsules cannot be marked complete. Keep capture off/on behavior unchanged.

No training is authorized for Stage 0A. This schema fix is diagnostic-only; the current R346 binary capsules remain immutable.

### Stage 0B: offline teacher reliability and decision-profile audit

Run on existing R346 sidecars only. No GPU training, no optimizer step and no model update.

1. Build valid boundary rows using Stage 0A's exact pre-state chain. Use tasks `t >= 2` unless a contemporaneous exact task00 pre-state is found. Record every unavailable boundary explicitly.
2. Build the old-space teacher from the previous capsule's all-seen post Gaussian (old classes) plus current capsule's `z_old_pairs`/labels (new classes). Build the new-space student from the current capsule's post-task all-seen means/covs/inverse.
3. Reconstruct the exact wrapped A map from `adapter_state` plus `P_A`. Validate the saved fingerprint and live-probe parity (max absolute error `<=1e-6`).
4. Verify QMC-GC design reconstruction against `Z_sha256`, seed, N, S and per-class map hashes. Recreate exact quadrature nodes only through the tracked `QuadratureState` implementation. If hashes do not match, block that boundary.
5. Use separate deterministic held-out support nodes from the same old Gaussians; do not reuse nodes used to estimate transported student moments. Use fixed seeds derived only from run seed and feature dimension (not task ID or protocol). Evaluate sample-count convergence (for example 128/256/512 points per old class) and process queries in chunks.
6. For every valid boundary/protocol, report by old class and task: teacher top-1 accuracy against the generating Gaussian class; student top-1 accuracy; teacher/student agreement; old-to-new takeover; centered score-profile MSE (both `1/C` and raw); maximum coordinate error; pairwise-margin sign agreement; centered score RMS; and fraction satisfying the pointwise `gamma/2` condition.
7. Assess uncertainty by class bootstrap, not by treating thousands of points from one Gaussian as independent task seeds. The R346 smoke has only seed 0 per protocol; it is an offline feasibility screen, not three-seed evidence.
8. Kill DSP before gradient analysis if the old-space teacher is reliably worse than the current student on old support, if the score profile is already at numerical floor, or if score vectors are degenerate.

### Stage 0C: A-only gradient feasibility, no optimizer

Only for boundaries passing 0B:

1. Freeze all teacher tensors, current-class moments and router matrices. Rebuild a differentiable student transport from the saved A adapter and fixed `P_A`.
2. Use a deterministic fit-node set to estimate old-class transported student means/covariances through A. Reproduce the exact QMC-GC post moments first; require parity with saved post state (document tolerances and numerical fallbacks). Use a disjoint held-out query-node set for the loss and a third held-out set for directional evaluation.
3. Recompute student precision matrices inside the autograd graph with the exact covariance processing. Gradients must pass through A-mapped queries **and** through transported means/covariances/inverse covariance. Teacher is stop-gradient.
4. Compute `L_DSP_profile` with the `1/C` normalization. Compute the exact current adapter base objective `L_A0` from paired `z_old/z_new` and the resolved active terms. Do not assume alpha or other optional terms are off without checking resolved config.
5. Compute gradients only with respect to the saved A-adapter parameters. Report finiteness, nonzero norm, `||g_DSP||/||g_A0||`, cosine similarity, and separate query-path/statistics-path contributions. Prove no gradient is created for backbone or D parameters; they must not be instantiated as trainable in this analysis.
6. Compute the held-out directional derivative `d L_held / d epsilon |_{epsilon=0, theta-epsilon*g_DSP}`. Report it per boundary and protocol. A negative value means the DSP gradient points toward lower held-out profile error. Do not call optimizer.step or mutate saved parameters.
7. Also report whether the same direction worsens generating-class top-1, old-to-new takeover or existing pair-fit error. A gradient that lowers profile MSE by imitating a wrong teacher is a failure, not a pass.

### Stage 0 stop codes

- `PASS_DSP_OFFLINE_FEASIBILITY`: exact state/readout/A parity; teacher not worse than student on held-out old support; profile discrepancy above numerical floor; full A-only gradient finite/nonzero; held-out directional derivative improves without materially degrading generating-class correctness or pair fit.
- `FAIL_CAPSULE_SEMANTICS`: no exact pre-state chain can be established for enough boundaries or semantic fields are inconsistent.
- `FAIL_TEACHER_UNRELIABLE`: old-space teacher is reliably worse than student.
- `FAIL_SCORE_ALREADY_CLOSED`: deployed score profiles are already at numerical floor; added objective has no meaningful target.
- `FAIL_GRADIENT_PATH`: A-only gradient is zero/nonfinite, dominated by an invalid path, or does not improve held-out error.
- `INCONCLUSIVE`: diagnostics are mixed or too few valid boundaries remain.

Executor must return the raw per-boundary CSVs, machine-readable JSON, hashes and concise report to Brain. Do not run any 10ep/30ep/200ep benchmark or update performance registries.

## 5. Brain's current bet and falsification

**Bet:** H6's support mismatch remains a plausible bottleneck: A is optimized on current-task paired features and then extrapolated to old Gaussian support. R346 provides the paired features and exact A map needed to test this without old-image replay. The most useful immediate result is whether the current deployed all-seen score profiles actually drift on held-out old Gaussian support, and whether that drift has a usable A-only gradient.

**Falsification:** close the DSP route before implementation if the teacher is unreliable, profile error is negligible, or the A-only gradient does not reduce held-out error while preserving generating-class correctness. Do not tune the loss coefficient to rescue any of these failures.

**Evidence boundary:** R346's invariance/completeness summary is verified from GitHub. The field overwrite is directly verified in source. The tensor-level teacher/profile/gradient numbers have **not** been computed by Brain yet because the binary `.pt` sidecars are server-local and are not present in the accessible GitHub verification JSON. Executor's next role is limited to running this pre-specified offline extraction/analysis and synchronizing the compact results; Brain retains the mathematical interpretation and next research decision.

---

## 6. Explicit prohibitions

- No DSP implementation or training loss in this round.
- No optimizer step, adapter fitting, backbone training, B0, 10ep, 30ep or 200ep.
- No R330/R340 substitution, old images, replay, inferred Ca values or inverse-A reconstruction of the missing task01 pre-state.
- No protocol-specific parameters, no change to QMC-GC design or sample count, no candidate promotion.
- Do not report `PASS_CAPSULE_PIPELINE` as `PASS_DSP_OFFLINE_FEASIBILITY`.


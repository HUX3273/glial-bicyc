# FSCCL Transport-Support Identifiability Audit — Executor Taskbook

Status: proposed offline analysis only. This taskbook authorizes **no continual-learning training, no H6 modification, and no controller implementation**. It is subordinate to `research/FSCCL_RESEARCH_MEMORY_2026-12-09.md`.

## 1. Research question

In BiCyC/H6, the task-`j` adapter is fitted on current-task paired features
`z_old=f_{theta_{j,0}}(x_j)` and `z_new=f_{theta_{j,k}}(x_j)`, but its output is used to transport historical class Gaussians
`G_c=N(mu_c,Sigma_c)` into the current feature space.

Can the **support mismatch** between the old-class Gaussian memory and the current-task adapter-input distribution explain/predict the true old-task functional damage measured by Stage A-2?

This is a diagnostic of the existing H6/BiCyC information path. It is not a new loss, not a new transport module, and not a proposed controller. Prior ECAF-R Gaussian-support loss and ECAF-R2 W2 objectives are NO-GO and must not be reimplemented.

## 2. Immutable constraints

- H6 and official BiCyC source files remain unchanged.
- No H6 training, no optimizer steps on the backbone, no new seeds, no budget extension.
- No old images may be introduced into training or replay. The only current-task inputs for the support statistic are the current task's existing train split.
- Existing Stage A-2 old-task validation readouts may be used strictly as offline outcome labels; they must not be fed into a model/controller.
- No PDFEM threshold adjustment, no PDFEM Gate-1, no PDFEM code modification, no adapter/controller implementation.
- Do not merge PR #21. PR #22 is documentation only and remains draft pending review.

## 3. Artifact inventory and identity gate

Use the Stage A-2 artifact root documented in `STAGE_A2_2026-12-05.md`:

`/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/adaptive50/runs_autoresearch/stageA2_ckpt200/s{0,1,2}`

Expected checkpoint epochs are `0,1,2,5,10,20,50,100,200`. Before analysis:

1. Verify each checkpoint SHA-256 and byte count against the existing Stage A-2 manifest.
2. Verify seed, task, epoch, source commit, config, transform, and model identity.
3. Confirm that task-start checkpoints contain the pre-existing old-class `means/covs/task_offset/classes_in_tasks` and model state.
4. Inventory whether the actual task-end `adapter_module` state was persisted anywhere. Stage A-2 checkpoint documentation lists model state and distribution state but does not list adapter weights. If no exact adapter state exists, **do not silently retrain/reconstruct it and call it the actual H6 adapter**. Report that the adapter-output part is unavailable; continue only with the support-geometry diagnostic below.
5. Confirm current-task train split identity and transform. Do not substitute validation/test data for this support statistic.

Any identity mismatch stops the affected seed/task and must be reported, not repaired in-place.

## 4. Primary support statistic (no model fitting)

For each seed (s), new task (j>0):

- Load the task-start checkpoint. Its model is (f_{old}), and its old class Gaussian memories are (G_c=N(\mu_c,\Sigma_c)), (c<j).
- Forward only current-task train inputs (x\sim D_j^{train}) through (f_{old}), obtaining the paired adapter-input cloud (Z_j^{old}).
- Estimate its mean (m_j) and covariance (C_j), using class-balanced aggregation over current-task classes.
- Define a fixed regularized covariance (C_j^*=C_j+\lambda_j I), with (\lambda_j=10^{-3}\,\mathrm{tr}(C_j)/64). This constant is preregistered; do not tune it.
- For every old class (c), compute the expected squared Mahalanobis distance of its stored Gaussian from the current adapter-input cloud:

[
d_{c,j}=\frac{1}{64}\left[
(\mu_c-m_j)^T(C_j^*)^{-1}(\mu_c-m_j)
+\mathrm{tr}((C_j^*)^{-1}\Sigma_c)
\right].
]

Report each old class, each old task, and the new-task aggregate. Preserve the tail (median, 90th percentile, maximum); do not report only one global average.

This is a **support-separation proxy**, not proof of actual adapter error. It must be named accordingly.

## 5. Optional paired-map diagnostic (only if exact artifacts permit)

If exact task-start and task-end models and current-task train inputs are available, compute paired features ((z_{old},z_{new})) on a fixed train/held-out split of the current task. A fixed ridge-linear map may be fitted solely as a diagnostic baseline to report held-out current-support residual and leverage on old Gaussian samples.

- It is not the production H6 MLP adapter.
- It is not allowed to update H6 or any training checkpoint.
- It must be clearly labelled a linear diagnostic surrogate.
- If a mapping diagnostic would require training/reconstructing an adapter without an exact saved state and exact original RNG/data-order contract, omit it.

## 6. Outcome alignment

Use the Stage A-2 offline signed-margin readouts already produced from the same checkpoint series.

Primary outcome:
- (D_{i,j,k}): old-task (i)'s signed functional-margin change during new task (j), at checkpoint interval/epoch (k), using the exact Stage A-2 definition.

Primary analysis:
- 200ep is primary.
- 30ep is a separate budget-specific diagnostic only; never pool it with 200ep.
- Align class-level (d_{c,j}) to old-task-level damage by aggregating classes belonging to old task (i), using the task mapping in checkpoint metadata.
- Statistical unit is seed × new-task × old-task (with clustering by new task and seed); do not treat all cells as independent.
- Test whether support distance predicts damage beyond (a) new-task index, (b) old-task age/index, (c) baseline old margin, and (d) update norm.
- Use leave-one-new-task-out and leave-one-seed-out evaluation. Report per-seed/per-task coefficients and uncertainty; no post-hoc feature selection or threshold tuning.

## 7. Cross-seed PDFEM state diagnosis (secondary only)

To interpret the low raw cosine in FSCCL-73, optionally compute linear CKA on the same current-task input images across the three seeds at matched task/epoch checkpoints. This is only a representation-geometry diagnostic.

- Do not replace PDFEM's failed Gate-0 metric.
- Do not lower the 0.5 threshold or rerun PDFEM.
- Do not use CKA as an online memory key without a separate future hypothesis and validation.
- Clearly distinguish "coordinate-wise vector cosine" from "matched-input representation geometry".

## 8. Decision gate

This is an explanatory audit, not a performance Gate. H-TSI remains unsupported unless all of the following hold:

1. Support-distance association with true old-margin damage has consistent direction across all three seeds.
2. It adds held-out predictive information beyond the task-index-only and baseline-margin/update-norm controls.
3. The result is not driven by one new task, one old task, or a small number of classes.
4. The 200ep conclusion is robust; 30ep differences are separately explained.
5. The conclusion survives clustered uncertainty / leave-one-task-out analysis.

If any criterion fails, record H-TSI as unsupported/NO-GO. Do not add more statistics, fit a more complex predictor, or build a controller to rescue it.

Even if this audit passes, it only authorizes a new Brain-level design review. It does not authorize controller code or continual-learning training.

## 9. Deliverables

- `identity_manifest.json`: checkpoint/config/data/source hashes, exact paths, seed/task/epoch.
- `support_geometry.csv`: per-class and per-old-task support distances.
- `damage_alignment.csv`: matched Stage A-2 outcomes with explicit unit/cluster columns.
- `summary.md`: primary and secondary results, per-seed/task tables, confidence intervals, all limitations.
- Analysis script(s), command line, environment identity, stdout/stderr, exit code, SHA256SUMS.
- Explicit statement whether actual H6 adapter weights were found. Never label a surrogate as actual adapter.

Suggested output root:
`/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl_transport_support_identifiability_20261209`

## 10. STOP

Stop without running anything if:
- checkpoint/data identity cannot be verified;
- task-start Gaussian memories are absent or inconsistent;
- Stage A-2 outcome definitions cannot be reproduced;
- analysis would require old-sample replay or any H6 training;
- actual adapter state is absent and a requested result would require pretending a surrogate is the production adapter.

No GPU training is part of this task. Forward-only feature extraction may use the available device if necessary; record that it is inference/analysis only.

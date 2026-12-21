# R373 — Conflict-Signal Validity Audit (No-Training Taskbook)

**Purpose:** decide whether R371/R372 plastic–KD feature-gradient conflict carries task-specific information about official continual-learning damage, or is largely a chance sign statistic. This is an analysis-only handoff. No GPU training, no candidate code changes, and no threshold tuning are authorized.

**Parent identity:** R372 source HEAD 2b82329ed8b23bce40eca71f30a82d5a5b7e99e3.  
**R372 results:** Executor branch commit ba25b7cd245b7674a4f27003812e69695d8a85bf.  
**Outcome:** P0 passed 4/4 (8/10); P3 failed F_last (+0.41 pp) and terminal coverage (13/20). R372 is not accepted. Do not run 30ep/200ep for R372.

## 1. Brain's current hypothesis

R372 aggregate diagnostics:

| Quantity | P0 | P3 |
|---|---:|---:|
| Records | 100 | 300 |
| Mean conflict fraction | 0.516596 | 0.515363 |
| Mean conflict cosine | -0.033182 | -0.030734 |
| Mean gate dose | 0.061962 | 0.094618 |
| Mean block count | 6.00 | 3.933 |
| Plastic norm before → after | 0.032014 → 0.031812 | 0.036144 → 0.035941 |
| KD norm before → after | unchanged | unchanged |

Per-mode conflict fractions also cluster around 0.50–0.53. P0 and P3 therefore have essentially the same sign-conflict incidence, while P3 has a larger average gate dose and still has worse F_last and coverage.

A plausible null explanation is that plastic and KD coordinate signs are approximately independent and symmetric. Under that stylized null, P(p_j q_j < 0)=0.5. For independent standard-normal coordinates and equal weights, E[(-p_j q_j)_+]=1/pi, while the global norm-product denominator is approximately K. The expected mean per-mode dose is therefore of order 1/(pi K): about 0.053 at K=6 and 0.081 at K=4. These are close to observed 0.062 and 0.095. This is **not a fitted null model or a significance test**; it is a warning that R372 may be gating near-random sign fluctuations rather than a protocol-specific harmful direction.

The decisive question is whether task/time-resolved gate exposure predicts the **official per-task forgetting component**.

## 2. Stage A — repair evidence identity (no training)

Use existing R372 artifacts only.

1. Preserve the failed GPU0 attempt as a separate runtime-failure record. It is not a performance sample.
2. Use the successful P0 GPU3 manifest **manifest_stage1_R372_SBGCP10_P0_s0.json** (rc=0) and successful P3 GPU3 manifest **manifest_stage1_R372_SBGCP10_P3_s0.json** (rc=0), both under research/r372_forensics/outputs/.
3. The combined manifest_stage1.json still records the initial P0 GPU0 attempt (rc=1), while stage1_results.json points to the same run directory after the GPU3 rerun. Rebuild the canonical performance manifest from only the two successful manifests, keep the GPU0 failure separate, and regenerate the Stage-1 summary.
4. Confirm metric values are unchanged by this metadata repair. Record exact paths and SHA256 for both successful acc_tag matrices, manifests, analysis script, and source commit. Do not infer success from a failed launch's return code or infer a metric matrix from a failed launch.
5. Record the canonical metric version, class counts (P0: 10 classes/task; P3: 5 classes/task), and exact B0 baseline identity.

**Deliverable A:** reproducible evidence manifest under research/r372_forensics/outputs, with the failed GPU0 launch explicitly excluded from performance evidence.

## 3. Stage B — task-resolved SBGCP telemetry (no training)

Locate raw APG/SBGCP batch diagnostic JSONL files under the two successful run directories. Confirm exact paths, line counts, event types and SHA256. Preserve originals; do not overwrite or trim them.

Create and commit a deterministic script, e.g. research/r372_forensics/runs/analyze_sbgcp_taskwise.py, that:

1. Parses real per-batch records and groups by protocol, training task, epoch, and (where appropriate) spectral mode/block.
2. Confirms task-index semantics and whether active C003 modes are ordered by descending spectral energy. If ordering cannot be established, report raw active-mode indices and do not call them top/middle/low modes.
3. Computes per task/protocol: record count; active basis rank; spectral block count and block-size distribution; conflict fraction; conflict cosine mean/median/quantiles; gate-dose mean/median/quantiles; per-mode/rank valid fraction; conflict fraction conditioned on validity; mean attenuation; total plastic gradient norm before/after and relative norm change; KD norm identity; zero-norm incidence.
4. Since active rank can vary by task, do not average unequal-length vectors as if index j always refers to the same eigen-direction. Use verified eigenvalue-rank positions or rank-normalized bins; retain raw per-task rank and mode arrays.
5. Distinguish attenuation from energy suppression. Current mode attenuation/conflict vectors do not contain per-mode plastic-gradient energy. Do **not** claim they measure the percentage of gradient energy removed. If raw records contain only these vectors and total norms, state that per-mode energy suppression is not recoverable from R372.
6. State whether statistics vary by training task/time or remain close to protocol-wide averages. No task-conditioned conclusion may be based solely on protocol-level JSON.

**Deliverable B:** script, taskwise tables (CSV/JSON), short interpretation, and raw-diagnostic hashes.

## 4. Stage C — decompose official forgetting by evaluation task

Read exact full acc_tag matrices from successful P0/P3 GPU3 runs and registered protocol-matched B0 matrices. Use src/official_metrics.py; do not substitute any legacy forget field.

For each protocol and evaluation task i, compute candidate and B0:

\[
F_i=\max\left(0,\max_{s\ge i} A_{s,i}-A_{K-1,i}\right),
\qquad
\Delta F_i=F_i^{candidate}-F_i^{B0}.
\]

Also report:
- stage attaining each task's best post-introduction accuracy;
- candidate-vs-B0 peak-accuracy delta;
- candidate-vs-B0 terminal-accuracy delta;
- candidate-vs-B0 per-task forgetting delta and weighted contribution n_i Delta F_i / sum(n);
- which evaluation tasks account for most of P3's aggregate +0.41 pp F_last gap;
- whether each worse F_i comes from reduced peak acquisition, a larger subsequent drop, or both.

Do not equate terminal-negative tasks with tasks that dominate F_last. F_last depends on each task's best post-introduction matrix entry, not only final accuracy.

**Deliverable C:** task-level F_last decomposition for P0/P3, candidate and B0.

## 5. Stage D — test alignment between conflict exposure and later damage

Join Stage B with Stage C using training-task chronology.

- For each old evaluation task i, summarize its later exposure to SBGCP while training tasks t>i (overall and per verified spectral-rank bin).
- Compare exposure with Delta F_i and terminal accuracy delta. Spearman/Pearson are exploratory only; show table/scatter and sample size. P3 has 20 evaluation tasks, so do not present small-sample correlations as inferential evidence.
- Compare P0/P3. Ask whether high conflict/gate exposure is followed by more forgetting, less forgetting, or no consistent relationship.
- Report whether the most harmed P3 evaluation tasks are exposed to higher, lower, or ordinary gate dose.
- Explicitly distinguish observational association, temporal precedence, and causal evidence.

If raw SBGCP logs do not preserve enough task/mode information, report missing fields. Do not infer them from protocol averages and do not request a rerun in this task.

**Deliverable D:** joined task-level table and an honest conclusion about whether R372's signal has predictive validity for official forgetting.

## 6. Stage E — R371 long-budget evidence

The R372 Executor report says independent R371 200ep × 3 seeds occupied GPU1/GPU2 and were not disturbed. Check repository/server records without interrupting, restarting, or modifying those jobs.

- If exact R371 200ep × seeds [0,1,2] results are complete, collect manifests, raw matrices, per-seed official metrics, and existing diagnostics.
- If still running, report status and leave untouched.
- Do not start substitute R371 or R372 runs.

R371 is a more aggressive scalar-gate comparison, but it remains unaccepted unless registered protocol gates are met. Do not assume a 10ep near-pass predicts a 200ep pass.

## 7. Brain decision rule after this audit

Return findings to Brain without training.

- **Retire the cosine-gate family** if conflict incidence/dose is near the symmetric-sign null, does not discriminate P0/P3 or task-specific future forgetting, and does not align with Delta F_i. Do not create R373 by changing a scalar multiplier or block threshold.
- **Reconsider the signal, not the dose** if taskwise analysis shows consistent temporal association with official forgetting but the current gate is misdirected or non-discriminative. A new method must use a signal tied to functional/metric damage, not merely negative plastic–KD cosine.
- **Keep R371 only as a research control** if 200ep evidence is incomplete or fails official gates; a 10ep P3 gap of +0.06 is not acceptance.
- No 30ep/200ep training is authorized by this document. No source changes to the R372 candidate are authorized.

The next Brain design should be chosen only after Deliverables A–E return. The objective is a protocol-general, task-specific signal of actual old-function damage inside H6, not continued refinement of an unvalidated feature-gradient sign heuristic.

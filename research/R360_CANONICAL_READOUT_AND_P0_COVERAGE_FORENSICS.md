# R360 — Canonical Readout Reconciliation & P0 H6-Base Coverage Forensics

**Status:** Brain-authored offline taskbook; no training authorization.  
**Base branch:** `executor/h6-autoresearch` at `ff8367cdfd46fff59caf7d5e8b7be11aec46f4d9`.  
**Scope:** Reconcile the actual evaluator used by registered H6 runs, correct R359's offline readout interpretation, and identify the reproducible source of P0 QMC-GC/H6-base terminal task losses.  
**Authorization:** Existing-artifact analysis only. No GPU jobs, no new 10/30/200ep runs, no algorithm edits, no hyperparameter search, no 200ep.

---

## 0. Brain ruling

RAPG is frozen as a research branch. Do not continue probe-vs-QMC deployment-support diagnostics. R359 closes the question of whether RAPG's measured geometry shift consistently explains P0/P3 performance: it does not. The mainline returns to **H6 base = QMC-GC, RAPG off**.

However, a new source-level issue must be resolved before proposing any readout modification:

> R359's offline competition script computes raw-feature Mahalanobis scores, but the registered runner installs `patch_eval_official()` before invoking `main_incremental.main()`. That wrapper replaces `Appr.eval` for every `lebt_active` task with the superclass official evaluator. The official evaluator normalizes both query features and class means when `is_normalization=True`.

Therefore, the R359 canonical `acc_tag` matrix and its raw-score offline competition table may refer to **different readout functions**. The R359 report's statement that the measured raw score is the final deployed readout is not accepted until the exact runner/evaluator path is reconciled. The raw-score competition results remain a valid counterfactual diagnostic, but must not be used as the explanation of canonical accuracy until the canonical readout is reproduced.

R352 already tested the `--lebt-scope train` switch on the R351 source and found that the runner-level patch made canonical evaluation official-normalized regardless of `lebt_scope`. Do not repeat R352. Instead, establish the actual path for the later R344/R359 source identities and recompute the existing R359 states under the exact official evaluator.

A second important timing correction: R358 records **LEBT fixed onset at zero-based task index 5** and **APG onset at zero-based task index 6**. They are adjacent but not the same boundary. The P0 terminal loss on the sixth task must not be attributed to APG without evidence; it coincides with LEBT's first active task, while APG first becomes active on the following task.

---

## 1. Fixed historical evidence and identities

Reuse, do not rerun:

- R344 QMC-GC 30ep P0/P3 seeds 0/1/2 (R344 source `56bab2f78020`, config `c161a2f7f5f7`).
- R330 B0-H6WEIGHT 30ep P0/P3 seeds 0/1/2 (official source `73c9717621cf`).
- R351 QMC-GC 10ep P0/P3 seed0 and B0-H6WEIGHT 10ep seed0.
- R359 four 30ep seed0 state-capture runs. Use the OFF runs as H6-base state captures; their accuracy hashes match the R344 QMC-GC control cells.
- R357/R358 forensic tables and raw APG/LEBT/PGQ logs.

Canonical acceptance remains based on `src/official_metrics.py` and the complete task×task `acc_tag` matrix. No alternate metric may replace A_last, A_inc, F_last or terminal task coverage.

---

## 2. Stage A — prove the actual evaluator path for each run family

Inspect exact source identities, not only the current branch:

1. `fsccl74/run_h6_reset.py::patch_eval_official`
2. The call site that installs the patch before `main_incremental.main`.
3. `src/approach/bicyc_lebt.py::Appr.eval`
4. `src/approach/bicyc.py::Appr.eval`
5. The `is_normalization` value and precision construction in the matching run config.

For R344, R351, R359 and R354, record:

- source commit and runner commit;
- whether `patch_eval_official()` is invoked;
- whether `lebt_active` is true at each evaluated task;
- actual evaluator function reached;
- whether query features and means are L2-normalized;
- which `covs_inverted` tensor is used;
- whether Ca gate or hybrid logic participates;
- whether the saved canonical `acc_tag` can be reproduced by the stated evaluator.

**Hard rule:** distinguish the method's class-level `Appr.eval` implementation from the runtime monkey-patched evaluator. A docstring saying “PRIMARY raw readout” does not establish that the runner actually calls it.

Deliver `evaluator_path_audit.csv` and a short source-trace section in the report.

---

## 3. Stage B — correct R359 geometry under the canonical evaluator

Use the existing R359 OFF state captures and paired validation features. Do not rerun training or regenerate features.

The official superclass evaluator in `src/approach/bicyc.py` computes, when `is_normalization=True`:

[
z_N=\frac{z}{\|z\|_2+\epsilon},\qquad
\mu_{c,N}=\frac{\mu_c}{\|\mu_c\|_2+\epsilon},
]

[
d_{c,N}^2(z)=(z_N-\mu_{c,N})^T
\Lambda_c(z_N-\mu_{c,N}),
\qquad \Lambda_c=\texttt{covs\_inverted}[c].
]

Recompute the following from the same saved states:

1. Raw-score diagnostic, matching the existing R359 calculation.
2. Official normalized score, matching the exact superclass implementation.
3. Actual predicted class and old/new confusion under both.
4. Per-new-class old-prediction rate, with denominator explicitly equal to the number of validation samples from that true new class.
5. Per-old-class prediction counts and old-query all-seen / old-only accuracy.
6. Old/new nearest-score gap and old-class win rate under each score.

Use the same query features, means, precision matrices and sample IDs. Verify numerical parity against a direct call or a minimal copied implementation of the official evaluator. Include tolerance and max absolute score/logit discrepancy.

### 3.1 Correct R359 mean/covariance decomposition

For the homologous boundaries 1–5, repeat the 2×2 cross-counterfactual in the **official normalized query/prototype coordinate**:

- normalize each query feature exactly as the official evaluator does;
- normalize each class mean exactly as the official evaluator does;
- retain the corresponding saved `covs_inverted` matrices;
- use only ON/OFF states with matching backbone hash and identical validation features.

Compute ON/ON, OFF/OFF, ON-mean/OFF-precision and OFF-mean/ON-precision. Report mean, precision and interaction contributions. Label this a score-geometry decomposition, not a causal accuracy decomposition.

For boundaries 6 onward, retain group-internal analysis only. Do not cross-assemble statistics from different backbone coordinate systems.

### 3.2 Required R359 erratum

The report must explicitly state whether the earlier R359 competition table used a non-canonical raw score while canonical `acc_tag` used normalized score. If confirmed:

- relabel old R359 raw competition results as counterfactual raw-readout diagnostics;
- remove claims that the raw-score old-prediction rate is the actual canonical classifier's error rate;
- replace or supplement them with normalized-score results;
- correct the `pp` unit mistake separately: score gaps are score units, not percentage points;
- correct class-absorption denominators.

Do not delete the original report or overwrite historical outputs. Add an append-only erratum and new versioned outputs.

---

## 4. Stage C — isolate the real P0 H6-base task-coverage deficit

The 30ep QMC-GC H6-base result is close on aggregate metrics but fails the terminal task-coverage gate. R357 reports:

- H6-base minus B0 terminal task deltas:
  `[+2.03, -0.43, +1.10, +0.23, +0.30, -1.63, +0.43, +1.73, -0.93, -0.50]` pp;
- strict wins: 6/10;
- losses: tasks 2, 6, 9, 10;
- aggregate mean deltas: A_last +0.233, A_inc +0.158, F_last -0.137.

Independently reconstruct these values from the registered R344 and R330 matrices for each seed, not only from the R357 summary.

Required outputs:

1. P0 task-wise terminal H6-base−B0 delta for each of seeds 0/1/2.
2. Mean, SD and sign consistency per task.
3. Stagewise task diagonal and terminal-column trajectories.
4. Per-task forgetting contribution and first-to-final drop.
5. Per-row new-task accuracy delta and old-task accuracy delta.
6. The exact tasks/boundaries where the H6−B0 advantage first changes sign.
7. P3 matched results as a control for protocol specificity.
8. Canonical aggregate metrics recomputed from the original matrices.

Do not treat 6/10 as a continuous optimization objective. The gate is a strict task-level acceptance rule; the scientific target is to identify a repeatable mechanism behind the four losing tasks without damaging the six winning tasks.

---

## 5. Stage D — distinguish LEBT onset from APG onset

Use source and existing `lebt_s*.jsonl` / `apg_s*.jsonl` telemetry to establish exact activation semantics:

- LEBT fixed onset: zero-based task index 5 (sixth task).
- APG onset: zero-based task index 6 (seventh task).
- Verify whether task-boundary state writes occur before or after each activation.
- Verify which training batches actually pass through routed APG, and whether the first active task has partial or full exposure.

For each protocol and seed, calculate a paired transition difference-in-differences relative to B0:

[
D_t=
[(H6-B0)_t-(H6-B0)_{t-1}],
]

separately for:
- previously seen task accuracy;
- the newly introduced task's diagonal accuracy;
- the full seen-class row mean.

Report (D_t) around the LEBT onset and APG onset separately. Do not infer causality from a coincident task index alone.

**Specific question:** Does P0's task-6 terminal deficit arise as an immediate LEBT-onset discontinuity, or does the loss emerge later with cumulative APG/routed exposure and longer training? Compare P3 at matched old-class counts and equivalent relative boundary positions.

The R355-RMAR task-6 catastrophe is not evidence about H6 base: RMAR is a different objective and is permanently closed. Use it only as a warning that first-onset transitions can expose large regressions.

---

## 6. Stage E — evaluate the proposed “feature norm growth” explanation

The user hypothesis is that 30ep feature-norm growth makes the raw Mahalanobis readout fail. This claim is not accepted yet.

First determine the actual canonical evaluator from Stage A. If it normalizes query features and means, feature-norm growth cannot directly explain a change in the canonical score through query/prototype magnitude alone. It may still affect:

- backbone optimization and representation direction;
- covariance estimation and the resulting correlation precision;
- adapter fitting and Gaussian transport before readout;
- batch-normalization or task-boundary state.

Using existing R359 features/states and existing logs, report by boundary:

- feature norm distribution (median, IQR, tails) for old/current validation features;
- class-mean norm distribution;
- angular/cosine geometry after normalization;
- covariance/precision changes actually used by the canonical evaluator;
- normalized versus raw score rank correlation and class-prediction disagreement;
- whether changes align temporally with LEBT onset, APG onset, or gradual training duration.

Do not infer that raw feature norm is the cause merely because its magnitude increases. If the official evaluator is normalized, distinguish magnitude-mediated training effects from direct readout effects.

---

## 7. Stage F — literature and prior-work policy

Do not repeat the FeCAM or BiCyc literature review already recorded in R352 and prior project documents. No external literature search is required to resolve a source-path discrepancy or recompute a known evaluator.

Only if Stage A–E reveal a genuinely new scientific bottleneck should the Brain commission a narrowly targeted literature search. Any such search must first deduplicate against the existing project bibliography and previously reviewed works. Do not use literature as a substitute for resolving repository evidence.

---

## 8. Decision tree after offline analysis

**Outcome 1 — R359 raw-vs-canonical mismatch confirmed, normalized geometry materially differs.**  
Correct the R359 interpretation. Decide whether canonical normalized geometry itself exhibits old/new confusion that tracks P0 losses. Do not immediately change readout; first determine whether the error is due to means, precision, or representation drift.

**Outcome 2 — normalized readout has the same taskwise failure signature.**  
Reject the raw-scale explanation. Prioritize LEBT/APG onset and H6 state-transition dynamics, with task 6 and task 7 analyzed separately.

**Outcome 3 — no stable onset discontinuity; losses accumulate late.**  
Prioritize cumulative routed exposure / boundary-local transport / distillation interaction, not a one-boundary readout switch.

**Outcome 4 — task losses are seed-unstable or do not map to a common mechanism.**  
Do not create a candidate from the 6/10 threshold alone. Reassess whether the current 30ep screen is underpowered for per-task claims and design the smallest confirmatory experiment only after Brain review.

No outcome in this taskbook authorizes an algorithm modification. R360 is an offline reconciliation and diagnosis stage.

---

## 9. Deliverables

Create `research/r360_forensics/` with:

- `R360_REPORT.md`
- `evaluator_path_audit.csv`
- `r359_raw_vs_official_normalized.csv`
- `r359_official_normalized_cross_counterfactual.csv`
- `p0_taskwise_seed_deltas.csv`
- `p0_stagewise_transition_did.csv`
- `p3_matched_control.csv`
- `feature_norm_and_angular_diagnostics.csv`
- `source_identity_manifest.json`
- reproducible analysis scripts.

Include exact file hashes, source commits, run IDs, matrix hashes, state-capture provenance and metric recomputation checks.

All original R359 files remain immutable. New calculations must be stored as new outputs.

---

## 10. Stop conditions

- No training runs or GPU allocation.
- No source algorithm changes.
- No RAPG continuation.
- No readout or APG/LEBT candidate proposal in this stage.
- No 200ep.
- If any artifact is absent, report it as unavailable; do not launch replacement runs.
- Return to Brain with the complete offline report. Brain will then select exactly one H6-internal mathematical intervention, if the evidence supports one, and issue a separate experimental taskbook.

**The goal is not to force a fix for task 6. It is to establish which actual H6-base operation causes the repeatable P0 terminal task losses while preserving the existing P0 wins and P3 generalization.**

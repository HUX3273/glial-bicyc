# H6-TC2 Primary Readout Correction — Executor Taskbook

**Task ID:** H6-TC2-PRIMARY-READOUT-CORRECTION-20261212  
**Branch:** h6-tc2-primary-readout-audit  
**Base:** 36e93783f17480ac1e56167edbf069223f87ddc8  
**Purpose:** Correct the Gate B per-class readout target.  
**Training authorization:** Exactly three conditional 30ep/task replay runs, and only after Stage 0 source/tests PASS.

## 1. Why this correction is mandatory

Direct code inspection found a readout mismatch in the previous Gate B analysis:

1. src/approach/bicyc_lebt.py::Appr.eval() returns super().eval() while LEBT is inactive.
2. When LEBT is active, it returns _evaluate_raw_gate(). The H6 primary prediction is raw-feature Mahalanobis distance multiplied by the class Ca protection gate, with an optional early-task hybrid branch.
3. In the active branch, super().eval() is called afterwards only as a secondary official-readout record.
4. src/approach/h6_diag.py::run_readout_audit() records bayes_predictions() using is_normalization. It does not apply the H6 primary Ca gate or the optional hybrid branch.

Therefore, previous readout_task_comparison.csv correlations target the official secondary readout on LEBT-active tasks, not H6's primary acc_tag classifier. The Gate B acc_tag exact identity remains valid. The support-domain feature measurements remain valid. The old per-class association must not be presented as the H-TC2 test for H6 primary retention.

## 2. Code changes in this branch

The instrumentation change is intentionally a prediction tap:

- In _evaluate_raw_gate(), accumulate per-class count and correct using the predictions and targets already used by the existing H6 primary metric.
- No extra model forward, score recomputation, loss, optimizer step, RNG operation, or model-state mutation.
- Write primary_readout/task_XX_per_class.json through H6Diagnostics.record_primary_readout().
- Record the exact scoring identity and runtime readout settings: Ca protection beta, hybrid early-task count, and hybrid weight.
- Keep the existing readout/task_XX_per_class.json official diagnostic unchanged. For tasks where LEBT is inactive, this official readout is also the primary H6 readout because Appr.eval() delegates directly to super().eval().
- For LEBT-active tasks, use the new primary_readout artifact. Do not mix the two sources for the same task.

The primary artifact must have capture=same_live_eval_predictions_no_additional_forward and additional_forward=false.

## 3. Stage 0 — mandatory source and test gate (CPU only)

Sync this exact branch and record HEAD.

Run:

    python -m unittest tests.test_h6_instrumentation -v
    python -m unittest tests.test_h6_tc2_offline_analysis -v
    python -m py_compile src/approach/h6_diag.py src/approach/bicyc_lebt.py scripts/analyze_h6_tc2_gate_b.py scripts/summarize_h6_tc2_gate_b_strata.py

Required checks:
- All tests pass.
- The primary-readout tap test confirms one model forward only and exact per-class counts from the predictions already generated.
- Duplicate primary-readout writes fail closed.
- Existing instrumentation tests remain unchanged and pass.
- No real training, smoke, evaluation run, dataset access, or GPU use is performed in Stage 0. The synthetic unit test is allowed to execute one CPU dummy-model forward to prove the tap reuses the existing prediction tensor and does not add a second forward.
- Inspect diff against base and confirm the only changed paths are src/approach/h6_diag.py, src/approach/bicyc_lebt.py, tests/test_h6_instrumentation.py, H6_GENERALIZATION/H6_TC2_GATE_B_ADJUDICATION_20261212.md, H6_GENERALIZATION/H6_TC2_PRIMARY_READOUT_CORRECTION_DESIGN_20261212.md, H6_GENERALIZATION/H6_TC2_PRIMARY_READOUT_CORRECTION_EXECUTOR_TASKBOOK_20261212.md, and H6_GENERALIZATION/LITERATURE_SYNTHESIS_CORE20_20261212.md. No H6 loss, optimizer, architecture, config, metric definition, loader, profile, or official third-party code changes.

If any test fails, STOP. Do not launch Stage 1.

## 4. Stage 1 — exactly three corrected diagnostic replays

Stage 1 is authorized only if Stage 0 passes.

Use the exact Gate B identities and protocol settings:

| Run | Protocol | Class order | Method | Seed | Epochs/task |
|---|---|---|---|---:|---:|
| P1 | T10 | permutation A | H6 | 0 | 30 |
| P2 | T10 | permutation B | H6 | 0 | 30 |
| P3 | T20 | canonical | H6 | 0 | 30 |

- Reuse the exact protocol profile, base config, data order, H6 parameters, optimizer, loader, metric definitions, and seed recorded in the original Gate B run_identity.json / run config. Do not reconstruct them from memory; copy the exact values from the archived run metadata.
- Expected original acc_tag SHA256:
  - P1: 862920014bd399cb0bb63800042bde47e3a02584d799d2b8cbbba0dd4fab668a
  - P2: a0d8ab27739ff2b1af0c8d04d8b63539e1541fa59db9c801aaf39ee38e5d66d2
  - P3: 684bbd579baf5ea4a3e7690f9cf1153ecbaa3261b5ee241ca825a9b7460dacdc
- Use a new run root:
  /data/hxz/official_repro/BiCyc_official30_v1/autoresearch/h6_tc2_primary_readout_20261212/
- Do not overwrite or modify any previous Gate B run or artifact.
- Use scheduler-allowed GPUs; record GPU IDs and utilization. Do not assume the GPUs used in Gate B are still available.
- Run P1/P2/P3 in a fail-closed sequence. After each run, compare the full acc_tag matrix byte-for-byte/SHA256 to its matching Gate B archive before starting the next run.
- If any task differs, stop immediately, preserve all artifacts, and do not interpret primary-readout metrics. No retries with changed seeds/configs.

Forbidden:
- B0 runs, extra seeds, other epoch budgets, hyperparameter search, autoresearch, additional protocol permutations, 10ep/200ep runs, or new mechanisms.

## 5. Primary-readout artifact acceptance

For every task boundary:
- If task < LEBT_START, the existing readout/task_XX_per_class.json is the primary readout because H6 delegates to official super().eval().
- If task >= LEBT_START, the new primary_readout/task_XX_per_class.json is the primary H6 readout.
- P1/P2: expect primary tap tasks 5–9.
- P3: expect primary tap tasks 10–19.

Check:
1. All expected primary task artifacts exist exactly once.
2. sum(class.correct) / sum(class.count) equals that task's returned H6 acc_tag within floating point tolerance; per-task metric equality is mandatory.
3. Every class is present, with correct first-task and age metadata.
4. metadata.lebt_active=true, score identity is raw_mahalanobis_times_ca_gate, and beta/hybrid settings match the exact run environment.
5. additional_forward=false; source path confirms the tap reuses tag_preds.
6. New primary artifacts are in the run manifest with byte size and SHA256.
7. Existing official readout artifacts remain available as secondary comparators on active tasks.
8. Original acc_tag exact identity and all previous integrity checks pass.

Any mismatch is STOP; do not compute associations.

## 6. Scientific analysis after all three runs pass

Use the corrected primary readout trajectory, not the previous official-secondary readout, for the H-TC2 question:

- Per class, compare task-t mapped residual to the same class's primary readout accuracy change at task t+1.
- Report P1/P2/P3 separately.
- Report signed delta convention explicitly: more negative means larger accuracy decline; the H-TC2 predicted association is negative.
- Keep current vs historical support gaps, raw backbone drift, and normalized mapped residual distinct.
- Do not treat class-boundary observations as independent seeds; no p-values or causal claims.
- Compare active H6 primary readout against the official secondary readout at the same task, to quantify how much the target mismatch changed the prior interpretation.
- Do not infer 200ep results from these 30ep runs.

Decision:
- Strong, consistent negative association across protocols can support H-TC2 as a candidate contributor, not prove causality.
- Near-zero or inconsistent association with the correct primary readout means H-TC2 remains unsupported as the main explanation.
- If the corrected readout behaves differently from the official secondary readout, explicitly retract the prior Gate B association conclusion.

## 7. Return format

Return:
1. Branch HEAD and clean/dirty state.
2. Stage 0 test and compile outputs.
3. Exact P1/P2/P3 run identities, paths, profiles, GPU IDs.
4. Per-run acc_tag hashes and exact comparisons against Gate B.
5. Primary-readout artifact inventory and task-level acc_tag reconciliation.
6. Manifest/integrity audit and unchanged-input confirmation.
7. Corrected per-class analysis CSV/JSON and concise report.
8. Explicit confirmation: no B0, extra seeds, other budgets, hyperparameter search, or unauthorized experiments.

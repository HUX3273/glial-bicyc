# H6-TC2 Primary Readout v2 — Executor Taskbook

**Task ID:** H6-TC2-PRIMARY-READOUT-V2-20261212  
**Branch:** h6-tc2-primary-readout-v2  
**Base:** 326a0c3b5151b633e37818e79811261823bd2ed9  
**Supersedes:** v1 Stage 1 implementation after P1 measurement failure.  
**Purpose:** Capture H6 primary per-class test readout using explicit outer-boundary/evaluated-task context.  
**Training authorization:** Exactly three conditional 30ep/task replay runs, only after Stage 0 passes.

## 1. Current status and failure interpretation

The v1 Stage 0 passed at HEAD `326a0c3`. Its P1 run failed at outer Task 5 during the first LEBT-active evaluation call. In `src/main_incremental.py`, outer task `t` loops over evaluated task `u=0..t`, calling both train and test evaluation with argument `u`. The v1 recorder misread `u) as outer boundary `t`, required counts for all seen classes despite each loader containing only one task, and attempted a single artifact per task despite repeated invocations.

This is a diagnostic measurement failure, not an H6 training failure. The v1 P1 partial output is invalid for acc_tag identity or science. Preserve the failed run root and all artifacts; never overwrite it.

## 2. Explicitly authorized source scope

Brain authorizes the following diagnostics-only changes:
- `src/main_incremental.py`: add context set/clear around only the existing test call `appr.eval(u, tst_loader[u])`, using outer `t`, evaluated task `u`, split `test`. Always clear in `finally`.
- `src/approach/h6_diag.py`: context API, unique tuple-keyed artifact writer, sparse per-evaluated-task class validation, manifest registration.
- `src/approach/bicyc_lebt.py`: consume the active context and record classwise counts/correct from existing `tag_preds` and `target`.
- `tests/test_h6_instrumentation.py`: tests for context lifecycle, multiple evaluated tasks at one outer boundary, unique paths, exact class coverage for one task, duplicate rejection, and no additional forward.
- Add/update only the v2 design/taskbook and the Gate B adjudication note as needed.

No other production path is authorized. In particular, do not modify `src/approach/bicyc.py`, official third-party code, H6 loss, optimizer, architecture, parameters, loader construction, transforms, metric definitions, task schedule, configs, or experiment profiles.

## 3. Required implementation semantics

1. In the main incremental evaluation loop, set context immediately before the existing test evaluation call and clear it in `finally`. Do not set context around train evaluation.
2. When diagnostics are disabled, the context wrapper must be a no-op and the original call sequence/results must remain identical.
3. The raw-gate tap records only if a valid context is active. Unscoped calls must not write.
4. Artifact identity is `(outer_task, eval_task, split)`, with split fixed to `test`.
5. Artifact path:
   `primary_readout/boundary_XX/eval_task_YY_test.json`.
6. For eval task `u`, only classes in `task_offset[u]:task_offset[u+1]` may have nonzero counts. Require every class in that interval to have a positive count and require all other classes to have zero counts.
7. Store only the evaluated task's classes, with class ID, first task, age at outer boundary, count, correct, and accuracy. Record exact H6 score identity and runtime Ca/hybrid settings.
8. Use the already computed `tag_preds`; no extra forward, score recomputation, RNG use, loss, optimizer step, or model mutation.
9. Duplicate tuple writes, invalid context, missing evaluated classes, out-of-task counts, or count/correct inconsistencies must fail closed.
10. The artifact aggregate must reconcile to the matching `acc_tag[outer_task, eval_task]` entry within tolerance.

## 4. Stage 0 — mandatory source/tests gate (CPU only)

Sync branch `h6-tc2-primary-readout-v2`; record exact HEAD and clean/dirty status.

Run:
```bash
python -m unittest tests.test_h6_instrumentation -v
python -m unittest tests.test_h6_tc2_offline_analysis -v
python -m py_compile src/main_incremental.py src/approach/h6_diag.py src/approach/bicyc_lebt.py scripts/analyze_h6_tc2_gate_b.py scripts/summarize_h6_tc2_gate_b_strata.py
```

Required tests:
- Existing instrumentation and offline-analysis suites all pass.
- A synthetic outer boundary with multiple eval tasks creates distinct artifacts for each `(outer_task, eval_task, test)`.
- Each artifact contains exactly the class interval for its evaluated task; zero counts outside that interval are accepted but not serialized.
- Missing counts inside the evaluated task, nonzero counts outside it, invalid context, and duplicate tuple writes fail closed.
- The tap's model forward count equals the number of loader batches; enabling the tap does not add a forward.
- Context is cleared even if `appr.eval` raises.
- No dataset access, real training, smoke, evaluation run, or GPU use.

Inspect diff against base `326a0c3`. Only the paths authorized in §2 may change. If any test or compile fails, STOP. Do not start Stage 1.

## 5. Stage 1 — exactly three corrected diagnostic replays

Stage 1 is authorized only after Stage 0 passes in full.

| Run | Protocol | Class order | Method | Seed | Epochs/task |
|---|---|---|---|---:|---:|
| P1 | T10 | permutation A | H6 | 0 | 30 |
| P2 | T10 | permutation B | H6 | 0 | 30 |
| P3 | T20 | canonical | H6 | 0 | 30 |

- Reconstruct every setting from original Gate B run metadata, not memory.
- Preserve the v1 failed P1 root. Use a new root:
  `/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/h6_tc2_primary_readout_v2_20261212/`
- Do not modify previous Gate B or v1 failed-run artifacts.
- Run sequentially on scheduler-allowed GPUs.
- After each run, compare the full `acc_tag` matrix and SHA256 to its matching original Gate B archive before starting the next run.
- Expected Gate B SHA256:
  - P1: `862920014bd399cb0bb63800042bde47e3a02584d799d2b8cbbba0dd4fab668a`
  - P2: `a0d8ab27739ff2b1af0c8d04d8b63539e1541fa59db9c801aaf39ee38e5d66d2`
  - P3: `684bbd579baf5ea4a3e7690f9cf1153ecbaa3261b5ee241ca825a9b7460dacdc`
- If any run differs, stop immediately; do not retry with altered settings and do not interpret primary-readout metrics.

Forbidden: B0, extra seeds, other budgets, hyperparameter search, autoresearch, other permutations, 10ep/200ep runs, new mechanisms.

## 6. Artifact acceptance

For each active outer boundary `t >= LEBT_START` and each evaluated task `u <= t`:
- exactly one `boundary_t/eval_task_u_test.json` exists;
- artifact context reports the correct outer task and eval task;
- class IDs exactly equal `task_offset[u]:task_offset[u+1]`;
- class counts are positive, correct <= count, first-task and age metadata are correct;
- metadata confirms LEBT active and exact score/Ca/hybrid settings;
- `additional_forward=false`;
- manifest path, byte size, and SHA256 reconcile;
- aggregate class accuracy equals `acc_tag[t,u]);
- full `acc_tag` matrix exactly matches the original Gate B run.

Any mismatch is STOP; no association analysis.

## 7. Scientific analysis

Use test artifacts only. Exclude train evaluations and exclude the transition `LEBT_START-1 -> LEBT_START`; do not mix pre-LEBT official readout with active H6 raw-gate readout.

Analyze only active-to-active transitions:
- P1/P2 T10: `t -> t+1`, `t=LEBT_START...8`.
- P3 T20: `t -> t+1`, `t=LEBT_START...18`.

For each class, compare mapped residual at outer boundary `t) with the same class's H6-primary test accuracy change from boundary `t` to `t+1`. Report each protocol separately. More negative accuracy delta means larger decline; predicted H-TC2 association is negative.

Do not treat class/boundary observations as independent seeds. No p-values or causal claims. No 200ep inference. Compare against the prior v1 secondary-readout association only to document the target correction; explicitly retract the old association if the corrected primary readout differs.

## 8. Return format

1. Branch HEAD, clean/dirty state, diff file list.
2. Stage 0 test and compile outputs.
3. P1/P2/P3 run identities, profiles, roots, GPU IDs.
4. Per-run full `acc_tag` hashes and exact Gate B comparison.
5. Artifact inventory and per-(outer task, eval task) metric reconciliation.
6. Manifest/integrity audit and unchanged-input confirmation.
7. Corrected per-class analysis and concise adjudication.
8. Explicit confirmation no B0, extra seeds, other budgets, hyperparameter search, or unauthorized runs.

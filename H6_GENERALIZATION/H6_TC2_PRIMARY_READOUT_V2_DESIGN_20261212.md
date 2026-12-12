# H6-TC2 Primary Readout v2 — Measurement Design

**Date:** 2026-12-12  
**Branch:** h6-tc2-primary-readout-v2  
**Base:** 326a0c3b5151b633e37818e79811261823bd2ed9  
**Status:** Design authorization only; implementation and Stage 0 remain pending.

## 1. Why v1 failed

The v1 tap treated the argument `t` of `Appr._evaluate_raw_gate(t, val_loader)` as the outer training boundary. Source inspection of `src/main_incremental.py` shows that after outer task `t` is trained, the evaluation loop calls `appr.eval(u, trn_loader_copy)` and `appr.eval(u, tst_loader[u])` for every `u <= t`. Thus the argument received by `_evaluate_raw_gate` is the evaluated task `u`, not the outer boundary `t`.

Each call sees only one task's classes. A full seen-class vector therefore legitimately contains zeros outside the evaluated task. Further, the same `u` is evaluated more than once at a given outer boundary. The v1 single-file-per-task recorder incorrectly interpreted these zeros as missing classes and would collide on repeated calls even if zero counts were allowed.

The v1 P1 failure at outer Task 5 / first evaluation call is a measurement-protocol failure. It is not a model-training failure. Its partial `acc_tag` must not be used for comparison or scientific interpretation.

## 2. Authorized correction

Add a diagnostics-only evaluation context to the existing test-evaluation call in `src/main_incremental.py`. Immediately before the existing `appr.eval(u, tst_loader[u])` call, set:

- `outer_task = t`
- `eval_task = u`
- `split = "test"`

Clear the context in a `finally` block immediately after the same call. Do not wrap or alter the training-evaluation call. Do not change call order, loaders, transforms, returned values, logging, model state, metric calculations, or any H6 learning code.

The context is held by `appr._h6_diag` and is inert when diagnostics are disabled. In `_evaluate_raw_gate`, the classwise tap may write only when a valid test-evaluation context is active. Calls made during training/validation or any other unscoped evaluation must not write a primary-readout artifact.

## 3. Correct artifact granularity

Use one artifact per unique tuple `(outer_task, eval_task, split)`:

`primary_readout/boundary_XX/eval_task_YY_test.json`

The raw-gate tap still consumes the exact `tag_preds` and `target` already produced by the primary H6 classifier. No additional model forward, score recomputation, loss, optimizer step, RNG operation, or model-state mutation is permitted.

For a call evaluating task `u`, only classes in:

`task_offset[u] : task_offset[u + 1]`

are expected to have nonzero counts. All other seen classes must have zero counts. The recorder must:
- validate `0 <= eval_task <= outer_task`;
- validate the split is exactly `test`;
- validate the observed class IDs are exactly the evaluated task's class interval;
- reject zero counts for any class in that interval;
- reject nonzero counts outside that interval;
- reject duplicate tuple writes;
- serialize only the evaluated task's classes, with `class_id`, `first_task`, `task_age = outer_task - first_task`, count, correct, and accuracy;
- record `outer_task`, `eval_task`, split, H6 score identity, Ca beta, hybrid settings, `additional_forward=false`, and capture source;
- register each artifact and its SHA/byte size in the manifest.

The per-invocation aggregate `sum(correct)/sum(count)` must equal the returned H6 `acc_tag[outer_task, eval_task]` within the predeclared floating-point tolerance.

## 4. Scientific analysis boundary

The corrected tap is active only when H6's LEBT-active raw-gate path is used. For each outer boundary at or after `LEBT_START`, the main test loop evaluates every task `u <= t`; the v2 tap captures each task-specific test loader separately.

For the mapped-residual-to-readout-change analysis, use only test artifacts and only transitions for which both boundaries have the active primary readout:
- T10: transitions `t -> t+1` for `t = LEBT_START ... 8`;
- T20: transitions `t -> t+1` for `t = LEBT_START ... 18`.

Do not mix the pre-LEBT official readout with active raw-gate readout in one accuracy-delta trajectory. Do not use train-split results. Do not infer the omitted transition `LEBT_START-1 -> LEBT_START`.

For each class belonging to evaluated task `u`, compare its support-domain mapped residual at outer boundary `t` with its exact H6-primary test accuracy change from boundary `t` to `t+1`. Report P1/P2/P3 separately. Boundaries/classes are not independent seeds; no p-values or causal claims. No 200ep inference.

## 5. Invariants

- H6 algorithm, loss, optimizer, architecture, parameters, task schedule, config, loaders, class order, metric definitions, and official BiCyc code remain unchanged.
- `src/main_incremental.py` receives only the diagnostic context set/clear around the existing test `appr.eval(u, tst_loader[u])` call.
- No changes to `src/approach/bicyc.py` or any official third-party source.
- Diagnostics-disabled execution must follow the exact prior path.
- Stage 0 is CPU-only and may use synthetic tests only.
- Stage 1 remains exactly three conditional 30ep/task replays; no run until Stage 0 is all green.

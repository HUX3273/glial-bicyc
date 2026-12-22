# ENM-2 Reliability Fix Report — 2026-12-22

Scope: concurrency/lease safety, experiment attempt recovery, Gate delta chain, and Agent-source telemetry. **No H6 algorithm change, no C007 candidate/SHA change, no C005/C006 rerun, no queue reset, no Controller pause.**

## 1. Fixed defects — before / after

| # | Before | After |
|---|---|---|
| 1 | `claim_task()` read→decide→write was not atomic; `submit_output()` only checked `status == claimed`, so a stale/concurrent Agent could submit and overwrite. | Cross-process `O_EXCL` lock file guards claim/submit; every claim gets a unique `claim_token`; `submit_output` requires `task_id + claim_token`, checks lease validity, and writes output with exclusive create (`open(...,'x')`). Done tasks cannot be overwritten. |
| 2 | `DEFAULT_CLAIM_TTL = 3600` equal to the hourly automation interval; no renewal; a long research task could be reclaimed while still alive. | TTL raised to 7200 and, critically, `renew_lease()` extends the lease with a valid token. `reclaim_stale()` uses `lease_expires_epoch` (not original `claimed_utc`); reclaim clears the token, immediately invalidating the old Agent. A renewed one-hour-old task is not stale. |
| 3 | `attempts = len(glob("attempt*"))` counted directories, logs and temp files; after one failed attempt plus Controller restart, `attempt3` could be scheduled and `max_attempts=2` exhausted. | `next_attempt_number()` parses only `attemptN` directories, takes the maximum N and returns N+1 capped at `max_attempts`. Logs/temp files never consume retry budget. Success reuse still happens upstream via `find_reusable()`. |
| 4 | Gate used stored `mean_signed_deltas` to form the six-dimensional vector; only candidate metrics were recomputed from matrices. | `recompute_gate_vector()` recomputes BOTH candidate and frozen B0 metrics from task-level matrices, rebuilds per-seed signed deltas and their seed means, cross-checks stored `b0_metrics`/`signed_deltas`, and uses only the recomputed vector for the Gate. Stored deltas that disagree produce `RESULT_INVALID`. |
| 5 | Session-mode `AGENT_STARTED` called CLI discovery and recorded `adapter_kind=codebuddy-cli`, `agent_binary=.../codebuddy`, even though the work was done by the in-app Agent. | Session mode never calls CLI discovery; records `adapter_kind=in_app_session`, `agent_binary=None`, `agent_invocation_id=<task_id>`, claim token/generation/submission time in the output record. `claimed_by` uses the real session ID when available, otherwise `unattributed-session` (never a fake UUID presented as real). |

## 2. New tests

`tests/test_h6_enm2_reliability.py` (6 tests):
- two concurrent `claim_task()` calls → exactly one winner with a claim token;
- lease renewal blocks reclaim after one hour; renewed claim can still submit;
- expired claim is reclaimed, old token cannot submit, fresh token can;
- two concurrent submits → at most one accepted; submitted output cannot be overwritten;
- attempt numbering ignores `attempt1.log` / `attempt9.tmp` and resumes from the highest real `attemptN`;
- tampered `mean_signed_deltas` makes `evaluate_gate()` return `RESULT_INVALID`.

All existing suites were also run (`test_h6_session_agent`, `test_h6_native_agent`, `test_h6_state_machine`, `test_h6_autoresearch_reliability`, `test_h6_policy_v3`). Final result: **98 tests OK** (2026-12-22 13:01 UTC).

## 3. Protected state

- C007 remains `stage10_running` / `10ep_screening` with code SHA `ef8aefd157988…`; no candidate file or SHA was touched.
- C007 task `candidate_C007_01_e01904c3` remains `done`; queue was not cleared or rebuilt.
- Controller run ID `ba312416…` was not paused or restarted during the fix.
- C005/C006 historical evidence and all gates/seed policy/B0/evaluator files are unchanged.

## 4. Deployment note

Fixes are implemented and tested in worktree `executor/enm2-reliability`. The running Controller was not restarted mid-C007, so its in-memory modules remain the pre-fix versions. The new code should be adopted by the Controller at the next safe process boundary (after the current 10ep artifact is archived and verified), without changing C007 state. The in-app Agent automation prompt must be updated to pass `--claim-token` on submit and call `renew` for long tasks; until then, the Controller's legacy output path still accepts a submitted task record.

## 5. Residual risks

- File-lock safety depends on the lock file being visible on the same filesystem; all queue files are under `autoresearch-lifecycle/agents/tasks`, so this holds.
- A legacy task claimed before this fix has no `claim_token`; it is deliberately not submittable by the new strict path (fail-closed). This does not affect C007, whose output was already submitted.
- Gate recomputation reads the frozen B0 matrices from `tools/autoresearch/reference/b0_<stage>.json`; these files are protected by identity pins.

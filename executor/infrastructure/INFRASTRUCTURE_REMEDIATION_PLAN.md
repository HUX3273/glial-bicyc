# INFRASTRUCTURE_REMEDIATION_PLAN

**Branch:** `executor/h6-infra-hardening` (from production `executor/h6-strict-gate@52061f8c`).
**Rule:** P0 before P1 before P2; no change to gate rules, protocol/seed policy, evaluator, datasets, B0, or historical evidence.

## P0 fixes

### R1 — Duplicate-controller guard (D1)

- **Root cause:** `lifecycle.detect_live_controller()` returned `False` when the controller PID was alive but its heartbeat file was older than 180 s. `main()` treated that as "no live controller" and could start a second process on the same state/worktree.
- **Fix:** a live PID is now authoritative. `detect_live_controller()` returns `True` with `pid_alive_stale_heartbeat` / `pid_alive_no_fresh_heartbeat`; takeover only when `pid_dead`. Stale heartbeat remains a diagnostic signal, never permission.
- **Files:** `tools/autoresearch/lifecycle.py` (`detect_live_controller`), test `tests/test_h6_native_agent.py`, `tests/test_h6_infra_hardening.py`.
- **Risk:** an orphaned live PID (reused by another process after a crash) will refuse startup until the operator clears `state["controller"]`. This is the intended fail-safe direction; operator procedure is in `INFRASTRUCTURE_OPERATIONS.md`.
- **Tests:** dead PID allows takeover; live PID + fresh heartbeat blocks; live PID + stale heartbeat blocks; existing restart-recovery test.

### R2 — O(1) event sequence + lossless rotation (D2, D10)

- **Root cause:** `_last_seq()` read the whole event log (6.6–7.1 MB) on every `emit()`. No rotation meant every live publish carried the entire growing log.
- **Fix:** tail-read cache (`_tail_last_seq`, reads at most 64 KB once, then `self._seq` cache); `EVENT_LOG.jsonl` rotates at `live_policy.max_event_log_bytes` (default 4,000,000) into `LIVE/EVENT_LOG_ARCHIVE/events_<last_seq>_<utc>.jsonl`; sequence remains monotonic across rotation and restart. Archives are published once as static blobs.
- **Files:** `tools/autoresearch/state_machine.py` (`LiveState.__init__`, `_tail_last_seq`, `_last_seq`, `_maybe_rotate_event_log`, `emit`), `tools/autoresearch/stage_config.json` (`live_policy.max_event_log_bytes`).
- **Risk:** old live branch history remains large (284 MB `.git` is historical); rotation stops future growth. The first post-deploy emit rotates the current 7.1 MB log.
- **Tests:** `TestEventLedger` — monotonic seq across instances, lossless rotation (archive + active events = total), and an instrumented test proving `emit()` reads <100 KB of a 20k-line log.

### R3 — Waiting without busy loop or event storm (D3)

- **Root cause:** `maybe_run_evolve()` returned `False` for "pending", and `main()` set `stepped=True` for `not done`, skipping the idle sleep. Each loop emitted `EVOLVE_TASK_WAITING`.
- **Fix:**
  - waiting is no longer "progress": `main()` leaves `stepped=False`, so the loop sleeps `infra_policy.idle_loop_sleep_seconds` (now 2 s);
  - `_emit_wait_once()` deduplicates `EVOLVE_TASK_WAITING` / `POSTMORTEM_TASK_WAITING` / `AGENT_TASK_WAITING` by (task, queue status), so one event per state change;
  - `poll_agent_waiting()` no longer sleeps 30 s; pickup latency is bounded by the idle poll.
- **Files:** `tools/autoresearch/lifecycle.py`, `tools/autoresearch/stage_config.json`.
- **Risk:** polling every 2 s reads small JSON files; negligible CPU (previous 30 s poll delayed legitimate hand-offs).
- **Tests:** `TestWaitTelemetry` (20 polls → 1 event; poll call returns in <1 s), E2E dry-run fail branch (25 calls → one `EVOLVE_TASK_WAITING`).

## P1 fixes

### R4 — Non-blocking live publish (D4)

- **Root cause:** `live_maybe_publish()` executed the complete GitHub publish/read-back inline in the research loop; each publish took 20–55 s on this network and delayed the next research state.
- **Fix:** one daemon `h6-live-publisher` thread performs `LiveState.publish()` for queued wakes; `live_maybe_publish()` only sets an event (returns immediately). `force=True` remains synchronous for shutdown/HOLD/STOP durability. The publisher snapshots `ACTIVE_STATE` via JSON deep copy to avoid concurrent mutation while rendering the dashboard.
- **Files:** `tools/autoresearch/lifecycle.py` (`_publish_worker_loop`, `start_publish_worker`, `live_maybe_publish`, `_heartbeat_loop`).
- **Risk:** publish is now asynchronous; live snapshot can lag a few seconds. All authoritative state remains in local `state.json`/`EVENT_LOG`; evidence sync is still synchronous before gate. Executor stop paths force a synchronous flush.
- **Tests:** `TestAsyncPublisher` proves `live_maybe_publish` returns in <0.2 s while a 0.5 s publish runs in the worker; `force=True` blocks.

### R5 — Incremental in-memory git commits (D5)

- **Root cause:** `_make_commit()` re-read every file of the branch with one `git cat-file` per file, then re-hashed every file (`hash-object`) on each publish. Evidence archive grows with every candidate; cost O(history).
- **Fix:** temporary `GIT_INDEX_FILE` + `git read-tree <old>` + `git update-index --add --cacheinfo` only for supplied files + `write-tree` + `commit-tree`; no full-tree read/hash. Works in worktrees via `rev-parse --absolute-git-dir`.
- **Files:** `tools/autoresearch/evidence_sync.py` (`_make_commit`, `_git(env=...)`).
- **Risk:** changed-file overlay keeps old files (same semantics as before), verified by preserving a 60-file tree while adding one file.
- **Tests:** `TestIncrementalCommit` — no `cat-file`, exactly one `update-index`/`hash-object`, old files intact, 61 files after add; benchmark `tools/autoresearch/infra_benchmark.py` (120 files: 24.0 s → 0.87 s, 27.6×).

### R6 — Complete source snapshot in evidence (D6)

- **Root cause:** `bundle_from_result()` stored only manifest hashes. Reproducibility required a checkout that might not exist on the remote (C015).
- **Fix:** `_attach_source_snapshot()` embeds the exact git blob bytes for `src`, `fsccl74`, `fsccl61/pipeline` at the candidate commit into `source_snapshot/<path>` plus `source_manifest.json` (per-file SHA256 + manifest hash). The snapshot manifest hash must equal the result's `manifest_sha256` (fail-closed for real stage results). Failure bundles embed a snapshot when `candidate_sha` is resolvable and record `UNAVAILABLE` otherwise. `validate_bundle()` verifies every file hash and manifest hash; tampering is rejected.
- **Files:** `tools/autoresearch/evidence_sync.py` (`_attach_source_snapshot`, `_validate_source_snapshot`, `bundle_from_result`, `build_failure_bundle`, `validate_bundle`).
- **Risk:** evidence bundles grow by the source tree size (≈52 files). This is required for reproducibility; git object dedup keeps repeated commits cheap.
- **Tests:** `TestEvidenceSourceSnapshot` — real bundle has `source_snapshot` + matching manifest; tampering rejected; existing policy-v3 bundle tests still pass (synthetic fixtures exempt).

### R7 — Candidate branch remote resolvability (D7)

- **Finding:** controller never pushed `ar/Cxxx-10ep` to origin; legacy `github_sync.py` watcher last ran 2026-12-22. C015/C019 refs absent from remote.
- **Fix:** `evidence_sync.publish_branch_ref()` pushes the candidate commit as `refs/heads/ar/<cid>-10ep` (force-with-lease only when a prior remote branch exists; remote SHA verified by `ls-remote`). `commit_candidate_changes()` calls it after `ensure_trial_ref`, records `candidate_ref_sync` in the candidate state and emits `candidate_ref_pushed`/`candidate_ref_sync_pending`. Failure is non-blocking (evidence source snapshot is the authoritative fallback) and retried at next evidence sync/manual step.
- **Files:** `tools/autoresearch/evidence_sync.py` (`publish_branch_ref`), `tools/autoresearch/lifecycle.py` (`commit_candidate_changes`).
- **Risk:** pushes a small candidate branch once per candidate; branch is a mutable dev ref, never an evidence/history branch.
- **Tests:** `TestIncrementalCommit.test_publish_branch_ref_round_trip` (local bare remote round-trip). Production GitHub path is **NOT_VERIFIED** until deployment.

## P2 fixes

- **R8 (D8):** 30 s `poll_agent_waiting` sleep removed; loop idle 2 s.
- **R9 (D9):** `maybe_publish()` only computes the full live fingerprint at most every 30 s; local writes set `_dirty` synchronously.
- **R10 (D10):** covered by R2 rotation.

## Compatibility / migration

- No change to `state.json` schema; new fields are additive (`last_event_log_rotation`, `live_policy.max_event_log_bytes`).
- Existing `EVENT_LOG.jsonl` continues; first emit after deployment rotates it losslessly.
- `LiveState` API unchanged (`publish`, `maybe_publish`, `emit` semantics preserved).
- New evidence bundles include extra files; old bundles remain readable; `validate_bundle` only requires snapshots for non-synthetic stage results created by the new code.
- Rollback: redeploy `executor/h6-strict-gate@52061f8c` (old code); state is backward-compatible; new `EVENT_LOG_ARCHIVE/` files are inert extra files.

## Verification

See `INFRASTRUCTURE_TEST_REPORT.md`: 9 targeted suites + 11+2 new hardening/E2E tests; benchmark evidence; no production state touched.

# INFRASTRUCTURE_HANDOFF

**Hand-off date:** 2026-12-23 (UTC)
**Prepared by:** Executor infrastructure takeover round
**Branch:** `executor/h6-infra-hardening` (from `executor/h6-strict-gate@52061f8c`)
**Branch tip at hand-off:** `fa389979935e77e7ccdf8ae41bf0a130d8a6879c` (code commits `08039ada` + `fa389979`; docs commit follows)

## 1. Current production state (verified at hand-off)

| Item | Value |
|---|---|
| Controller process | PID `42520`, run_id `861e9b72680a417fb105a7d8a2c75838` — **still alive** (old code, `executor/h6-strict-gate@52061f8c`) |
| Controller state | `IMPLEMENTING_CANDIDATE` — waiting for the fused Agent task; no stage running |
| Current candidate | `C020` (created `2026-12-23T16:35:09Z`; parent `7dfec3241f23`; branch `ar/C020-10ep`) |
| Pending Agent task | `evolve_C020_01_fe3b4aa0` — status `pending`, TTL 7200 s, no lease |
| Last completed candidate | `C019` 10ep `ALGORITHM_GATE_FAILED` at `16:34:16Z`; evidence `592c32ec…` remote-verified |
| Last failed candidate | `C019`; postmortem lands with the C020 fused task |
| GPU jobs | none for H6 (server `nvidia-smi` shows an unrelated 11 GB python process, no `run_h6_reset`/`remote_runner`) |
| Live branch tip | `8cecde86…` at audit; live publish `remote_verified: true`, `last_error: null` |
| Evidence branch tip | `592c32ec8d6d2226273ebb7e4c84e911e417f656` (C019 10ep) |
| State snapshot | `work_gate0/infra_takeover_20261223/` (state, heartbeat, task inventory, refs) |

**The production controller was intentionally NOT restarted or modified.** All work is on `executor/h6-infra-hardening`; a controlled switch requires the maintenance step in §4.

## 2. What is fixed and verified on the branch

- **Duplicate controller:** `detect_live_controller` now refuses a second controller whenever the recorded PID is alive, even if its heartbeat is stale (`pid_alive_stale_heartbeat`); dead PID only allows takeover. Tests + regression suite pass.
- **Event ledger:** O(1) tail-read sequence cache + lossless rotation at 4 MB; 20k-event `_last_seq` 104.7× faster; `emit()` reads <100 KB.
- **Waiting loop:** no more busy loop / event storm. Waiting sleeps 2 s, telemetry deduplicated by task/status; 25 polls → one `EVOLVE_TASK_WAITING`.
- **Publish:** moved off the research loop to a single-flight daemon; `live_maybe_publish()` returns immediately; `force=True` still synchronous for shutdown/HOLD.
- **Git commits:** incremental temp-index `_make_commit` — 120-file archive 20.99 s → 0.65 s (32.2×); evidence sync 338 files measured 6.17 s locally vs 75–83 s live.
- **Evidence reproducibility:** stage bundles now embed complete `source_snapshot/` (src, fsccl74, fsccl61/pipeline) + `source_manifest.json`; manifest hash must match `result.manifest_sha256`; tamper rejected. Failure bundles include snapshot when commit exists, else manifest records `UNAVAILABLE`.
- **Flow speed:** `idle_loop_sleep_seconds=2`; `poll_agent_waiting` no longer sleeps 30 s; `maybe_publish` fingerprint scan throttled to 30 s.

## 3. Still open / NOT_VERIFIED

| Item | Status | Next action |
|---|---|---|
| Production switch to hardened branch | **NOT_VERIFIED / not executed** | §4 maintenance window + user authorization |
| Candidate branch remote resolvability (D7) | **IMPLEMENTED on branch, production path NOT_VERIFIED** — `publish_branch_ref` pushes + verifies `ar/<cid>-10ep`; old C015/C019 refs remain absent (historical) | first post-deploy candidate will create a real remote branch |
| Real GitHub TLS soak of async publisher | **NOT_VERIFIED** — local bare-remote tests only | watch `live_publish_state.json.last_error` for first 24 h after deploy |
| Historical C015 source | **NOT recoverable** — no remote branch and old bundle has no source snapshot | documented as historical reproducibility defect; do not fabricate |
| Event-log rotation against live 7.1 MB file | not yet executed (old controller) | first `emit()` after deploy will rotate; verify `last_event_log_rotation` |
| Existing live branch history size | 284 MB `.git`; historical blobs remain | future publishes are incremental; optional offline gc/archival not performed |

## 4. Controlled production migration plan (requires authorization)

1. **Preconditions:** no H6 GPU jobs (`ps aux | grep run_h6_reset` empty); controller alive; `state.status=RUNNING`; `state.current_candidate=C020`; `evolve_task_id` set. Take a fresh copy of `state.json`, `heartbeat.json`, `events.jsonl`, `brain_control.json`, `live_publish_state.json`, `agents/tasks/` to `work_gate0/infra_takeover_<utc>/`.
2. **Stop the old controller gracefully:** write `autoresearch-lifecycle/brain_control.json`:
   ```json
   {"hold_requested": false, "stop_requested": true, "stop_reason": "infra hardening switch"}
   ```
   Wait for PID 42520 to exit (`heartbeat.json.process_alive=false` / process gone). Do not kill tasks or edit leases.
3. **Prepare the code checkout:** ensure `strict_wt` is clean, then fast-forward it to the hardened branch:
   ```powershell
   cd "D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/strict_wt"
   git merge --ff-only executor/h6-infra-hardening
   ```
   Verify `git rev-parse HEAD` equals the hand-off tip.
4. **Reset controller status** (operator action, not a Brain resume): load `state.json`, set `status="RUNNING"`, clear `stop_reason`, keep `current_candidate=C020`, `pending_postmortem=C019`, `evolve_task_id` unchanged; write atomically; append event `operator_infra_switch`.
5. **Start one controller** from `strict_wt` with `H6_AR_ROOT=D:/Desktop/H6 generalization/glial-bicyc`. Verify within 30 s:
   - `heartbeat.json` has a new `controller_run_id`/PID and `process_alive=true`;
   - `state.controller_state` progresses `RECOVERING → IMPLEMENTING_CANDIDATE`;
   - `events.jsonl` has `controller_started`, `startup_reconciliation`; current candidate still C020; no new candidate created;
   - `live_publish_state.json.remote_verified=true`; `EVENT_LOG.jsonl` rotated (if a new event emitted).
6. **Rollback:** stop new controller, `git checkout 52061f8c` in `strict_wt`, restore the pre-switch state snapshot, clear `brain_control`, start old code. No evidence or candidate data is deleted.

## 5. What the next Agent should do first

1. Confirm PID/run_id and C020 task status; **do not** start a second controller.
2. Claim `evolve_C020_01_fe3b4aa0` (`session_agent.py claim`) and produce the fused postmortem(C019) + C020 design/implementation JSON; submit exactly once.
3. The controller will commit C020 and run 10ep P0/P3 seed0; do not alter protocol, seed or budget.
4. On failure, the loop creates C021 automatically; keep servicing tasks. On pass, proceed to 30ep/200ep per policy — never shortcut.
5. After the first full cycle under hardened code, record observed hand-off timings in `INFRASTRUCTURE_TEST_REPORT.md` addendum and re-check `last_event_log_rotation`.

## 6. Verification pointers

- Audit: `executor/infrastructure/INFRASTRUCTURE_AUDIT.md`
- Remediation: `executor/infrastructure/INFRASTRUCTURE_REMEDIATION_PLAN.md`
- State machine: `executor/infrastructure/INFRASTRUCTURE_STATE_MACHINE.md`
- Tests: `executor/infrastructure/INFRASTRUCTURE_TEST_REPORT.md`
- Benchmark: `executor/infrastructure/evidence/infra_benchmark.json`
- Pre-takeover snapshot: `work_gate0/infra_takeover_20261223/`

# INFRASTRUCTURE_AUDIT

**Scope:** H6 continuous Executor-native autoresearch controller, as actually running on this machine.
**Audit basis:** source at `executor/h6-strict-gate@52061f8c` (production checkout `autoresearch-lifecycle/strict_wt`), runtime state `autoresearch-lifecycle/`, and measured hand-off timings from `logs/controller.log` / `live/LIVE/EVENT_LOG.jsonl` / `autoresearch-live`.
**Audit date:** 2026-12-23 (UTC), infra branch `executor/h6-infra-hardening`.
**No production state was modified during the audit.**

## 1. Deployment under audit (actual, not conceptual)

| Item | Value |
|---|---|
| Controller process | PID `42520`, run_id `861e9b72680a417fb105a7d8a2c75838`, started `2026-12-23T09:43:31Z` |
| Controller code | `executor/h6-strict-gate@52061f8c`; process command line points at `tools/autoresearch/lifecycle.py` in the main worktree whose normalized content is byte-identical to `autoresearch-lifecycle/strict_wt` (only CRLF vs LF differs — verified by normalized diff) |
| Working tree / durable root | `D:/Desktop/H6 generalization/glial-bicyc` (`H6_AR_ROOT`) |
| Durable state | `autoresearch-lifecycle/{state.json, events.jsonl, heartbeat.json, LEDGER.md, reports/, memory/, verify/, validation/}` |
| Agent task queue | `autoresearch-lifecycle/agents/tasks/` |
| Live mirror | `autoresearch-live` branch, prefix `research/h6_autoresearch/` |
| Evidence mirror | `autoresearch-evidence` branch, prefix `research/h6_autoresearch/candidates/` |
| Memory mirror | `autoresearch-memory` branch |
| Current candidate at takeover | `C019` 10ep failed at `2026-12-23T16:34:16Z`; `C020` created `16:35:09Z`, fused `evolve` task `evolve_C020_01_fe3b4aa0` pending |

## 2. Actual execution chain (verified call sites)

```
lifecycle.main() [lifecycle.py:2766]
  ├─ detect_live_controller()  ── duplicate-controller guard (pid + heartbeat)
  ├─ reconcile_startup()       ── agent/stage/cell recovery from state.json
  ├─ loop:
  │   ├─ Brain control file (hold/stop)         [state_machine.read_brain_control]
  │   ├─ pending_postmortem + evolve_task_id → maybe_run_evolve()
  │   │     ├─ SA.read_output(task)             ← in-app Agent submits one JSON
  │   │     ├─ apply_postmortem_output()        → memory append + sync_memory_branch
  │   │     └─ apply_agent_output()             → commit_candidate_changes()
  │   ├─ current_candidate.status:
  │   │     new → run_agent_candidate()          → SA.write_task(kind=evolve/candidate)
  │   │     agent_waiting → poll_agent_waiting()
  │   │     stage10_running → run_stage10_verification()
  │   │     stage30/200_running → validate_loop()
  │   │     *_failed → clear current + pending_postmortem → next loop creates successor
  │   └─ live_maybe_publish()                   → GitHub live snapshot (was synchronous)
  ├─ heartbeat thread: write_heartbeat + live.heartbeat every 30s
  └─ stage verification subprocesses:
        h6_verify.py --stage 10ep  → C.sync_worktree(sha) → ssh remote_runner.py
        stage_validate.py --stage 30ep/200ep → same remote runner path
            remote_runner: allocate free GPUs → run P0/P3 cells → summary.json
        h6_verify/stage_validate: canonical official_metrics → result.json → gate
  └─ evidence_sync.sync_stage_bundle(): build bundle → validate → in-memory commit
        → push autoresearch-evidence → fetch + byte read-back → SYNCED
```

## 3. State dimensions

- **Controller state**: `INITIALIZING, RECOVERING, IDLE, DESIGNING_CANDIDATE, IMPLEMENTING_CANDIDATE, RUNNING_10EP, FINALIZING_10EP, ARCHIVING_10EP, EVALUATING_10EP_GATE, RUNNING_30EP, FINALIZING_30EP, ARCHIVING_30EP, EVALUATING_30EP_GATE, RUNNING_200EP, FINALIZING_200EP, ARCHIVING_200EP, EVALUATING_200EP_GATE, CREATING_NEXT_CANDIDATE, SUCCESS, PAUSED, STOPPED, ERROR_RECOVERY` (`state_machine.py:CONTROLLER_STATES`).
- **Candidate status**: `new, agent_running, agent_waiting, agent_retry, agent_paused, stage10_running, stage10_verify_retry, stage10_paused, stage10_sync_pending, stage10_failed, stage30_running, stage30_failed, stage200_running, stage200_failed, accepted, superseded`.
- **Experiment cell**: `NOT_STARTED, QUEUED, RUNNING, COMPLETED, FAILED_INFRA, FAILED_RESULT_VALIDATION, RETRYING, ARCHIVED`; cells `P0_s0/P3_s0` (10/30ep) and `P0_s0/P0_s1/P3_s0/P3_s1` (200ep).
- **Evidence**: `NOT_CREATED, GENERATING, LOCAL_VALIDATED, SYNC_PENDING, PUSHED, REMOTE_VERIFIED, ARCHIVED`; promotion blocked unless `evidence.ok and evidence.remote_verified`.

## 4. Measured hand-off latency (pre-hardening)

| Transition | Observed | Root cause |
|---|---:|---|
| Candidate code committed → `STAGE_STARTED` (10ep) | `15:57:36Z → 15:58:34Z` = **58 s** | synchronous live publish (git push + fetch read-back) blocks main loop; 2–3 s idle sleep |
| Gate failed → next `candidate_created` | `16:34:16Z → 16:35:09Z` = **53 s** | live publish + 3 s idle + branch checkout |
| Evidence sync complete → next candidate | C018 `15:20:55Z → 15:21:30Z` = **35 s** | same blocking live publish |
| Verify result written → evidence `SYNCED` | C019 `16:32:53Z → 16:34:16Z` = **83 s** | `_make_commit` re-read/re-hashed the complete evidence archive (338 files); push+fetch |
| `poll_agent_waiting` worst-case pickup | **≤33 s** | hard-coded `sleep(30)` + 3 s idle |
| Agent wait telemetry | **12,612 `EVOLVE_TASK_WAITING` events** out of 14,775 live events (85%) | waiting returned without sleep and main loop skipped idle sleep |
| Live branch commits during agent wait | every **25–35 s** for 38 min (73 commits) | event-triggered publish from the busy loop, each pushing the growing event log |

## 5. Defects and risk classification

### P0 — duplicate controller / state integrity / unbounded live state

**D1. Duplicate-controller guard could start a second controller while a live PID existed.**
`lifecycle.detect_live_controller()` returned `False, "pid_alive_but_no_fresh_heartbeat"` when the recorded PID was alive but the heartbeat file was older than 180 s. `main()` only checks this boolean, so a stale heartbeat was treated as permission to launch a second controller over the same `state.json` and worktree. This directly violates the no-second-controller rule.

**D2. Event-ledger append is O(file size) on every event.**
`LiveState._last_seq()` read the entire `EVENT_LOG.jsonl` (6.6–7.1 MB, 15k+ lines) for every `emit()`. During agent waiting this ran several times per second. File at audit: **7,130,279 bytes / 15,379 lines**.

**D3. Waiting busy loop + event storm.**
`maybe_run_evolve()` returned `False` while the task was pending, and `lifecycle.main()` set `stepped = True` for "not done", which skipped the idle sleep. Every iteration emitted `EVOLVE_TASK_WAITING` (and the non-fused path `POSTMORTEM_TASK_WAITING`), growing the ledger and triggering live publishes. This is a permanent CPU/disk/GitHub-traffic leak while waiting for an Agent.

### P1 — hand-off latency / reproducibility

**D4. Live publish blocks every research state transition.**
`live_maybe_publish()` called `LiveState.publish()` inline in the main loop: `git ls-remote` + in-memory commit + `git push` + `git fetch` + byte-for-byte read-back, typically 20–55 s on this network. Hand-offs waited for observability, not for science.

**D5. `_make_commit()` is O(all historical files).**
`_read_tree_files()` issued one `git cat-file` per existing file, then `hash-object` per file, on every publish. With 338 evidence files this cost ~50–75 s per evidence sync (C019 measured 83 s from result write to sync). Cost grows linearly with candidate history — a permanent slowdown.

**D6. Evidence bundle had no complete source snapshot.**
`bundle_from_result()` stored `code_sha` + `code_source_manifest_sha256` only; no source bytes. `sync_record.json` confirms C015/C019 bundles contain only `manifest.json`, `result.json`, `report.md`, per-seed matrices, diagnostics. A manifest hash alone cannot reconstruct the algorithm. Historical C015 branch is not present on `origin` (`git ls-remote` shows no `ar/C015-10ep`), so C015 is marked **historical reproducibility defect — NOT recoverable by this audit**.

**D7. Candidate branch remote resolvability is not enforced.**
`commit_candidate_changes()` creates a local commit/trial ref; no controller step pushes `ar/Cxxx-10ep` to GitHub. Remote `refs/heads/ar/C015-10ep`/`ar/C019-10ep` are absent; only evidence/live/memory and `executor/h6-autoresearch` are synced. New evidence source snapshots mitigate recovery of source bytes; remediation additionally adds `evidence_sync.publish_branch_ref()` called from `commit_candidate_changes()` with `--force-with-lease` + remote SHA verification (best effort; `SKIPPED_NO_TOKEN` if no credential). (`autoresearch-lifecycle/github_sync.py` remains a legacy branch-push watcher, last run `2026-12-22T10:24:34Z`.)

### P2 — polling / observability

**D8. `poll_agent_waiting()` 30 s fixed sleep** — up to 33 s from Agent submit to candidate commit.
**D9. `maybe_publish()` full fingerprint scan on every idle tick** — hashes all live files (≈7 MB) even when no local write occurred.
**D10. No event-log rotation** — the 7 MB ledger is included in every live snapshot commit; live branch repo has grown to 284 MB `.git`, with commits every 25–35 s during waits.

## 6. Known-risk conclusions (requested专项)

| Risk | Finding | Evidence |
|---|---|---|
| C015 source reproducibility | **Historical defect, not fixed retroactively.** Commit `7dfec3241f23` exists only in local objects; no remote branch; old bundle has no source bytes. | `git ls-remote` refs; `autoresearch-lifecycle/evidence/C015/10ep` file list |
| Gate policy version consistency | **Consistent at runtime.** `stage_config.gate_policy_version=v3_strict`; `state.gate_policy_version=v3_strict`; every candidate C010+ tagged `v3_strict`; decision ledger D0026–D0028 `v3_strict`. Legacy v1/v2 tags belong to historical candidates only. | `state.json`, `stage_config.json`, `live/decisions/candidate_gate_decisions.jsonl` |
| Dashboard / card / decision ledger | **Consistent for C019.** Live status `IMPLEMENTING_CANDIDATE/C020` matches state; card `pass=False` matches D0028 `gate_pass=False`; evidence commit `592c32ec…` matches sync record. Views are projections of `state.json`/live snapshot. | `live/LIVE/CURRENT_STATE.json`, `live/candidate_cards/C019.md`, D0028 |
| Research memory prompt visibility | **Complete.** C020 fused task embeds `CANDIDATE_HISTORY.md` (3,797 chars, includes C019), `H6_CURRENT_ARCHITECTURE.md` (2,545), `RESEARCH_CONSTITUTION.md` (3,306), `RESEARCH_KNOWLEDGE.md` (24,049); history list covers C011–C020; postmortem half has the same four memory docs. | `agents/tasks/evolve_C020_01_fe3b4aa0.json` |

## 7. What was *not* wrong (avoid unnecessary rewrites)

- Deterministic gate/strict policy and canonical evaluator chain are intact (`h6_rules.evaluate_gate`, `src/official_metrics.py`; no change).
- Evidence is required before gate decision and `record_decision` only accepts remote-verified evidence.
- Task queue claim/lease/attempt semantics are sound (atomic O_EXCL lock, token, generation, immutable output; existing tests).
- Heartbeat is written by the live controller only; 15 min stale threshold is configured; no second-controller start was accepted in this audit.
- B0 reference pairing and per-seed coverage recomputation are correct in current artifacts.

## 8. Risk rating summary

| Severity | Count | Items |
|---|---:|---|
| P0 | 3 | D1 duplicate-controller guard; D2 O(N) event seq; D3 waiting busy loop/event storm |
| P1 | 4 | D4 blocking publish; D5 O(archive) commit; D6 missing source snapshot; D7 candidate ref remote push not enforced |
| P2 | 3 | D8 30 s poll; D9 fingerprint scan; D10 no event-log rotation |

The remediation implemented on `executor/h6-infra-hardening` addresses D1–D10 (D7 via `publish_branch_ref` + evidence source snapshots; see `INFRASTRUCTURE_REMEDIATION_PLAN.md`).

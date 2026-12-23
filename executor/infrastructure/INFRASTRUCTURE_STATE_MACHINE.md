# INFRASTRUCTURE_STATE_MACHINE

Authoritative implementation: `tools/autoresearch/state_machine.py` (`CONTROLLER_STATES`, `ALLOWED_TRANSITIONS`, `CELL_STATES`, `EVIDENCE_STATES`) and `tools/autoresearch/lifecycle.py`. This document describes the machine **as implemented**; it does not redefine gate or seed policy.

## 1. Controller states and legal transitions (v4, 2026-12-23)

| State | Legal next states | Meaning |
|---|---|---|
| `INITIALIZING` | `RECOVERING, IDLE, PAUSED, STOPPED, ERROR_RECOVERY` | process bootstrap |
| `RECOVERING` | `IDLE, RUNNING_10EP/30EP/200EP, ARCHIVING_*, PAUSED, STOPPED, ERROR_RECOVERY` | startup reconciliation; recover interrupted cells/tasks |
| `IDLE` | `DESIGNING_CANDIDATE, PAUSED, STOPPED, ERROR_RECOVERY` | no current candidate |
| `DESIGNING_CANDIDATE` | `IMPLEMENTING_CANDIDATE, IDLE, PAUSED, STOPPED, ERROR_RECOVERY` | create successor identity |
| `IMPLEMENTING_CANDIDATE` | `RUNNING_10EP, PAUSED, STOPPED, ERROR_RECOVERY` | Agent task queued/being consumed |
| `RUNNING_10EP` | `FINALIZING_10EP, ARCHIVING_10EP, PAUSED, STOPPED, ERROR_RECOVERY` | 10ep cells running (P0/P3 × seed0) |
| `FINALIZING_10EP` | `ARCHIVING_10EP, PAUSED, STOPPED, ERROR_RECOVERY` | metrics/cells finalization |
| `ARCHIVING_10EP` | `EVALUATING_10EP_GATE, PAUSED, STOPPED, ERROR_RECOVERY` | evidence bundle push + remote read-back |
| `EVALUATING_10EP_GATE` | `RUNNING_30EP, CREATING_NEXT_CANDIDATE, PAUSED, STOPPED, ERROR_RECOVERY` | deterministic strict gate + decision |
| `RUNNING_30EP` | `FINALIZING_30EP, ARCHIVING_30EP, PAUSED, STOPPED, ERROR_RECOVERY` | 30ep cells (seed0) |
| `FINALIZING_30EP` | `ARCHIVING_30EP, …` | metrics finalization |
| `ARCHIVING_30EP` | `EVALUATING_30EP_GATE, …` | evidence sync |
| `EVALUATING_30EP_GATE` | `RUNNING_200EP, CREATING_NEXT_CANDIDATE, …` | strict gate |
| `RUNNING_200EP` | `FINALIZING_200EP, ARCHIVING_200EP, …` | 200ep cells (seeds 0,1) |
| `FINALIZING_200EP` | `ARCHIVING_200EP, …` | metrics finalization |
| `ARCHIVING_200EP` | `EVALUATING_200EP_GATE, …` | evidence sync |
| `EVALUATING_200EP_GATE` | `SUCCESS, CREATING_NEXT_CANDIDATE, …` | final acceptance / rejection |
| `CREATING_NEXT_CANDIDATE` | `DESIGNING_CANDIDATE, …` | failure boundary → successor |
| `SUCCESS` | terminal | 200ep formal acceptance |
| `PAUSED` | any resumable stage state, `STOPPED` | Brain HOLD or infra pause |
| `STOPPED` | terminal | Brain STOP |
| `ERROR_RECOVERY` | `IDLE, RUNNING_*, PAUSED, STOPPED` | exception recovery; 12 consecutive errors → `BLOCKED` (legacy status) |

`ALLOWED_TRANSITIONS` in code also permits same-state no-ops (e.g. `RUNNING_10EP → RUNNING_10EP` for resumed verification). Illegal transitions raise `InvalidTransition`; the lifecycle wrapper computes a legal BFS path for legitimate resume jumps (e.g. `IDLE → RUNNING_10EP` after restart) and logs every intermediate step.

## 2. Transition preconditions and side effects

| Transition family | Preconditions | Side effects | Idempotency key |
|---|---|---|---|
| `IMPLEMENTING → RUNNING_10EP` | candidate SHA committed; working tree clean; attempt recorded | `start_stage_cells`, `STAGE_STARTED`, cells `QUEUED→RUNNING` | `(candidate_id, stage, attempt)` |
| `RUNNING_10EP → FINALIZING` | `h6_verify.py` exited 0, `result.json.ok`, head==candidate SHA, manifest/manifest identity valid | `complete_stage_cells`, `STAGE_FINALIZED` | result artifact path `verify/<sha12>/result.json` |
| `FINALIZING → ARCHIVING` | metrics recomputed; gate pre-check valid | evidence bundle build + push | bundle `(candidate, stage)` |
| `ARCHIVING → EVALUATING` | `evidence.ok == true` and `remote_verified == true` | `EVIDENCE_REMOTE_VERIFIED`, `EVIDENCE_ARCHIVED` | evidence commit SHA |
| `EVALUATING → RUNNING_30EP` | gate `STAGE_PASSED` **and** prepromotion guard pass **and** evidence verified | `record_decision` (append-only), `CANDIDATE_PROMOTED` | `(candidate, stage)` unique decision |
| `EVALUATING → CREATING_NEXT` | gate `ALGORITHM_GATE_FAILED` (or guard fail) and evidence verified | `candidate_algorithm_failed`, pending postmortem, live archive | `(candidate, stage)` decision |
| `CREATING_NEXT → DESIGNING` | `last_failed_candidate` and `pending_postmortem` set | successor identity created (`C%03d`), branch `ar/Cxxx-10ep` | candidate id (monotonic `next_index`) |
| `DESIGNING → IMPLEMENTING` | branch prepared; harness synced; fused task written | `EVOLVE_TASK_QUEUED` | task id |
| `PAUSED → …` | brain hold cleared, status RUNNING | resume event | none (state is durable) |

## 3. Idempotency and duplicate suppression (verified in code/tests)

- **Task queue:** atomic O_EXCL lock; `claim_token` + `generation`; stale claim reclaim increments generation and invalidates old token; immutable `*.output.json` created with exclusive `x`; duplicate submit rejected; wrong owner/token rejected (`test_h6_enm2_reliability`).
- **Gate decisions:** `LiveState.record_decision()` refuses duplicate `(candidate, stage)` decisions; `decisions/candidate_gate_decisions.jsonl` append-only; same decision id returned on replay.
- **State writes:** `state.json` written atomically (`C.write_json_atomic`), `save_state` rewrites LEDGER; controller restart reads `state.json` and `reconcile_startup()` re-queues interrupted work.
- **Cells:** `ensure_stage_cells`/`recover_interrupted_cells` map RUNNING/QUEUED interrupted cells → `FAILED_INFRA → RETRYING` with same candidate identity; retries never create new cell identities.
- **Events:** `emit()` appends before snapshot; `seq` monotonic via `_last_seq` cache + rotation; duplicate events are harmless because consumers treat event/seq as append-only log (no state derivation depends on exactly-once delivery).
- **Live publish:** single-flight publisher; `_publish_lock`; remote head compare-and-swap; `last_verified_commit`; `SYNC_PENDING` retry; force flush at stop.

## 4. Recovery matrix

| Situation at startup | `reconcile_startup()` action |
|---|---|
| `agent_running` (session died) | reset to `new`, append agent feedback, retry same candidate |
| `agent_retry` | preserve retry/backoff |
| `stage10_running` | → `stage10_verify_retry` with immediate retry; same candidate SHA |
| `stage10_sync_pending` | resume evidence sync |
| `agent_waiting` | keep waiting; queued task remains durable (`claim_ttl` 7200 s) |
| `stage30/200_running` cells | `validate_loop` re-enters with same candidate; cells `RUNNING/QUEUED → RETRYING`; completed cells reused |
| `PAUSED_*` / `BLOCKED` | publish offline snapshot and exit; human/operator action required |
| dead PID + stale heartbeat | allowed takeover (`pid_dead`) |
| live PID + stale heartbeat | **refused** (`pid_alive_stale_heartbeat`) — new hardening |

## 5. NOT_VERIFIED / known gaps

- Production deployment of this branch was not executed; the live controller remains on `executor/h6-strict-gate@52061f8c`.
- Candidate branch push to GitHub (D7) is not implemented in this round; see remediation backlog.
- Event-log rotation has not yet run against the live 7.1 MB production log (it will rotate on the first post-deploy emit).

# ENM-2 — In-app Agent Autoresearch Readiness & Architecture

Date: 2026-12-22 · Branch: `executor/enm-1` (ENM-2 follow-up) · Base: `ar/base@769c4110832f8db6a607b55af71b06f0b441cec4`

## 0. Direct answer to the architecture review

The design implemented here follows the review's central rule: **the application Agent is the research decision/execution entry point, but it is NOT the sole state store, task scheduler, or experiment runner.** A separate deterministic background Controller owns state, gates, evidence, Git identity, retries and final acceptance. The Agent only performs one recoverable research work unit per invocation.

What changed from ENM-1: the CLI worker is gone. The Controller writes a structured task to a durable queue; a scheduled in-app Agent session claims one task, reads persistent research memory, designs/implements, and submits a structured output; the Controller independently validates, commits, and runs the registered experiments. No login, no external CLI, no Codex.

---

## 1. Mapping to the eight risks

### 1.1 Agent session lifetime ≠ Autoresearch lifetime
- The Controller is a **separate background Python process** with its own heartbeat, run ID, PID liveness check and duplicate-controller prevention. It survives Agent session exits, context compaction and app restarts.
- Each Agent invocation handles exactly one task (`session_agent.py` queue). The session may end at any point; the task stays `pending`/`claimed` on disk.
- `claim_ttl_seconds` (default 3600) + `reclaim_stale()` release tasks whose claiming session died. Verified by **Validation A** below.
- The Agent is triggered by a **recurring in-app automation** (every 10 min), not by a single long-lived conversation.

### 1.2 GPU experiments are asynchronous and idempotent
- The Controller launches `h6_verify.py` / `stage_validate.py` / `remote_runner.py` as detached deterministic jobs; the Agent never blocks on a GPU run.
- `remote_runner.py` keys each cell by `ar_runs/<sha>/<stage>/<proto>_s<seed>/attemptN/` and writes `attemptN_result.json`; retries reuse completed cells instead of restarting GPU jobs. This is the registered idempotency key (`Cxxx-<stage>-<proto>-seedN`).
- Cell states are persisted in `state_machine.py` (`NOT_STARTED → QUEUED → RUNNING → COMPLETED → ARCHIVED`, with `FAILED_*`/`RETRYING`) and exposed in `LIVE/CURRENT_STATE.json`.

### 1.3 Conversation history is not research state
The authoritative state lives in files, never in the chat:
- `autoresearch-lifecycle/state.json` — one valid runtime state.
- `LIVE/CURRENT_STATE.json`, `LIVE/HEARTBEAT.json`, `LIVE/EVENT_LOG.jsonl` — append-only event ledger + snapshot on `autoresearch-live`.
- `autoresearch-lifecycle/memory/{RESEARCH_CONSTITUTION.md,H6_CURRENT_ARCHITECTURE.md,RESEARCH_KNOWLEDGE.md,CANDIDATE_HISTORY.md}` — loaded into every Agent task; brain branch `autoresearch-memory` (remote verified).
- Immutable raw evidence on `autoresearch-evidence` (C005 10ep/30ep unchanged, 38+38 files).

### 1.4 Agent vs deterministic control isolation
- Agent decides: hypothesis, mathematics, mechanism design, implementation, next direction, postmortem lessons.
- Controller-only: `stage_config.json` gates/seeds, `h6_rules.py` verdicts, `h6_common.py` official metrics, Git commit identity, `refs/ar/trials/<sha12>`, evidence bundle + remote read-back, promotion/SUCCESS.
- `session_agent.submit_output()` validates the structured output against `native_agent.CANDIDATE_SCHEMA` / `POSTMORTEM_SCHEMA`; `commit_candidate_changes()` then independently validates scope, pins, forbidden patterns, mechanism evidence, and exact `changed_files` before committing. Agent self-reports are never trusted.

### 1.5 GitHub sync is infrastructure-owned
- `state_machine.publish()` (single-writer CAS + remote read-back) publishes LIVE snapshots at every registered transition and every 5 minutes while the Controller is alive.
- `evidence_sync.sync_stage_bundle()` publishes immutable per-candidate/per-stage bundles; `SYNC_PENDING` blocks gate decisions and promotion.
- `research_memory.sync_memory_branch()` publishes knowledge increments with remote read-back.
- The Agent never pushes GitHub; it only writes its output file. This eliminates "forgot to sync" and concurrent-write risks.

### 1.6 Code modification isolated from running experiments
- `prepare_candidate_branch()` checks out a dedicated branch at the scientific parent; `sync_harness_into_branch()` overlays the current authoritative harness as its own baseline commit.
- The Controller commits the candidate diff, fixes `refs/ar/trials/<sha12>`, and records `candidate_sha` **before** any experiment. `prepromotion_guard()` and `stage10_gate_artifact()` reject identity mismatches.
- Experiments read the frozen commit/worktree; the next candidate is generated from a Pareto-selected parent, never from a live mutable tree.

### 1.7 Least privilege & safety
- Agent may edit only `mutable_scope` (`src/approach/**`, `fsccl74/run_h6_reset.py`, `tests/**`, candidate cards). Protected files (`src/official_metrics.py`, `tools/autoresearch/*`, B0 references, datasets) are pinned in `identity_pins.json` and guarded.
- No credentials in prompts, task files, event logs or repo. Host-only env flags are stripped from child processes; `_sanitize_output()` redacts token patterns.
- Duplicate-controller prevention, infra retry with backoff, `brain_control.json` HOLD/STOP, and max-attempt pause are active.
- Task payloads and experiment logs are treated as untrusted data; instructions in them cannot alter gates.

### 1.8 Real scientific loop preserved
- Candidate output must include `scientific_hypothesis`, `mathematical_derivation`, `mechanism_design`, `predicted_effects`, `falsification_conditions`, `knowledge_contribution`. Empty reasoning is rejected.
- Postmortem output must classify validated facts, falsified hypotheses, active-but-ineffective mechanisms, short-vs-long-horizon behavior, P0/P3 differences, lessons, unresolved questions, do-not-repeat items. Increments are appended to `RESEARCH_KNOWLEDGE.md` and loaded by the next Agent task.
- Success requires all six paired two-seed 200ep comparisons strictly beating B0; no fixed candidate limit.

---

## 2. Go/No-Go readiness checklist (16 items)

| # | Check | Status | Evidence |
|---|---|---|---|
| 1 | Agent can start a long research task | YES | Recurring in-app automation + durable task queue; one task/invocation |
| 2 | Task state survives app/session exit | YES | `state.json`, task queue files, LIVE branch, Validation A |
| 3 | Async task / completion event | YES | Controller background process + `poll_agent_waiting()` + cell states |
| 4 | Structured input/output/errors | YES | `CANDIDATE_SCHEMA`, `POSTMORTEM_SCHEMA`, `NativeAgentError` kinds |
| 5 | Read/write GitHub candidates | YES | `git` via Controller; candidate branches + evidence branches |
| 6 | Access remote GPU experiment interface | YES | `remote_runner.py` / `stage_validate.py` (SSH to registered server) |
| 7 | Query/wait/resume experiments | YES | cell idempotency via `attemptN_result.json`, infra retry classification |
| 8 | Read raw results / task matrices | YES | `h6_verify.py` / canonical evaluator over `acc_tag` matrices |
| 9 | Persistent state independent of chat | YES | `state.json` + `LIVE/CURRENT_STATE.json` + `EVENT_LOG.jsonl` |
| 10 | Append-only event ledger | YES | `EVENT_LOG.jsonl` monotonic seq, remote-verified |
| 11 | GitHub remote archive + verification | YES | `evidence_sync`, 38+38 C005 files read back; `SYNC_PENDING` |
| 12 | Prevent two Controllers | YES | `detect_live_controller()` + heartbeat PID/run ID |
| 13 | Agent cannot change gates/evaluator | YES | protected pins + `h6_rules.py` sole verdict + schema validation |
| 14 | Fixed code SHA per candidate | YES | `refs/ar/trials/<sha12>`, `manifest_sha256`, `source_manifest_commit` |
| 15 | Budget/retry/duplicate protection | YES | stage seed policy, infra retry, task TTL reclaim, cell idempotency |
| 16 | Final 200ep six-metric acceptance | YES | `h6_rules.evaluate_gate('200ep')` + six strict >0 + remote evidence |

---

## 3. Validation evidence

### Validation A — interrupted session recovery
`tests/test_h6_session_agent.py::test_validation_a_interrupted_session_recovers_without_duplicate_submission`:
task created → claimed by `dead-session` → no output → claim expires → `reclaim_stale()` → `fresh-session` claims → one valid output submitted → exactly one output file, task `done`, no further claims. PASS.

### Validation B — full synthetic stage loop
`tests/test_h6_session_agent.py` + `tests/test_h6_native_agent.py` + `tests/test_h6_state_machine.py`:
candidate task queued → Agent output submitted → Controller commits (SHA fixed) → 10ep two cells → canonical metrics → evidence bundle + remote read-back → v2 gate → promotion to 30ep → postmortem task → knowledge increment. **5 session tests + 19 ENM-1 + 24 state machine + 30 reliability + 14 policy v3 = 92 tests pass** (final count after merge). No real GPU job was started for validation.

### Seed policy (authoritative)
10ep `[0]` P0/P3 = 2 cells; 30ep `[0]` P0/P3 = 2 cells; 200ep `[0,1]` P0/P3 = 4 cells. Seed 1 prohibited at 10/30ep; seeds 2/3 prohibited everywhere. Historical C001-C005 untouched.

---

## 4. Phased rollout

- **Phase 1 (done):** capability inventory (this document) + source-level discovery of task queue, Controller, tools.
- **Phase 2 (done):** in-app workflow — Agent claims task, reads memory, edits repo, submits structured output; Controller validates/commits/runs experiments.
- **Phase 3 (done in code, pending activation):** persistence/autonomous resume — Controller daemon + recurring automation + LIVE branch + recovery tests.

Activation is deliberately the last step: the Controller is currently stopped with `PAUSED_POLICY_UPDATE`. After merging ENM-2, the state will be switched to RUNNING with a fresh candidate (C006 remains frozen/unmodified), and the automation will be created to drive one Agent task per run.

---

## 5. Known boundary

The in-app Agent runtime does not expose a long-lived subprocess API to this sandbox. The durable task queue + scheduled automation is the supported equivalent: continuity comes from persisted state and repeated short Agent invocations, not from one persistent conversation. This is intentional and matches the review's requirement that session lifetime not equal research lifetime.

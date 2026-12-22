# H6 Autoresearch — Executor-native Migration (ENM-1) Report

Date: 2026-12-22 · Branch: `executor/enm-1@1247a753f1dcbb79543db622adef2a20d77327f1` · Merged into `ar/base@4d3a216349584325f0ea3376143d8fd63c95a666` (PR #70) · Base before migration: `ar/base@57f826f763d6a48c18a377cb2b3a42a7fd0bc6eb`

## 0. Executive summary

ENM-1 replaces **only the Codex-specific agent invocation layer** of H6 Autoresearch. The controller, state machine, seed policy, gates, canonical evaluator, remote evidence sync, live status panel and persistent scientific memory are preserved.

After migration the controller invokes the Executor's own headless Agent CLI (`codebuddy -p --output-format json --json-schema ...`) through a thin adapter (`tools/autoresearch/native_agent.py`). The Agent performs scientific reasoning and candidate implementation; the Controller owns Git identity, experiment scheduling, gates, evidence, retries and final acceptance. No Codex CLI, `codex exec`, Codex Goals, Codex session hooks or Codex credits are required.

**Honest capability boundary (see §2):** the bundled native CLI exists and implements the required headless structured protocol, but a standalone process launched from this shell currently fails at-rest credential decryption (`Authentication required. Please use /login`), because the desktop session's encrypted auth snapshot is not handed over to detached CLI processes. The adapter therefore classifies this as `AGENT_AUTH_REQUIRED` and pauses the controller safely (`PAUSED_AGENT_BLOCKED`) instead of misclassifying it as an algorithm failure. Once the host provides a usable CLI auth handover (or an equivalent executable implementing the same contract via `H6_NATIVE_AGENT_BIN` / `native_agent.bin`), the research loop resumes with no code change.

---

## 1. Codex dependency map (PART I.1)

### Codex-specific — REMOVED from `tools/autoresearch/lifecycle.py`
| Component | Original role | ENM-1 disposition |
|---|---|---|
| `SKILL_CLI` (`~/.agents/skills/codex-autoresearch/scripts/autoresearch.py`) | inner background controller entry | removed |
| `run_skill`, `run_skill_async`, `skill_status`, `read_events`, `verify_command` | `codex exec` process launch, goal JSON, events polling | removed |
| `GOAL_TEMPLATE`, `codex_bin`, `--codex-bin`, Codex goals/session hooks | worker prompt + CLI flags | removed |
| `launch_stage10`, `stop_and_archive_for_promotion`, `poll_stage10`, `ensure_inner_controller`, `archive_inner_run`, `_heartbeat_loop` inner-controller resurrection | inner Codex search loop management | replaced by `run_agent_candidate` / `run_stage10_verification` / `_archive_and_complete_stage10` |
| `stage_config.json:codex_bin` | Codex binary path | removed; replaced by `native_agent` / `agent_policy` / `research_memory` |

### Reusable — REUSE_UNCHANGED / REUSE_WITH_ADAPTER
| Component | Disposition |
|---|---|
| `h6_rules.py` (v2 gates, seed policy, reports, Pareto, failure classification) | REUSE_UNCHANGED |
| `h6_verify.py` (10ep canonical verify, seed0 projection) | REUSE_UNCHANGED |
| `h6_guard.py` (pins, scope, forbidden patterns, mechanism evidence) | REUSE_UNCHANGED (used by `validate_candidate_diff`) |
| `h6_common.py` (git, manifest, official metrics, pid_alive) | REUSE_UNCHANGED |
| `stage_validate.py`, `remote_runner.py` (30ep/200ep deterministic measurement) | REUSE_UNCHANGED |
| `evidence_sync.py` (immutable evidence branch + remote read-back) | REUSE_UNCHANGED (+ `on_progress` hook from v4) |
| `state_machine.py` (v4 controller/cell/evidence states, event log, live branch) | REUSE_UNCHANGED |
| `lifecycle.py` (outer controller skeleton, `validate_loop`, `prepromotion_guard`, `pick_next_from_failure`, `consider_checkpoint`, live sync) | MODIFY (Codex blocks removed, native loop inserted) |
| `stage_config.json` | MODIFY (seed/gates/harness pins unchanged; native agent + memory config added) |
| `identity_pins.json` | MODIFY (refresh hashes for protected files) |

### NEW_COMPONENT_REQUIRED
- `tools/autoresearch/native_agent.py` — thin structured CLI adapter, prompt builders, schemas, timeout/auth/error classification, transcript archiving.
- `tools/autoresearch/research_memory.py` — four persistent scientific memory documents + append-only knowledge increments + remote-verified `autoresearch-memory` branch.
- `tests/fake_native_agent.py`, `tests/test_h6_native_agent.py` — synthetic CPU-only fixtures.

---

## 2. Executor-native Agent runtime capability assessment (PART I.2)

Discovered from the live host (no credentials printed or stored in repo):

- **Binary:** bundled WorkBuddy CLI at
  `C:/Users/13219/AppData/Local/Programs/WorkBuddy/versions/5.13.2/resources/app.asar.unpacked/cli/bin/codebuddy`
  (Node wrapper; bundled Node also discovered under `~/.workbuddy/binaries/node/versions/*` and `.../cli/node.exe`).
- **Invocation:** headless `-p` with prompt on stdin, `--output-format json`, `--json-schema`, `--permission-mode`, `--dangerously-skip-permissions`, `--max-turns`, `--model`, `--setting-sources`, `--strict-mcp-config --mcp-config`, `--add-dir`, `--session-id` / `--resume`.
- **Capabilities confirmed by CLI schema:** repository file read/write, shell tool execution, Git/GitHub access, long-running tasks, structured JSON output, session resume, streaming/progress events (`--output-format json` event stream), tool and model configuration via host settings.
- **Error/timeout handling:** `subprocess` timeout + Windows process-tree kill (`taskkill /T /F`) → `AGENT_TIMEOUT`; auth markers (`Authentication required`, `Please use /login`, etc.) → `AGENT_AUTH_REQUIRED`; non-zero exit → `AGENT_EXIT_ERROR`; unparseable/invalid structured output → `AGENT_PROTOCOL_ERROR` / `AGENT_OUTPUT_INVALID`. All retry the **same candidate**, never becoming an algorithm failure.
- **Credentials:** inherited from host environment only; never written to repository files, prompts, event logs or records. `native_agent._sanitize_output` redacts `x-access-token:`, `Bearer` and `sk-` patterns before archiving.
- **Current blocker (standalone headless invocation):** desktop auth snapshot `~/.workbuddy/auth/workbuddy-desktop.info` stores encrypted `accessToken`/`refreshToken`; the detached CLI cannot obtain the at-rest decryption key (`category=missing-key`), so `-p` exits with `Authentication required. Please use /login`. This is a **host auth handover issue**, not an adapter or algorithm defect. Adapter supports `H6_NATIVE_AGENT_BIN`, `CODEBUDDY_AUTH_TOKEN` / `CODEBUDDY_AUTH_SNAPSHOT_PATH` when supplied by the host; no secret is hardcoded.

---

## 3. Target architecture (PART II)

```mermaid
flowchart LR
  Brain[Research Brain<br/>HOLD/STOP + scientific judgment]
  Agent[Layer A: Research Executor<br/>native_agent.py: hypotheses, math,<br/>implementation, postmortem]
  Ctrl[Layer B: Autoresearch Controller<br/>lifecycle.py + state_machine.py<br/>state/Git/gates/retries/final acceptance]
  Runner[Layer C: Experiment Runner<br/>h6_verify.py / stage_validate.py<br/>remote_runner.py + GPU server]
  Evidence[Layer D: Evidence & Research Memory<br/>autoresearch-live / autoresearch-evidence<br/>autoresearch-memory]
  Brain -->|brain_control.json| Ctrl
  Brain <-->|GitHub observation| Evidence
  Ctrl -->|structured task + memory| Agent
  Agent -->|structured output + working tree| Ctrl
  Ctrl -->|registered cells| Runner
  Runner -->|canonical result + acc_tag matrices| Ctrl
  Ctrl -->|verified bundles / events / snapshots| Evidence
  Ctrl -->|lessons| Agent
```

**Authority split:** Agent decides research (hypotheses, mathematics, mechanism design, code, next direction); Controller decides process (budget, seed, protocol, gates, Git identity, evidence, retries, acceptance). The Agent can neither change `stage_config.json` gates nor declare success; only a Controller-verified canonical artifact can produce a verdict.

---

## 4. Native Agent invocation contract (PART III)

### Task input (prompt assembled by `build_candidate_prompt` / `build_postmortem_prompt`)
- `run_id`, `candidate_id`, `parent_candidate`, `parent_sha`, `direction_id` / `direction_name`, `branch`, `worktree`, `failure_context`.
- Four persistent memory files (`RESEARCH_CONSTITUTION.md`, `H6_CURRENT_ARCHITECTURE.md`, `RESEARCH_KNOWLEDGE.md`, `CANDIDATE_HISTORY.md`), compact candidate history, current state summary, authoritative gate/seed table.
- Non-negotiable constraints: no task_id / task-position / future info / old-sample replay / protocol-specific manual parameters; no GPU training by Agent; no edits to protected harness/evaluator files; candidate card with `<!-- H6_MECHANISM_EVIDENCE {...} -->`.
- Structured JSON schema passed via `--json-schema`.

### Candidate output (required fields)
`candidate_id`, `status=IMPLEMENTATION_READY`, `scientific_hypothesis`, `mathematical_derivation`, `mechanism_design`, `predicted_effects{P0,P3,long_horizon}`, `falsification_conditions`, `implementation_summary`, `changed_files`, `verification_plan`, `knowledge_contribution{validated_facts,new_hypotheses,unresolved_questions,do_not_repeat}`, `research_notes`.
Controller additionally validates: scope paths, `src/approach/` change, forbidden patterns on added lines, protected identity pins, exact `changed_files` match with working-tree diff, candidate card mechanism evidence (hypothesis + activation/effect counters + falsifier). Rejected diffs are archived as `.patch`/`.errors.json` and the working tree is reset before retry.

### Postmortem output (after algorithm failure)
`candidate_id`, `stage`, `verdict`, `analysis_summary`, `validated_facts`, `falsified_hypotheses`, `active_but_ineffective_mechanisms`, `short_vs_long_horizon`, `protocol_differences`, `lessons`, `unresolved_questions`, `recommended_next_directions`, `do_not_repeat`.
Validated increments are appended to `RESEARCH_KNOWLEDGE.md` (idempotent, append-only) and published, with remote read-back, to `autoresearch-memory`.

### Artifacts per invocation
`autoresearch-lifecycle/agents/<candidate>/<kind>_attemptNN/{prompt.txt,record.json,stdout.log,stderr.log,output.json}` — sanitized; session ID recorded for resume; binary + version recorded for execution identity.

---

## 5. Controller state machine & seed configuration (PART VI–VII)

- Reuses v4 `state_machine.py` (explicit Controller / Cell / Evidence states, append-only monotonic `EVENT_LOG.jsonl`, heartbeat freshness + `STALE` after 15 min, 5-min live publish, single-writer CAS, remote read-back, `brain_control.json` HOLD/STOP).
- Native loop transitions: `DESIGNING_CANDIDATE` → `IMPLEMENTING_CANDIDATE` → `RUNNING_10EP` → `FINALIZING_10EP` → `ARCHIVING_10EP` → `EVALUATING_10EP_GATE` → `RUNNING_30EP` / `CREATING_NEXT_CANDIDATE` → postmortem → next candidate; `30ep`/`200ep` follow the same finalize → archive → gate → decision ordering in `validate_loop`.
- Authoritative seed policy (`stage_config.json`, unchanged): `10ep [0]` (P0_s0, P3_s0), `30ep [0]` (P0_s0, P3_s0), `200ep [0,1]` (P0_s0, P0_s1, P3_s0, P3_s1). No seed1 at 10/30ep; no seed2/3 anywhere.
- Gates: v2 screening at 10ep/30ep; strict six-metric two-seed mean at 200ep; catastrophic-degradation protection retained; `SYNC_PENDING` blocks promotion and gate decisions.

---

## 6. Migration safety, historical continuity & C006 (PART IX)

No running controller was killed: prior state was already `PAUSED_POLICY_UPDATE` with no active GPU experiment, PID 77372 stopped deliberately during the v3 policy update, `github_sync.py` watcher excluded from controller identity.

- C005 10ep/30ep evidence bundles on `autoresearch-evidence` (`4548e75405e5…` / `7ba6945644a3…`, 38 files each) untouched; C005 30ep remains read-only recovered, not rerun.
- C006 unfinished branch `ar/C006-10ep@f5ea221` preserved, not discarded.
- `adopt_existing_candidate()` implements safe resumption: checks out the existing branch, overlays the current authoritative controller harness as its own baseline commit (`harness_synced_to_candidate`), validates the cumulative candidate diff against the recorded `scope_base_sha` / `parent_sha`, fixes the new trial ref, and enters 10ep verification **without** making a new Agent design call. The original C006 commit stays reachable and unchanged.

---

## 7. Verification (PART X)

Synthetic CPU-only fixtures (no GPU, no network, no real model call) in `tests/test_h6_native_agent.py` (18 tests) plus v4 state-machine (24), reliability (30) and policy-v3 (14) suites. Coverage:

1. Native agent discovery & version probe; headless CLI invocation contract.
2. Structured input prompt (memory files, constraints, gates, history) and structured output validation (fact/derivation/reasoning fields required).
3. Timeout / auth-required / exit error / invalid JSON / invalid schema / invalid output classification and process-tree cleanup.
4. Repository read/write permissions and clean-tree restoration on rejection.
5. Git commit identity: Controller commits, self-reported `candidate_commit` ignored, `refs/ar/trials/<sha12>` fixed.
6. Candidate lifecycle: `new → agent_running → stage10_running → stage30_running` / failure archive.
7. Stage seed mapping (2 cells at 10ep, 4 at 200ep) and gate calculation (v2 + strict final).
8. Experiment completion accounting (cell states QUEUED/RUNNING/COMPLETED/ARCHIVED).
9. GitHub event synchronization, local bare remote push and byte-level read-back (`autoresearch-evidence`, `autoresearch-live`, `autoresearch-memory`).
10. Controller restart recovery / interrupted-agent retry / duplicate-controller prevention.
11. Infrastructure retry does not replace candidate or re-invoke Agent.
12. Algorithm failure → evidence archive → postmortem knowledge increment → next candidate.
13. Final acceptance enforcement: only all six positive + remotely verified evidence can emit SUCCESS.

**Final test result (2026-12-22 11:40 UTC):** `python -m unittest tests.test_h6_native_agent tests.test_h6_state_machine tests.test_h6_autoresearch_reliability tests.test_h6_policy_v3` → **Ran 86 tests in 287.778s — OK** (18 ENM-1 + 24 v4 state machine + 30 reliability + 14 policy v3). Synthetic CPU fixtures only; no GPU experiment, no network, no real model call.

### Exact changed files (PR #70, commit `1247a753f1dc`)
- Added: `tools/autoresearch/native_agent.py`, `tools/autoresearch/research_memory.py`, `tests/fake_native_agent.py`, `tests/test_h6_native_agent.py`, `research/h6_autoresearch/ENM1_MIGRATION_REPORT_20261222.md`.
- Modified: `tools/autoresearch/lifecycle.py`, `tools/autoresearch/stage_config.json`, `tools/autoresearch/identity_pins.json`, `tools/autoresearch/h6_guard.py` (docstring), `tools/autoresearch/h6_verify.py` (docstring), `tools/autoresearch/WORKER_GUIDE.md`, `AGENTS.md`, `research/h6_autoresearch/CONTINUOUS_AUTORESEARCH_MANDATE.md`.

---

## 8. Current Autoresearch state after migration

- Main runtime state (`autoresearch-lifecycle/state.json`) remains `PAUSED_POLICY_UPDATE`, `current_candidate=C006` (`paused_policy_update`, branch `ar/C006-10ep@f5ea221`); **no new algorithm candidate was started** during migration, as required by PART XI.
- Live observation branch `autoresearch-live` continues to expose the last known synchronized state; heartbeat is `MISSING/STALE` while the controller is stopped.
- **Safe resume status:** C006 can safely resume via `resume_existing=true` + `adopt_existing_candidate()`, but the native Agent must first have a working host auth handover; otherwise the controller will start, publish an honest live snapshot, and immediately enter `PAUSED_AGENT_BLOCKED` (`AGENT_AUTH_REQUIRED`) without altering historical evidence.

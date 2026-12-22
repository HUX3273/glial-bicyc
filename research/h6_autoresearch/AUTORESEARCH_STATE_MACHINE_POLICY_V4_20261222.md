# Autoresearch State Machine, GitHub Observability & Synchronization Timing Policy v4

Effective 2026-12-22. Extends and merges with policy v3 (stage-dependent seed
budget + mandatory remote-verified evidence sync); supersedes the earlier
"sync at round end" practice. `tools/autoresearch/stage_config.json`
(`live_policy`, `evidence_policy`, `stage_seed_policy`) and
`tools/autoresearch/state_machine.py` are the single sources of truth.

## 1. Three independent state dimensions

| dimension | values | where recorded |
|---|---|---|
| Controller | `INITIALIZING, RECOVERING, IDLE, DESIGNING_CANDIDATE, IMPLEMENTING_CANDIDATE, RUNNING_10EP, FINALIZING_10EP, ARCHIVING_10EP, EVALUATING_10EP_GATE, RUNNING_30EP, FINALIZING_30EP, ARCHIVING_30EP, EVALUATING_30EP_GATE, RUNNING_200EP, FINALIZING_200EP, ARCHIVING_200EP, EVALUATING_200EP_GATE, CREATING_NEXT_CANDIDATE, SUCCESS, PAUSED, STOPPED, ERROR_RECOVERY` | `LIVE/CURRENT_STATE.json.controller_status`, `EVENT_LOG.jsonl` |
| Experiment cell | `NOT_STARTED, QUEUED, RUNNING, COMPLETED, FAILED_INFRA, FAILED_RESULT_VALIDATION, RETRYING, ARCHIVED` | `cand.cells[stage][P0_s0...]`, `CURRENT_STATE.cells` |
| Evidence | `NOT_CREATED, GENERATING, LOCAL_VALIDATED, SYNC_PENDING, PUSHED, REMOTE_VERIFIED, ARCHIVED` | `CURRENT_STATE.evidence_sync_status`, `evidence_archive`, `EVENT_LOG.jsonl` |

The dimensions are independent: an experiment cell can be `COMPLETED` while
the stage evidence is still `SYNC_PENDING`. Transitions are validated against
explicit tables in `state_machine.py` (`ALLOWED_TRANSITIONS`,
`CELL_TRANSITIONS`, `EVIDENCE_TRANSITIONS`); invalid transitions raise
`InvalidTransition` in the module and are logged (never silently accepted) by
the lifecycle controller.

### Controller transition diagram

```mermaid
stateDiagram-v2
    [*] --> INITIALIZING
    INITIALIZING --> RECOVERING: controller start (RUNNING)
    INITIALIZING --> PAUSED: paused state
    INITIALIZING --> SUCCESS: already accepted
    RECOVERING --> IDLE
    IDLE --> DESIGNING_CANDIDATE: pick next / create candidate
    DESIGNING_CANDIDATE --> IMPLEMENTING_CANDIDATE
    IMPLEMENTING_CANDIDATE --> RUNNING_10EP: launch inner loop (P0/P3 x seed0)
    RUNNING_10EP --> FINALIZING_10EP: trial passes screening gate
    FINALIZING_10EP --> ARCHIVING_10EP: metrics + cells finalized
    ARCHIVING_10EP --> EVALUATING_10EP_GATE: evidence remote-verified
    ARCHIVING_10EP --> ARCHIVING_10EP: SYNC_PENDING retry (no promotion)
    EVALUATING_10EP_GATE --> RUNNING_30EP: STAGE_PASSED + decision recorded
    EVALUATING_10EP_GATE --> CREATING_NEXT_CANDIDATE: ALGORITHM_GATE_FAILED
    RUNNING_30EP --> FINALIZING_30EP: validation complete
    FINALIZING_30EP --> ARCHIVING_30EP
    ARCHIVING_30EP --> EVALUATING_30EP_GATE: evidence remote-verified
    EVALUATING_30EP_GATE --> RUNNING_200EP: STAGE_PASSED + decision recorded
    EVALUATING_30EP_GATE --> CREATING_NEXT_CANDIDATE: failed / archived
    RUNNING_200EP --> FINALIZING_200EP
    FINALIZING_200EP --> ARCHIVING_200EP
    ARCHIVING_200EP --> EVALUATING_200EP_GATE: evidence remote-verified
    EVALUATING_200EP_GATE --> SUCCESS: all six 2-seed mean deltas > 0
    EVALUATING_200EP_GATE --> CREATING_NEXT_CANDIDATE: failed / archived
    CREATING_NEXT_CANDIDATE --> DESIGNING_CANDIDATE
    RUNNING_10EP --> RUNNING_10EP: INFRA retry (same candidate/cell)
    RUNNING_30EP --> RUNNING_30EP: INFRA/validation retry (same candidate/cell)
    RUNNING_200EP --> RUNNING_200EP: INFRA/validation retry (same candidate/cell)
    RUNNING_10EP --> PAUSED: brain HOLD
    RUNNING_30EP --> PAUSED: brain HOLD
    RUNNING_200EP --> PAUSED: brain HOLD
    PAUSED --> IDLE: brain HOLD cleared
    RUNNING_10EP --> ERROR_RECOVERY: controller exception
    ERROR_RECOVERY --> IDLE
    INITIALIZING --> STOPPED: brain STOP
    PAUSED --> STOPPED: brain STOP
    SUCCESS --> [*]
    STOPPED --> [*]
```

Cell transitions: `NOT_STARTED -> QUEUED -> RUNNING -> COMPLETED -> ARCHIVED`;
failures go `RUNNING/QUEUED -> FAILED_INFRA | FAILED_RESULT_VALIDATION ->
RETRYING -> QUEUED/RUNNING` (same candidate, same protocol/seed cell identity).
Evidence transitions: `NOT_CREATED -> GENERATING -> LOCAL_VALIDATED -> PUSHED ->
REMOTE_VERIFIED -> ARCHIVED`, with `SYNC_PENDING` reachable from any in-flight
state and retry returning through local-validation/push.

## 2. Mandatory ordering per stage

1. Queue / start required cells and emit `CELL_QUEUED` / `CELL_STARTED` BEFORE
   launching the measurement batch (records are written before the process).
2. Run the measurement (all required protocols/seeds per stage).
3. On a valid artifact: `FINALIZING_<stage>` -> canonical metrics/coverage
   computed -> each cell `COMPLETED` -> event `STAGE_FINALIZED`.
4. `ARCHIVING_<stage>`: generate complete evidence bundle -> local consistency
   validation (`LOCAL_VALIDATED`) -> commit/push to `autoresearch-evidence`
   (`PUSHED`) -> remote read-back byte verification (`REMOTE_VERIFIED`) ->
   `ARCHIVED` + `experiments/<CID>/<stage>/summary.json`.
5. Only after `ARCHIVED`: `EVALUATING_<stage>_GATE`, call the gate evaluator
   (recomputed after verification), append the decision to
   `decisions/candidate_gate_decisions.jsonl`, emit `GATE_PASSED`/`GATE_FAILED`.
6. Only after the decision is recorded: promote (`RUNNING_30EP`/`RUNNING_200EP`),
   accept (`SUCCESS` + `decisions/final_acceptance.json`), or archive the failed
   candidate (`CREATING_NEXT_CANDIDATE`).
7. A stage whose evidence is `SYNC_PENDING` never promotes, never accepts and
   never triggers next-candidate creation; it retries the same bundle (local
   artifacts preserved) until verified.

`record_decision` structurally refuses to append a gate decision unless the
evidence record is `ok=true` and `remote_verified=true` (historical recovered
decisions are explicitly flagged `historical=true`, with `evidence_present`
recorded and never represented as a live verified pass).

## 3. Failure classification (unchanged from v2/v3, kept distinct)

| event | handling |
|---|---|
| candidate fails gate | archive full results, next candidate (`ALGORITHM_GATE_FAILED`) |
| GPU/process/network interruption | retry same candidate + same cell identity with backoff (`INFRA_RETRYING` / `FAILED_INFRA -> RETRYING`) |
| evaluator/matrix/manifest/metric inconsistency | result-validation failure, retry the validation path (`FAILED_RESULT_VALIDATION`) — never algorithm failure |
| GitHub push/read-back failure | `SYNC_PENDING`, retry, local evidence kept |
| SHA / seed / protocol / budget mismatch | `IDENTITY_INVALID`, result quarantined, never used for promotion |
| all six 200ep two-seed mean deltas > 0 | `SUCCESS`; only here does the loop terminate |

## 4. Synchronization timing

Event-driven on the live branch (`autoresearch-live`) plus a 5-minute heartbeat:

* Controller startup/recovery/takeover; candidate creation; trial/code commit;
  every cell queued/started/completed/failed/retrying/archived; every stage
  finalized; gate evaluated/passed/failed; decision recorded; candidate
  archived/promoted; final acceptance; brain hold/stop/resume; exceptions.
* Every event is appended to `LIVE/EVENT_LOG.jsonl` (monotonic `seq`, unique
  `event_id`, UTC, `controller_run_id`, candidate, stage, protocol/seed/cell,
  `code_sha`, `evidence_commit`, `outcome`, `error`, `details`) BEFORE the
  `CURRENT_STATE` snapshot is updated; `EVENT_LOG.jsonl` is append-only
  (restored logs are only extended, never rewritten).
* `HEARTBEAT.json` is written by the live controller every 30 s and published
  at least every 300 s (`heartbeat_publish_seconds`). The heartbeat is never
  refreshed by a dead process or by an offline CLI snapshot. Readers classify
  age > 900 s (`heartbeat_stale_seconds`) as `STALE`; missing as `MISSING`.
* Publish uses in-memory git trees (no worktree/HEAD mutation), a single-writer
  lock plus remote compare-and-swap check (a moved remote branch raises a
  conflict instead of overwriting), non-force push and a fetch + byte
  comparison of every published file. Failure leaves local files intact, marks
  `live_sync_pending=true` / `live_sync_status=SYNC_PENDING`, emits
  `LIVE_SYNC_PENDING` once, retries every 30 s and emits `LIVE_SYNC_VERIFIED`
  when recovered.

## 5. GitHub live observation interface

Branch **`autoresearch-live`**, root **`research/h6_autoresearch/`**:

```
research/h6_autoresearch/
├── LIVE/
│   ├── CURRENT_STATE.json      current snapshot (controller/candidate/cells/evidence)
│   ├── HEARTBEAT.json          live heartbeat (written by live controller only)
│   ├── EVENT_LOG.jsonl         append-only event ledger
│   └── CURRENT_CANDIDATE.md    current candidate one-pager
├── AUTORESEARCH_STATUS.md      human-readable dashboard for Research Brain
├── candidate_cards/<CID>.md    candidate card (hypothesis, cells, gates, trials)
├── experiments/<CID>/<stage>/  summary.json + report.md (index to immutable evidence)
├── decisions/
│   ├── candidate_gate_decisions.jsonl   append-only decision ledger
│   └── final_acceptance.json            written only on final 200ep SUCCESS
```

Immutable raw evidence stays on the separate **`autoresearch-evidence`** branch
(`research/h6_autoresearch/candidates/<CID>/<stage>/`); `experiments/` on the
live branch holds only small summaries and commit pointers so frequently
updated status files never mix with raw matrices/metrics.

### How Research Brain checks progress

Read branch `autoresearch-live`:
1. `research/h6_autoresearch/LIVE/CURRENT_STATE.json` — first stop (current
   candidate, stage, cell progress, evidence sync status, heartbeat_utc).
2. `research/h6_autoresearch/AUTORESEARCH_STATUS.md` — dashboard.
3. `research/h6_autoresearch/decisions/candidate_gate_decisions.jsonl` — every
   gate decision (with evidence commit).
4. For numbers: `research/h6_autoresearch/experiments/<CID>/<stage>/summary.json`
   then the immutable bundle commit on `autoresearch-evidence`.

Important interpretation rule: GitHub proves only the **last successful sync**.
The branch HEAD is not proof the controller is still alive now. Always read
`heartbeat_utc` / `heartbeat freshness` / `process_alive` alongside the status,
and distinguish "latest known state" from "current live process state".

## 6. Brain observation & control

`LIVE/CURRENT_STATE.json` carries `brain_control` (`hold_requested`,
`stop_requested`; default `false`). The controller polls the local simple
control file `autoresearch-lifecycle/brain_control.json` (defaults false; a
missing file or field is NEVER an implicit stop). Helper CLI:

```bash
python tools/autoresearch/state_machine.py control --hold true --reason "..."
python tools/autoresearch/state_machine.py control --hold false
python tools/autoresearch/state_machine.py control --stop true --reason "..."
python tools/autoresearch/state_machine.py status --json
```

* `HOLD`: the controller finishes/checkpoints the current atomic operation
  (including interrupting an infra backoff sleep), emits `BRAIN_HOLD`, moves to
  `PAUSED`, keeps the candidate state and heartbeat alive, and resumes via
  `PAUSED -> IDLE` once cleared (`BRAIN_RESUME`).
* `STOP`: no new experiment is started; current evidence is preserved; emits
  `BRAIN_STOP` and transitions to `STOPPED`; the controller exits cleanly.
* Default mode remains fully autonomous iteration; no Brain approval is needed
  at ordinary transitions.

## 7. Stage-dependent seed policy (unchanged, authoritative)

| stage | protocols | seeds | cells |
|---|---|---|---|
| 10ep screening | P0, P3 | `[0]` | 2 (`P0_s0`, `P3_s0`) |
| 30ep confirmation | P0, P3 | `[0]` | 2 (`P0_s0`, `P3_s0`) |
| 200ep final validation | P0, P3 | `[0, 1]` | 4 (`P0_s0`, `P0_s1`, `P3_s0`, `P3_s1`) |

Seed 1 is prohibited at 10ep/30ep; seeds 2/3 are prohibited everywhere.
Historical candidates C001-C005 keep their original seed configuration and
decisions are frozen.

## 8. Independent lifecycle controller and recovery

`tools/autoresearch/lifecycle.py` runs from an immutable harness checkout with
`H6_AR_ROOT` pointing at the research repository. On start it projects the
legacy `state.json` into the live snapshot, records `controller_started`
(event + state transition `INITIALIZING -> RECOVERING`), recovers any cell left
`RUNNING` by a dead controller (`FAILED_INFRA -> RETRYING`, same candidate and
cell identity), reconciles HEAD/branch/inner-run state, and continues.
`LiveState.restore_from_remote()` can rebuild a lost local live directory from
the remote live branch; append-only logs are adopted only when the local copy
is absent or a strict prefix (local unsynced events are never discarded).

## 9. Historical recovery status (C005)

C005 10ep and 30ep were recovered read-only from the original archived
artifacts under the original two-seed policy; nothing was rerun or rewritten.
Both bundles are published and remote-verified on `autoresearch-evidence`:

* 10ep: bundle `research/h6_autoresearch/candidates/C005/10ep/` (38 files),
  commit `4548e75405e5f8c6ca9a5758c2866744e6a16fcb`, verdict `STAGE_PASSED`
  (historical two-seed screening).
* 30ep: bundle `research/h6_autoresearch/candidates/C005/30ep/` (38 files),
  commit `7ba6945644a35bd7d19537e0af843588134b5137`, verdict
  `ALGORITHM_GATE_FAILED` (P0 mean terminal coverage 0.40 < 0.50).

Missing historical instrumentation (never reconstructed): cosine similarity
between consecutive boundary update directions and old-class Gaussian
mean/covariance cumulative displacement; see
`C005_HISTORICAL_RECOVERY.md` and `C005_30EP_MECHANISM_DIAGNOSTICS_INTERIM.md`.

## 10. Lightweight verification

`tests/test_h6_state_machine.py` (24 CPU tests, synthetic fixtures + local bare
git remote) covers: transition correctness, event monotonicity/append-only,
snapshot consistency, heartbeat freshness/STALE/dead process, cell accounting,
stage seed mapping, finalization ordering (evidence verified before decision),
live sync + remote read-back, recovery (interrupted cells + restore), SYNC_PENDING
block/retry, infra retry without candidate replacement, algorithm failure ->
next candidate, final SUCCESS only after all six 200ep deltas with verified
evidence, and brain HOLD/STOP polling.

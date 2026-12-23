# INFRASTRUCTURE_OPERATIONS

Operator runbook for the H6 Executor-native autoresearch controller. All paths are relative to `D:/Desktop/H6 generalization/glial-bicyc` unless stated. Never start a second controller; always check `heartbeat.json` + PID first.

## 1. Normal start / restart

1. Verify no live controller:
   - `cat autoresearch-lifecycle/heartbeat.json` → `process_alive: true` and a fresh `heartbeat_utc` means **DO NOT START** another process.
   - `GET-Process -Id <pid>` (Windows) or `ps -p <pid>` must show the controller.
   - `python tools/autoresearch/lifecycle.py --help` is not a start path; the real entry point is `python -c "import lifecycle; lifecycle.main()"` from the controller checkout with `H6_AR_ROOT` set to the research root.
2. If the PID is dead: confirm `state.json["status"] == "RUNNING"`; if `STOPPED_BY_BRAIN`/`PAUSED_BY_BRAIN`, clear the corresponding `brain_control.json` flags first.
3. Start **from the controller checkout**, not from the research working tree:
   ```powershell
   $env:H6_AR_ROOT = "D:/Desktop/H6 generalization/glial-bicyc"
   cd "D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/strict_wt"
   python tools/autoresearch/lifecycle.py
   ```
4. Watch `logs/controller.log` for `lifecycle controller start pid=... controller_run_id=...` and `controller_started`; then check `heartbeat.json` within 30 s.

## 2. Health checks (ordered)

1. **Process**: `heartbeat.json.process_alive == true`, PID matches a live process.
2. **Progress**: `state.json.controller_state` is not stuck; `logs/controller.log` has recent lines; `live_publish_state.json.last_publish_utc` is recent.
3. **Heartbeat freshness**: `heartbeat.json.heartbeat_utc` age < `stale_after_seconds` (900 s). Heartbeat freshness alone is **not** proof of progress (see audit).
4. **Queue**: `python tools/autoresearch/session_agent.py list --root .` — pending/claimed tasks with sane `lease_expires_epoch`.
5. **GPU jobs**: check the GPU host (`ssh hxz@10.108.12.142`, `nvidia-smi`) and `autoresearch-lifecycle/reports/verify_10ep_*.log` / `remote.log`.
6. **Evidence**: `state.evidence_archive[<cid>][<stage>].status == SYNCED` and `remote_verified == true`; `live_publish_state.json.remote_verified`.
7. **Disk**: `/data/hxz` (server) has limited space; `.git` local 284 MB at audit; watch `git count-objects -vH`.

## 3. Controller recovery (crash / restart)

- Do **not** delete `state.json`, `EVENT_LOG.jsonl`, leases or cells.
- If the PID is dead, start once (section 1). `reconcile_startup()` will:
  - `agent_running → new` (same candidate),
  - `stage10_running → stage10_verify_retry` (same candidate SHA),
  - `stage10_sync_pending` resumes sync,
  - interrupted cells `RUNNING/QUEUED → RETRYING` under the same cell identity.
- Verify after start: `events.jsonl` has `controller_takeover/controller_started/startup_reconciliation`; `state.json.current_candidate` unchanged; candidate SHA unchanged; no duplicate commit in the candidate branch.

## 4. Agent task recovery

- If an in-app Agent session dies mid-task: the task remains `claimed` until `lease_expires_epoch` (default 2 h). The next `session_agent.py claim` reclaims it with `generation+1`; old claim token is invalid.
- If you must act sooner: start a new Agent session, `claim --task-id <id>`; **never** edit the task JSON by hand.
- If the task queue is corrupted: inspect `agents/tasks/*.json` for invalid JSON; move aside only with a dated backup (`agents/tasks/quarantine_<utc>/`) and record an event; then restart the controller.
- Do not submit a second output for the same task: `*.output.json` is immutable and submit will reject.

## 5. GPU job recovery

- A running GPU cell is identified by `job_id`/cell dir under `/data/hxz/fsccl74_h6_autoresearch/ar_runs/<sha12>/<stage>/<P?_s?>/attempt<N>/`.
- If SSH drops but the job runs: do **not** kill it; re-attach with `nvidia-smi` and the runner log. Controller `h6_verify` streams the remote runner; a controller restart lets `remote_runner` reuse completed attempts.
- If a GPU job fails: `FAILED_INFRA` retries the same cell/attempt with backoff [15,60,180,300]s; after 12 attempts the controller pauses `PAUSED_INFRA_RETRY_EXHAUSTED` — never treat it as an algorithm failure.

## 6. GitHub sync failure

- Evidence sync: `sync_record.json` / `state.evidence_archive` shows `SYNC_PENDING`; gate cannot advance. Retry loop sleeps 10 s; leave it running. `SYNC_PENDING` means local bundle is preserved.
- Live publish: `live_publish_state.json.last_error` shows the SSL/network error; publisher retries every `live_policy.sync_retry_seconds` (30 s). Local `live/` files remain authoritative. On success `remote_verified: true`.
- If the remote branch was moved by another writer: `live` publish detects remote != expected and refuses with `single-writer violated`; do **not** force-push. Inspect `git ls-remote` and `last_verified_commit`; restore only after a written incident note.
- Never `git push --force` historical evidence branches (`autoresearch-evidence`, `autoresearch-memory`, `autoresearch-live`); evidence/memory revisions are new commits only.

## 7. HOLD / STOP

- Write `autoresearch-lifecycle/brain_control.json`:
  ```json
  {"hold_requested": true, "hold_reason": "maintenance", "stop_requested": false}
  ```
  The controller transitions to `PAUSED` and stops advancing; it publishes an offline snapshot on exit.
- To stop permanently: `{"stop_requested": true, "stop_reason": "user"}` → `STOPPED` terminal.
- To resume: clear `hold_requested`/`stop_requested`, set `state.status = "RUNNING"` if it is `PAUSED_BY_BRAIN`, then start once (section 1). Never bypass Gate rules to resume.

## 8. Known operator traps

- A stale heartbeat alone is **not** a dead controller. A live PID blocks a second start by design (new guard); use process inspection.
- `PLAYWRIGHT`/`pytest` processes can hold locks; do not kill Python processes by name.
- `autoresearch-lifecycle/` is git-ignored: never `git clean -fdx` this directory.
- `work_gate0/` snapshots are outside git; keep them for evidence during incident response.
- After hardening deployment: check `live_publish_state.json` for first publish and `EVENT_LOG_ARCHIVE/` rotation; watch `state.json.last_event_log_rotation`.

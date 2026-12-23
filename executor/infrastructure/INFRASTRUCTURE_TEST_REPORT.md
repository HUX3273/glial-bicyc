# INFRASTRUCTURE_TEST_REPORT

**Branch:** `executor/h6-infra-hardening`
**Date:** 2026-12-23 (UTC)
**Environment:** Windows, Python 3.12.6 (`C:\Users\13219\.office-raccoon\agent\box-agent-runtime\runtime\python\python.exe`, numpy 2.5.4). No GPU / network used by tests; local bare git repositories only.

## 1. Summary

| Suite | Result |
|---|---|
| `tests.test_h6_state_machine` | OK |
| `tests.test_h6_session_agent` | OK |
| `tests.test_h6_native_agent` | OK |
| `tests.test_h6_enm2_reliability` | OK |
| `tests.test_h6_strict_gate_policy` | OK |
| `tests.test_h6_policy_v3` | OK |
| `tests.test_h6_autoresearch_reliability` | OK |
| `tests.test_h6_infra_hardening` (new) | OK — 14 tests |
| `tests.test_h6_infra_e2e_dry_run` (new) | OK — 2 tests |
| **Total** | **153 tests, all OK** |

Command:
```powershell
python -m unittest tests.test_h6_state_machine tests.test_h6_session_agent `
  tests.test_h6_native_agent tests.test_h6_enm2_reliability tests.test_h6_strict_gate_policy `
  tests.test_h6_policy_v3 tests.test_h6_autoresearch_reliability `
  tests.test_h6_infra_hardening tests.test_h6_infra_e2e_dry_run
```
Result: `Ran 153 tests — OK` (152-test run at 5 min 37 s plus the added branch-ref round-trip test, re-run green).

## 2. New tests (what they prove)

### `tests/test_h6_infra_hardening.py` (14)

| Test | Assertion |
|---|---|
| `TestDuplicateControllerGuard.*` (3) | dead PID allows takeover; live PID + stale heartbeat **refuses** a second controller; live PID + fresh heartbeat refuses |
| `TestEventLedger.test_seq_is_monotonic_and_cached_across_instances` | seq 1..4 across controller restart |
| `TestEventLedger.test_event_log_rotates_losslessly` | rotation at threshold; archive + active log hold every event; seq continues |
| `TestEventLedger.test_emit_does_not_read_whole_event_log` | 20k-line log: `emit()` reads **<100 KB**, not the whole file |
| `TestWaitTelemetry.test_emit_wait_once_deduplicates` | 20 polls × same status → exactly 1 event; status change → second event |
| `TestWaitTelemetry.test_poll_agent_waiting_does_not_sleep_30s` | 10 poll calls return in **<1 s**, exactly 1 waiting event |
| `TestIncrementalCommit.test_make_commit_reads_only_changed_files` | no `cat-file`, one `update-index`/`hash-object`; 60 old files intact + 1 new = 61; <2 s |
| `TestIncrementalCommit.test_make_commit_no_parent_branch` | first commit on empty branch works |
| `TestEvidenceSourceSnapshot.test_real_bundle_embeds_complete_source_snapshot` | real commit → `source_snapshot/` + `source_manifest.json`; manifest hash equals result manifest; validation OK |
| `TestEvidenceSourceSnapshot.test_tampered_source_snapshot_is_rejected` | mutated source bytes → hash mismatch rejected |
| `TestIncrementalCommit.test_publish_branch_ref_round_trip` | candidate branch pushed to a local bare remote and verified by `ls-remote` |
| `TestAsyncPublisher.test_live_maybe_publish_returns_immediately` | enqueue <0.2 s while publish takes 0.5 s; `force=True` is synchronous |

### `tests/test_h6_infra_e2e_dry_run.py` (2)

- **Full pass chain:** real `run_agent_candidate` → fake in-app Agent edits files and submits → `poll_agent_waiting` → Controller commit → `_fake_10ep` pass → `stage30_running` → real `validate_loop` 30ep → 200ep → `state.status == ACCEPTED`, `cand.status == accepted`. Hand-off from Agent output to verification start asserted `< 20 s`; observed same-second (`17:00:04Z` output → `17:00:04Z` verification start in the log).
- **Failure branch:** 10ep gate fail → `stage10_failed` → `pending_postmortem=C890` → `maybe_run_evolve` creates `C891` and queues `evolve_C891_...`; 25 repeated calls emit exactly **one** `EVOLVE_TASK_WAITING` event (no busy-loop spam).

## 3. Micro-benchmarks (`tools/autoresearch/infra_benchmark.py`)

Saved at `executor/infrastructure/evidence/infra_benchmark.json`:

| Benchmark | Legacy | Hardened | Speed-up |
|---|---:|---:|---:|
| In-memory git commit, 120-file branch + 14-file bundle | **20.99 s** | **0.65 s** | **32.2×** |
| Event `_last_seq` over 20,000 events | 7.5 ms per call (whole-file read) | 0.1 ms (tail read) | **104.7×** |

The legacy commit cost matches the live observation: C019 evidence sync took 75–83 s with a 338-file archive; new code performs the commit in sub-second local time (network push/fetch remains the only external cost).

Additional local measurement: `sync_stage_bundle` against a local bare remote with a 338-file historical evidence branch completed with `ok=True, remote_verified=True, file_count=14` in **6.17 s** including full bundle build/validation and source snapshot; the old code path re-read/re-hashed all 338 files before pushing.

## 4. Hand-off timing measurements (production log vs expected)

| Hand-off | Production (old code) | Hardened expectation | Evidence |
|---|---:|---:|---|
| Agent output submit → candidate commit → 10ep `STAGE_STARTED` | 58 s | < 3 s controller overhead + fingerprinting | `controller.log 15:57:36→15:58:34`; E2E dry run same-second |
| Gate fail → next candidate created | 53 s | < 3 s (publisher off main loop) | `16:34:16→16:35:09` |
| Evidence result write → evidence `SYNCED` | 83 s | local commit ~0.7 s + push/fetch ~2–5 s | `16:32:53→16:34:16`; benchmark |
| Waiting poll interval | 30 s + 3 s | 2 s | code + `TestWaitTelemetry` |
| Waiting telemetry events | 12,612 / 14,775 | 1 per task/status change | `TestWaitTelemetry` |

## 5. Fault/recovery coverage inherited from existing suites

The following scenarios remain covered by the existing 137+ tests (all pass unchanged, except two assertions updated for the deliberate `idle_loop_sleep_seconds` and duplicate-controller semantics):

- atomic claim / duplicate claim / lease expiry / renewal / stale token / duplicate submission (`test_h6_enm2_reliability`);
- interrupted session recovery without duplicate submission (`test_h6_session_agent`);
- state transition table, evidence gating, cell recovery, restart reconciliation (`test_h6_state_machine`);
- strict gate v3: all six signed deltas, per-seed coverage, 80% boundary, tie fails, stored-coverage tampering, 200ep per-seed requirement (`test_h6_strict_gate_policy`);
- evidence bundle contents, remote read-back, failure bundle local preservation (`test_h6_policy_v3`);
- gate policy migration and historical seed policy (`test_h6_policy_v3`, `test_h6_autoresearch_reliability`).

## 6. Not verified in this round (explicit)

- **NOT_VERIFIED:** production controller restart on the hardened branch (deployment is a separate controlled step; the live controller was not restarted during the test run).
- **NOT_VERIFIED:** real GitHub TLS/network soak of the async publisher after deployment (tests use local bare remotes; the observed production SSL error is a network condition, handled by SYNC_PENDING retry).
- **NOT_VERIFIED:** candidate branch push to GitHub (backlog D7; evidence source snapshot mitigates source recovery).
- **NOT_VERIFIED:** 30ep/200ep real GPU runs under the hardened code (no GPU used; gate/evaluator unchanged).

## 7. Files changed

- `tools/autoresearch/state_machine.py` — event seq cache, rotation, fingerprint throttle.
- `tools/autoresearch/lifecycle.py` — duplicate-controller guard, waiting dedupe/idle pacing, async single-flight live publisher.
- `tools/autoresearch/evidence_sync.py` — incremental temp-index commits, source snapshots, bundle validation.
- `tools/autoresearch/stage_config.json` — `idle_loop_sleep_seconds 2`, `max_event_log_bytes 4000000`.
- `tools/autoresearch/infra_benchmark.py` — benchmark harness.
- `tests/test_h6_infra_hardening.py`, `tests/test_h6_infra_e2e_dry_run.py` — new tests.
- `tests/test_h6_native_agent.py`, `tests/test_h6_strict_gate_policy.py` — expectation updates for intended semantics.

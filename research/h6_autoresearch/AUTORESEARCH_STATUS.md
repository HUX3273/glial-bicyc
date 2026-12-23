# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-23T05:13:27Z

## Controller

| field | value |
|---|---|
| controller_run_id | `7efab6ece7e24d9e814827e740cf50ba` |
| controller_status | **IDLE** |
| heartbeat_utc | 2026-12-23T05:13:26Z |
| heartbeat freshness | **FRESH** (age 4 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `519a88d6223b` |
| brain hold_requested / stop_requested | False / False |
| current_error | 10ep verification failure EXPERIMENT_INCOMPLETE; retry same candidate |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C010** |
| parent_candidate | C009 |
| candidate_code_sha | `084581335a00096d968b776959831c47b4408406` |
| direction / hypothesis | a_map_continuity / Attenuating the boundary-local A-map transport mask on spectral modes where the incoming task energy overlaps consolidated old memory prevents old-class support |
| current_stage | 10ep |
| current_protocol / seed | P0 / 0 |
| cells completed / total | **0 / 0** |
| current_cell_status | RETRYING |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-23T04:12:37Z", "candidate": "C009", "decision_id": "D0017", "evidence_commit": "022cd58e2e0c4b4826daebe64b31d5c86bcc45dc", "gate_pass": false, "gate_policy": "v2", "reasons": ["catastrophic coverage P0=0.40 < 0.50", "P0 coverage 0.40 < 0.50"], "stage": "30ep", "vector": {"P0.d_A_inc": 0.25755158730157746, "P0.d_A_last": -0.0799999999999983, "P0.d_F_last": -0.3100000000000005, "P3.d_A_inc": 0.3064689008961352, "P3.d_A_last": 1.4100000000000001, "P3.d_F_last": 0.4499999999999993}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **NOT_CREATED** |
| last_verified_evidence_commit | `022cd58e2e0c` |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | RETRYING | 1 | `` | EXPERIMENT_INCOMPLETE: verify rc=2 |
| P3_s0 | P3 | 0 | RETRYING | 1 | `` | EXPERIMENT_INCOMPLETE: verify rc=2 |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C003 | affine_support_anchor | superseded | PASS | - | - | superseded by 2-seed policy (2026-12-22): 30ep validation aborted; old validation used see |
| C004 | affine_support_anchor | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.0034623015873052054, "d_A_last": -0.30 |
| C005 | a_map_continuity | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.022277777777777175, "d_A_last": -0.289 |
| C006 | transport_composition | paused_policy_update | - | - | - |  |
| C007 | lebt_basis_geometry | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.2613293650793622, "d_A_last": -0.12000 |
| C008 | apg_long_horizon | stage200_failed | STAGE_PASSED | STAGE_PASSED | ALGORITHM_GATE_FAILED | 200ep final acceptance failed: {"P0": {"d_A_inc": -0.2543115079365208, "d_A_last": -1.4749 |
| C009 | open_direction | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.25755158730158456, "d_A_last": -0.0799 |
| C010 | a_map_continuity | stage10_running | - | - | - |  |

## Evidence archive (immutable, branch `autoresearch-evidence`)

| candidate | stage | status | remote_verified | commit | files |
|---|---|---|---|---|---|
| C005 | 10ep | SYNCED | True | `4548e75405e5` | 38 |
| C005 | 30ep | SYNCED | True | `7ba6945644a3` | 38 |
| C007 | 10ep | SYNCED | True | `92bcdb93f966` | 14 |
| C007 | 30ep | SYNCED | True | `4de37f288917` | 14 |
| C008 | 10ep | SYNCED | True | `25e9d8e4cd9c` | 14 |
| C008 | 200ep | SYNCED | True | `3e7d1833531e` | 24 |
| C008 | 30ep | SYNCED | True | `0235ce71b669` | 14 |
| C009 | 10ep | SYNCED | True | `059b6ccbad7d` | 14 |
| C009 | 30ep | SYNCED | True | `022cd58e2e0c` | 14 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0008 | 2026-12-22T10:49:34Z | C005 | 10ep | STAGE_PASSED | 6 | `4548e75405e5` |
| D0009 | 2026-12-22T10:49:35Z | C005 | 30ep | ALGORITHM_GATE_FAILED | 4 | `7ba6945644a3` |
| D0010 | 2026-12-22T13:22:06Z | C007 | 10ep | STAGE_PASSED | 6 | `92bcdb93f966` |
| D0011 | 2026-12-22T14:07:15Z | C007 | 30ep | ALGORITHM_GATE_FAILED | 4 | `4de37f288917` |
| D0012 | 2026-12-22T14:30:01Z | C900 | 30ep | STAGE_PASSED | None | `None` |
| D0013 | 2026-12-22T15:19:08Z | C008 | 10ep | STAGE_PASSED | 6 | `25e9d8e4cd9c` |
| D0014 | 2026-12-22T16:09:30Z | C008 | 30ep | STAGE_PASSED | 4 | `0235ce71b669` |
| D0015 | 2026-12-23T02:13:00Z | C008 | 200ep | ALGORITHM_GATE_FAILED | 2 | `3e7d1833531e` |
| D0016 | 2026-12-23T03:15:04Z | C009 | 10ep | STAGE_PASSED | 6 | `059b6ccbad7d` |
| D0017 | 2026-12-23T04:12:37Z | C009 | 30ep | ALGORITHM_GATE_FAILED | 4 | `022cd58e2e0c` |

## Latest events (last 12 of 3110)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 3099 | 2026-12-23T04:23:44Z | CELL_STARTED | C010 | 10ep | P0_s0 | RUNNING |
| 3100 | 2026-12-23T04:23:44Z | CELL_QUEUED | C010 | 10ep | P3_s0 | QUEUED |
| 3101 | 2026-12-23T04:23:44Z | CELL_STARTED | C010 | 10ep | P3_s0 | RUNNING |
| 3102 | 2026-12-23T04:23:44Z | STAGE_STARTED | C010 | 10ep | None | RUNNING |
| 3103 | 2026-12-23T04:32:41Z | VALIDATION_FAILURE_CLASSIFIED | C010 | 10ep | None | EXPERIMENT_INCOMPLETE |
| 3104 | 2026-12-23T04:32:41Z | CELL_FAILED | C010 | 10ep | P0_s0 | FAILED_INFRA |
| 3105 | 2026-12-23T04:32:41Z | CELL_RETRYING | C010 | 10ep | P0_s0 | RETRYING |
| 3106 | 2026-12-23T04:32:41Z | CELL_FAILED | C010 | 10ep | P3_s0 | FAILED_INFRA |
| 3107 | 2026-12-23T04:32:41Z | CELL_RETRYING | C010 | 10ep | P3_s0 | RETRYING |
| 3108 | 2026-12-23T05:13:26Z | STATE_TRANSITION | C010 | 10ep | None | RECOVERING |
| 3109 | 2026-12-23T05:13:26Z | CONTROLLER_STARTED | C010 | 10ep | None | RECOVERING |
| 3110 | 2026-12-23T05:13:27Z | STATE_TRANSITION | C010 | 10ep | None | IDLE |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

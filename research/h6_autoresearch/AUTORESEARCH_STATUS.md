# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-22T14:33:59Z

## Controller

| field | value |
|---|---|
| controller_run_id | `ba312416150f4439b5f47fa23192e814` |
| controller_status | **IMPLEMENTING_CANDIDATE** |
| heartbeat_utc | 2026-12-22T14:33:38Z |
| heartbeat freshness | **FRESH** (age 0 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `403d33fb684d` |
| brain hold_requested / stop_requested | False / False |
| current_error | git push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git 15c210e7c0dcd94843b3d0d6fee306cf7e40fae0:refs/heads/autoresearch-live failed (128): fatal: unable to access 'https://github.com/HUX3273/glial-bicyc.git/': TLS connect error: error:0A000126:SSL routines::unexpected eof while reading
 |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C008** |
| parent_candidate | C007 |
| candidate_code_sha | `-` |
| direction / hypothesis | apg_long_horizon / [direction E] APG long-horizon readout exposure and interaction with the A-map |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-22T14:07:15Z", "candidate": "C007", "decision_id": "D0011", "evidence_commit": "4de37f28891701d87d9f83383cbbd88d2d45283b", "gate_pass": false, "gate_policy": "v2", "stage": "30ep", "vector": {"P0.d_A_inc": 0.2613293650793622, "P0.d_A_last": -0.12000000000000455, "P0.d_F_last": -0.41000000000000014, "P3.d_A_inc": 0.293500478451719, "P3.d_A_last": 1.3099999999999987, "P3.d_F_last": 0.33999999999999986}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `4de37f288917` |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `ef8aefd15798` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `ef8aefd15798` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C001 | affine_support_anchor | stage30_failed | PASS | FAIL | - | 30ep gate failed: {"P0": {"d_A_inc": 0.04369047619047942, "d_A_last": -0.23333333333333428 |
| C002 | affine_support_anchor | stage30_failed | PASS | FAIL | - | 30ep gate failed: {"P0": {"d_A_inc": 0.03138359788360153, "d_A_last": -0.27333333333333343 |
| C003 | affine_support_anchor | superseded | PASS | - | - | superseded by 2-seed policy (2026-12-22): 30ep validation aborted; old validation used see |
| C004 | affine_support_anchor | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.0034623015873052054, "d_A_last": -0.30 |
| C005 | a_map_continuity | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.022277777777777175, "d_A_last": -0.289 |
| C006 | transport_composition | paused_policy_update | - | - | - |  |
| C007 | lebt_basis_geometry | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.2613293650793622, "d_A_last": -0.12000 |
| C008 | apg_long_horizon | agent_waiting | - | - | - |  |

## Evidence archive (immutable, branch `autoresearch-evidence`)

| candidate | stage | status | remote_verified | commit | files |
|---|---|---|---|---|---|
| C005 | 10ep | SYNCED | True | `4548e75405e5` | 38 |
| C005 | 30ep | SYNCED | True | `7ba6945644a3` | 38 |
| C007 | 10ep | SYNCED | True | `92bcdb93f966` | 14 |
| C007 | 30ep | SYNCED | True | `4de37f288917` | 14 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0003 | 2026-12-22T10:49:34Z | C002 | 10ep | STAGE_PASSED | None | `None` |
| D0004 | 2026-12-22T10:49:34Z | C002 | 30ep | ALGORITHM_GATE_FAILED | None | `None` |
| D0005 | 2026-12-22T10:49:34Z | C003 | 10ep | STAGE_PASSED | None | `None` |
| D0006 | 2026-12-22T10:49:34Z | C004 | 10ep | STAGE_PASSED | 6 | `None` |
| D0007 | 2026-12-22T10:49:34Z | C004 | 30ep | ALGORITHM_GATE_FAILED | 4 | `None` |
| D0008 | 2026-12-22T10:49:34Z | C005 | 10ep | STAGE_PASSED | 6 | `4548e75405e5` |
| D0009 | 2026-12-22T10:49:35Z | C005 | 30ep | ALGORITHM_GATE_FAILED | 4 | `7ba6945644a3` |
| D0010 | 2026-12-22T13:22:06Z | C007 | 10ep | STAGE_PASSED | 6 | `92bcdb93f966` |
| D0011 | 2026-12-22T14:07:15Z | C007 | 30ep | ALGORITHM_GATE_FAILED | 4 | `4de37f288917` |
| D0012 | 2026-12-22T14:30:01Z | C900 | 30ep | STAGE_PASSED | None | `None` |

## Latest events (last 12 of 1405)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 1394 | 2026-12-22T14:30:15Z | CELL_STARTED | C900 | 30ep | P3_s0 | RUNNING |
| 1395 | 2026-12-22T14:30:15Z | STAGE_FINALIZED | C900 | 30ep | None | metrics_computed |
| 1396 | 2026-12-22T14:30:15Z | DECISION_PUBLISHED | C900 | 30ep | None | STAGE_PASSED |
| 1397 | 2026-12-22T14:30:15Z | CANDIDATE_PROMOTED | C900 | 30ep | None | STAGE_PASSED |
| 1398 | 2026-12-22T14:30:19Z | AGENT_TASK_WAITING | C008 | 10ep | None | WAITING |
| 1399 | 2026-12-22T14:30:59Z | AGENT_TASK_WAITING | C008 | 10ep | None | WAITING |
| 1400 | 2026-12-22T14:31:39Z | AGENT_TASK_WAITING | C008 | 10ep | None | WAITING |
| 1401 | 2026-12-22T14:32:39Z | AGENT_TASK_WAITING | C008 | 10ep | None | WAITING |
| 1402 | 2026-12-22T14:33:19Z | AGENT_TASK_WAITING | C008 | 10ep | None | WAITING |
| 1403 | 2026-12-22T14:33:21Z | EVIDENCE_SYNC_PENDING | C900 | 10ep | None | SYNC_PENDING |
| 1404 | 2026-12-22T14:33:21Z | EVIDENCE_ARCHIVED | C900 | 10ep | None | ARCHIVED |
| 1405 | 2026-12-22T14:33:59Z | AGENT_TASK_WAITING | C008 | 10ep | None | WAITING |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

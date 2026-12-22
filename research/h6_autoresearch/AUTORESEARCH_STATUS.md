# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-22T15:19:35Z

## Controller

| field | value |
|---|---|
| controller_run_id | `5c02d4dab84243339ee9a5f3951f964b` |
| controller_status | **IDLE** |
| heartbeat_utc | 2026-12-22T15:19:29Z |
| heartbeat freshness | **FRESH** (age 0 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNC_PENDING |
| last_verified_live_commit (previous) | `c4a814b30f69` |
| brain hold_requested / stop_requested | False / False |
| current_error | git push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git 98244c82a893e885537d614bb298f53a57344b8b:refs/heads/autoresearch-live failed (128): fatal: unable to access 'https://github.com/HUX3273/glial-bicyc.git/': OpenSSL SSL_read: OpenSSL/3.5.7: error:0A000126:SSL routines::unexpected eof while reading, errno 0
 |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C008** |
| parent_candidate | C007 |
| candidate_code_sha | `62a49045373393febba2f62e9998c1d801bf4950` |
| direction / hypothesis | apg_long_horizon / Conditioning the native APG old-class gradient-suppression operator on the dimensionless A-map displacement of stored old-class support relative to its own Gaus |
| current_stage | 30ep |
| current_protocol / seed | P0 / 0 |
| cells completed / total | **0 / 2** |
| current_cell_status | RUNNING |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-22T15:19:08Z", "candidate": "C008", "decision_id": "D0013", "evidence_commit": "25e9d8e4cd9c5c8eb196f166c1886be76cad9207", "gate_pass": true, "gate_policy": "v2", "stage": "10ep", "vector": {"P0.d_A_inc": 0.41850396825396885, "P0.d_A_last": 1.1699999999999982, "P0.d_F_last": 1.6500000000000021, "P3.d_A_inc": 0.9200324186477431, "P3.d_A_last": 1.5600000000000005, "P3.d_F_last": 0.22999999999999865}, "verdict": "STAGE_PASSED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `25e9d8e4cd9c` |

### Cells (30ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | RUNNING | 1 | `` |  |
| P3_s0 | P3 | 0 | RUNNING | 1 | `` |  |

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
| C008 | apg_long_horizon | stage30_running | STAGE_PASSED | - | - |  |

## Evidence archive (immutable, branch `autoresearch-evidence`)

| candidate | stage | status | remote_verified | commit | files |
|---|---|---|---|---|---|
| C005 | 10ep | SYNCED | True | `4548e75405e5` | 38 |
| C005 | 30ep | SYNCED | True | `7ba6945644a3` | 38 |
| C007 | 10ep | SYNCED | True | `92bcdb93f966` | 14 |
| C007 | 30ep | SYNCED | True | `4de37f288917` | 14 |
| C008 | 10ep | SYNCED | True | `25e9d8e4cd9c` | 14 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0004 | 2026-12-22T10:49:34Z | C002 | 30ep | ALGORITHM_GATE_FAILED | None | `None` |
| D0005 | 2026-12-22T10:49:34Z | C003 | 10ep | STAGE_PASSED | None | `None` |
| D0006 | 2026-12-22T10:49:34Z | C004 | 10ep | STAGE_PASSED | 6 | `None` |
| D0007 | 2026-12-22T10:49:34Z | C004 | 30ep | ALGORITHM_GATE_FAILED | 4 | `None` |
| D0008 | 2026-12-22T10:49:34Z | C005 | 10ep | STAGE_PASSED | 6 | `4548e75405e5` |
| D0009 | 2026-12-22T10:49:35Z | C005 | 30ep | ALGORITHM_GATE_FAILED | 4 | `7ba6945644a3` |
| D0010 | 2026-12-22T13:22:06Z | C007 | 10ep | STAGE_PASSED | 6 | `92bcdb93f966` |
| D0011 | 2026-12-22T14:07:15Z | C007 | 30ep | ALGORITHM_GATE_FAILED | 4 | `4de37f288917` |
| D0012 | 2026-12-22T14:30:01Z | C900 | 30ep | STAGE_PASSED | None | `None` |
| D0013 | 2026-12-22T15:19:08Z | C008 | 10ep | STAGE_PASSED | 6 | `25e9d8e4cd9c` |

## Latest events (last 12 of 1543)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 1532 | 2026-12-22T15:19:08Z | CELL_ARCHIVED | C008 | 10ep | P0_s0 | ARCHIVED |
| 1533 | 2026-12-22T15:19:08Z | CELL_ARCHIVED | C008 | 10ep | P3_s0 | ARCHIVED |
| 1534 | 2026-12-22T15:19:08Z | GATE_EVALUATED | C008 | 10ep | None | STAGE_PASSED |
| 1535 | 2026-12-22T15:19:08Z | DECISION_RECORDED | C008 | 10ep | None | STAGE_PASSED |
| 1536 | 2026-12-22T15:19:08Z | GATE_PASSED | C008 | 10ep | None | STAGE_PASSED |
| 1537 | 2026-12-22T15:19:09Z | CANDIDATE_PROMOTED | C008 | 10ep | None | STAGE_PASSED |
| 1538 | 2026-12-22T15:19:35Z | STAGE_STARTED | C008 | 30ep | None | RUNNING |
| 1539 | 2026-12-22T15:19:35Z | CELL_QUEUED | C008 | 30ep | P0_s0 | QUEUED |
| 1540 | 2026-12-22T15:19:35Z | CELL_STARTED | C008 | 30ep | P0_s0 | RUNNING |
| 1541 | 2026-12-22T15:19:35Z | CELL_QUEUED | C008 | 30ep | P3_s0 | QUEUED |
| 1542 | 2026-12-22T15:19:35Z | CELL_STARTED | C008 | 30ep | P3_s0 | RUNNING |
| 1543 | 2026-12-22T15:20:04Z | LIVE_SYNC_PENDING | C008 | 30ep | None | SYNC_PENDING |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

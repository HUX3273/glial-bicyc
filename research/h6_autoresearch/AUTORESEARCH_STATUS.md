# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-23T02:21:44Z

## Controller

| field | value |
|---|---|
| controller_run_id | `5c02d4dab84243339ee9a5f3951f964b` |
| controller_status | **IMPLEMENTING_CANDIDATE** |
| heartbeat_utc | 2026-12-23T02:21:29Z |
| heartbeat freshness | **FRESH** (age 7 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNC_PENDING |
| last_verified_live_commit (previous) | `9dacc6a50a19` |
| brain hold_requested / stop_requested | False / False |
| current_error | git push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git 65fc60ae8bf3aaa9e9a2085e4df9fa7344ba0562:refs/heads/autoresearch-live failed (128): fatal: unable to access 'https://github.com/HUX3273/glial-bicyc.git/': TLS connect error: error:0A000126:SSL routines::unexpected eof while reading
 |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C009** |
| parent_candidate | C007 |
| candidate_code_sha | `-` |
| direction / hypothesis | open_direction / [direction F] New source-grounded mechanisms beyond the fixed directions |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-23T02:13:00Z", "candidate": "C008", "decision_id": "D0015", "evidence_commit": "3e7d1833531e20619d373dd777c42ee1a5e1b508", "gate_pass": false, "gate_policy": "v2", "stage": "200ep", "vector": {"P0.d_A_inc": -0.2543115079365208, "P0.d_A_last": -1.4749999999999943, "P0.d_F_last": 1.0449999999999982, "P3.d_A_inc": -0.8933355999435761, "P3.d_A_last": -0.7199999999999989, "P3.d_F_last": 5.800000000000001}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `3e7d1833531e` |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `62a490453733` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `62a490453733` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C002 | affine_support_anchor | stage30_failed | PASS | FAIL | - | 30ep gate failed: {"P0": {"d_A_inc": 0.03138359788360153, "d_A_last": -0.27333333333333343 |
| C003 | affine_support_anchor | superseded | PASS | - | - | superseded by 2-seed policy (2026-12-22): 30ep validation aborted; old validation used see |
| C004 | affine_support_anchor | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.0034623015873052054, "d_A_last": -0.30 |
| C005 | a_map_continuity | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.022277777777777175, "d_A_last": -0.289 |
| C006 | transport_composition | paused_policy_update | - | - | - |  |
| C007 | lebt_basis_geometry | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.2613293650793622, "d_A_last": -0.12000 |
| C008 | apg_long_horizon | stage200_failed | STAGE_PASSED | STAGE_PASSED | ALGORITHM_GATE_FAILED | 200ep final acceptance failed: {"P0": {"d_A_inc": -0.2543115079365208, "d_A_last": -1.4749 |
| C009 | open_direction | agent_waiting | - | - | - |  |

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

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0006 | 2026-12-22T10:49:34Z | C004 | 10ep | STAGE_PASSED | 6 | `None` |
| D0007 | 2026-12-22T10:49:34Z | C004 | 30ep | ALGORITHM_GATE_FAILED | 4 | `None` |
| D0008 | 2026-12-22T10:49:34Z | C005 | 10ep | STAGE_PASSED | 6 | `4548e75405e5` |
| D0009 | 2026-12-22T10:49:35Z | C005 | 30ep | ALGORITHM_GATE_FAILED | 4 | `7ba6945644a3` |
| D0010 | 2026-12-22T13:22:06Z | C007 | 10ep | STAGE_PASSED | 6 | `92bcdb93f966` |
| D0011 | 2026-12-22T14:07:15Z | C007 | 30ep | ALGORITHM_GATE_FAILED | 4 | `4de37f288917` |
| D0012 | 2026-12-22T14:30:01Z | C900 | 30ep | STAGE_PASSED | None | `None` |
| D0013 | 2026-12-22T15:19:08Z | C008 | 10ep | STAGE_PASSED | 6 | `25e9d8e4cd9c` |
| D0014 | 2026-12-22T16:09:30Z | C008 | 30ep | STAGE_PASSED | 4 | `0235ce71b669` |
| D0015 | 2026-12-23T02:13:00Z | C008 | 200ep | ALGORITHM_GATE_FAILED | 2 | `3e7d1833531e` |

## Latest events (last 12 of 1618)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 1607 | 2026-12-23T02:13:46Z | AGENT_TASK_WAITING | C009 | 10ep | None | WAITING |
| 1608 | 2026-12-23T02:14:26Z | AGENT_TASK_WAITING | C009 | 10ep | None | WAITING |
| 1609 | 2026-12-23T02:15:06Z | AGENT_TASK_WAITING | C009 | 10ep | None | WAITING |
| 1610 | 2026-12-23T02:15:46Z | AGENT_TASK_WAITING | C009 | 10ep | None | WAITING |
| 1611 | 2026-12-23T02:16:42Z | AGENT_TASK_WAITING | C009 | 10ep | None | WAITING |
| 1612 | 2026-12-23T02:17:22Z | AGENT_TASK_WAITING | C009 | 10ep | None | WAITING |
| 1613 | 2026-12-23T02:18:02Z | AGENT_TASK_WAITING | C009 | 10ep | None | WAITING |
| 1614 | 2026-12-23T02:19:00Z | AGENT_TASK_WAITING | C009 | 10ep | None | WAITING |
| 1615 | 2026-12-23T02:19:40Z | AGENT_TASK_WAITING | C009 | 10ep | None | WAITING |
| 1616 | 2026-12-23T02:20:20Z | AGENT_TASK_WAITING | C009 | 10ep | None | WAITING |
| 1617 | 2026-12-23T02:21:00Z | AGENT_TASK_WAITING | C009 | 10ep | None | WAITING |
| 1618 | 2026-12-23T02:22:21Z | LIVE_SYNC_PENDING | C009 | 10ep | None | SYNC_PENDING |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

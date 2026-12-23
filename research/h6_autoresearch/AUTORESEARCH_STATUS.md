# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-23T07:34:45Z

## Controller

| field | value |
|---|---|
| controller_run_id | `7efab6ece7e24d9e814827e740cf50ba` |
| controller_status | **CREATING_NEXT_CANDIDATE** |
| heartbeat_utc | 2026-12-23T07:33:39Z |
| heartbeat freshness | **FRESH** (age 3 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `d2cab43ccb51` |
| brain hold_requested / stop_requested | False / False |
| current_error | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.0369); P0.d_A_last not > 0 (-0.3800); P3.d_A_inc not > 0 (-0.3235); P3.d_A_last not > 0 (-0.5800); coverage P0 seed0 4/10 < 8/10 (80%) |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C012** |
| parent_candidate | C009 |
| candidate_code_sha | `3e9b82384c21b1b4a3575c119544f8a9ac865124` |
| direction / hypothesis | lebt_basis_geometry / The C007/C009 'whitened_centers_fisher' old-space LEBT basis was never actually dispatched from build_full_discriminative_basis (the old basis remained the raw  |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-23T07:34:45Z", "candidate": "C012", "decision_id": "D0020", "evidence_commit": "b092ee4432947bf5613a2bfdc7722eee5474f774", "gate_pass": false, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": -0.036932539682538845, "P0.d_A_last": -0.38000000000000256, "P0.d_F_last": 0.23000000000000043, "P3.d_A_inc": -0.32348913607891916, "P3.d_A_last": -0.5800000000000001, "P3.d_F_last": 0.3099999999999987}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `b092ee443294` |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 2 | `3e9b82384c21` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 2 | `3e9b82384c21` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C005 | a_map_continuity | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.022277777777777175, "d_A_last": -0.289 |
| C006 | transport_composition | paused_policy_update | - | - | - |  |
| C007 | lebt_basis_geometry | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.2613293650793622, "d_A_last": -0.12000 |
| C008 | apg_long_horizon | stage200_failed | STAGE_PASSED | STAGE_PASSED | ALGORITHM_GATE_FAILED | 200ep final acceptance failed: {"P0": {"d_A_inc": -0.2543115079365208, "d_A_last": -1.4749 |
| C009 | open_direction | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.25755158730158456, "d_A_last": -0.0799 |
| C010 | a_map_continuity | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%) |
| C011 | transport_composition | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C012 | lebt_basis_geometry | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.0369); P0.d_A_last not > 0 (-0.3800); P |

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
| C010 | 10ep | SYNCED | True | `2ca43bc4a141` | 14 |
| C011 | 10ep | SYNCED | True | `939c22b819f1` | 14 |
| C012 | 10ep | SYNCED | True | `b092ee443294` | 14 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0011 | 2026-12-22T14:07:15Z | C007 | 30ep | ALGORITHM_GATE_FAILED | 4 | `4de37f288917` |
| D0012 | 2026-12-22T14:30:01Z | C900 | 30ep | STAGE_PASSED | None | `None` |
| D0013 | 2026-12-22T15:19:08Z | C008 | 10ep | STAGE_PASSED | 6 | `25e9d8e4cd9c` |
| D0014 | 2026-12-22T16:09:30Z | C008 | 30ep | STAGE_PASSED | 4 | `0235ce71b669` |
| D0015 | 2026-12-23T02:13:00Z | C008 | 200ep | ALGORITHM_GATE_FAILED | 2 | `3e7d1833531e` |
| D0016 | 2026-12-23T03:15:04Z | C009 | 10ep | STAGE_PASSED | 6 | `059b6ccbad7d` |
| D0017 | 2026-12-23T04:12:37Z | C009 | 30ep | ALGORITHM_GATE_FAILED | 4 | `022cd58e2e0c` |
| D0018 | 2026-12-23T05:58:20Z | C010 | 10ep | ALGORITHM_GATE_FAILED | 6 | `2ca43bc4a141` |
| D0019 | 2026-12-23T06:44:20Z | C011 | 10ep | ALGORITHM_GATE_FAILED | 6 | `939c22b819f1` |
| D0020 | 2026-12-23T07:34:45Z | C012 | 10ep | ALGORITHM_GATE_FAILED | 2 | `b092ee443294` |

## Latest events (last 12 of 4606)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 4595 | 2026-12-23T07:33:20Z | EVIDENCE_GENERATING | C012 | 10ep | None | GENERATING |
| 4596 | 2026-12-23T07:33:20Z | EVIDENCE_LOCAL_VALIDATED | C012 | 10ep | None | LOCAL_VALIDATED |
| 4597 | 2026-12-23T07:34:45Z | EVIDENCE_REMOTE_VERIFIED | C012 | 10ep | None | REMOTE_VERIFIED |
| 4598 | 2026-12-23T07:34:45Z | EVIDENCE_ARCHIVED | C012 | 10ep | None | ARCHIVED |
| 4599 | 2026-12-23T07:34:45Z | STATE_TRANSITION | C012 | 10ep | None | EVALUATING_10EP_GATE |
| 4600 | 2026-12-23T07:34:45Z | CELL_ARCHIVED | C012 | 10ep | P0_s0 | ARCHIVED |
| 4601 | 2026-12-23T07:34:45Z | CELL_ARCHIVED | C012 | 10ep | P3_s0 | ARCHIVED |
| 4602 | 2026-12-23T07:34:45Z | GATE_EVALUATED | C012 | 10ep | None | ALGORITHM_GATE_FAILED |
| 4603 | 2026-12-23T07:34:45Z | DECISION_RECORDED | C012 | 10ep | None | ALGORITHM_GATE_FAILED |
| 4604 | 2026-12-23T07:34:45Z | GATE_FAILED | C012 | 10ep | None | ALGORITHM_GATE_FAILED |
| 4605 | 2026-12-23T07:34:45Z | STATE_TRANSITION | C012 | 10ep | None | CREATING_NEXT_CANDIDATE |
| 4606 | 2026-12-23T07:34:45Z | CANDIDATE_ARCHIVED | C012 | 10ep | None | ALGORITHM_GATE_FAILED |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

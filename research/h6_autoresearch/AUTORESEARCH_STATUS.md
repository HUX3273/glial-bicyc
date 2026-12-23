# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-23T12:21:06Z

## Controller

| field | value |
|---|---|
| controller_run_id | `861e9b72680a417fb105a7d8a2c75838` |
| controller_status | **CREATING_NEXT_CANDIDATE** |
| heartbeat_utc | 2026-12-23T12:20:35Z |
| heartbeat freshness | **FRESH** (age 31 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `38cf507fc24f` |
| brain hold_requested / stop_requested | False / False |
| current_error | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.26818650793650534, "d_A_last": 0.01999999999999602, "d_F_last": -0.4299999999999997}, "P3": {"d_A_inc": 0.3458424192336693, "d_A_last": 1.3499999999999979, "d_F_last": 0.27999999999999936}} |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C015** |
| parent_candidate | C009 |
| candidate_code_sha | `7dfec3241f237c271ae61f773497d01d52c36b6f` |
| direction / hypothesis | a_map_continuity / C014's per-direction historical-support confidence ordering is informative, but its absolute Fisher ratio systematically under-scales APG's old-class protection |
| current_stage | 30ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-23T12:20:45Z", "candidate": "C015", "decision_id": "D0024", "evidence_commit": "e046e0ba7c69c015d7ebe9968b6ba2fbd91d254d", "gate_pass": false, "gate_policy": "v3_strict", "stage": "30ep", "vector": {"P0.d_A_inc": 0.26818650793649823, "P0.d_A_last": 0.01999999999999602, "P0.d_F_last": -0.4299999999999997, "P3.d_A_inc": 0.3458424192336693, "P3.d_A_last": 1.3499999999999979, "P3.d_F_last": 0.27999999999999936}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `e046e0ba7c69` |

### Cells (30ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `7dfec3241f23` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `7dfec3241f23` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C008 | apg_long_horizon | stage200_failed | STAGE_PASSED | STAGE_PASSED | ALGORITHM_GATE_FAILED | 200ep final acceptance failed: {"P0": {"d_A_inc": -0.2543115079365208, "d_A_last": -1.4749 |
| C009 | open_direction | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.25755158730158456, "d_A_last": -0.0799 |
| C010 | a_map_continuity | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%) |
| C011 | transport_composition | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C012 | lebt_basis_geometry | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.0369); P0.d_A_last not > 0 (-0.3800); P |
| C013 | apg_long_horizon | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C014 | open_direction | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C015 | a_map_continuity | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.26818650793650534, "d_A_last": 0.01999 |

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
| C013 | 10ep | SYNCED | True | `0ac8832ccdbe` | 14 |
| C014 | 10ep | SYNCED | True | `2ef44749110b` | 14 |
| C015 | 10ep | SYNCED | True | `9eb9dcb0cda0` | 14 |
| C015 | 30ep | SYNCED | True | `e046e0ba7c69` | 14 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0015 | 2026-12-23T02:13:00Z | C008 | 200ep | ALGORITHM_GATE_FAILED | 2 | `3e7d1833531e` |
| D0016 | 2026-12-23T03:15:04Z | C009 | 10ep | STAGE_PASSED | 6 | `059b6ccbad7d` |
| D0017 | 2026-12-23T04:12:37Z | C009 | 30ep | ALGORITHM_GATE_FAILED | 4 | `022cd58e2e0c` |
| D0018 | 2026-12-23T05:58:20Z | C010 | 10ep | ALGORITHM_GATE_FAILED | 6 | `2ca43bc4a141` |
| D0019 | 2026-12-23T06:44:20Z | C011 | 10ep | ALGORITHM_GATE_FAILED | 6 | `939c22b819f1` |
| D0020 | 2026-12-23T07:34:45Z | C012 | 10ep | ALGORITHM_GATE_FAILED | 2 | `b092ee443294` |
| D0021 | 2026-12-23T08:48:59Z | C013 | 10ep | ALGORITHM_GATE_FAILED | 6 | `0ac8832ccdbe` |
| D0022 | 2026-12-23T10:26:23Z | C014 | 10ep | ALGORITHM_GATE_FAILED | 6 | `2ef44749110b` |
| D0023 | 2026-12-23T11:27:45Z | C015 | 10ep | STAGE_PASSED | 6 | `9eb9dcb0cda0` |
| D0024 | 2026-12-23T12:20:45Z | C015 | 30ep | ALGORITHM_GATE_FAILED | 5 | `e046e0ba7c69` |

## Latest events (last 12 of 9532)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 9521 | 2026-12-23T12:19:23Z | EVIDENCE_LOCAL_VALIDATED | C015 | 30ep | None | LOCAL_VALIDATED |
| 9522 | 2026-12-23T12:20:45Z | EVIDENCE_REMOTE_VERIFIED | C015 | 30ep | None | REMOTE_VERIFIED |
| 9523 | 2026-12-23T12:20:45Z | EVIDENCE_ARCHIVED | C015 | 30ep | None | ARCHIVED |
| 9524 | 2026-12-23T12:20:45Z | STATE_TRANSITION | C015 | 30ep | None | EVALUATING_30EP_GATE |
| 9525 | 2026-12-23T12:20:45Z | CELL_ARCHIVED | C015 | 30ep | P0_s0 | ARCHIVED |
| 9526 | 2026-12-23T12:20:45Z | CELL_ARCHIVED | C015 | 30ep | P3_s0 | ARCHIVED |
| 9527 | 2026-12-23T12:20:45Z | GATE_EVALUATED | C015 | 30ep | None | ALGORITHM_GATE_FAILED |
| 9528 | 2026-12-23T12:20:46Z | DECISION_RECORDED | C015 | 30ep | None | ALGORITHM_GATE_FAILED |
| 9529 | 2026-12-23T12:20:46Z | GATE_FAILED | C015 | 30ep | None | ALGORITHM_GATE_FAILED |
| 9530 | 2026-12-23T12:20:46Z | DECISION_PUBLISHED | C015 | 30ep | None | ALGORITHM_GATE_FAILED |
| 9531 | 2026-12-23T12:20:46Z | STATE_TRANSITION | C015 | 30ep | None | CREATING_NEXT_CANDIDATE |
| 9532 | 2026-12-23T12:20:46Z | CANDIDATE_ARCHIVED | C015 | 30ep | None | ALGORITHM_GATE_FAILED |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

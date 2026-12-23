# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-23T12:19:35Z

## Controller

| field | value |
|---|---|
| controller_run_id | `861e9b72680a417fb105a7d8a2c75838` |
| controller_status | **ARCHIVING_30EP** |
| heartbeat_utc | 2026-12-23T12:19:04Z |
| heartbeat freshness | **FRESH** (age 0 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `832a091fd8c3` |
| brain hold_requested / stop_requested | False / False |
| current_error | - |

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
| current_cell_status | COMPLETED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-23T11:27:45Z", "candidate": "C015", "decision_id": "D0023", "evidence_commit": "9eb9dcb0cda05a874e3d034e1c8fa0d62366c7bd", "gate_pass": true, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": 0.46909523809523535, "P0.d_A_last": 1.4399999999999977, "P0.d_F_last": 1.7300000000000004, "P3.d_A_inc": 0.9093623930678909, "P3.d_A_last": 1.9399999999999995, "P3.d_F_last": 0.7400000000000002}, "verdict": "STAGE_PASSED"}` |
| evidence_sync_status | **LOCAL_VALIDATED** |
| last_verified_evidence_commit | `9eb9dcb0cda0` |

### Cells (30ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | COMPLETED | 1 | `7dfec3241f23` |  |
| P3_s0 | P3 | 0 | COMPLETED | 1 | `7dfec3241f23` |  |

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
| C015 | a_map_continuity | stage30_running | STAGE_PASSED | - | - |  |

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

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0014 | 2026-12-22T16:09:30Z | C008 | 30ep | STAGE_PASSED | 4 | `0235ce71b669` |
| D0015 | 2026-12-23T02:13:00Z | C008 | 200ep | ALGORITHM_GATE_FAILED | 2 | `3e7d1833531e` |
| D0016 | 2026-12-23T03:15:04Z | C009 | 10ep | STAGE_PASSED | 6 | `059b6ccbad7d` |
| D0017 | 2026-12-23T04:12:37Z | C009 | 30ep | ALGORITHM_GATE_FAILED | 4 | `022cd58e2e0c` |
| D0018 | 2026-12-23T05:58:20Z | C010 | 10ep | ALGORITHM_GATE_FAILED | 6 | `2ca43bc4a141` |
| D0019 | 2026-12-23T06:44:20Z | C011 | 10ep | ALGORITHM_GATE_FAILED | 6 | `939c22b819f1` |
| D0020 | 2026-12-23T07:34:45Z | C012 | 10ep | ALGORITHM_GATE_FAILED | 2 | `b092ee443294` |
| D0021 | 2026-12-23T08:48:59Z | C013 | 10ep | ALGORITHM_GATE_FAILED | 6 | `0ac8832ccdbe` |
| D0022 | 2026-12-23T10:26:23Z | C014 | 10ep | ALGORITHM_GATE_FAILED | 6 | `2ef44749110b` |
| D0023 | 2026-12-23T11:27:45Z | C015 | 10ep | STAGE_PASSED | 6 | `9eb9dcb0cda0` |

## Latest events (last 12 of 9521)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 9510 | 2026-12-23T11:28:34Z | STAGE_STARTED | C015 | 30ep | None | RUNNING |
| 9511 | 2026-12-23T11:28:34Z | CELL_QUEUED | C015 | 30ep | P0_s0 | QUEUED |
| 9512 | 2026-12-23T11:28:34Z | CELL_STARTED | C015 | 30ep | P0_s0 | RUNNING |
| 9513 | 2026-12-23T11:28:35Z | CELL_QUEUED | C015 | 30ep | P3_s0 | QUEUED |
| 9514 | 2026-12-23T11:28:35Z | CELL_STARTED | C015 | 30ep | P3_s0 | RUNNING |
| 9515 | 2026-12-23T12:19:23Z | STATE_TRANSITION | C015 | 30ep | None | FINALIZING_30EP |
| 9516 | 2026-12-23T12:19:23Z | CELL_COMPLETED | C015 | 30ep | P0_s0 | COMPLETED |
| 9517 | 2026-12-23T12:19:23Z | CELL_COMPLETED | C015 | 30ep | P3_s0 | COMPLETED |
| 9518 | 2026-12-23T12:19:23Z | STAGE_FINALIZED | C015 | 30ep | None | metrics_computed |
| 9519 | 2026-12-23T12:19:23Z | STATE_TRANSITION | C015 | 30ep | None | ARCHIVING_30EP |
| 9520 | 2026-12-23T12:19:23Z | EVIDENCE_GENERATING | C015 | 30ep | None | GENERATING |
| 9521 | 2026-12-23T12:19:23Z | EVIDENCE_LOCAL_VALIDATED | C015 | 30ep | None | LOCAL_VALIDATED |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

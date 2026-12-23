# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-23T21:01:51Z

## Controller

| field | value |
|---|---|
| controller_run_id | `f9aebbd901794e6c8b984e1e7d9d5ce2` |
| controller_status | **IDLE** |
| heartbeat_utc | 2026-12-23T21:01:51Z |
| heartbeat freshness | **FRESH** (age 1 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `02a46f0ae25e` |
| brain hold_requested / stop_requested | False / False |
| current_error | - |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C020** |
| parent_candidate | C015 |
| candidate_code_sha | `1ab247e5d0069ed1f376a0cc2827978831476437` |
| direction / hypothesis | a_map_continuity / C019's affine covariance replacement caused broad old-task retention loss and is excluded. Returning to C015, C020 tests the direction-A hypothesis that C005's  |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | COMPLETED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-23T16:34:16Z", "candidate": "C019", "decision_id": "D0028", "evidence_commit": "592c32ec8d6d2226273ebb7e4c84e911e417f656", "gate_pass": false, "gate_policy": "v3_strict", "reasons": ["P0.d_A_inc not > 0 (-0.6756)", "P0.d_A_last not > 0 (-0.2500)", "P0.d_F_last not > 0 (-9.4800)", "P3.d_A_inc not > 0 (-1.3682)"], "stage": "10ep", "vector": {"P0.d_A_inc": -0.6755555555555475, "P0.d_A_last": -0.25, "P0.d_F_last": -9.479999999999999, "P3.d_A_inc": -1.3681842293413524, "P3.d_A_last": -1.75, "P3.d_F_last": -21.47}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **NOT_CREATED** |
| last_verified_evidence_commit | `592c32ec8d6d` |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | COMPLETED | 1 | `1ab247e5d006` |  |
| P3_s0 | P3 | 0 | COMPLETED | 1 | `1ab247e5d006` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C013 | apg_long_horizon | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C014 | open_direction | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C015 | a_map_continuity | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.26818650793650534, "d_A_last": 0.01999 |
| C016 | transport_composition | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 12/20 < |
| C017 | lebt_basis_geometry | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C018 | apg_long_horizon | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%) |
| C019 | open_direction | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.6756); P0.d_A_last not > 0 (-0.2500); P |
| C020 | a_map_continuity | stage10_running | - | - | - |  |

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
| C016 | 10ep | SYNCED | True | `4d6f0612283e` | 14 |
| C017 | 10ep | SYNCED | True | `b18e4a1cdda9` | 14 |
| C018 | 10ep | SYNCED | True | `684e25f82517` | 14 |
| C019 | 10ep | SYNCED | True | `592c32ec8d6d` | 14 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0019 | 2026-12-23T06:44:20Z | C011 | 10ep | ALGORITHM_GATE_FAILED | 6 | `939c22b819f1` |
| D0020 | 2026-12-23T07:34:45Z | C012 | 10ep | ALGORITHM_GATE_FAILED | 2 | `b092ee443294` |
| D0021 | 2026-12-23T08:48:59Z | C013 | 10ep | ALGORITHM_GATE_FAILED | 6 | `0ac8832ccdbe` |
| D0022 | 2026-12-23T10:26:23Z | C014 | 10ep | ALGORITHM_GATE_FAILED | 6 | `2ef44749110b` |
| D0023 | 2026-12-23T11:27:45Z | C015 | 10ep | STAGE_PASSED | 6 | `9eb9dcb0cda0` |
| D0024 | 2026-12-23T12:20:45Z | C015 | 30ep | ALGORITHM_GATE_FAILED | 5 | `e046e0ba7c69` |
| D0025 | 2026-12-23T13:16:39Z | C016 | 10ep | ALGORITHM_GATE_FAILED | 6 | `4d6f0612283e` |
| D0026 | 2026-12-23T14:08:13Z | C017 | 10ep | ALGORITHM_GATE_FAILED | 6 | `b18e4a1cdda9` |
| D0027 | 2026-12-23T15:20:55Z | C018 | 10ep | ALGORITHM_GATE_FAILED | 6 | `684e25f82517` |
| D0028 | 2026-12-23T16:34:16Z | C019 | 10ep | ALGORITHM_GATE_FAILED | 0 | `592c32ec8d6d` |

## Latest events (last 12 of 1885)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 16307 | 2026-12-23T20:18:11Z | CELL_STARTED | C020 | 10ep | P3_s0 | RUNNING |
| 16308 | 2026-12-23T20:18:11Z | STAGE_STARTED | C020 | 10ep | None | RUNNING |
| 16309 | 2026-12-23T20:52:58Z | STATE_TRANSITION | C020 | 10ep | None | FINALIZING_10EP |
| 16310 | 2026-12-23T20:52:58Z | CELL_COMPLETED | C020 | 10ep | P0_s0 | COMPLETED |
| 16311 | 2026-12-23T20:52:58Z | CELL_COMPLETED | C020 | 10ep | P3_s0 | COMPLETED |
| 16312 | 2026-12-23T20:52:58Z | STAGE_FINALIZED | C020 | 10ep | None | metrics_computed |
| 16313 | 2026-12-23T20:52:58Z | STATE_TRANSITION | C020 | 10ep | None | ARCHIVING_10EP |
| 16314 | 2026-12-23T20:52:58Z | EVIDENCE_GENERATING | C020 | 10ep | None | GENERATING |
| 16315 | 2026-12-23T20:53:02Z | EVIDENCE_LOCAL_VALIDATED | C020 | 10ep | None | LOCAL_VALIDATED |
| 16316 | 2026-12-23T21:01:51Z | STATE_TRANSITION | C020 | 10ep | None | RECOVERING |
| 16317 | 2026-12-23T21:01:51Z | CONTROLLER_STARTED | C020 | 10ep | None | RECOVERING |
| 16318 | 2026-12-23T21:01:51Z | STATE_TRANSITION | C020 | 10ep | None | IDLE |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

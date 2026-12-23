# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-23T21:03:10Z

## Controller

| field | value |
|---|---|
| controller_run_id | `f9aebbd901794e6c8b984e1e7d9d5ce2` |
| controller_status | **CREATING_NEXT_CANDIDATE** |
| heartbeat_utc | 2026-12-23T21:02:21Z |
| heartbeat freshness | **FRESH** (age 19 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `c7e52a269070` |
| brain hold_requested / stop_requested | False / False |
| current_error | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%) |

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
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-23T21:03:10Z", "candidate": "C020", "decision_id": "D0029", "evidence_commit": "af1a40240afc2dc390204c0c4f9fc31c4ce1c622", "gate_pass": false, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": 0.4541547619047641, "P0.d_A_last": 1.3900000000000006, "P0.d_F_last": 1.7100000000000009, "P3.d_A_inc": 0.8973699639713608, "P3.d_A_last": 1.6600000000000001, "P3.d_F_last": 0.4599999999999991}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `af1a40240afc` |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 2 | `1ab247e5d006` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 2 | `1ab247e5d006` |  |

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
| C020 | a_map_continuity | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |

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
| C020 | 10ep | SYNCED | True | `af1a40240afc` | 68 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0020 | 2026-12-23T07:34:45Z | C012 | 10ep | ALGORITHM_GATE_FAILED | 2 | `b092ee443294` |
| D0021 | 2026-12-23T08:48:59Z | C013 | 10ep | ALGORITHM_GATE_FAILED | 6 | `0ac8832ccdbe` |
| D0022 | 2026-12-23T10:26:23Z | C014 | 10ep | ALGORITHM_GATE_FAILED | 6 | `2ef44749110b` |
| D0023 | 2026-12-23T11:27:45Z | C015 | 10ep | STAGE_PASSED | 6 | `9eb9dcb0cda0` |
| D0024 | 2026-12-23T12:20:45Z | C015 | 30ep | ALGORITHM_GATE_FAILED | 5 | `e046e0ba7c69` |
| D0025 | 2026-12-23T13:16:39Z | C016 | 10ep | ALGORITHM_GATE_FAILED | 6 | `4d6f0612283e` |
| D0026 | 2026-12-23T14:08:13Z | C017 | 10ep | ALGORITHM_GATE_FAILED | 6 | `b18e4a1cdda9` |
| D0027 | 2026-12-23T15:20:55Z | C018 | 10ep | ALGORITHM_GATE_FAILED | 6 | `684e25f82517` |
| D0028 | 2026-12-23T16:34:16Z | C019 | 10ep | ALGORITHM_GATE_FAILED | 0 | `592c32ec8d6d` |
| D0029 | 2026-12-23T21:03:10Z | C020 | 10ep | ALGORITHM_GATE_FAILED | 6 | `af1a40240afc` |

## Latest events (last 12 of 1917)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 16339 | 2026-12-23T21:02:44Z | EVIDENCE_GENERATING | C020 | 10ep | None | GENERATING |
| 16340 | 2026-12-23T21:02:48Z | EVIDENCE_LOCAL_VALIDATED | C020 | 10ep | None | LOCAL_VALIDATED |
| 16341 | 2026-12-23T21:03:10Z | EVIDENCE_REMOTE_VERIFIED | C020 | 10ep | None | REMOTE_VERIFIED |
| 16342 | 2026-12-23T21:03:10Z | EVIDENCE_ARCHIVED | C020 | 10ep | None | ARCHIVED |
| 16343 | 2026-12-23T21:03:10Z | STATE_TRANSITION | C020 | 10ep | None | EVALUATING_10EP_GATE |
| 16344 | 2026-12-23T21:03:10Z | CELL_ARCHIVED | C020 | 10ep | P0_s0 | ARCHIVED |
| 16345 | 2026-12-23T21:03:10Z | CELL_ARCHIVED | C020 | 10ep | P3_s0 | ARCHIVED |
| 16346 | 2026-12-23T21:03:10Z | GATE_EVALUATED | C020 | 10ep | None | ALGORITHM_GATE_FAILED |
| 16347 | 2026-12-23T21:03:10Z | DECISION_RECORDED | C020 | 10ep | None | ALGORITHM_GATE_FAILED |
| 16348 | 2026-12-23T21:03:10Z | GATE_FAILED | C020 | 10ep | None | ALGORITHM_GATE_FAILED |
| 16349 | 2026-12-23T21:03:10Z | STATE_TRANSITION | C020 | 10ep | None | CREATING_NEXT_CANDIDATE |
| 16350 | 2026-12-23T21:03:10Z | CANDIDATE_ARCHIVED | C020 | 10ep | None | ALGORITHM_GATE_FAILED |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

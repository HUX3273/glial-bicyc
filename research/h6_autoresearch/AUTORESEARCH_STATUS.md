# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-24T05:02:42Z

## Controller

| field | value |
|---|---|
| controller_run_id | `8e7f421777144dfd8715d1e6309a6a94` |
| controller_status | **IMPLEMENTING_CANDIDATE** |
| heartbeat_utc | 2026-12-24T05:01:28Z |
| heartbeat freshness | **FRESH** (age 14 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `534173a186db` |
| brain hold_requested / stop_requested | False / False |
| current_error | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.0178); coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 9/20 < 16/20 (80%) |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C027** |
| parent_candidate | C015 |
| candidate_code_sha | `12ff07fbeb5f429dcd8e2d986dedffb52f3c36c8` |
| direction / hypothesis | E/bidirectional_cycle_consistency: adapter-only two-sided BiCyc cycle gradients / The existing BiCyc cycle objectives are one-sided in autograd: each detached inner map prevents cycle stationarity with respect to that map, permitting inverse- |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-24T04:32:47Z", "candidate": "C026", "decision_id": "D0035", "evidence_commit": "3c19bfcefafc36e488926a7f43efb9d6d733ed4f", "gate_pass": false, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": -0.017833333333335588, "P0.d_A_last": 0.5399999999999991, "P0.d_F_last": 1.2300000000000004, "P3.d_A_inc": 0.05668575765479744, "P3.d_A_last": 0.4299999999999997, "P3.d_F_last": 1.7699999999999996}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `3c19bfcefafc` |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `e17aab53bcdf` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `e17aab53bcdf` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C020 | a_map_continuity | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C021 | transport_composition | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.2605); P0.d_F_last not > 0 (-5.5500); P |
| C022 | lebt_basis_geometry | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C023 | apg_long_horizon | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 14/20 < |
| C024 | open_direction | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 14/20 < |
| C025 | a_map_continuity | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 14/20 < |
| C026 | C/transport_composition: nonlinear QMC Jensen-mean closure | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.0178); coverage P0 seed0 6/10 < 8/10 (8 |
| C027 | E/bidirectional_cycle_consistency: adapter-only two-sided BiCyc cycle gradients | stage10_running | - | - | - |  |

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
| C021 | 10ep | SYNCED | True | `3c5f0965d82f` | 68 |
| C022 | 10ep | SYNCED | True | `127e21e4c549` | 67 |
| C023 | 10ep | SYNCED | True | `d3e55691be80` | 67 |
| C024 | 10ep | SYNCED | True | `64e6dac9d1c6` | 68 |
| C025 | 10ep | SYNCED | True | `07c23c4c78bc` | 68 |
| C026 | 10ep | SYNCED | True | `3c19bfcefafc` | 67 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0026 | 2026-12-23T14:08:13Z | C017 | 10ep | ALGORITHM_GATE_FAILED | 6 | `b18e4a1cdda9` |
| D0027 | 2026-12-23T15:20:55Z | C018 | 10ep | ALGORITHM_GATE_FAILED | 6 | `684e25f82517` |
| D0028 | 2026-12-23T16:34:16Z | C019 | 10ep | ALGORITHM_GATE_FAILED | 0 | `592c32ec8d6d` |
| D0029 | 2026-12-23T21:03:10Z | C020 | 10ep | ALGORITHM_GATE_FAILED | 6 | `af1a40240afc` |
| D0030 | 2026-12-23T23:02:19Z | C021 | 10ep | ALGORITHM_GATE_FAILED | 3 | `3c5f0965d82f` |
| D0031 | 2026-12-24T00:16:28Z | C022 | 10ep | ALGORITHM_GATE_FAILED | 6 | `127e21e4c549` |
| D0032 | 2026-12-24T01:13:07Z | C023 | 10ep | ALGORITHM_GATE_FAILED | 6 | `d3e55691be80` |
| D0033 | 2026-12-24T02:21:21Z | C024 | 10ep | ALGORITHM_GATE_FAILED | 6 | `64e6dac9d1c6` |
| D0034 | 2026-12-24T03:22:46Z | C025 | 10ep | ALGORITHM_GATE_FAILED | 6 | `07c23c4c78bc` |
| D0035 | 2026-12-24T04:32:47Z | C026 | 10ep | ALGORITHM_GATE_FAILED | 5 | `3c19bfcefafc` |

## Latest events (last 12 of 2182)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 16604 | 2026-12-24T04:32:47Z | STATE_TRANSITION | C026 | 10ep | None | CREATING_NEXT_CANDIDATE |
| 16605 | 2026-12-24T04:32:47Z | CANDIDATE_ARCHIVED | C026 | 10ep | None | ALGORITHM_GATE_FAILED |
| 16606 | 2026-12-24T04:32:49Z | STATE_TRANSITION | C026 | 10ep | None | DESIGNING_CANDIDATE |
| 16607 | 2026-12-24T04:32:49Z | STATE_TRANSITION | C026 | 10ep | None | IMPLEMENTING_CANDIDATE |
| 16608 | 2026-12-24T04:32:49Z | CANDIDATE_CREATED | C027 | 10ep | None | created |
| 16609 | 2026-12-24T04:32:51Z | EVOLVE_TASK_QUEUED | C027 | 10ep | None | WAITING |
| 16610 | 2026-12-24T04:32:53Z | EVOLVE_TASK_WAITING | C027 | 10ep | None | WAITING |
| 16611 | 2026-12-24T04:41:03Z | EVOLVE_TASK_WAITING | C027 | 10ep | None | WAITING |
| 16612 | 2026-12-24T05:01:52Z | RESEARCH_MEMORY_SYNC_PENDING | C027 | 10ep | None | SYNC_PENDING |
| 16613 | 2026-12-24T05:01:52Z | POSTMORTEM_RECORDED | C026 | 10ep | None | KNOWLEDGE_APPENDED |
| 16614 | 2026-12-24T05:01:52Z | AGENT_OUTPUT_RECEIVED | C027 | 10ep | None | structured_output |
| 16615 | 2026-12-24T05:02:42Z | CANDIDATE_CODE_COMMITTED | C027 | 10ep | None | IMPLEMENTATION_READY |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

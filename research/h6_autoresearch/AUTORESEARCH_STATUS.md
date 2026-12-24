# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-24T00:38:13Z

## Controller

| field | value |
|---|---|
| controller_run_id | `5761ae9f29f34a738d3e413e885988b8` |
| controller_status | **IMPLEMENTING_CANDIDATE** |
| heartbeat_utc | 2026-12-24T00:36:39Z |
| heartbeat freshness | **FRESH** (age 4 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `3c1307d7a509` |
| brain hold_requested / stop_requested | False / False |
| current_error | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C022** |
| parent_candidate | C015 |
| candidate_code_sha | `e2e023c48c10bc861f9f9b3aec6d05e53f31793a` |
| direction / hypothesis | lebt_basis_geometry / C015's inherited whitened-Fisher helper applies eigenvalue-derived energy to SVD-transformed columns, whose order/orientation need not match the Fisher spectrum |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-24T00:16:28Z", "candidate": "C022", "decision_id": "D0031", "evidence_commit": "127e21e4c549c4a6776c5df878b0abcc5afdfe6c", "gate_pass": false, "gate_policy": "v3_strict", "reasons": ["coverage P3 seed0 15/20 < 16/20 (80%)"], "stage": "10ep", "vector": {"P0.d_A_inc": 0.3691269841269822, "P0.d_A_last": 1.2300000000000004, "P0.d_F_last": 1.5, "P3.d_A_inc": 0.5250667892049492, "P3.d_A_last": 0.9600000000000009, "P3.d_F_last": 0.2599999999999998}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **NOT_CREATED** |
| last_verified_evidence_commit | `127e21e4c549` |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `e2e023c48c10` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `e2e023c48c10` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C016 | transport_composition | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 12/20 < |
| C017 | lebt_basis_geometry | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C018 | apg_long_horizon | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%) |
| C019 | open_direction | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.6756); P0.d_A_last not > 0 (-0.2500); P |
| C020 | a_map_continuity | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C021 | transport_composition | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.2605); P0.d_F_last not > 0 (-5.5500); P |
| C022 | lebt_basis_geometry | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C023 | apg_long_horizon | agent_waiting | - | - | - |  |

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

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0022 | 2026-12-23T10:26:23Z | C014 | 10ep | ALGORITHM_GATE_FAILED | 6 | `2ef44749110b` |
| D0023 | 2026-12-23T11:27:45Z | C015 | 10ep | STAGE_PASSED | 6 | `9eb9dcb0cda0` |
| D0024 | 2026-12-23T12:20:45Z | C015 | 30ep | ALGORITHM_GATE_FAILED | 5 | `e046e0ba7c69` |
| D0025 | 2026-12-23T13:16:39Z | C016 | 10ep | ALGORITHM_GATE_FAILED | 6 | `4d6f0612283e` |
| D0026 | 2026-12-23T14:08:13Z | C017 | 10ep | ALGORITHM_GATE_FAILED | 6 | `b18e4a1cdda9` |
| D0027 | 2026-12-23T15:20:55Z | C018 | 10ep | ALGORITHM_GATE_FAILED | 6 | `684e25f82517` |
| D0028 | 2026-12-23T16:34:16Z | C019 | 10ep | ALGORITHM_GATE_FAILED | 0 | `592c32ec8d6d` |
| D0029 | 2026-12-23T21:03:10Z | C020 | 10ep | ALGORITHM_GATE_FAILED | 6 | `af1a40240afc` |
| D0030 | 2026-12-23T23:02:19Z | C021 | 10ep | ALGORITHM_GATE_FAILED | 3 | `3c5f0965d82f` |
| D0031 | 2026-12-24T00:16:28Z | C022 | 10ep | ALGORITHM_GATE_FAILED | 6 | `127e21e4c549` |

## Latest events (last 12 of 2019)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 16441 | 2026-12-24T00:16:31Z | CANDIDATE_CREATED | C023 | 10ep | None | created |
| 16442 | 2026-12-24T00:16:32Z | EVOLVE_TASK_QUEUED | C023 | 10ep | None | WAITING |
| 16443 | 2026-12-24T00:16:38Z | STATE_TRANSITION | C023 | 10ep | None | RECOVERING |
| 16444 | 2026-12-24T00:16:38Z | CONTROLLER_STARTED | C023 | 10ep | None | RECOVERING |
| 16445 | 2026-12-24T00:16:38Z | STATE_TRANSITION | C023 | 10ep | None | IDLE |
| 16446 | 2026-12-24T00:16:38Z | STATE_TRANSITION | C023 | 10ep | None | DESIGNING_CANDIDATE |
| 16447 | 2026-12-24T00:16:38Z | STATE_TRANSITION | C023 | 10ep | None | IMPLEMENTING_CANDIDATE |
| 16448 | 2026-12-24T00:16:38Z | EVOLVE_TASK_WAITING | C023 | 10ep | None | WAITING |
| 16449 | 2026-12-24T00:26:57Z | EVOLVE_TASK_WAITING | C023 | 10ep | None | WAITING |
| 16450 | 2026-12-24T00:38:13Z | RESEARCH_MEMORY_SYNC_PENDING | C023 | 10ep | None | SYNC_PENDING |
| 16451 | 2026-12-24T00:38:13Z | POSTMORTEM_RECORDED | C022 | 10ep | None | KNOWLEDGE_APPENDED |
| 16452 | 2026-12-24T00:38:13Z | AGENT_OUTPUT_RECEIVED | C023 | 10ep | None | structured_output |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

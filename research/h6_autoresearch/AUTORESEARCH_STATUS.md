# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-23T23:41:37Z

## Controller

| field | value |
|---|---|
| controller_run_id | `592320f696224a4d94d39c9aa21b3d78` |
| controller_status | **IDLE** |
| heartbeat_utc | 2026-12-23T23:40:39Z |
| heartbeat freshness | **FRESH** (age 27 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `bccd38f6bbd1` |
| brain hold_requested / stop_requested | False / False |
| current_error | agent output rejected: no candidate code changes found; no src/approach/ algorithm change; no candidate card research/h6_autoresearch/candidate_cards/C022*.md changed; changed_files mismatch: reported=['research/h6_autoresearch/candidate_cards/C022.md', 'src/approach/glia61/config.py', 'src/approach/h6_invariant_ops.py',  |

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
| last_stage_gate | `{"at": "2026-12-23T23:02:19Z", "candidate": "C021", "decision_id": "D0030", "evidence_commit": "3c5f0965d82f0fc3dacf2a8ef18b9b3521d0660c", "gate_pass": false, "gate_policy": "v3_strict", "reasons": ["P0.d_A_inc not > 0 (-0.2605)", "P0.d_F_last not > 0 (-5.5500)", "P3.d_F_last not > 0 (-6.7800)", "coverage P0 seed0 5/10 < 8/10 (80%)"], "stage": "10ep", "vector": {"P0.d_A_inc": -0.2605039682539605, "P0.d_A_last": 0.379999999999999, "P0.d_F_last": -5.549999999999999, "P3.d_A_inc": 0.17228960513171288, "P3.d_A_last": 0.40000000000000036, "P3.d_F_last": -6.779999999999999}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **NOT_CREATED** |
| last_verified_evidence_commit | `3c5f0965d82f` |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `968a0f5edbf3` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `968a0f5edbf3` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C015 | a_map_continuity | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.26818650793650534, "d_A_last": 0.01999 |
| C016 | transport_composition | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 12/20 < |
| C017 | lebt_basis_geometry | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C018 | apg_long_horizon | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%) |
| C019 | open_direction | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.6756); P0.d_A_last not > 0 (-0.2500); P |
| C020 | a_map_continuity | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C021 | transport_composition | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.2605); P0.d_F_last not > 0 (-5.5500); P |
| C022 | lebt_basis_geometry | stage10_running | - | - | - |  |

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

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0021 | 2026-12-23T08:48:59Z | C013 | 10ep | ALGORITHM_GATE_FAILED | 6 | `0ac8832ccdbe` |
| D0022 | 2026-12-23T10:26:23Z | C014 | 10ep | ALGORITHM_GATE_FAILED | 6 | `2ef44749110b` |
| D0023 | 2026-12-23T11:27:45Z | C015 | 10ep | STAGE_PASSED | 6 | `9eb9dcb0cda0` |
| D0024 | 2026-12-23T12:20:45Z | C015 | 30ep | ALGORITHM_GATE_FAILED | 5 | `e046e0ba7c69` |
| D0025 | 2026-12-23T13:16:39Z | C016 | 10ep | ALGORITHM_GATE_FAILED | 6 | `4d6f0612283e` |
| D0026 | 2026-12-23T14:08:13Z | C017 | 10ep | ALGORITHM_GATE_FAILED | 6 | `b18e4a1cdda9` |
| D0027 | 2026-12-23T15:20:55Z | C018 | 10ep | ALGORITHM_GATE_FAILED | 6 | `684e25f82517` |
| D0028 | 2026-12-23T16:34:16Z | C019 | 10ep | ALGORITHM_GATE_FAILED | 0 | `592c32ec8d6d` |
| D0029 | 2026-12-23T21:03:10Z | C020 | 10ep | ALGORITHM_GATE_FAILED | 6 | `af1a40240afc` |
| D0030 | 2026-12-23T23:02:19Z | C021 | 10ep | ALGORITHM_GATE_FAILED | 3 | `3c5f0965d82f` |

## Latest events (last 12 of 1981)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 16403 | 2026-12-23T23:22:55Z | LIVE_SYNC_VERIFIED | C022 | 10ep | None | SYNCED |
| 16404 | 2026-12-23T23:22:58Z | AGENT_STARTED | C022 | 10ep | None | RUNNING |
| 16405 | 2026-12-23T23:22:58Z | AGENT_TASK_QUEUED | C022 | 10ep | None | WAITING |
| 16406 | 2026-12-23T23:23:00Z | AGENT_TASK_WAITING | C022 | 10ep | None | WAITING |
| 16407 | 2026-12-23T23:30:42Z | AGENT_TASK_WAITING | C022 | 10ep | None | WAITING |
| 16408 | 2026-12-23T23:40:39Z | STATE_TRANSITION | C022 | 10ep | None | RECOVERING |
| 16409 | 2026-12-23T23:40:39Z | CONTROLLER_STARTED | C022 | 10ep | None | RECOVERING |
| 16410 | 2026-12-23T23:40:40Z | STATE_TRANSITION | C022 | 10ep | None | IDLE |
| 16411 | 2026-12-23T23:40:40Z | AGENT_TASK_WAITING | C022 | 10ep | None | WAITING |
| 16412 | 2026-12-23T23:41:28Z | AGENT_OUTPUT_RECEIVED | C022 | 10ep | None | structured_output |
| 16413 | 2026-12-23T23:41:28Z | AGENT_OUTPUT_RECEIVED | C022 | 10ep | None | structured_output |
| 16414 | 2026-12-23T23:41:37Z | CANDIDATE_CODE_COMMITTED | C022 | 10ep | None | IMPLEMENTATION_READY |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

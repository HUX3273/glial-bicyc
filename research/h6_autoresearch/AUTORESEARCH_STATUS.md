# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-23T15:58:00Z

## Controller

| field | value |
|---|---|
| controller_run_id | `861e9b72680a417fb105a7d8a2c75838` |
| controller_status | **IMPLEMENTING_CANDIDATE** |
| heartbeat_utc | 2026-12-23T15:57:22Z |
| heartbeat freshness | **FRESH** (age 38 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `69cd7bc79552` |
| brain hold_requested / stop_requested | False / False |
| current_error | git push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git ca65e8e8fd629aac70189e1be45008320ba6fba2:refs/heads/autoresearch-live failed (128): fatal: unable to access 'https://github.com/HUX3273/glial-bicyc.git/': OpenSSL SSL_connect: SSL_ERROR_SYSCALL in connection to github.com:443 
 |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C019** |
| parent_candidate | C015 |
| candidate_code_sha | `77ecf575e83b3a62577eb897299c5866f43bf2cb` |
| direction / hypothesis | open_direction / Repeated nonlinear QMC pushforward of old-class Gaussians through the current-task-fitted MLP adapter A_g distorts the within-class covariance shape; C015 30ep  |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-23T15:20:55Z", "candidate": "C018", "decision_id": "D0027", "evidence_commit": "684e25f82517053e37f0aa06a4a034abe4182552", "gate_pass": false, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": 0.4640952380952399, "P0.d_A_last": 1.3900000000000006, "P0.d_F_last": 1.6799999999999997, "P3.d_A_inc": 0.8923788333269762, "P3.d_A_last": 1.7100000000000009, "P3.d_F_last": 0.6799999999999997}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `684e25f82517` |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `e98efa7382d4` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `e98efa7382d4` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C012 | lebt_basis_geometry | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.0369); P0.d_A_last not > 0 (-0.3800); P |
| C013 | apg_long_horizon | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C014 | open_direction | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C015 | a_map_continuity | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.26818650793650534, "d_A_last": 0.01999 |
| C016 | transport_composition | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 12/20 < |
| C017 | lebt_basis_geometry | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C018 | apg_long_horizon | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%) |
| C019 | open_direction | stage10_running | - | - | - |  |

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

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0018 | 2026-12-23T05:58:20Z | C010 | 10ep | ALGORITHM_GATE_FAILED | 6 | `2ca43bc4a141` |
| D0019 | 2026-12-23T06:44:20Z | C011 | 10ep | ALGORITHM_GATE_FAILED | 6 | `939c22b819f1` |
| D0020 | 2026-12-23T07:34:45Z | C012 | 10ep | ALGORITHM_GATE_FAILED | 2 | `b092ee443294` |
| D0021 | 2026-12-23T08:48:59Z | C013 | 10ep | ALGORITHM_GATE_FAILED | 6 | `0ac8832ccdbe` |
| D0022 | 2026-12-23T10:26:23Z | C014 | 10ep | ALGORITHM_GATE_FAILED | 6 | `2ef44749110b` |
| D0023 | 2026-12-23T11:27:45Z | C015 | 10ep | STAGE_PASSED | 6 | `9eb9dcb0cda0` |
| D0024 | 2026-12-23T12:20:45Z | C015 | 30ep | ALGORITHM_GATE_FAILED | 5 | `e046e0ba7c69` |
| D0025 | 2026-12-23T13:16:39Z | C016 | 10ep | ALGORITHM_GATE_FAILED | 6 | `4d6f0612283e` |
| D0026 | 2026-12-23T14:08:13Z | C017 | 10ep | ALGORITHM_GATE_FAILED | 6 | `b18e4a1cdda9` |
| D0027 | 2026-12-23T15:20:55Z | C018 | 10ep | ALGORITHM_GATE_FAILED | 6 | `684e25f82517` |

## Latest events (last 12 of 14748)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 14737 | 2026-12-23T15:56:18Z | EVOLVE_TASK_WAITING | C019 | 10ep | None | WAITING |
| 14738 | 2026-12-23T15:56:18Z | EVOLVE_TASK_WAITING | C019 | 10ep | None | WAITING |
| 14739 | 2026-12-23T15:56:18Z | EVOLVE_TASK_WAITING | C019 | 10ep | None | WAITING |
| 14740 | 2026-12-23T15:56:18Z | EVOLVE_TASK_WAITING | C019 | 10ep | None | WAITING |
| 14741 | 2026-12-23T15:56:18Z | EVOLVE_TASK_WAITING | C019 | 10ep | None | WAITING |
| 14742 | 2026-12-23T15:56:18Z | EVOLVE_TASK_WAITING | C019 | 10ep | None | WAITING |
| 14743 | 2026-12-23T15:56:18Z | EVOLVE_TASK_WAITING | C019 | 10ep | None | WAITING |
| 14744 | 2026-12-23T15:56:18Z | EVOLVE_TASK_WAITING | C019 | 10ep | None | WAITING |
| 14745 | 2026-12-23T15:57:35Z | RESEARCH_MEMORY_SYNCED | C019 | 10ep | None | SYNCED |
| 14746 | 2026-12-23T15:57:35Z | POSTMORTEM_RECORDED | C018 | 10ep | None | KNOWLEDGE_APPENDED |
| 14747 | 2026-12-23T15:57:35Z | AGENT_OUTPUT_RECEIVED | C019 | 10ep | None | structured_output |
| 14748 | 2026-12-23T15:57:36Z | CANDIDATE_CODE_COMMITTED | C019 | 10ep | None | IMPLEMENTATION_READY |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

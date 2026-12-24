# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-24T06:11:04Z

## Controller

| field | value |
|---|---|
| controller_run_id | `8e7f421777144dfd8715d1e6309a6a94` |
| controller_status | **RUNNING_10EP** |
| heartbeat_utc | 2026-12-24T06:11:02Z |
| heartbeat freshness | **FRESH** (age 16 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNC_PENDING |
| last_verified_live_commit (previous) | `b370956582b3` |
| brain hold_requested / stop_requested | False / False |
| current_error | git push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git 1ab04c6183b0f8b2806f26fc78aa562e1ce88956:refs/heads/autoresearch-live failed (128): fatal: unable to access 'https://github.com/HUX3273/glial-bicyc.git/': OpenSSL SSL_read: OpenSSL/3.5.7: error:0A000126:SSL routines::unexpected eof while reading, errno 0
 |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C028** |
| parent_candidate | C015 |
| candidate_code_sha | `3847c595e032c198d013200038b9063b2bf1dfbc` |
| direction / hypothesis | C/transport_composition: frozen-D inverse-consistent QMC projection / The old-class QMC state recursion contains support-specific inverse inconsistency: the parent stores moments of Y=A_g(X) even when the already trained routed D_ |
| current_stage | 10ep |
| current_protocol / seed | P0 / 0 |
| cells completed / total | **0 / 2** |
| current_cell_status | RUNNING |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-24T05:36:01Z", "candidate": "C027", "decision_id": "D0036", "evidence_commit": "8d65be4e3b8a6b0b874e23f5cd467fe3da8657dd", "gate_pass": false, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": 0.6652103174603212, "P0.d_A_last": 1.3200000000000003, "P0.d_F_last": 1.1600000000000001, "P3.d_A_inc": 0.720532393045552, "P3.d_A_last": 0.6999999999999993, "P3.d_F_last": -1.0700000000000003}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `8d65be4e3b8a` |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | RUNNING | 1 | `` |  |
| P3_s0 | P3 | 0 | RUNNING | 1 | `` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C021 | transport_composition | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.2605); P0.d_F_last not > 0 (-5.5500); P |
| C022 | lebt_basis_geometry | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C023 | apg_long_horizon | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 14/20 < |
| C024 | open_direction | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 14/20 < |
| C025 | a_map_continuity | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 14/20 < |
| C026 | C/transport_composition: nonlinear QMC Jensen-mean closure | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.0178); coverage P0 seed0 6/10 < 8/10 (8 |
| C027 | E/bidirectional_cycle_consistency: adapter-only two-sided BiCyc cycle gradients | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-1.0700); coverage P3 seed0 12/20 < 16/20 |
| C028 | C/transport_composition: frozen-D inverse-consistent QMC projection | stage10_running | - | - | - |  |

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
| C027 | 10ep | SYNCED | True | `8d65be4e3b8a` | 67 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0027 | 2026-12-23T15:20:55Z | C018 | 10ep | ALGORITHM_GATE_FAILED | 6 | `684e25f82517` |
| D0028 | 2026-12-23T16:34:16Z | C019 | 10ep | ALGORITHM_GATE_FAILED | 0 | `592c32ec8d6d` |
| D0029 | 2026-12-23T21:03:10Z | C020 | 10ep | ALGORITHM_GATE_FAILED | 6 | `af1a40240afc` |
| D0030 | 2026-12-23T23:02:19Z | C021 | 10ep | ALGORITHM_GATE_FAILED | 3 | `3c5f0965d82f` |
| D0031 | 2026-12-24T00:16:28Z | C022 | 10ep | ALGORITHM_GATE_FAILED | 6 | `127e21e4c549` |
| D0032 | 2026-12-24T01:13:07Z | C023 | 10ep | ALGORITHM_GATE_FAILED | 6 | `d3e55691be80` |
| D0033 | 2026-12-24T02:21:21Z | C024 | 10ep | ALGORITHM_GATE_FAILED | 6 | `64e6dac9d1c6` |
| D0034 | 2026-12-24T03:22:46Z | C025 | 10ep | ALGORITHM_GATE_FAILED | 6 | `07c23c4c78bc` |
| D0035 | 2026-12-24T04:32:47Z | C026 | 10ep | ALGORITHM_GATE_FAILED | 5 | `3c19bfcefafc` |
| D0036 | 2026-12-24T05:36:01Z | C027 | 10ep | ALGORITHM_GATE_FAILED | 5 | `8d65be4e3b8a` |

## Latest events (last 12 of 2221)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 16643 | 2026-12-24T05:41:07Z | EVOLVE_TASK_WAITING | C028 | 10ep | None | WAITING |
| 16644 | 2026-12-24T05:58:53Z | RESEARCH_MEMORY_SYNC_PENDING | C028 | 10ep | None | SYNC_PENDING |
| 16645 | 2026-12-24T05:58:53Z | POSTMORTEM_RECORDED | C027 | 10ep | None | KNOWLEDGE_APPENDED |
| 16646 | 2026-12-24T05:58:53Z | AGENT_OUTPUT_RECEIVED | C028 | 10ep | None | structured_output |
| 16647 | 2026-12-24T05:59:49Z | CANDIDATE_CODE_COMMITTED | C028 | 10ep | None | IMPLEMENTATION_READY |
| 16648 | 2026-12-24T05:59:51Z | STATE_TRANSITION | C028 | 10ep | None | RUNNING_10EP |
| 16649 | 2026-12-24T05:59:51Z | CELL_QUEUED | C028 | 10ep | P0_s0 | QUEUED |
| 16650 | 2026-12-24T05:59:51Z | CELL_STARTED | C028 | 10ep | P0_s0 | RUNNING |
| 16651 | 2026-12-24T05:59:51Z | CELL_QUEUED | C028 | 10ep | P3_s0 | QUEUED |
| 16652 | 2026-12-24T05:59:51Z | CELL_STARTED | C028 | 10ep | P3_s0 | RUNNING |
| 16653 | 2026-12-24T05:59:51Z | STAGE_STARTED | C028 | 10ep | None | RUNNING |
| 16654 | 2026-12-24T06:11:48Z | LIVE_SYNC_PENDING | C028 | 10ep | None | SYNC_PENDING |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

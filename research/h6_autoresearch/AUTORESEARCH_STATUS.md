# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-24T10:38:17Z

## Controller

| field | value |
|---|---|
| controller_run_id | `8e7f421777144dfd8715d1e6309a6a94` |
| controller_status | **IMPLEMENTING_CANDIDATE** |
| heartbeat_utc | 2026-12-24T10:37:12Z |
| heartbeat freshness | **FRESH** (age 5 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `325ec69c1337` |
| brain hold_requested / stop_requested | False / False |
| current_error | git push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git 3d84a0757a345ea88044dbb086f5332ec897cd49:refs/heads/autoresearch-live failed (128): fatal: unable to access 'https://github.com/HUX3273/glial-bicyc.git/': CONNECT tunnel failed, response 502
 |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C031** |
| parent_candidate | C015 |
| candidate_code_sha | `671664cc791eddff391b555152c2a9d694346cf0` |
| direction / hypothesis | pivot: decision-aware inverse QMC state closure / C028's frozen-D Euclidean inverse residual can improve coordinate agreement while damaging old-class decisions. Correcting each detached QMC pushforward in the  |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-24T09:52:16Z", "candidate": "C031", "decision_id": "D0040", "evidence_commit": "e94a878f1a9e6a7c121b0d5cff7266b5f8e4c503", "gate_pass": false, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": 0.4579007936507935, "P0.d_A_last": 1.4100000000000001, "P0.d_F_last": 1.7400000000000002, "P3.d_A_inc": 0.9118066995783742, "P3.d_A_last": 1.6899999999999995, "P3.d_F_last": 0.4599999999999991}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `e94a878f1a9e` |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `671664cc791e` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `671664cc791e` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C025 | a_map_continuity | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 14/20 < |
| C026 | C/transport_composition: nonlinear QMC Jensen-mean closure | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.0178); coverage P0 seed0 6/10 < 8/10 (8 |
| C027 | E/bidirectional_cycle_consistency: adapter-only two-sided BiCyc cycle gradients | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-1.0700); coverage P3 seed0 12/20 < 16/20 |
| C028 | C/transport_composition: frozen-D inverse-consistent QMC projection | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_F_last not > 0 (-0.1700); P3.d_A_inc not > 0 (-1.7549); P |
| C029 | F/open_direction: readout-consistent target-norm spherical A-map regression | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_A_last not > 0 (-0.0300); P3.d_F_last not > 0 (-6.2400);  |
| C030 | pivot: identity-risk-normalized A-map transport objective | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-0.6300); coverage P0 seed0 6/10 < 8/10 ( |
| C031 | pivot: decision-aware inverse QMC state closure | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 13/20 < 16/20 (80%) |
| C032 | transport_composition | agent_waiting | - | - | - |  |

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
| C028 | 10ep | SYNCED | True | `d6221c717800` | 67 |
| C029 | 10ep | SYNCED | True | `b7df2119730f` | 67 |
| C030 | 10ep | SYNCED | True | `65e14b3d015d` | 67 |
| C031 | 10ep | SYNCED | True | `e94a878f1a9e` | 67 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0031 | 2026-12-24T00:16:28Z | C022 | 10ep | ALGORITHM_GATE_FAILED | 6 | `127e21e4c549` |
| D0032 | 2026-12-24T01:13:07Z | C023 | 10ep | ALGORITHM_GATE_FAILED | 6 | `d3e55691be80` |
| D0033 | 2026-12-24T02:21:21Z | C024 | 10ep | ALGORITHM_GATE_FAILED | 6 | `64e6dac9d1c6` |
| D0034 | 2026-12-24T03:22:46Z | C025 | 10ep | ALGORITHM_GATE_FAILED | 6 | `07c23c4c78bc` |
| D0035 | 2026-12-24T04:32:47Z | C026 | 10ep | ALGORITHM_GATE_FAILED | 5 | `3c19bfcefafc` |
| D0036 | 2026-12-24T05:36:01Z | C027 | 10ep | ALGORITHM_GATE_FAILED | 5 | `8d65be4e3b8a` |
| D0037 | 2026-12-24T06:31:57Z | C028 | 10ep | ALGORITHM_GATE_FAILED | 2 | `d6221c717800` |
| D0038 | 2026-12-24T07:41:08Z | C029 | 10ep | ALGORITHM_GATE_FAILED | 4 | `b7df2119730f` |
| D0039 | 2026-12-24T08:44:40Z | C030 | 10ep | ALGORITHM_GATE_FAILED | 5 | `65e14b3d015d` |
| D0040 | 2026-12-24T09:52:16Z | C031 | 10ep | ALGORITHM_GATE_FAILED | 6 | `e94a878f1a9e` |

## Latest events (last 12 of 2363)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 16785 | 2026-12-24T09:52:18Z | STATE_TRANSITION | C031 | 10ep | None | IMPLEMENTING_CANDIDATE |
| 16786 | 2026-12-24T09:52:18Z | CANDIDATE_CREATED | C032 | 10ep | None | created |
| 16787 | 2026-12-24T09:52:21Z | EVOLVE_TASK_QUEUED | C032 | 10ep | None | WAITING |
| 16788 | 2026-12-24T09:52:23Z | EVOLVE_TASK_WAITING | C032 | 10ep | None | WAITING |
| 16789 | 2026-12-24T10:00:36Z | EVOLVE_TASK_WAITING | C032 | 10ep | None | WAITING |
| 16790 | 2026-12-24T10:27:51Z | LIVE_SYNC_PENDING | C032 | 10ep | None | SYNC_PENDING |
| 16791 | 2026-12-24T10:30:53Z | LIVE_SYNC_VERIFIED | C032 | 10ep | None | SYNCED |
| 16792 | 2026-12-24T10:33:47Z | LIVE_SYNC_PENDING | C032 | 10ep | None | SYNC_PENDING |
| 16793 | 2026-12-24T10:38:02Z | LIVE_SYNC_VERIFIED | C032 | 10ep | None | SYNCED |
| 16794 | 2026-12-24T10:38:16Z | RESEARCH_MEMORY_SYNCED | C032 | 10ep | None | SYNCED |
| 16795 | 2026-12-24T10:38:17Z | POSTMORTEM_RECORDED | C031 | 10ep | None | KNOWLEDGE_APPENDED |
| 16796 | 2026-12-24T10:38:17Z | AGENT_OUTPUT_RECEIVED | C032 | 10ep | None | structured_output |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

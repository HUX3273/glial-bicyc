# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-25T08:15:25Z

## Controller

| field | value |
|---|---|
| controller_run_id | `5bc3f61da2164e4d83a1d792871573eb` |
| controller_status | **IMPLEMENTING_CANDIDATE** |
| heartbeat_utc | 2026-12-25T08:15:08Z |
| heartbeat freshness | **FRESH** (age 7 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNC_PENDING |
| last_verified_live_commit (previous) | `f26b74a49a4e` |
| brain hold_requested / stop_requested | False / False |
| current_error | git fetch --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git +refs/heads/autoresearch-live:refs/remotes/evidence_verify_81792061 failed (128): fatal: unable to access 'https://github.com/HUX3273/glial-bicyc.git/': OpenSSL SSL_read: OpenSSL/3.5.7: error:0A000126:SSL routines::unexpected eof while reading, errno 0
 |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C041** |
| parent_candidate | C015 |
| candidate_code_sha | `-` |
| direction / hypothesis | open_direction / [direction F] New source-grounded mechanisms beyond the fixed directions |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-25T07:21:33Z", "candidate": "C040", "decision_id": "D0051", "evidence_commit": "3dea9c09ec4ebbbaadf9d2131a2aa23a7802b498", "gate_pass": false, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": 0.45090079365079916, "P0.d_A_last": 1.2899999999999991, "P0.d_F_last": 1.6400000000000006, "P3.d_A_inc": 0.8926454274140063, "P3.d_A_last": 1.6400000000000006, "P3.d_F_last": 0.41000000000000014}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `3dea9c09ec4e` |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `aec7be4a4e4f` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `aec7be4a4e4f` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C034 | E/apg_transport_conflict_geometry: per-sample TCP-APG | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 13/20 < |
| C035 | F/open_direction: neutral-birth reactivation-Ca readout | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.26818650793650534, "d_A_last": 0.01999 |
| C036 | pivot: decision-aware Mahalanobis self-distance gauge on old-class readout covar | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.26818650793650534, "d_A_last": 0.01999 |
| C037 | A/a_map_continuity: curvature-only second-moment continuity with fresh momentum | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%) |
| C038 | C/transport_composition: target-residual augmented QMC Gaussian closure (RACE) | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C039 | D/lebt_temporal_geometry: trace-normalized full-support QMC C_slow covariance tr | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%) |
| C040 | E/apg_long_horizon: discriminative-subspace-aware transport decay | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C041 | open_direction | agent_waiting | - | - | - |  |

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
| C032 | 10ep | SYNCED | True | `7e725366c4bd` | 67 |
| C033 | 10ep | SYNCED | True | `673811d25f10` | 67 |
| C034 | 10ep | SYNCED | True | `fce0e70f6676` | 67 |
| C035 | 10ep | SYNCED | True | `2642d2609e4c` | 67 |
| C035 | 30ep | SYNCED | True | `f1c52725e45c` | 67 |
| C036 | 10ep | SYNCED | True | `e140d6b95079` | 67 |
| C036 | 30ep | SYNCED | True | `2952f13c1781` | 67 |
| C037 | 10ep | SYNCED | True | `397aab21d756` | 68 |
| C038 | 10ep | SYNCED | True | `426feb10b220` | 67 |
| C039 | 10ep | SYNCED | True | `d595af556c3d` | 67 |
| C040 | 10ep | SYNCED | True | `3dea9c09ec4e` | 67 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0042 | 2026-12-24T12:30:22Z | C033 | 10ep | ALGORITHM_GATE_FAILED | 6 | `673811d25f10` |
| D0043 | 2026-12-24T14:21:11Z | C034 | 10ep | ALGORITHM_GATE_FAILED | 6 | `fce0e70f6676` |
| D0044 | 2026-12-24T15:48:47Z | C035 | 10ep | STAGE_PASSED | 6 | `2642d2609e4c` |
| D0045 | 2026-12-24T16:35:58Z | C035 | 30ep | ALGORITHM_GATE_FAILED | 5 | `f1c52725e45c` |
| D0046 | 2026-12-25T01:02:53Z | C036 | 10ep | STAGE_PASSED | 6 | `e140d6b95079` |
| D0047 | 2026-12-25T01:55:06Z | C036 | 30ep | ALGORITHM_GATE_FAILED | 5 | `2952f13c1781` |
| D0048 | 2026-12-25T03:34:05Z | C037 | 10ep | ALGORITHM_GATE_FAILED | 6 | `397aab21d756` |
| D0049 | 2026-12-25T04:56:42Z | C038 | 10ep | ALGORITHM_GATE_FAILED | 6 | `426feb10b220` |
| D0050 | 2026-12-25T05:56:44Z | C039 | 10ep | ALGORITHM_GATE_FAILED | 6 | `d595af556c3d` |
| D0051 | 2026-12-25T07:21:33Z | C040 | 10ep | ALGORITHM_GATE_FAILED | 6 | `3dea9c09ec4e` |

## Latest events (last 12 of 2760)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 17182 | 2026-12-25T07:21:33Z | GATE_FAILED | C040 | 10ep | None | ALGORITHM_GATE_FAILED |
| 17183 | 2026-12-25T07:21:33Z | STATE_TRANSITION | C040 | 10ep | None | EVALUATING_10EP_GATE |
| 17184 | 2026-12-25T07:21:33Z | STATE_TRANSITION | C040 | 10ep | None | CREATING_NEXT_CANDIDATE |
| 17185 | 2026-12-25T07:21:33Z | CANDIDATE_ARCHIVED | C040 | 10ep | None | ALGORITHM_GATE_FAILED |
| 17186 | 2026-12-25T07:21:55Z | RESEARCH_MEMORY_SYNCED | C040 | 10ep | None | SYNCED |
| 17187 | 2026-12-25T07:21:55Z | STATE_TRANSITION | C040 | 10ep | None | DESIGNING_CANDIDATE |
| 17188 | 2026-12-25T07:21:55Z | STATE_TRANSITION | C040 | 10ep | None | IMPLEMENTING_CANDIDATE |
| 17189 | 2026-12-25T07:21:55Z | CANDIDATE_CREATED | C041 | 10ep | None | created |
| 17190 | 2026-12-25T07:21:58Z | EVOLVE_TASK_QUEUED | C041 | 10ep | None | WAITING |
| 17191 | 2026-12-25T07:22:20Z | RESEARCH_MEMORY_SYNCED | C041 | 10ep | None | SYNCED |
| 17192 | 2026-12-25T07:22:20Z | EVOLVE_TASK_WAITING | C041 | 10ep | None | WAITING |
| 17193 | 2026-12-25T08:14:54Z | LIVE_SYNC_PENDING | C041 | 10ep | None | SYNC_PENDING |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

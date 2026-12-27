# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-27T15:44:10Z

## Controller

| field | value |
|---|---|
| controller_run_id | `4806768a535047349c22c8093a073747` |
| controller_status | **CREATING_NEXT_CANDIDATE** |
| heartbeat_utc | 2026-12-27T15:43:47Z |
| heartbeat freshness | **FRESH** (age 26 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNC_PENDING |
| last_verified_live_commit (previous) | `406057ebd9ae` |
| brain hold_requested / stop_requested | False / False |
| controller_error | git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=30 push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git 0d81a4c9d57175046a42004fb9939d936c66083d:refs/heads/autoresearch-live failed (128): fatal: unable to access 'https://github.com/HUX3273/glial-bicyc.git/': SSL certificate problem: unable to get local issuer certificate
 |
| current_error (lane A mirror) | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 14/20 < 16/20 (80%) |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C081** |
| parent_candidate | C074 |
| candidate_code_sha | `b95457ee4e68863215951f566da9d6da7f1b968e` |
| direction / hypothesis | autonomous (training-path anchor metric): spectral-mask-aligned new->old distill / On H6-AR's LEBT-active tasks the new-to-old distillation anchor L_new2old = mean_b ||D_g(z_new) - z_old||^2 is measured in the raw Euclidean feature metric over |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-27T15:34:58Z", "candidate": "C081", "decision_id": "D0091", "evidence_commit": "e96f12d23b2bd09b98e5d2843a7787044e0baaad", "gate_pass": false, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": 0.6431031746031834, "P0.d_A_last": 1.259999999999998, "P0.d_F_last": 1.5500000000000007, "P3.d_A_inc": 0.5672738459940447, "P3.d_A_last": 1.0099999999999998, "P3.d_F_last": 0.5}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **SYNC_PENDING** |
| last_verified_evidence_commit | `b1db913bbfdc` |

## Lanes

| lane | enabled | state | current_candidate | stage | error |
|---|---|---|---|---|---|
| A | True | POSTMORTEM | C081 | 10ep | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 14/20 < 16/20 (80%) |
| B | False | IDLE | - | - | - |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `b95457ee4e68` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `b95457ee4e68` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C075 | autonomous: boundary backbone state transition / tail weight averaging (C075 BTW | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C076 | autonomous: view-conditioned mixture prototype state and matched-view readout (C | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 1.174555555555557, "d_A_last": 1.1599999 |
| C077 | open_direction | superseded | - | - | - |  |
| C078 | open_direction | superseded | - | - | - |  |
| C079 | affine_support_anchor | superseded | - | - | - |  |
| C080 | affine_support_anchor | superseded | - | - | - |  |
| C081 | autonomous (training-path anchor metric): spectral-mask-aligned new->old distill | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 14/20 < |
| C082 | autonomous (state-statistics gauge): gauge-balanced LEBT sufficient statistics ( | stage10_running | - | - | - |  |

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
| C041 | 10ep | SYNCED | True | `1d918749d21e` | 67 |
| C042 | 10ep | SYNCED | True | `5c19eec6b2b5` | 67 |
| C043 | 10ep | SYNCED | True | `09664743511c` | 67 |
| C044 | 10ep | SYNCED | True | `d47193155ebc` | 67 |
| C045 | 10ep | SYNCED | True | `7c62d8027fae` | 67 |
| C046 | 10ep | SYNCED | True | `b7e337313742` | 67 |
| C047 | 10ep | SYNCED | True | `6e7f05e4aabe` | 68 |
| C048 | 10ep | SYNCED | True | `18a9081afea9` | 68 |
| C049 | 10ep | SYNCED | True | `eb80ab8cc431` | 68 |
| C050 | 10ep | SYNCED | True | `ebd23dd4383d` | 68 |
| C051 | 10ep | SYNCED | True | `59dbf8cbee09` | 68 |
| C051 | 30ep | SYNCED | True | `6d86d3bec6c8` | 68 |
| C052 | 10ep | SYNCED | True | `7b5d93e7631a` | 68 |
| C053 | 10ep | SYNCED | True | `0b0407ddbcb2` | 68 |
| C054 | 10ep | SYNCED | True | `8fe94fa3cf56` | 68 |
| C055 | 10ep | SYNCED | True | `57b586298301` | 68 |
| C056 | 10ep | SYNCED | True | `2d8ee9f9a8a5` | 68 |
| C057 | 10ep | SYNCED | True | `f4c52a22a889` | 68 |
| C059 | 10ep | SYNCED | True | `ca4a0818b08d` | 68 |
| C060 | 10ep | SYNCED | True | `1458e54ab404` | 68 |
| C061 | 10ep | SYNCED | True | `f1c5d95d6a5f` | 67 |
| C062 | 10ep | SYNCED | True | `2fb35a5cbee0` | 67 |
| C063 | 10ep | SYNCED | True | `aa7e018404ba` | 68 |
| C064 | 10ep | SYNCED | True | `422c9cbb196b` | 68 |
| C065 | 10ep | SYNCED | True | `6463df648149` | 68 |
| C066 | 10ep | SYNCED | True | `42d4401da645` | 68 |
| C067 | 10ep | SYNCED | True | `fd981be1798c` | 68 |
| C068 | 10ep | SYNCED | True | `62e4769dc2c2` | 68 |
| C069 | 10ep | SYNCED | True | `49dd41715c4d` | 68 |
| C070 | 10ep | SYNCED | True | `bf68754db079` | 68 |
| C071 | 10ep | SYNCED | True | `6a9e15c1ad4c` | 68 |
| C072 | 10ep | SYNCED | True | `b1db913bbfdc` | 68 |
| C073 | 10ep | SYNC_PENDING | False | `None` | 68 |
| C074 | 10ep | SYNC_PENDING | False | `None` | 68 |
| C074 | 200ep | SYNC_PENDING | False | `None` | 78 |
| C074 | 30ep | SYNC_PENDING | False | `None` | 68 |
| C075 | 10ep | SYNC_PENDING | False | `None` | 69 |
| C076 | 10ep | SYNC_PENDING | False | `None` | 69 |
| C076 | 30ep | SYNC_PENDING | False | `None` | 69 |
| C081 | 10ep | SYNC_PENDING | False | `None` | 69 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0082 | 2026-12-27T02:42:27Z | C072 | 10ep | ALGORITHM_GATE_FAILED | 4 | `b1db913bbfdc` |
| D0083 | 2026-12-27T02:46:36Z | C071 | 10ep | ALGORITHM_GATE_FAILED | 2 | `6a9e15c1ad4c` |
| D0084 | 2026-12-27T05:32:52Z | C074 | 10ep | STAGE_PASSED | 6 | `7fe1d03e7395` |
| D0085 | 2026-12-27T05:34:47Z | C073 | 10ep | ALGORITHM_GATE_FAILED | 6 | `5c69d095bd01` |
| D0086 | 2026-12-27T06:29:06Z | C074 | 30ep | ALGORITHM_GATE_FAILED | 5 | `2624a7a9ae74` |
| D0087 | 2026-12-27T10:32:19Z | C074 | 200ep | ALGORITHM_GATE_FAILED | 5 | `7f08d218edd5` |
| D0088 | 2026-12-27T11:24:38Z | C075 | 10ep | ALGORITHM_GATE_FAILED | 6 | `6b921fa3bbd6` |
| D0089 | 2026-12-27T11:26:22Z | C076 | 10ep | STAGE_PASSED | 6 | `ea46f2e8711f` |
| D0090 | 2026-12-27T12:24:09Z | C076 | 30ep | ALGORITHM_GATE_FAILED | 5 | `63c974e3d0cd` |
| D0091 | 2026-12-27T15:34:58Z | C081 | 10ep | ALGORITHM_GATE_FAILED | 6 | `e96f12d23b2b` |

## Latest events (last 12 of 4633)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 19055 | 2026-12-27T15:34:57Z | EVIDENCE_SYNC_PENDING | C081 | 10ep | None | SYNC_PENDING |
| 19056 | 2026-12-27T15:34:57Z | EVIDENCE_SYNC_PENDING | C081 | 10ep | None | SYNC_PENDING |
| 19057 | 2026-12-27T15:34:57Z | EVIDENCE_SYNC_DEFERRED | C081 | 10ep | None | DEFERRED_REMOTE_SYNC |
| 19058 | 2026-12-27T15:34:58Z | CELL_ARCHIVED | C081 | 10ep | P0_s0 | ARCHIVED |
| 19059 | 2026-12-27T15:34:58Z | CELL_ARCHIVED | C081 | 10ep | P3_s0 | ARCHIVED |
| 19060 | 2026-12-27T15:34:58Z | GATE_EVALUATED | C081 | 10ep | None | ALGORITHM_GATE_FAILED |
| 19061 | 2026-12-27T15:34:58Z | DECISION_RECORDED | C081 | 10ep | None | ALGORITHM_GATE_FAILED |
| 19062 | 2026-12-27T15:34:58Z | GATE_FAILED | C081 | 10ep | None | ALGORITHM_GATE_FAILED |
| 19063 | 2026-12-27T15:34:58Z | STATE_TRANSITION | C081 | 10ep | None | EVALUATING_10EP_GATE |
| 19064 | 2026-12-27T15:34:58Z | STATE_TRANSITION | C081 | 10ep | None | CREATING_NEXT_CANDIDATE |
| 19065 | 2026-12-27T15:34:58Z | CANDIDATE_ARCHIVED | C081 | 10ep | None | ALGORITHM_GATE_FAILED |
| 19066 | 2026-12-27T15:44:05Z | RESEARCH_MEMORY_SYNC_PENDING | C081 | 10ep | None | SYNC_PENDING |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

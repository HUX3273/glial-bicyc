# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-25T16:19:55Z

## Controller

| field | value |
|---|---|
| controller_run_id | `5327cc98f3ca4cb3bad1607346eb1f65` |
| controller_status | **IMPLEMENTING_CANDIDATE** |
| heartbeat_utc | 2026-12-25T16:18:21Z |
| heartbeat freshness | **FRESH** (age 4 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `ca6a5182c8c5` |
| brain hold_requested / stop_requested | False / False |
| controller_error | - |
| current_error (lane A mirror) | - |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C041** |
| parent_candidate | C015 |
| candidate_code_sha | `505a1652de797f3a58b59010db4d696d0961e23e` |
| direction / hypothesis | F/open_direction: task-agnostic prototype-geometry acquisition objective / Task-local CE 只对当前任务 local_C 类的随机线性头优化未归一化特征，不惩罚新类特征与旧类原型的角度拥挤，而 canonical acc_tag 是在全部已见类上计算 L2-normalized Mahalanobis 分数的 argmax；这造成 C015 最新任务在 forgetting=0 时 |
| current_stage | 10ep |
| current_protocol / seed | P0 / 0 |
| cells completed / total | **0 / 2** |
| current_cell_status | RUNNING |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-25T07:21:33Z", "candidate": "C040", "decision_id": "D0051", "evidence_commit": "3dea9c09ec4ebbbaadf9d2131a2aa23a7802b498", "gate_pass": false, "gate_policy": "v3_strict", "reasons": ["coverage P0 seed0 7/10 < 8/10 (80%)", "coverage P3 seed0 15/20 < 16/20 (80%)"], "stage": "10ep", "vector": {"P0.d_A_inc": 0.45090079365079916, "P0.d_A_last": 1.2899999999999991, "P0.d_F_last": 1.6400000000000006, "P3.d_A_inc": 0.8926454274140063, "P3.d_A_last": 1.6400000000000006, "P3.d_F_last": 0.41000000000000014}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **NOT_CREATED** |
| last_verified_evidence_commit | `3dea9c09ec4e` |

## Lanes

| lane | enabled | state | current_candidate | stage | error |
|---|---|---|---|---|---|
| A | True | 10EP | C041 | 10ep | - |
| B | False | IDLE | - | - | - |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | RUNNING | 1 | `` |  |
| P3_s0 | P3 | 0 | RUNNING | 1 | `` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C035 | F/open_direction: neutral-birth reactivation-Ca readout | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.26818650793650534, "d_A_last": 0.01999 |
| C036 | pivot: decision-aware Mahalanobis self-distance gauge on old-class readout covar | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.26818650793650534, "d_A_last": 0.01999 |
| C037 | A/a_map_continuity: curvature-only second-moment continuity with fresh momentum | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%) |
| C038 | C/transport_composition: target-residual augmented QMC Gaussian closure (RACE) | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C039 | D/lebt_temporal_geometry: trace-normalized full-support QMC C_slow covariance tr | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%) |
| C040 | E/apg_long_horizon: discriminative-subspace-aware transport decay | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C041 | F/open_direction: task-agnostic prototype-geometry acquisition objective | stage10_running | - | - | - |  |
| C042 | C/transport_composition: variance-unbiased transport-map fitting | stage10_running | - | - | - |  |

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

## Latest events (last 12 of 2786)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 17208 | 2026-12-25T15:07:51Z | STATE_TRANSITION | C041 | 10ep | None | IDLE |
| 17209 | 2026-12-25T15:07:51Z | STATE_TRANSITION | C041 | 10ep | None | DESIGNING_CANDIDATE |
| 17210 | 2026-12-25T15:07:51Z | STATE_TRANSITION | C041 | 10ep | None | IMPLEMENTING_CANDIDATE |
| 17211 | 2026-12-25T15:07:51Z | EVOLVE_TASK_WAITING | C041 | 10ep | None | WAITING |
| 17212 | 2026-12-25T15:52:57Z | EVOLVE_TASK_WAITING | C041 | 10ep | None | WAITING |
| 17213 | 2026-12-25T16:19:28Z | RESEARCH_MEMORY_SYNCED | C041 | 10ep | None | SYNCED |
| 17214 | 2026-12-25T16:19:28Z | POSTMORTEM_RECORDED | C040 | 10ep | None | KNOWLEDGE_APPENDED |
| 17215 | 2026-12-25T16:19:54Z | RESEARCH_MEMORY_SYNCED | C040 | 10ep | None | SYNCED |
| 17216 | 2026-12-25T16:19:55Z | CELL_QUEUED | C041 | 10ep | P0_s0 | QUEUED |
| 17217 | 2026-12-25T16:19:55Z | CELL_STARTED | C041 | 10ep | P0_s0 | RUNNING |
| 17218 | 2026-12-25T16:19:55Z | CELL_QUEUED | C041 | 10ep | P3_s0 | QUEUED |
| 17219 | 2026-12-25T16:19:55Z | CELL_STARTED | C041 | 10ep | P3_s0 | RUNNING |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

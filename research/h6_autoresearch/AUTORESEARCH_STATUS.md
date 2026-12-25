# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-25T05:56:44Z

## Controller

| field | value |
|---|---|
| controller_run_id | `5bc3f61da2164e4d83a1d792871573eb` |
| controller_status | **CREATING_NEXT_CANDIDATE** |
| heartbeat_utc | 2026-12-25T05:56:03Z |
| heartbeat freshness | **FRESH** (age 12 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `82f10c371ca8` |
| brain hold_requested / stop_requested | False / False |
| current_error | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%) |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C039** |
| parent_candidate | C015 |
| candidate_code_sha | `0d53e79455da5545c7373b1584c6bffeec69aa24` |
| direction / hypothesis | D/lebt_temporal_geometry: trace-normalized full-support QMC C_slow covariance tr / A trace-one full-support QMC pushforward of persistent LEBT C_slow through the actual routed A_g can remove mixed-frame routing drift while preventing covarianc |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-25T05:56:44Z", "candidate": "C039", "decision_id": "D0050", "evidence_commit": "d595af556c3dc1dbdee008f457c49c78e8a50d4f", "gate_pass": false, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": 0.5198492063492068, "P0.d_A_last": 1.4899999999999984, "P0.d_F_last": 1.6500000000000004, "P3.d_A_inc": 0.9739113886629376, "P3.d_A_last": 1.7599999999999998, "P3.d_F_last": 0.5199999999999996}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `d595af556c3d` |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `0d53e79455da` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `0d53e79455da` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C032 | C/transport_composition: synchronous raw-moment closure | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C033 | D/lebt_temporal_geometry: boundary-covariant C_slow transport | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 14/20 < 16/20 (80%) |
| C034 | E/apg_transport_conflict_geometry: per-sample TCP-APG | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 13/20 < |
| C035 | F/open_direction: neutral-birth reactivation-Ca readout | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.26818650793650534, "d_A_last": 0.01999 |
| C036 | pivot: decision-aware Mahalanobis self-distance gauge on old-class readout covar | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.26818650793650534, "d_A_last": 0.01999 |
| C037 | A/a_map_continuity: curvature-only second-moment continuity with fresh momentum | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%) |
| C038 | C/transport_composition: target-residual augmented QMC Gaussian closure (RACE) | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C039 | D/lebt_temporal_geometry: trace-normalized full-support QMC C_slow covariance tr | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%) |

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

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0041 | 2026-12-24T11:14:13Z | C032 | 10ep | ALGORITHM_GATE_FAILED | 6 | `7e725366c4bd` |
| D0042 | 2026-12-24T12:30:22Z | C033 | 10ep | ALGORITHM_GATE_FAILED | 6 | `673811d25f10` |
| D0043 | 2026-12-24T14:21:11Z | C034 | 10ep | ALGORITHM_GATE_FAILED | 6 | `fce0e70f6676` |
| D0044 | 2026-12-24T15:48:47Z | C035 | 10ep | STAGE_PASSED | 6 | `2642d2609e4c` |
| D0045 | 2026-12-24T16:35:58Z | C035 | 30ep | ALGORITHM_GATE_FAILED | 5 | `f1c52725e45c` |
| D0046 | 2026-12-25T01:02:53Z | C036 | 10ep | STAGE_PASSED | 6 | `e140d6b95079` |
| D0047 | 2026-12-25T01:55:06Z | C036 | 30ep | ALGORITHM_GATE_FAILED | 5 | `2952f13c1781` |
| D0048 | 2026-12-25T03:34:05Z | C037 | 10ep | ALGORITHM_GATE_FAILED | 6 | `397aab21d756` |
| D0049 | 2026-12-25T04:56:42Z | C038 | 10ep | ALGORITHM_GATE_FAILED | 6 | `426feb10b220` |
| D0050 | 2026-12-25T05:56:44Z | C039 | 10ep | ALGORITHM_GATE_FAILED | 6 | `d595af556c3d` |

## Latest events (last 12 of 2716)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 17138 | 2026-12-25T05:56:24Z | EVIDENCE_GENERATING | C039 | 10ep | None | GENERATING |
| 17139 | 2026-12-25T05:56:26Z | EVIDENCE_LOCAL_VALIDATED | C039 | 10ep | None | LOCAL_VALIDATED |
| 17140 | 2026-12-25T05:56:44Z | EVIDENCE_REMOTE_VERIFIED | C039 | 10ep | None | REMOTE_VERIFIED |
| 17141 | 2026-12-25T05:56:44Z | EVIDENCE_ARCHIVED | C039 | 10ep | None | ARCHIVED |
| 17142 | 2026-12-25T05:56:44Z | CELL_ARCHIVED | C039 | 10ep | P0_s0 | ARCHIVED |
| 17143 | 2026-12-25T05:56:44Z | CELL_ARCHIVED | C039 | 10ep | P3_s0 | ARCHIVED |
| 17144 | 2026-12-25T05:56:44Z | GATE_EVALUATED | C039 | 10ep | None | ALGORITHM_GATE_FAILED |
| 17145 | 2026-12-25T05:56:44Z | DECISION_RECORDED | C039 | 10ep | None | ALGORITHM_GATE_FAILED |
| 17146 | 2026-12-25T05:56:44Z | GATE_FAILED | C039 | 10ep | None | ALGORITHM_GATE_FAILED |
| 17147 | 2026-12-25T05:56:44Z | STATE_TRANSITION | C039 | 10ep | None | EVALUATING_10EP_GATE |
| 17148 | 2026-12-25T05:56:44Z | STATE_TRANSITION | C039 | 10ep | None | CREATING_NEXT_CANDIDATE |
| 17149 | 2026-12-25T05:56:44Z | CANDIDATE_ARCHIVED | C039 | 10ep | None | ALGORITHM_GATE_FAILED |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

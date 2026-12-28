# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-28T13:08:49Z

## Controller

| field | value |
|---|---|
| controller_run_id | `aacb8e96e3b74e2ca597c2c1c2dd2a73` |
| controller_status | **CREATING_NEXT_CANDIDATE** |
| heartbeat_utc | 2026-12-28T13:06:39Z |
| heartbeat freshness | **FRESH** (age 10 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `b7318a9e9be8` |
| brain hold_requested / stop_requested | False / False |
| controller_error | - |
| current_error (lane A mirror) | 10ep screening gate failed: P0.d_A_inc not > 0 (-1.9737); P0.d_A_last not > 0 (-2.3200); P3.d_A_inc not > 0 (-3.1964); P3.d_A_last not > 0 (-2.4300); coverage P0 seed0 1/10 < 8/10 (80%) |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C093** |
| parent_candidate | C074 |
| candidate_code_sha | `a951d35178dbac8d5bd0c2b079936d4b230e1f2d` |
| direction / hypothesis | manual research MR-20261228T092122Z-794da3: DABC dominance-aware block clipping  / H6-AR's single global L2 gradient clip over the concatenated shared block (model + criterion) and private block (distiller + adapter) couples the two blocks: on |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-28T13:07:34Z", "candidate": "C093", "decision_id": "D0105", "evidence_commit": "3edfcd95da0a482523bf3c3dbdddbbe2daedc630", "gate_pass": false, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": -1.9737420634920646, "P0.d_A_last": -2.3200000000000003, "P0.d_F_last": 0.3800000000000008, "P3.d_A_inc": -3.196367534340446, "P3.d_A_last": -2.4299999999999997, "P3.d_F_last": 1.2899999999999991}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `3edfcd95da0a` |

## Lanes

| lane | enabled | state | current_candidate | stage | error |
|---|---|---|---|---|---|
| A | True | POSTMORTEM | C093 | 10ep | 10ep screening gate failed: P0.d_A_inc not > 0 (-1.9737); P0.d_A_last not > 0 (-2.3200); P3.d_A_inc not > 0 (-3.1964); P |
| B | False | IDLE | - | - | - |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `a951d35178db` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `a951d35178db` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C087 | manual research MR-20261227T235453Z-24fece: acquisition-reserved APG (AR-APG) | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 13/20 < |
| C088 | manual research MR-20261227T235453Z-24fece: acquisition-metric whitening (AQW),  | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C089 | F / manual research MR-20261228T064421Z-c19005: RGC-APG version-bound (reliabili | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C090 | F: support SNR-preserving boundary transport refit (independent mechanism on bou | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 14/20 < 16/20 (80%) |
| C091 | autonomous: LEBT D-router core/bridge overlap reference support (FSOR) | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 14/20 < 16/20 (80%) |
| C092 | autonomous: readout-geometry old-prototype competition margin (CMG) | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 14/20 < 16/20 (80%) |
| C093 | manual research MR-20261228T092122Z-794da3: DABC dominance-aware block clipping  | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-1.9737); P0.d_A_last not > 0 (-2.3200); P |
| C094 | autonomous: retention-side memory-referenced angular anchor (MRAA) answering the | stage10_running | - | - | - |  |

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
| C073 | 10ep | SYNCED | True | `5c69d095bd01` | 68 |
| C074 | 10ep | SYNCED | True | `7fe1d03e7395` | 68 |
| C074 | 200ep | SYNCED | True | `7f08d218edd5` | 78 |
| C074 | 30ep | SYNCED | True | `2624a7a9ae74` | 68 |
| C075 | 10ep | SYNCED | True | `6b921fa3bbd6` | 69 |
| C076 | 10ep | SYNCED | True | `ea46f2e8711f` | 69 |
| C076 | 30ep | SYNCED | True | `63c974e3d0cd` | 69 |
| C081 | 10ep | SYNCED | True | `e96f12d23b2b` | 69 |
| C082 | 10ep | SYNCED | True | `ff11ad3f8cda` | 69 |
| C082 | 30ep | SYNCED | True | `bbfe0462ebab` | 69 |
| C083 | 10ep | SYNCED | True | `48e1b771d3ca` | 69 |
| C084 | 10ep | SYNCED | True | `90a4610775dc` | 69 |
| C085 | 10ep | SYNCED | True | `6622266ea376` | 69 |
| C085 | 30ep | SYNCED | True | `f5bb82659dc6` | 69 |
| C086 | 10ep | SYNCED | True | `71c058e521be` | 69 |
| C087 | 10ep | SYNCED | True | `038312d319cf` | 69 |
| C088 | 10ep | SYNCED | True | `6aff45d4ab15` | 69 |
| C089 | 10ep | SYNCED | True | `aa04e0ae8879` | 69 |
| C090 | 10ep | SYNCED | True | `1e611e1478fa` | 69 |
| C091 | 10ep | SYNCED | True | `84baa89fa74e` | 69 |
| C092 | 10ep | SYNCED | True | `f9b4298e8b43` | 69 |
| C093 | 10ep | SYNCED | True | `3edfcd95da0a` | 69 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0096 | 2026-12-28T00:02:05Z | C086 | 10ep | ALGORITHM_GATE_FAILED | 6 | `71c058e521be` |
| D0097 | 2026-12-28T00:55:51Z | C085 | 30ep | ALGORITHM_GATE_FAILED | 5 | `f5bb82659dc6` |
| D0098 | 2026-12-28T01:55:12Z | C082 | 30ep | ALGORITHM_GATE_FAILED | 5 | `bbfe0462ebab` |
| D0099 | 2026-12-28T04:27:28Z | C088 | 10ep | ALGORITHM_GATE_FAILED | 6 | `6aff45d4ab15` |
| D0100 | 2026-12-28T04:28:02Z | C087 | 10ep | ALGORITHM_GATE_FAILED | 6 | `038312d319cf` |
| D0101 | 2026-12-28T08:23:50Z | C090 | 10ep | ALGORITHM_GATE_FAILED | 6 | `1e611e1478fa` |
| D0102 | 2026-12-28T08:26:54Z | C089 | 10ep | ALGORITHM_GATE_FAILED | 6 | `aa04e0ae8879` |
| D0103 | 2026-12-28T11:03:35Z | C091 | 10ep | ALGORITHM_GATE_FAILED | 6 | `84baa89fa74e` |
| D0104 | 2026-12-28T11:05:51Z | C092 | 10ep | ALGORITHM_GATE_FAILED | 6 | `f9b4298e8b43` |
| D0105 | 2026-12-28T13:07:34Z | C093 | 10ep | ALGORITHM_GATE_FAILED | 2 | `3edfcd95da0a` |

## Latest events (last 12 of 5167)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 19589 | 2026-12-28T13:06:55Z | EVIDENCE_LOCAL_VALIDATED | C093 | 10ep | None | LOCAL_VALIDATED |
| 19590 | 2026-12-28T13:07:34Z | EVIDENCE_REMOTE_VERIFIED | C093 | 10ep | None | REMOTE_VERIFIED |
| 19591 | 2026-12-28T13:07:34Z | EVIDENCE_ARCHIVED | C093 | 10ep | None | ARCHIVED |
| 19592 | 2026-12-28T13:07:34Z | CELL_ARCHIVED | C093 | 10ep | P0_s0 | ARCHIVED |
| 19593 | 2026-12-28T13:07:34Z | CELL_ARCHIVED | C093 | 10ep | P3_s0 | ARCHIVED |
| 19594 | 2026-12-28T13:07:34Z | GATE_EVALUATED | C093 | 10ep | None | ALGORITHM_GATE_FAILED |
| 19595 | 2026-12-28T13:07:34Z | DECISION_RECORDED | C093 | 10ep | None | ALGORITHM_GATE_FAILED |
| 19596 | 2026-12-28T13:07:34Z | GATE_FAILED | C093 | 10ep | None | ALGORITHM_GATE_FAILED |
| 19597 | 2026-12-28T13:07:35Z | STATE_TRANSITION | C093 | 10ep | None | EVALUATING_10EP_GATE |
| 19598 | 2026-12-28T13:07:35Z | STATE_TRANSITION | C093 | 10ep | None | CREATING_NEXT_CANDIDATE |
| 19599 | 2026-12-28T13:07:35Z | CANDIDATE_ARCHIVED | C093 | 10ep | None | ALGORITHM_GATE_FAILED |
| 19600 | 2026-12-28T13:08:36Z | RESEARCH_MEMORY_SYNCED | C093 | 10ep | None | SYNCED |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

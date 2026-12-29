# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-29T00:23:37Z

## Controller

| field | value |
|---|---|
| controller_run_id | `aacb8e96e3b74e2ca597c2c1c2dd2a73` |
| controller_status | **CREATING_NEXT_CANDIDATE** |
| heartbeat_utc | 2026-12-29T00:19:20Z |
| heartbeat freshness | **FRESH** (age 13 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `db031fa6f6d2` |
| brain hold_requested / stop_requested | False / False |
| controller_error | - |
| current_error (lane A mirror) | 10ep screening gate failed: coverage P3 seed0 14/20 < 16/20 (80%) |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C106** |
| parent_candidate | C074 |
| candidate_code_sha | `dc3cbc1edcabb9b059d8b51dea75a7bae82a0c9a` |
| direction / hypothesis | Boundary-local A-map dynamics: two-view pooled boundary-refit pairs (2VBR) / Every stored prototype (old transported or newborn) is a two-view pooled statistic: create_distributions builds class means and covariances from the concatenati |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-29T00:22:16Z", "candidate": "C106", "decision_id": "D0119", "evidence_commit": "8ee8b9e38bc2f57e57580366136cc47355170548", "gate_pass": false, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": 0.7023849206349269, "P0.d_A_last": 1.8900000000000006, "P0.d_F_last": 0.8000000000000007, "P3.d_A_inc": 1.036364648938953, "P3.d_A_last": 1.58, "P3.d_F_last": 0.009999999999999787}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `8ee8b9e38bc2` |

## Lanes

| lane | enabled | state | current_candidate | stage | error |
|---|---|---|---|---|---|
| A | True | POSTMORTEM | C106 | 10ep | 10ep screening gate failed: coverage P3 seed0 14/20 < 16/20 (80%) |
| B | False | IDLE | - | - | - |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `dc3cbc1edcab` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `dc3cbc1edcab` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C099 | manual research MR-20261228T151336Z-aabfdb: CE/KD directional conflict at the sh | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C100 | independent hypothesis B: moment-sufficient KD anchor (Bures-Wasserstein batch-G | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_A_inc not > 0 (-0.6610); P3.d_A_last not > 0 (-1.4500); P |
| C101 | query-estimator convention completion of the two-view pooled readout (eval-side, | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 1.2150476190476098, "d_A_last": 1.049999 |
| C102 | metric geometry of the paired backbone-reaching new->old anchor (training-side,  | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-0.1300); coverage P3 seed0 13/20 < 16/20 |
| C103 | affine_support_anchor | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_F_last not > 0 (-1.3300); P3.d_F_last not > 0 (-3.1500);  |
| C104 | affine_support_anchor | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C105 | Boundary-local A-map dynamics: boundary-refreshed LEBT A-router subspace (BRAS) | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 14/20 < 16/20 (80%) |
| C106 | Boundary-local A-map dynamics: two-view pooled boundary-refit pairs (2VBR) | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 14/20 < 16/20 (80%) |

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
| C094 | 10ep | SYNCED | True | `a0d50337a127` | 69 |
| C095 | 10ep | SYNCED | True | `b34be2c5d317` | 69 |
| C096 | 10ep | SYNCED | True | `3c668cbf1eaf` | 69 |
| C097 | 10ep | SYNCED | True | `be8cde39cd12` | 69 |
| C098 | 10ep | SYNCED | True | `04123d535c8b` | 69 |
| C099 | 10ep | SYNCED | True | `3c5770b7cfd9` | 69 |
| C100 | 10ep | SYNCED | True | `816064d0408c` | 69 |
| C101 | 10ep | SYNCED | True | `9ec88b99b5d7` | 69 |
| C101 | 30ep | SYNCED | True | `bd00624669b6` | 69 |
| C102 | 10ep | SYNCED | True | `9abe4081bd98` | 69 |
| C103 | 10ep | SYNCED | True | `644edfdcd3d3` | 69 |
| C104 | 10ep | SYNCED | True | `996c0bda116b` | 69 |
| C105 | 10ep | SYNCED | True | `056b6d8bfd3a` | 69 |
| C106 | 10ep | SYNCED | True | `8ee8b9e38bc2` | 69 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0110 | 2026-12-28T16:23:24Z | C098 | 10ep | ALGORITHM_GATE_FAILED | 6 | `04123d535c8b` |
| D0111 | 2026-12-28T17:57:41Z | C099 | 10ep | ALGORITHM_GATE_FAILED | 6 | `3c5770b7cfd9` |
| D0112 | 2026-12-28T18:00:24Z | C100 | 10ep | ALGORITHM_GATE_FAILED | 3 | `816064d0408c` |
| D0113 | 2026-12-28T19:57:33Z | C101 | 10ep | STAGE_PASSED | 6 | `9ec88b99b5d7` |
| D0114 | 2026-12-28T20:03:25Z | C102 | 10ep | ALGORITHM_GATE_FAILED | 5 | `9abe4081bd98` |
| D0115 | 2026-12-28T20:57:53Z | C101 | 30ep | ALGORITHM_GATE_FAILED | 4 | `bd00624669b6` |
| D0116 | 2026-12-28T22:37:24Z | C103 | 10ep | ALGORITHM_GATE_FAILED | 4 | `644edfdcd3d3` |
| D0117 | 2026-12-28T22:39:55Z | C104 | 10ep | ALGORITHM_GATE_FAILED | 6 | `996c0bda116b` |
| D0118 | 2026-12-29T00:18:21Z | C105 | 10ep | ALGORITHM_GATE_FAILED | 6 | `056b6d8bfd3a` |
| D0119 | 2026-12-29T00:22:16Z | C106 | 10ep | ALGORITHM_GATE_FAILED | 6 | `8ee8b9e38bc2` |

## Latest events (last 12 of 5582)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 20004 | 2026-12-29T00:21:18Z | EVIDENCE_LOCAL_VALIDATED | C106 | 10ep | None | LOCAL_VALIDATED |
| 20005 | 2026-12-29T00:22:15Z | EVIDENCE_REMOTE_VERIFIED | C106 | 10ep | None | REMOTE_VERIFIED |
| 20006 | 2026-12-29T00:22:15Z | EVIDENCE_ARCHIVED | C106 | 10ep | None | ARCHIVED |
| 20007 | 2026-12-29T00:22:16Z | CELL_ARCHIVED | C106 | 10ep | P0_s0 | ARCHIVED |
| 20008 | 2026-12-29T00:22:16Z | CELL_ARCHIVED | C106 | 10ep | P3_s0 | ARCHIVED |
| 20009 | 2026-12-29T00:22:16Z | GATE_EVALUATED | C106 | 10ep | None | ALGORITHM_GATE_FAILED |
| 20010 | 2026-12-29T00:22:16Z | DECISION_RECORDED | C106 | 10ep | None | ALGORITHM_GATE_FAILED |
| 20011 | 2026-12-29T00:22:16Z | GATE_FAILED | C106 | 10ep | None | ALGORITHM_GATE_FAILED |
| 20012 | 2026-12-29T00:22:16Z | STATE_TRANSITION | C106 | 10ep | None | EVALUATING_10EP_GATE |
| 20013 | 2026-12-29T00:22:16Z | STATE_TRANSITION | C106 | 10ep | None | CREATING_NEXT_CANDIDATE |
| 20014 | 2026-12-29T00:22:16Z | CANDIDATE_ARCHIVED | C106 | 10ep | None | ALGORITHM_GATE_FAILED |
| 20015 | 2026-12-29T00:24:02Z | RESEARCH_MEMORY_SYNCED | C106 | 10ep | None | SYNCED |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

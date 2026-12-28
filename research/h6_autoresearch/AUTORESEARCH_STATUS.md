# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-28T17:59:00Z

## Controller

| field | value |
|---|---|
| controller_run_id | `aacb8e96e3b74e2ca597c2c1c2dd2a73` |
| controller_status | **CREATING_NEXT_CANDIDATE** |
| heartbeat_utc | 2026-12-28T17:56:04Z |
| heartbeat freshness | **FRESH** (age 28 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `c3a2e2bb2b63` |
| brain hold_requested / stop_requested | False / False |
| controller_error | - |
| current_error (lane A mirror) | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%) |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C099** |
| parent_candidate | C074 |
| candidate_code_sha | `6a7d402fc6188e788eda54839644c934d500e605` |
| direction / hypothesis | manual research MR-20261228T151336Z-aabfdb: CE/KD directional conflict at the sh / The routed CE gradient g_CE = dL_CE/dz (APG plastic channel) and the identity-path KD gradient g_KD = dL_KD/dz (only L_new2old reaches the backbone in H6-AR) me |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-28T17:57:41Z", "candidate": "C099", "decision_id": "D0111", "evidence_commit": "3c5770b7cfd9df3eb910360a7c8d2a2f6d905fb0", "gate_pass": false, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": 0.1959801587301655, "P0.d_A_last": 1.5399999999999991, "P0.d_F_last": 1.950000000000001, "P3.d_A_inc": 0.9118555497220378, "P3.d_A_last": 1.9100000000000001, "P3.d_F_last": 0.33999999999999986}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `3c5770b7cfd9` |

## Lanes

| lane | enabled | state | current_candidate | stage | error |
|---|---|---|---|---|---|
| A | True | POSTMORTEM | C099 | 10ep | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%) |
| B | False | IDLE | - | - | - |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `6a7d402fc618` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `6a7d402fc618` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C093 | manual research MR-20261228T092122Z-794da3: DABC dominance-aware block clipping  | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-1.9737); P0.d_A_last not > 0 (-2.3200); P |
| C094 | autonomous: retention-side memory-referenced angular anchor (MRAA) answering the | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C095 | manual research MR-20261228T133132Z-558498: MRAA cardinality compensation (MRAA- | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C096 | manual research MR-20261228T133132Z-558498: paired fixed-unit-cardinality ablati | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C097 | feature-scale gauge of the stability anchor (acquisition-side, training dynamics | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C098 | gauge consistency of the APG separability exposure gate (retention/protection-si | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C099 | manual research MR-20261228T151336Z-aabfdb: CE/KD directional conflict at the sh | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C100 | independent hypothesis B: moment-sufficient KD anchor (Bures-Wasserstein batch-G | stage10_running | - | - | - |  |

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

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0102 | 2026-12-28T08:26:54Z | C089 | 10ep | ALGORITHM_GATE_FAILED | 6 | `aa04e0ae8879` |
| D0103 | 2026-12-28T11:03:35Z | C091 | 10ep | ALGORITHM_GATE_FAILED | 6 | `84baa89fa74e` |
| D0104 | 2026-12-28T11:05:51Z | C092 | 10ep | ALGORITHM_GATE_FAILED | 6 | `f9b4298e8b43` |
| D0105 | 2026-12-28T13:07:34Z | C093 | 10ep | ALGORITHM_GATE_FAILED | 2 | `3edfcd95da0a` |
| D0106 | 2026-12-28T13:15:05Z | C094 | 10ep | ALGORITHM_GATE_FAILED | 6 | `a0d50337a127` |
| D0107 | 2026-12-28T14:42:53Z | C096 | 10ep | ALGORITHM_GATE_FAILED | 6 | `3c668cbf1eaf` |
| D0108 | 2026-12-28T14:45:38Z | C095 | 10ep | ALGORITHM_GATE_FAILED | 6 | `b34be2c5d317` |
| D0109 | 2026-12-28T16:19:25Z | C097 | 10ep | ALGORITHM_GATE_FAILED | 6 | `be8cde39cd12` |
| D0110 | 2026-12-28T16:23:24Z | C098 | 10ep | ALGORITHM_GATE_FAILED | 6 | `04123d535c8b` |
| D0111 | 2026-12-28T17:57:41Z | C099 | 10ep | ALGORITHM_GATE_FAILED | 6 | `3c5770b7cfd9` |

## Latest events (last 12 of 5356)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 19778 | 2026-12-28T17:56:56Z | EVIDENCE_LOCAL_VALIDATED | C099 | 10ep | None | LOCAL_VALIDATED |
| 19779 | 2026-12-28T17:57:40Z | EVIDENCE_REMOTE_VERIFIED | C099 | 10ep | None | REMOTE_VERIFIED |
| 19780 | 2026-12-28T17:57:41Z | EVIDENCE_ARCHIVED | C099 | 10ep | None | ARCHIVED |
| 19781 | 2026-12-28T17:57:41Z | CELL_ARCHIVED | C099 | 10ep | P0_s0 | ARCHIVED |
| 19782 | 2026-12-28T17:57:41Z | CELL_ARCHIVED | C099 | 10ep | P3_s0 | ARCHIVED |
| 19783 | 2026-12-28T17:57:41Z | GATE_EVALUATED | C099 | 10ep | None | ALGORITHM_GATE_FAILED |
| 19784 | 2026-12-28T17:57:41Z | DECISION_RECORDED | C099 | 10ep | None | ALGORITHM_GATE_FAILED |
| 19785 | 2026-12-28T17:57:41Z | GATE_FAILED | C099 | 10ep | None | ALGORITHM_GATE_FAILED |
| 19786 | 2026-12-28T17:57:42Z | STATE_TRANSITION | C099 | 10ep | None | EVALUATING_10EP_GATE |
| 19787 | 2026-12-28T17:57:42Z | STATE_TRANSITION | C099 | 10ep | None | CREATING_NEXT_CANDIDATE |
| 19788 | 2026-12-28T17:57:42Z | CANDIDATE_ARCHIVED | C099 | 10ep | None | ALGORITHM_GATE_FAILED |
| 19789 | 2026-12-28T17:59:02Z | RESEARCH_MEMORY_SYNCED | C099 | 10ep | None | SYNCED |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

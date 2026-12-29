# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-29T12:50:22Z

## Controller

| field | value |
|---|---|
| controller_run_id | `7929a505c52f4a45b8460581e3e52649` |
| controller_status | **RUNNING_10EP** |
| heartbeat_utc | 2026-12-29T12:46:33Z |
| heartbeat freshness | **FRESH** (age 18 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `591218173898` |
| brain hold_requested / stop_requested | False / False |
| controller_error | git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=30 push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git b23b3cc81f95874396487f7b59859cc2e73da633:refs/heads/autoresearch-live failed (128): fatal: unable to access 'https://github.com/HUX3273/glial-bicyc.git/': TLS connect error: error:0A000126:SSL routines::unexpected eof while reading
 |
| current_error (lane A mirror) | 10ep verification failure INFRA_RETRYING; retry same candidate |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C115** |
| parent_candidate | C074 |
| candidate_code_sha | `96a8e502f3e1ccd89833c7e3d317efcbbfd8f63f` |
| direction / hypothesis | Protocol-invariant stored-class-state activation of LEBT routing and APG protect / The H6-AR arm activates its LEBT transport router and APG plastic-channel protection with hard-coded task indices (t>=5, t>=6). Those indices are protocol-depen |
| current_stage | 10ep |
| current_protocol / seed | P0 / 0 |
| cells completed / total | **0 / 2** |
| current_cell_status | RETRYING |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-29T11:48:50Z", "candidate": "C113", "evidence_commit": null, "gate_pass": false, "gate_policy": "v4_dual_channel", "stage": "30ep", "vector": {"P0.d_A_inc": 1.205972222222222, "P0.d_A_last": 0.990000000000002, "P0.d_F_last": -1.0100000000000016, "P3.d_A_inc": 1.3456037537883532, "P3.d_A_last": 2.599999999999998, "P3.d_F_last": -0.10000000000000142}, "verdict": "STAGE_PASSED"}` |
| evidence_sync_status | **NOT_CREATED** |
| last_verified_evidence_commit | `fdf93c9ca31f` |

## Lanes

| lane | enabled | state | current_candidate | stage | error |
|---|---|---|---|---|---|
| A | True | 10EP | C115 | 10ep | 10ep verification failure INFRA_RETRYING; retry same candidate |
| B | False | IDLE | - | - | - |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | RETRYING | 12 | `` | INFRA_RETRYING: verify rc=0 |
| P3_s0 | P3 | 0 | RETRYING | 12 | `` | INFRA_RETRYING: verify rc=0 |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C109 | manual_research: strict manual target C101 H6-AR-SCC (Symmetric Conflict-Compone | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 14/20 < 16/20 (80%) |
| C110 | independent sibling hypothesis: objective fidelity of H6's new-task learning obj | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-1.3994); P0.d_A_last not > 0 (-1.4500); P |
| C111 | open_direction: functional-nullspace innovation reinvestment on the APG-attenuat | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C112 | composition-aware Gaussian transport and moment-closure accumulation (boundary s | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_A_inc not > 0 (-0.0668); coverage P0 seed0 7/10 < 8/10 (8 |
| C113 | manual_research: exact C111 PVQ-FNIR (brain/C111-PVQ-FNIR @ bf657daa) | stage200_manual_pending | STAGE_PASSED | STAGE_PASSED | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C114 | open_direction: training-side pooled-view statistic parity with the C101 PVQ rea | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 12/20 < 16/20 (80%) |
| C115 | Protocol-invariant stored-class-state activation of LEBT routing and APG protect | stage10_failed | - | - | - | 10ep verification retries exhausted (12 attempts): INFRA_RETRYING |
| C116 | Horizon-invariant convergence-gated boundary adapter refit (boundary optimizatio | stage10_failed | - | - | - | 10ep verification retries exhausted (12 attempts): INFRA_RETRYING |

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
| C101 | 200ep | SYNCED | True | `62b0c696d804` | 79 |
| C101 | 30ep | SYNCED | True | `bd00624669b6` | 69 |
| C102 | 10ep | SYNCED | True | `9abe4081bd98` | 69 |
| C103 | 10ep | SYNCED | True | `644edfdcd3d3` | 69 |
| C104 | 10ep | SYNCED | True | `996c0bda116b` | 69 |
| C105 | 10ep | SYNCED | True | `056b6d8bfd3a` | 69 |
| C106 | 10ep | SYNCED | True | `8ee8b9e38bc2` | 69 |
| C109 | 10ep | SYNCED | True | `fe24343ec9c6` | 69 |
| C110 | 10ep | SYNCED | True | `1a3155165ec4` | 69 |
| C111 | 10ep | SYNCED | True | `b9b55b3d974f` | 70 |
| C112 | 10ep | SYNCED | True | `b6942fe7dd39` | 69 |
| C113 | 10ep | SYNCED | True | `0d294edf6bd6` | 70 |
| C114 | 10ep | SYNCED | True | `fdf93c9ca31f` | 70 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0117 | 2026-12-28T22:39:55Z | C104 | 10ep | ALGORITHM_GATE_FAILED | 6 | `996c0bda116b` |
| D0118 | 2026-12-29T00:18:21Z | C105 | 10ep | ALGORITHM_GATE_FAILED | 6 | `056b6d8bfd3a` |
| D0119 | 2026-12-29T00:22:16Z | C106 | 10ep | ALGORITHM_GATE_FAILED | 6 | `8ee8b9e38bc2` |
| D0120 | 2026-12-29T05:12:18Z | C101 | 200ep | ALGORITHM_GATE_FAILED | 6 | `62b0c696d804` |
| D0121 | 2026-12-29T06:33:21Z | C109 | 10ep | ALGORITHM_GATE_FAILED | 6 | `fe24343ec9c6` |
| D0122 | 2026-12-29T06:36:30Z | C110 | 10ep | ALGORITHM_GATE_FAILED | 0 | `1a3155165ec4` |
| D0123 | 2026-12-29T07:53:11Z | C112 | 10ep | ALGORITHM_GATE_FAILED | 5 | `b6942fe7dd39` |
| D0124 | 2026-12-29T07:57:50Z | C111 | 10ep | ALGORITHM_GATE_FAILED | 6 | `b9b55b3d974f` |
| D0125 | 2026-12-29T09:54:23Z | C113 | 10ep | ALGORITHM_GATE_FAILED | 6 | `0d294edf6bd6` |
| D0126 | 2026-12-29T09:58:50Z | C114 | 10ep | ALGORITHM_GATE_FAILED | 6 | `fdf93c9ca31f` |

## Latest events (last 12 of 6172)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 20594 | 2026-12-29T12:46:42Z | RESEARCH_MEMORY_SYNCED | C116 | 10ep | None | SYNCED |
| 20595 | 2026-12-29T12:47:44Z | CELL_QUEUED | C115 | 10ep | P0_s0 | QUEUED |
| 20596 | 2026-12-29T12:47:44Z | CELL_STARTED | C115 | 10ep | P0_s0 | RUNNING |
| 20597 | 2026-12-29T12:47:45Z | CELL_QUEUED | C115 | 10ep | P3_s0 | QUEUED |
| 20598 | 2026-12-29T12:47:45Z | CELL_STARTED | C115 | 10ep | P3_s0 | RUNNING |
| 20599 | 2026-12-29T12:48:04Z | STAGE_STARTED | C115 | 10ep | None | RUNNING |
| 20600 | 2026-12-29T12:49:51Z | RESEARCH_MEMORY_SYNCED | C115 | 10ep | None | SYNCED |
| 20601 | 2026-12-29T12:50:07Z | VALIDATION_FAILURE_CLASSIFIED | C115 | 10ep | None | INFRA_RETRYING |
| 20602 | 2026-12-29T12:50:07Z | CELL_FAILED | C115 | 10ep | P0_s0 | FAILED_INFRA |
| 20603 | 2026-12-29T12:50:07Z | CELL_RETRYING | C115 | 10ep | P0_s0 | RETRYING |
| 20604 | 2026-12-29T12:50:07Z | CELL_FAILED | C115 | 10ep | P3_s0 | FAILED_INFRA |
| 20605 | 2026-12-29T12:50:07Z | CELL_RETRYING | C115 | 10ep | P3_s0 | RETRYING |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

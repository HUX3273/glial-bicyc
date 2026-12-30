# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-30T04:41:54Z

## Controller

| field | value |
|---|---|
| controller_run_id | `d34bd62cb04a4984ae50e6d7cec4fce7` |
| controller_status | **IMPLEMENTING_CANDIDATE** |
| heartbeat_utc | 2026-12-30T04:36:48Z |
| heartbeat freshness | **FRESH** (age 0 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `d4686ca3a99a` |
| brain hold_requested / stop_requested | False / False |
| controller_error | git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=30 push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git d284560a755e79172ddfd00873fb7e25715dbddd:refs/heads/autoresearch-live failed (128): fatal: unable to access 'https://github.com/HUX3273/glial-bicyc.git/': TLS connect error: error:0A000126:SSL routines::unexpected eof while reading
 |
| current_error (lane A mirror) | git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=30 push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git d284560a755e79172ddfd00873fb7e25715dbddd:refs/heads/autoresearch-live failed (128): fatal: unable to access 'https://github.com/HUX3273/glial-bicyc.git/': TLS connect error: error:0A000126:SSL routines::unexpected eof while reading
 |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C122** |
| parent_candidate | C120 |
| candidate_code_sha | `4befe30fe9cf7be8c81ec36f68a35e951c78aa6d` |
| direction / hypothesis | boundary transport closure: alternating variable projection of the refit (direct / C120's exact ridge least-squares closure of the boundary adapter's last Linear layer failed at 30ep (P0 d_F_last -4.39, coverage 3/10; P3 d_F_last -1.68, covera |
| current_stage | 200ep |
| current_protocol / seed | P3 / 1 |
| cells completed / total | **4 / 4** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-30T03:31:42Z", "candidate": "C122", "decision_id": "D0135", "evidence_commit": "648ade655317242d800b313993414f55086c9938", "gate_pass": false, "gate_policy": "v4_dual_channel", "stage": "200ep", "vector": {"P0.d_A_inc": 1.0201825396825441, "P0.d_A_last": 0.23500000000000298, "P0.d_F_last": 1.174999999999999, "P3.d_A_inc": 0.030123596991238344, "P3.d_A_last": -0.4299999999999997, "P3.d_F_last": 3.92}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `648ade655317` |

## Lanes

| lane | enabled | state | current_candidate | stage | error |
|---|---|---|---|---|---|
| A | True | POSTMORTEM | C122 | 200ep | - |
| B | False | IDLE | - | - | - |

### Cells (200ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `4befe30fe9cf` |  |
| P0_s1 | P0 | 1 | ARCHIVED | 1 | `4befe30fe9cf` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `4befe30fe9cf` |  |
| P3_s1 | P3 | 1 | ARCHIVED | 1 | `4befe30fe9cf` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C117 | A / a_map_continuity: phase-split adapter optimizer-state continuity (task-phase | stage10_failed | - | - | - | 10ep verification retries exhausted (17 attempts): EXPERIMENT_INCOMPLETE |
| C118 | A / a_map_continuity: boundary-local A-map refit dynamics (covariate-shift weigh | stage10_failed | - | - | - | 10ep verification retries exhausted (12 attempts): EXPERIMENT_INCOMPLETE |
| C119 | transport_composition (hint, binding false) -> pivot: anchor influence shape on  | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C120 | transport_composition (hint, binding false) -> pivot: boundary-refit linear-bloc | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.339234126984131, "d_A_last": -0.820000 |
| C121 | boundary transport closure: support-trust-region variable projection (direction  | stage200_failed | STAGE_PASSED | STAGE_PASSED | ALGORITHM_GATE_FAILED | 200ep final acceptance failed: {"P0": {"d_A_inc": 0.9157896825396818, "d_A_last": -0.73999 |
| C122 | boundary transport closure: alternating variable projection of the refit (direct | stage200_failed | STAGE_PASSED | STAGE_PASSED | ALGORITHM_GATE_FAILED | 200ep final acceptance failed: {"P0": {"d_A_inc": 1.0201825396825441, "d_A_last": 0.235000 |
| C123 | boundary transport state geometry: off-support contraction of the deployed trans | stage10_running | - | - | - |  |
| C124 | readout competition geometry: prototype-cloud hubness (centrality) bias calibrat | stage10_running | - | - | - |  |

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
| C119 | 10ep | SYNCED | True | `4a428475041c` | 69 |
| C120 | 10ep | SYNCED | True | `07de2973df9b` | 69 |
| C120 | 30ep | SYNCED | True | `cdc9a454c46e` | 69 |
| C121 | 10ep | SYNCED | True | `43ad89cc6630` | 70 |
| C121 | 200ep | SYNCED | True | `5a9a1e8329a7` | 80 |
| C121 | 30ep | SYNCED | True | `d7452611ddf5` | 70 |
| C122 | 10ep | SYNCED | True | `0950248a2be4` | 70 |
| C122 | 200ep | SYNCED | True | `648ade655317` | 80 |
| C122 | 30ep | SYNCED | True | `c4a8313b98f0` | 70 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0126 | 2026-12-29T09:58:50Z | C114 | 10ep | ALGORITHM_GATE_FAILED | 6 | `fdf93c9ca31f` |
| D0127 | 2026-12-29T17:40:11Z | C119 | 10ep | ALGORITHM_GATE_FAILED | 6 | `4a428475041c` |
| D0128 | 2026-12-29T17:43:20Z | C120 | 10ep | STAGE_PASSED | 5 | `07de2973df9b` |
| D0129 | 2026-12-29T18:39:09Z | C120 | 30ep | ALGORITHM_GATE_FAILED | 3 | `cdc9a454c46e` |
| D0130 | 2026-12-29T20:23:40Z | C121 | 10ep | STAGE_PASSED | 6 | `43ad89cc6630` |
| D0131 | 2026-12-29T20:31:22Z | C122 | 10ep | STAGE_PASSED | 6 | `0950248a2be4` |
| D0132 | 2026-12-29T21:29:23Z | C121 | 30ep | STAGE_PASSED | 5 | `d7452611ddf5` |
| D0133 | 2026-12-29T21:38:02Z | C122 | 30ep | STAGE_PASSED | 5 | `c4a8313b98f0` |
| D0134 | 2026-12-30T01:01:36Z | C121 | 200ep | ALGORITHM_GATE_FAILED | 3 | `5a9a1e8329a7` |
| D0135 | 2026-12-30T03:31:42Z | C122 | 200ep | ALGORITHM_GATE_FAILED | 5 | `648ade655317` |

## Latest events (last 12 of 6811)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 21233 | 2026-12-30T03:38:57Z | RESEARCH_MEMORY_SYNCED | C123 | 10ep | None | SYNCED |
| 21234 | 2026-12-30T03:41:40Z | EVOLVE_TASK_WAITING | C123 | 10ep | None | WAITING |
| 21235 | 2026-12-30T03:42:05Z | LIVE_SYNC_VERIFIED | C123 | 10ep | None | SYNCED |
| 21236 | 2026-12-30T03:46:07Z | LIVE_SYNC_PENDING | C123 | 10ep | None | SYNC_PENDING |
| 21237 | 2026-12-30T04:17:10Z | LIVE_SYNC_VERIFIED | C123 | 10ep | None | SYNCED |
| 21238 | 2026-12-30T04:21:01Z | LIVE_SYNC_PENDING | C123 | 10ep | None | SYNC_PENDING |
| 21239 | 2026-12-30T04:26:02Z | LIVE_SYNC_VERIFIED | C123 | 10ep | None | SYNCED |
| 21240 | 2026-12-30T04:29:54Z | LIVE_SYNC_PENDING | C123 | 10ep | None | SYNC_PENDING |
| 21241 | 2026-12-30T04:41:01Z | RESEARCH_MEMORY_SYNCED | C123 | 10ep | None | SYNCED |
| 21242 | 2026-12-30T04:41:02Z | POSTMORTEM_RECORDED | C122 | 200ep | None | KNOWLEDGE_APPENDED |
| 21243 | 2026-12-30T04:41:54Z | LIVE_SYNC_VERIFIED | C122 | 200ep | None | SYNCED |
| 21244 | 2026-12-30T04:42:49Z | RESEARCH_MEMORY_SYNCED | C122 | 200ep | None | SYNCED |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

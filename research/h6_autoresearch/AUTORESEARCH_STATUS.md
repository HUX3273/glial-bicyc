# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-28T07:47:39Z

## Controller

| field | value |
|---|---|
| controller_run_id | `7590e45243624d8a893b7dfec77cebe3` |
| controller_status | **IMPLEMENTING_CANDIDATE** |
| heartbeat_utc | 2026-12-28T07:45:09Z |
| heartbeat freshness | **FRESH** (age 1 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `c57d3a4dfcc6` |
| brain hold_requested / stop_requested | False / False |
| controller_error | git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=30 push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git b52dc0fa14b94f3b5cfd26faf546ad8e76a7d52f:refs/heads/autoresearch-live failed (128): fatal: unable to access 'https://github.com/HUX3273/glial-bicyc.git/': OpenSSL SSL_connect: SSL_ERROR_SYSCALL in connection to github.com:443 
 |
| current_error (lane A mirror) | git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=30 push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git b52dc0fa14b94f3b5cfd26faf546ad8e76a7d52f:refs/heads/autoresearch-live failed (128): fatal: unable to access 'https://github.com/HUX3273/glial-bicyc.git/': OpenSSL SSL_connect: SSL_ERROR_SYSCALL in connection to github.com:443 
 |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C087** |
| parent_candidate | C074 |
| candidate_code_sha | `17520ad753080ede99f11604fa6e367a0e6df60c` |
| direction / hypothesis | manual research MR-20261227T235453Z-24fece: acquisition-reserved APG (AR-APG) / H6-AR's long-horizon immediate acquisition deficit on later tasks is caused in part by APG's old-class protection operator P attenuating the current task's own  |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-28T04:28:02Z", "candidate": "C087", "decision_id": "D0100", "evidence_commit": "038312d319cf59cceddf02243d2267f01e19e34b", "gate_pass": false, "gate_policy": "v3_strict", "reasons": ["coverage P0 seed0 7/10 < 8/10 (80%)", "coverage P3 seed0 13/20 < 16/20 (80%)"], "stage": "10ep", "vector": {"P0.d_A_inc": 0.7338809523809573, "P0.d_A_last": 1.7899999999999991, "P0.d_F_last": 1.6499999999999986, "P3.d_A_inc": 0.9489495646682151, "P3.d_A_last": 1.7100000000000009, "P3.d_F_last": 0.5299999999999994}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `5c69d095bd01` |

## Lanes

| lane | enabled | state | current_candidate | stage | error |
|---|---|---|---|---|---|
| A | True | POSTMORTEM | C087 | 10ep | - |
| B | False | IDLE | - | - | - |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `17520ad75308` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `17520ad75308` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C083 | autonomous: training-path anchor-bypass geometry (subspace-selective release) | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-0.0800); coverage P3 seed0 13/20 < 16/20 |
| C084 | transport_composition (direction C): frame-decomposed boundary transport | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-0.6600); coverage P0 seed0 7/10 < 8/10 ( |
| C085 | autonomous: gauge-balanced LEBT/APG sufficient statistics (compliant resubmissio | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 1.1836468253968206, "d_A_last": 1.149999 |
| C086 | autonomous: drift-triggered APG operator refresh (same-probe frame-motion chord  | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C087 | manual research MR-20261227T235453Z-24fece: acquisition-reserved APG (AR-APG) | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 13/20 < |
| C088 | manual research MR-20261227T235453Z-24fece: acquisition-metric whitening (AQW),  | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C089 | F / manual research MR-20261228T064421Z-c19005: RGC-APG version-bound (reliabili | stage10_running | - | - | - |  |
| C090 | F: support SNR-preserving boundary transport refit (independent mechanism on bou | stage10_running | - | - | - |  |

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

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0091 | 2026-12-27T15:34:58Z | C081 | 10ep | ALGORITHM_GATE_FAILED | 6 | `e96f12d23b2b` |
| D0092 | 2026-12-27T15:47:41Z | C082 | 10ep | GUARD_FAILED | 6 | `ff11ad3f8cda` |
| D0093 | 2026-12-27T17:54:46Z | C084 | 10ep | ALGORITHM_GATE_FAILED | 5 | `90a4610775dc` |
| D0094 | 2026-12-27T17:56:28Z | C083 | 10ep | ALGORITHM_GATE_FAILED | 5 | `48e1b771d3ca` |
| D0095 | 2026-12-28T00:01:08Z | C085 | 10ep | STAGE_PASSED | 6 | `6622266ea376` |
| D0096 | 2026-12-28T00:02:05Z | C086 | 10ep | ALGORITHM_GATE_FAILED | 6 | `71c058e521be` |
| D0097 | 2026-12-28T00:55:51Z | C085 | 30ep | ALGORITHM_GATE_FAILED | 5 | `f5bb82659dc6` |
| D0098 | 2026-12-28T01:55:12Z | C082 | 30ep | ALGORITHM_GATE_FAILED | 5 | `bbfe0462ebab` |
| D0099 | 2026-12-28T04:27:28Z | C088 | 10ep | ALGORITHM_GATE_FAILED | 6 | `6aff45d4ab15` |
| D0100 | 2026-12-28T04:28:02Z | C087 | 10ep | ALGORITHM_GATE_FAILED | 6 | `038312d319cf` |

## Latest events (last 12 of 4990)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 19412 | 2026-12-28T06:32:48Z | LIVE_SYNC_PENDING | C089 | 10ep | None | SYNC_PENDING |
| 19413 | 2026-12-28T06:35:33Z | LIVE_SYNC_VERIFIED | C089 | 10ep | None | SYNCED |
| 19414 | 2026-12-28T06:44:22Z | MANUAL_RESEARCH_WAITING | C089 | 10ep | None | WAITING |
| 19415 | 2026-12-28T06:46:26Z | MANUAL_RESEARCH_DISPATCHED | C089 | 10ep | None | DISPATCHED |
| 19416 | 2026-12-28T06:46:27Z | EVOLVE_TASK_WAITING | C089 | 10ep | None | WAITING |
| 19417 | 2026-12-28T06:59:21Z | LIVE_SYNC_PENDING | C089 | 10ep | None | SYNC_PENDING |
| 19418 | 2026-12-28T07:02:19Z | LIVE_SYNC_VERIFIED | C089 | 10ep | None | SYNCED |
| 19419 | 2026-12-28T07:05:25Z | EVOLVE_TASK_WAITING | C089 | 10ep | None | WAITING |
| 19420 | 2026-12-28T07:17:34Z | LIVE_SYNC_PENDING | C089 | 10ep | None | SYNC_PENDING |
| 19421 | 2026-12-28T07:25:37Z | LIVE_SYNC_VERIFIED | C089 | 10ep | None | SYNCED |
| 19422 | 2026-12-28T07:47:39Z | RESEARCH_MEMORY_SYNCED | C089 | 10ep | None | SYNCED |
| 19423 | 2026-12-28T07:47:39Z | POSTMORTEM_RECORDED | C087 | 10ep | None | KNOWLEDGE_APPENDED |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

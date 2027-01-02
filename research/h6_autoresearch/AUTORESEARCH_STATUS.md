# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2027-01-02T18:45:52Z

## Controller

| field | value |
|---|---|
| controller_run_id | `d95ae0eff228484ea1e150ed196430de` |
| controller_status | **RUNNING_200EP** |
| heartbeat_utc | 2027-01-02T18:45:36Z |
| heartbeat freshness | **FRESH** (age 26 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNC_PENDING |
| last_verified_live_commit (previous) | `fed3100407d7` |
| brain hold_requested / stop_requested | False / False |
| controller_error | git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=30 push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git dc231bee61180a7c1ccf239b0c11c145d7fc79e5:refs/heads/autoresearch-live failed (1): error: RPC failed; HTTP 502 curl 22 The requested URL returned error: 502
send-pack: unexpected disconnect while reading sideband packet
fatal: the remote end hung up unexpectedly
 |
| current_error (lane A mirror) | git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=30 push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git dc231bee61180a7c1ccf239b0c11c145d7fc79e5:refs/heads/autoresearch-live failed (1): error: RPC failed; HTTP 502 curl 22 The requested URL returned error: 502
send-pack: unexpected disconnect while reading sideband packet
fatal: the remote end hung up unexpectedly
 |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C145** |
| parent_candidate | C120 |
| candidate_code_sha | `85d748baf73fea079d183dca6af7524904ec3354` |
| direction / hypothesis | autonomous (task direction D hint non-binding): boundary-transport / training-ob / The residual 200ep late-hop newborn acquisition deficit of the C122/C131 lineage (P3 coverage 12-13/20, all six mean deltas positive; newborn diagonal delta gro |
| current_stage | 200ep |
| current_protocol / seed | P0 / 0 |
| cells completed / total | **0 / 4** |
| current_cell_status | RUNNING |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2027-01-02T16:30:08Z", "candidate": "C145", "decision_id": "D0183", "evidence_commit": "2223c48c67db5833f3cc4527fd739cc3159c4f24", "gate_pass": true, "gate_policy": "v4_dual_channel", "stage": "30ep", "vector": {"P0.d_A_inc": 1.14668253968253, "P0.d_A_last": 1.6099999999999994, "P0.d_F_last": 0.519999999999996, "P3.d_A_inc": 0.7563389319658569, "P3.d_A_last": 1.3900000000000006, "P3.d_F_last": -0.47000000000000064}, "verdict": "STAGE_PASSED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `2223c48c67db` |

## Lanes

| lane | enabled | state | current_candidate | stage | error |
|---|---|---|---|---|---|
| A | True | 200EP | C145 | 200ep | - |
| B | False | IDLE | - | - | - |

### Cells (200ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | RUNNING | 1 | `` |  |
| P0_s1 | P0 | 1 | RUNNING | 1 | `` |  |
| P3_s0 | P3 | 0 | RUNNING | 1 | `` |  |
| P3_s1 | P3 | 1 | RUNNING | 1 | `` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C139 | state/readout prototype estimation: empirical-Bayes held-out bias correction of  | stage10_failed | GUARD_FAILED | - | - | 10ep compliance guard failed: mechanism_evidence |
| C140 | boundary transport optimisation: validation-gated boundary refit early stopping  | stage200_failed | STAGE_PASSED | STAGE_PASSED | ALGORITHM_GATE_FAILED | 200ep final acceptance failed: {"P0": {"d_A_inc": 1.2056805555555528, "d_A_last": 1.195000 |
| C141 | readout metric normalization (prototype-referenced precision normalization) | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": -3.6798730158730137, "d_A_last": -0.3100 |
| C142 | state-geometry correction (tangent-radial covariance isotropy at write time) | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 1.1976031746031737, "d_A_last": 1.339999 |
| C143 | state-side readout-geometry calibration: cohort-referenced radial birth covarian | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 1.8808849206349265, "d_A_last": 2.089999 |
| C144 | boundary transport refit regularisation: competition damping of old-prototype /  | stage200_failed | STAGE_PASSED | STAGE_PASSED | ALGORITHM_GATE_FAILED | 200ep final acceptance failed: {"P0": {"d_A_inc": 1.077341269841277, "d_A_last": 1.3450000 |
| C145 | autonomous (task direction D hint non-binding): boundary-transport / training-ob | stage200_running | STAGE_PASSED | STAGE_PASSED | - |  |
| C146 | autonomous (task direction D hint non-binding): boundary-transport / training-ob | stage30_running | STAGE_PASSED | - | - |  |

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
| C123 | 10ep | SYNCED | True | `0be8686c3641` | 71 |
| C124 | 10ep | SYNCED | True | `4becfaed7d9d` | 71 |
| C125 | 10ep | SYNCED | True | `074aa46acee3` | 71 |
| C126 | 10ep | SYNCED | True | `bb2ef165c35f` | 71 |
| C127 | 10ep | SYNCED | True | `96f11c833093` | 71 |
| C128 | 10ep | SYNCED | True | `3c15c6d89934` | 71 |
| C128 | 200ep | SYNCED | True | `8f2236bf7d0c` | 81 |
| C128 | 30ep | SYNCED | True | `d2f60be652ad` | 71 |
| C129 | 10ep | SYNCED | True | `8899873933f1` | 71 |
| C129 | 200ep | SYNCED | True | `46b90dcb0601` | 81 |
| C129 | 30ep | SYNCED | True | `bf3f2c340fdf` | 71 |
| C130 | 10ep | SYNCED | True | `24afb4db5058` | 71 |
| C130 | 200ep | SYNCED | True | `480e5d16fbdf` | 81 |
| C130 | 30ep | SYNCED | True | `9d797b933e1b` | 71 |
| C131 | 10ep | SYNCED | True | `340d5ea758e5` | 71 |
| C131 | 200ep | SYNCED | True | `6762682c6f60` | 81 |
| C131 | 30ep | SYNCED | True | `a98cd6f11432` | 71 |
| C132 | 10ep | SYNCED | True | `4b0a2a615e38` | 71 |
| C133 | 10ep | SYNCED | True | `b1aa526c15f9` | 71 |
| C134 | 10ep | SYNCED | True | `228560c27d8d` | 71 |
| C135 | 10ep | SYNCED | True | `45d5c7873bd8` | 71 |
| C135 | 200ep | SYNCED | True | `e6a6b828e30d` | 81 |
| C135 | 30ep | SYNCED | True | `a07db27ed433` | 71 |
| C136 | 10ep | SYNCED | True | `838e0887266b` | 71 |
| C136 | 200ep | SYNCED | True | `861a465b0acc` | 81 |
| C136 | 30ep | SYNCED | True | `4b99ca6133a3` | 71 |
| C137 | 10ep | SYNCED | True | `2eb0272fc468` | 72 |
| C137 | 200ep | SYNCED | True | `485bd8d4c1cf` | 82 |
| C137 | 30ep | SYNCED | True | `f02916549f40` | 72 |
| C138 | 10ep | SYNCED | True | `c2b6ca071571` | 72 |
| C138 | 200ep | SYNCED | True | `b9b2ab8b88f1` | 82 |
| C138 | 30ep | SYNCED | True | `da8a384fc22f` | 72 |
| C139 | 10ep | SYNCED | True | `61ea5efa966b` | 72 |
| C140 | 10ep | SYNCED | True | `ab552e42365c` | 72 |
| C140 | 200ep | SYNCED | True | `f6cac14b757e` | 82 |
| C140 | 30ep | SYNCED | True | `e43b91528abc` | 72 |
| C141 | 10ep | SYNCED | True | `8a2a0b4cc674` | 72 |
| C141 | 30ep | SYNCED | True | `4015d1d45fcb` | 72 |
| C142 | 10ep | SYNCED | True | `0fd880b56088` | 72 |
| C142 | 30ep | SYNCED | True | `22c7ea2a3eea` | 72 |
| C143 | 10ep | SYNCED | True | `4c6e392d0cbe` | 72 |
| C143 | 30ep | SYNCED | True | `b02b4941d766` | 72 |
| C144 | 10ep | SYNCED | True | `180fd2c33060` | 72 |
| C144 | 200ep | SYNCED | True | `689591f14b95` | 82 |
| C144 | 30ep | SYNCED | True | `aea260e52a0f` | 72 |
| C145 | 10ep | SYNCED | True | `c387c30b5468` | 72 |
| C145 | 30ep | SYNCED | True | `2223c48c67db` | 72 |
| C146 | 10ep | SYNCED | True | `3b10caf6ba72` | 72 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0174 | 2027-01-02T03:47:51Z | C141 | 30ep | ALGORITHM_GATE_FAILED | 1 | `4015d1d45fcb` |
| D0175 | 2027-01-02T04:49:16Z | C142 | 30ep | ALGORITHM_GATE_FAILED | 4 | `22c7ea2a3eea` |
| D0176 | 2027-01-02T06:33:02Z | C143 | 10ep | STAGE_PASSED | 4 | `4c6e392d0cbe` |
| D0177 | 2027-01-02T07:16:27Z | C144 | 10ep | STAGE_PASSED | 6 | `180fd2c33060` |
| D0178 | 2027-01-02T08:19:22Z | C143 | 30ep | ALGORITHM_GATE_FAILED | 4 | `b02b4941d766` |
| D0179 | 2027-01-02T09:19:34Z | C144 | 30ep | STAGE_PASSED | 5 | `aea260e52a0f` |
| D0180 | 2027-01-02T13:10:14Z | C144 | 200ep | ALGORITHM_GATE_FAILED | 6 | `689591f14b95` |
| D0181 | 2027-01-02T14:40:57Z | C145 | 10ep | STAGE_PASSED | 6 | `c387c30b5468` |
| D0182 | 2027-01-02T15:30:29Z | C146 | 10ep | STAGE_PASSED | 6 | `3b10caf6ba72` |
| D0183 | 2027-01-02T16:30:08Z | C145 | 30ep | STAGE_PASSED | 5 | `2223c48c67db` |

## Latest events (last 12 of 1217)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 23242 | 2027-01-02T16:30:08Z | CANDIDATE_PROMOTED | C145 | 30ep | None | STAGE_PASSED |
| 23243 | 2027-01-02T16:30:09Z | CELL_QUEUED | C145 | 200ep | P0_s0 | QUEUED |
| 23244 | 2027-01-02T16:30:09Z | CELL_STARTED | C145 | 200ep | P0_s0 | RUNNING |
| 23245 | 2027-01-02T16:30:09Z | CELL_QUEUED | C145 | 200ep | P0_s1 | QUEUED |
| 23246 | 2027-01-02T16:30:09Z | CELL_STARTED | C145 | 200ep | P0_s1 | RUNNING |
| 23247 | 2027-01-02T16:30:09Z | CELL_QUEUED | C145 | 200ep | P3_s0 | QUEUED |
| 23248 | 2027-01-02T16:30:09Z | CELL_STARTED | C145 | 200ep | P3_s0 | RUNNING |
| 23249 | 2027-01-02T16:30:09Z | CELL_QUEUED | C145 | 200ep | P3_s1 | QUEUED |
| 23250 | 2027-01-02T16:30:09Z | CELL_STARTED | C145 | 200ep | P3_s1 | RUNNING |
| 23251 | 2027-01-02T16:30:17Z | STAGE_STARTED | C145 | 200ep | None | RUNNING |
| 23252 | 2027-01-02T16:31:02Z | RESEARCH_MEMORY_SYNCED | C145 | 200ep | None | SYNCED |
| 23253 | 2027-01-02T18:47:02Z | LIVE_SYNC_PENDING | C145 | 200ep | None | SYNC_PENDING |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

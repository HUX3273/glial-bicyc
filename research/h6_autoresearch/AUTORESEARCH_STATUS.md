# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-26T17:19:22Z

## Controller

| field | value |
|---|---|
| controller_run_id | `f60308520627495da46da350da5c5e87` |
| controller_status | **CREATING_NEXT_CANDIDATE** |
| heartbeat_utc | 2026-12-26T17:16:45Z |
| heartbeat freshness | **FRESH** (age 14 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNC_PENDING |
| last_verified_live_commit (previous) | `bfda93348ae7` |
| brain hold_requested / stop_requested | False / False |
| controller_error | git push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git 4ed2eb42d01b9b8c7f7278e05f834eb67d772960:refs/heads/autoresearch-live failed (1): 'D:\brain-bridge\tools\gh\bin\gh.exe' auth git-credential store: line 1: D:\brain-bridge\tools\gh\bin\gh.exe: No such file or directory
error: RPC failed; curl 35 OpenSSL SSL_read: SSL_ERROR_SYSCALL, errno 0
send-pack: unexpected disconnect while reading sideband packet
fatal: the remote end hung up unexpectedly
 |
| current_error (lane A mirror) | git push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git 4ed2eb42d01b9b8c7f7278e05f834eb67d772960:refs/heads/autoresearch-live failed (1): 'D:\brain-bridge\tools\gh\bin\gh.exe' auth git-credential store: line 1: D:\brain-bridge\tools\gh\bin\gh.exe: No such file or directory
error: RPC failed; curl 35 OpenSSL SSL_read: SSL_ERROR_SYSCALL, errno 0
send-pack: unexpected disconnect while reading sideband packet
fatal: the remote end hung up unexpectedly
 |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C066** |
| parent_candidate | C015 |
| candidate_code_sha | `0165607eed31c4cd35f2b40e906abdf78641bf65` |
| direction / hypothesis | autonomous (open direction F): normalization-frame state hypothesis / The shared eval-mode feature frame of H6-AR is defined by the backbone's BatchNorm running statistics, whose default exponential estimator (momentum 0.1, effect |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | COMPLETED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-26T17:12:47Z", "candidate": "C065", "decision_id": "D0076", "evidence_commit": "6463df648149d6a332751a6ed44c6f7d70d77e45", "gate_pass": false, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": 0.4555119047619023, "P0.d_A_last": 1.2999999999999972, "P0.d_F_last": 1.5299999999999994, "P3.d_A_inc": 0.927049610692027, "P3.d_A_last": 1.5999999999999996, "P3.d_F_last": 0.34999999999999964}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **LOCAL_VALIDATED** |
| last_verified_evidence_commit | `6463df648149` |

## Lanes

| lane | enabled | state | current_candidate | stage | error |
|---|---|---|---|---|---|
| A | True | 10EP | C066 | 10ep | - |
| B | False | IDLE | - | - | - |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | COMPLETED | 1 | `0165607eed31` |  |
| P3_s0 | P3 | 0 | COMPLETED | 1 | `0165607eed31` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C059 | Autonomous (cross-task prototype interference in boundary transport map geometry | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-0.3900); coverage P0 seed0 6/10 < 8/10 ( |
| C060 | Autonomous (cross-task prototype interference from view-mismatched birth suffici | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 14/20 < |
| C061 | Direction D (discriminative LEBT routing-basis dynamics), autonomously refined t | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-1.2900); coverage P0 seed0 5/10 < 8/10 ( |
| C062 | Direction D (discriminative LEBT routing-basis dynamics), autonomously refined t | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 12/20 < 16/20 (80%) |
| C063 | autonomous (stability-channel audit); assigned direction_id=E clue (APG long-hor | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C064 | autonomous (stability-plasticity temporal allocation audit); assigned direction_ | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C065 | autonomous (open direction F): gradient-interference geometry at the shared feat | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 13/20 < |
| C066 | autonomous (open direction F): normalization-frame state hypothesis | stage10_sync_pending | - | - | - |  |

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
| C066 | 10ep | SYNC_PENDING | False | `None` | 68 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0067 | 2026-12-26T05:52:40Z | C055 | 10ep | ALGORITHM_GATE_FAILED | 6 | `57b586298301` |
| D0068 | 2026-12-26T05:54:24Z | C056 | 10ep | ALGORITHM_GATE_FAILED | 3 | `2d8ee9f9a8a5` |
| D0069 | 2026-12-26T07:01:11Z | C057 | 10ep | ALGORITHM_GATE_FAILED | 1 | `f4c52a22a889` |
| D0070 | 2026-12-26T11:26:00Z | C059 | 10ep | ALGORITHM_GATE_FAILED | 5 | `ca4a0818b08d` |
| D0071 | 2026-12-26T11:42:40Z | C060 | 10ep | ALGORITHM_GATE_FAILED | 6 | `1458e54ab404` |
| D0072 | 2026-12-26T13:29:37Z | C062 | 10ep | ALGORITHM_GATE_FAILED | 6 | `2fb35a5cbee0` |
| D0073 | 2026-12-26T13:31:40Z | C061 | 10ep | ALGORITHM_GATE_FAILED | 5 | `f1c5d95d6a5f` |
| D0074 | 2026-12-26T14:57:44Z | C063 | 10ep | ALGORITHM_GATE_FAILED | 6 | `aa7e018404ba` |
| D0075 | 2026-12-26T15:02:51Z | C064 | 10ep | ALGORITHM_GATE_FAILED | 6 | `422c9cbb196b` |
| D0076 | 2026-12-26T17:12:47Z | C065 | 10ep | ALGORITHM_GATE_FAILED | 6 | `6463df648149` |

## Latest events (last 12 of 3953)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 18375 | 2026-12-26T17:16:21Z | EVIDENCE_LOCAL_VALIDATED | C066 | 10ep | None | LOCAL_VALIDATED |
| 18376 | 2026-12-26T17:16:43Z | LIVE_SYNC_PENDING | C066 | 10ep | None | SYNC_PENDING |
| 18377 | 2026-12-26T17:16:48Z | EVIDENCE_SYNC_PENDING | C066 | 10ep | None | SYNC_PENDING |
| 18378 | 2026-12-26T17:16:49Z | EVIDENCE_SYNC_PENDING | C066 | 10ep | None | SYNC_PENDING |
| 18379 | 2026-12-26T17:18:04Z | RESEARCH_MEMORY_SYNC_PENDING | C066 | 10ep | None | SYNC_PENDING |
| 18380 | 2026-12-26T17:18:16Z | EVIDENCE_GENERATING | C066 | 10ep | None | GENERATING |
| 18381 | 2026-12-26T17:18:26Z | EVIDENCE_LOCAL_VALIDATED | C066 | 10ep | None | LOCAL_VALIDATED |
| 18382 | 2026-12-26T17:18:53Z | EVIDENCE_SYNC_PENDING | C066 | 10ep | None | SYNC_PENDING |
| 18383 | 2026-12-26T17:18:53Z | EVIDENCE_SYNC_PENDING | C066 | 10ep | None | SYNC_PENDING |
| 18384 | 2026-12-26T17:19:05Z | RESEARCH_MEMORY_SYNCED | C066 | 10ep | None | SYNCED |
| 18385 | 2026-12-26T17:19:15Z | EVIDENCE_GENERATING | C066 | 10ep | None | GENERATING |
| 18386 | 2026-12-26T17:19:22Z | EVIDENCE_LOCAL_VALIDATED | C066 | 10ep | None | LOCAL_VALIDATED |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-27T05:34:13Z

## Controller

| field | value |
|---|---|
| controller_run_id | `c343105beff54de8b72fe60f95f7e025` |
| controller_status | **ARCHIVING_10EP** |
| heartbeat_utc | 2026-12-27T05:31:11Z |
| heartbeat freshness | **FRESH** (age 7 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNC_PENDING |
| last_verified_live_commit (previous) | `0edeb2481734` |
| brain hold_requested / stop_requested | False / False |
| controller_error | - |
| current_error (lane A mirror) | - |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C073** |
| parent_candidate | C015 |
| candidate_code_sha | `0139ce87b95e7436532dd2304e896f9d42917be1` |
| direction / hypothesis | autonomous (open): boundary transport refit covariate-view consistency (clean va / H6-AR's stored class memory (means/covs/covs_raw, built by bicyc.Appr.create_distributions with the clean val/test transform of the task's training images) live |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | COMPLETED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-27T05:32:52Z", "candidate": "C074", "decision_id": "D0084", "evidence_commit": "7fe1d03e739596856db87f217659fd7049299b24", "gate_pass": true, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": 0.7665992063492126, "P0.d_A_last": 1.9899999999999984, "P0.d_F_last": 1.7399999999999984, "P3.d_A_inc": 0.9239747554217317, "P3.d_A_last": 1.7799999999999994, "P3.d_F_last": 0.6799999999999979}, "verdict": "STAGE_PASSED"}` |
| evidence_sync_status | **GENERATING** |
| last_verified_evidence_commit | `6a9e15c1ad4c` |

## Lanes

| lane | enabled | state | current_candidate | stage | error |
|---|---|---|---|---|---|
| A | True | 10EP | C073 | 10ep | - |
| B | False | IDLE | - | - | - |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | COMPLETED | 1 | `0139ce87b95e` |  |
| P3_s0 | P3 | 0 | COMPLETED | 1 | `0139ce87b95e` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C067 | autonomous (open direction): teacher-evaluation-frame hypothesis | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-0.3700); coverage P0 seed0 7/10 < 8/10 ( |
| C068 | autonomous (open direction): companion-operator-initialization hypothesis | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_F_last not > 0 (-6.2800); P3.d_F_last not > 0 (-14.2200); |
| C069 | autonomous (open direction): boundary transport-write centroid gauge | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_F_last not > 0 (-1.9800); P3.d_A_inc not > 0 (-0.3066); P |
| C070 | autonomous (open direction): section 5B root-cause repair of the crashed C058 cy | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 14/20 < |
| C071 | autonomous (open direction): canonical readout discriminant completion (log-volu | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-24.5179); P0.d_A_last not > 0 (-11.9600); |
| C072 | autonomous (open direction): readout coordinate centring (prototype-centroid cos | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_F_last not > 0 (-0.2000); P3.d_F_last not > 0 (-0.9100);  |
| C073 | autonomous (open): boundary transport refit covariate-view consistency (clean va | stage10_running | - | - | - |  |
| C074 | autonomous (open): query/prototype view-convention alignment (two-view flip-cons | stage30_running | STAGE_PASSED | - | - |  |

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
| C074 | 10ep | SYNC_PENDING | False | `None` | 68 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0075 | 2026-12-26T15:02:51Z | C064 | 10ep | ALGORITHM_GATE_FAILED | 6 | `422c9cbb196b` |
| D0076 | 2026-12-26T17:12:47Z | C065 | 10ep | ALGORITHM_GATE_FAILED | 6 | `6463df648149` |
| D0077 | 2026-12-26T17:32:46Z | C066 | 10ep | ALGORITHM_GATE_FAILED | 0 | `42d4401da645` |
| D0078 | 2026-12-26T23:14:21Z | C068 | 10ep | ALGORITHM_GATE_FAILED | 4 | `62e4769dc2c2` |
| D0079 | 2026-12-26T23:15:55Z | C067 | 10ep | ALGORITHM_GATE_FAILED | 5 | `fd981be1798c` |
| D0080 | 2026-12-27T00:44:55Z | C070 | 10ep | ALGORITHM_GATE_FAILED | 6 | `bf68754db079` |
| D0081 | 2026-12-27T00:47:06Z | C069 | 10ep | ALGORITHM_GATE_FAILED | 2 | `49dd41715c4d` |
| D0082 | 2026-12-27T02:42:27Z | C072 | 10ep | ALGORITHM_GATE_FAILED | 4 | `b1db913bbfdc` |
| D0083 | 2026-12-27T02:46:36Z | C071 | 10ep | ALGORITHM_GATE_FAILED | 2 | `6a9e15c1ad4c` |
| D0084 | 2026-12-27T05:32:52Z | C074 | 10ep | STAGE_PASSED | 6 | `7fe1d03e7395` |

## Latest events (last 12 of 4320)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 18742 | 2026-12-27T05:32:52Z | STATE_TRANSITION | C074 | 10ep | None | ERROR_RECOVERY |
| 18743 | 2026-12-27T05:32:52Z | STATE_TRANSITION | C074 | 10ep | None | RUNNING_30EP |
| 18744 | 2026-12-27T05:32:52Z | CANDIDATE_PROMOTED | C074 | 10ep | None | STAGE_PASSED |
| 18745 | 2026-12-27T05:33:49Z | RESEARCH_MEMORY_SYNC_PENDING | C074 | 30ep | None | SYNC_PENDING |
| 18746 | 2026-12-27T05:34:13Z | STATE_TRANSITION | C074 | 30ep | None | ERROR_RECOVERY |
| 18747 | 2026-12-27T05:34:13Z | STATE_TRANSITION | C074 | 30ep | None | RUNNING_10EP |
| 18748 | 2026-12-27T05:34:13Z | STATE_TRANSITION | C074 | 30ep | None | FINALIZING_10EP |
| 18749 | 2026-12-27T05:34:13Z | CELL_COMPLETED | C073 | 10ep | P0_s0 | COMPLETED |
| 18750 | 2026-12-27T05:34:13Z | CELL_COMPLETED | C073 | 10ep | P3_s0 | COMPLETED |
| 18751 | 2026-12-27T05:34:13Z | STAGE_FINALIZED | C073 | 10ep | None | metrics_computed |
| 18752 | 2026-12-27T05:34:13Z | STATE_TRANSITION | C073 | 10ep | None | ARCHIVING_10EP |
| 18753 | 2026-12-27T05:34:13Z | EVIDENCE_GENERATING | C073 | 10ep | None | GENERATING |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-25T01:03:23Z

## Controller

| field | value |
|---|---|
| controller_run_id | `5bc3f61da2164e4d83a1d792871573eb` |
| controller_status | **RUNNING_30EP** |
| heartbeat_utc | 2026-12-25T01:02:21Z |
| heartbeat freshness | **FRESH** (age 7 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNC_PENDING |
| last_verified_live_commit (previous) | `4a6306649e82` |
| brain hold_requested / stop_requested | False / False |
| current_error | git push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git c0e7013516a38840f3fab80b75476fcc7a551b61:refs/heads/autoresearch-live failed (128): fatal: unable to access 'https://github.com/HUX3273/glial-bicyc.git/': TLS connect error: error:0A000126:SSL routines::unexpected eof while reading
 |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C036** |
| parent_candidate | C015 |
| candidate_code_sha | `aec5e32e504e472c80e3c633ff8b5dc28303d068` |
| direction / hypothesis | pivot: decision-aware Mahalanobis self-distance gauge on old-class readout covar / Old-class terminal-coverage loss is partly driven by per-class Mahalanobis self-distance mis-calibration: after A-map transport the readout covariance S_c drift |
| current_stage | 30ep |
| current_protocol / seed | P0 / 0 |
| cells completed / total | **0 / 2** |
| current_cell_status | RUNNING |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-25T01:02:53Z", "candidate": "C036", "decision_id": "D0046", "evidence_commit": "e140d6b950795ecdda6830a9ac367e713f473f46", "gate_pass": true, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": 0.46909523809523535, "P0.d_A_last": 1.4399999999999977, "P0.d_F_last": 1.7300000000000004, "P3.d_A_inc": 0.9093623930678909, "P3.d_A_last": 1.9399999999999995, "P3.d_F_last": 0.7400000000000002}, "verdict": "STAGE_PASSED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `e140d6b95079` |

### Cells (30ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | RUNNING | 1 | `` |  |
| P3_s0 | P3 | 0 | RUNNING | 1 | `` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C029 | F/open_direction: readout-consistent target-norm spherical A-map regression | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_A_last not > 0 (-0.0300); P3.d_F_last not > 0 (-6.2400);  |
| C030 | pivot: identity-risk-normalized A-map transport objective | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-0.6300); coverage P0 seed0 6/10 < 8/10 ( |
| C031 | pivot: decision-aware inverse QMC state closure | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 13/20 < 16/20 (80%) |
| C032 | C/transport_composition: synchronous raw-moment closure | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |
| C033 | D/lebt_temporal_geometry: boundary-covariant C_slow transport | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 14/20 < 16/20 (80%) |
| C034 | E/apg_transport_conflict_geometry: per-sample TCP-APG | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 13/20 < |
| C035 | F/open_direction: neutral-birth reactivation-Ca readout | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.26818650793650534, "d_A_last": 0.01999 |
| C036 | pivot: decision-aware Mahalanobis self-distance gauge on old-class readout covar | stage30_running | STAGE_PASSED | - | - |  |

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

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0037 | 2026-12-24T06:31:57Z | C028 | 10ep | ALGORITHM_GATE_FAILED | 2 | `d6221c717800` |
| D0038 | 2026-12-24T07:41:08Z | C029 | 10ep | ALGORITHM_GATE_FAILED | 4 | `b7df2119730f` |
| D0039 | 2026-12-24T08:44:40Z | C030 | 10ep | ALGORITHM_GATE_FAILED | 5 | `65e14b3d015d` |
| D0040 | 2026-12-24T09:52:16Z | C031 | 10ep | ALGORITHM_GATE_FAILED | 6 | `e94a878f1a9e` |
| D0041 | 2026-12-24T11:14:13Z | C032 | 10ep | ALGORITHM_GATE_FAILED | 6 | `7e725366c4bd` |
| D0042 | 2026-12-24T12:30:22Z | C033 | 10ep | ALGORITHM_GATE_FAILED | 6 | `673811d25f10` |
| D0043 | 2026-12-24T14:21:11Z | C034 | 10ep | ALGORITHM_GATE_FAILED | 6 | `fce0e70f6676` |
| D0044 | 2026-12-24T15:48:47Z | C035 | 10ep | STAGE_PASSED | 6 | `2642d2609e4c` |
| D0045 | 2026-12-24T16:35:58Z | C035 | 30ep | ALGORITHM_GATE_FAILED | 5 | `f1c52725e45c` |
| D0046 | 2026-12-25T01:02:53Z | C036 | 10ep | STAGE_PASSED | 6 | `e140d6b95079` |

## Latest events (last 12 of 2585)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 17007 | 2026-12-25T01:02:53Z | DECISION_RECORDED | C036 | 10ep | None | STAGE_PASSED |
| 17008 | 2026-12-25T01:02:53Z | GATE_PASSED | C036 | 10ep | None | STAGE_PASSED |
| 17009 | 2026-12-25T01:02:53Z | STATE_TRANSITION | C036 | 10ep | None | ERROR_RECOVERY |
| 17010 | 2026-12-25T01:02:53Z | STATE_TRANSITION | C036 | 10ep | None | RUNNING_30EP |
| 17011 | 2026-12-25T01:02:53Z | CANDIDATE_PROMOTED | C036 | 10ep | None | STAGE_PASSED |
| 17012 | 2026-12-25T01:03:23Z | RESEARCH_MEMORY_SYNC_PENDING | C036 | 30ep | None | SYNC_PENDING |
| 17013 | 2026-12-25T01:03:23Z | STAGE_STARTED | C036 | 30ep | None | RUNNING |
| 17014 | 2026-12-25T01:03:23Z | CELL_QUEUED | C036 | 30ep | P0_s0 | QUEUED |
| 17015 | 2026-12-25T01:03:23Z | CELL_STARTED | C036 | 30ep | P0_s0 | RUNNING |
| 17016 | 2026-12-25T01:03:23Z | CELL_QUEUED | C036 | 30ep | P3_s0 | QUEUED |
| 17017 | 2026-12-25T01:03:23Z | CELL_STARTED | C036 | 30ep | P3_s0 | RUNNING |
| 17018 | 2026-12-25T01:03:28Z | LIVE_SYNC_PENDING | C036 | 30ep | None | SYNC_PENDING |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-26T09:30:41Z

## Controller

| field | value |
|---|---|
| controller_run_id | `f60308520627495da46da350da5c5e87` |
| controller_status | **RECOVERING** |
| heartbeat_utc | 2026-12-26T09:30:41Z |
| heartbeat freshness | **FRESH** (age 1 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `35a995e16dcd` |
| brain hold_requested / stop_requested | False / False |
| controller_error | - |
| current_error (lane A mirror) | 10ep candidate runtime error (deterministic training crash): 10ep candidate runtime error (deterministic training crash): torch._C._LinAlgError: torch.linalg_cholesky: input is not positive-definite (leading minor of order 48/45) in src/approach/pgq_state.py safe_cholesky_pgq via bicyc_lebt._adapt_routed; attempt1..9 identical rc=1 across P0/P3 |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **None** |
| parent_candidate | C015 |
| candidate_code_sha | `b7739d2f85a8141faaa112117b663ac8ceff7f10` |
| direction / hypothesis | Direction A (followed): boundary-local A-map dynamics — old-support cycle closur / The boundary-local A-map refit optimises an objective inconsistent with the joint backbone-training objective that shaped its warm start and imposes no constrai |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **0 / 0** |
| current_cell_status | FAILED_RESULT_VALIDATION |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-26T09:30:01Z", "candidate": "C058", "evidence_commit": null, "gate_pass": false, "gate_policy": null, "stage": "10ep", "vector": {}, "verdict": "CANDIDATE_RUNTIME_ERROR"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `f4c52a22a889` |

## Lanes

| lane | enabled | state | current_candidate | stage | error |
|---|---|---|---|---|---|
| A | True | POSTMORTEM | - | - | 10ep candidate runtime error (deterministic training crash): 10ep candidate runtime error (deterministic training crash) |
| B | False | IDLE | - | - | - |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C051 | Autonomous: sample-conditional anchor-dose allocation (L_new2old per-sample supp | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.2294404761904758, "d_A_last": -0.14999 |
| C052 | Autonomous: within-task frame tracking of the old-class protection subspace (ort | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 14/20 < |
| C053 | Autonomous: readout-aligned radial-equalized acquisition head (RAH, cosine class | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C054 | Autonomous: tangent-projected readout covariance (TPRC, marginal tangent precisi | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%) |
| C055 | autonomous: backbone anti-collapse spectrum geometry (unit-sphere spectral isotr | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%) |
| C056 | autonomous: cycle-closed feature gradient on LEBT new-space cycle (CCFG) | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_A_inc not > 0 (-0.0731); P3.d_A_last not > 0 (-0.1300); P |
| C057 | Direction A (followed): boundary-local A-map dynamics / optimizer-state continui | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.5522); P0.d_F_last not > 0 (-1.2300); P |
| C058 | Direction A (followed): boundary-local A-map dynamics — old-support cycle closur | stage10_failed | CANDIDATE_RUNTIME_ERROR | - | - | 10ep candidate runtime error (deterministic training crash): 10ep candidate runtime error  |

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

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0060 | 2026-12-26T00:35:34Z | C050 | 10ep | ALGORITHM_GATE_FAILED | 5 | `ebd23dd4383d` |
| D0061 | 2026-12-26T00:37:31Z | C049 | 10ep | ALGORITHM_GATE_FAILED | 5 | `eb80ab8cc431` |
| D0062 | 2026-12-26T01:51:07Z | C052 | 10ep | ALGORITHM_GATE_FAILED | 6 | `7b5d93e7631a` |
| D0063 | 2026-12-26T01:52:57Z | C051 | 10ep | STAGE_PASSED | 6 | `59dbf8cbee09` |
| D0064 | 2026-12-26T02:44:50Z | C051 | 30ep | ALGORITHM_GATE_FAILED | 4 | `6d86d3bec6c8` |
| D0065 | 2026-12-26T03:51:49Z | C053 | 10ep | ALGORITHM_GATE_FAILED | 6 | `0b0407ddbcb2` |
| D0066 | 2026-12-26T04:09:32Z | C054 | 10ep | ALGORITHM_GATE_FAILED | 6 | `8fe94fa3cf56` |
| D0067 | 2026-12-26T05:52:40Z | C055 | 10ep | ALGORITHM_GATE_FAILED | 6 | `57b586298301` |
| D0068 | 2026-12-26T05:54:24Z | C056 | 10ep | ALGORITHM_GATE_FAILED | 3 | `2d8ee9f9a8a5` |
| D0069 | 2026-12-26T07:01:11Z | C057 | 10ep | ALGORITHM_GATE_FAILED | 1 | `f4c52a22a889` |

## Latest events (last 12 of 3541)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 17963 | 2026-12-26T07:55:15Z | CELL_STARTED | C058 | 10ep | P3_s0 | RUNNING |
| 17964 | 2026-12-26T07:55:25Z | STATE_TRANSITION | C058 | 10ep | None | ERROR_RECOVERY |
| 17965 | 2026-12-26T07:55:25Z | STATE_TRANSITION | C058 | 10ep | None | RUNNING_10EP |
| 17966 | 2026-12-26T07:55:25Z | STAGE_STARTED | C058 | 10ep | None | RUNNING |
| 17967 | 2026-12-26T07:56:18Z | RESEARCH_MEMORY_SYNCED | C058 | 10ep | None | SYNCED |
| 17968 | 2026-12-26T08:07:58Z | STATE_TRANSITION | C058 | 10ep | None | STOPPED |
| 17969 | 2026-12-26T08:07:58Z | CONTROLLER_STOPPED | C058 | 10ep | None | STOPPED |
| 17970 | 2026-12-26T09:30:01Z | CELL_FAILED | C058 | 10ep | P0_s0 | FAILED_RESULT_VALIDATION |
| 17971 | 2026-12-26T09:30:01Z | CELL_FAILED | C058 | 10ep | P3_s0 | FAILED_RESULT_VALIDATION |
| 17972 | 2026-12-26T09:30:01Z | CANDIDATE_ARCHIVED | C058 | 10ep | None | CANDIDATE_RUNTIME_ERROR |
| 17973 | 2026-12-26T09:30:41Z | STATE_TRANSITION | None | 10ep | None | RECOVERING |
| 17974 | 2026-12-26T09:30:41Z | CONTROLLER_STARTED | None | 10ep | None | RECOVERING |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

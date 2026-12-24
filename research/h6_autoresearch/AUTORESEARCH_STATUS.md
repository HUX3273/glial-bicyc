# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-24T11:14:14Z

## Controller

| field | value |
|---|---|
| controller_run_id | `8e7f421777144dfd8715d1e6309a6a94` |
| controller_status | **CREATING_NEXT_CANDIDATE** |
| heartbeat_utc | 2026-12-24T11:13:14Z |
| heartbeat freshness | **FRESH** (age 0 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `38b4501477ad` |
| brain hold_requested / stop_requested | False / False |
| current_error | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%) |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C032** |
| parent_candidate | C015 |
| candidate_code_sha | `bfb30903025057e1a1683ecf45e2d8ba07811b37` |
| direction / hypothesis | C/transport_composition: synchronous raw-moment closure / Pre-onset QMC-GC transports means and covariances but leaves covs_raw at stale coordinates, causing later LEBT Fisher and C_slow computations to mix current mea |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-24T11:14:13Z", "candidate": "C032", "decision_id": "D0041", "evidence_commit": "7e725366c4bda290384acc2cfe0e8f87198a75b1", "gate_pass": false, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": 0.5541468253968276, "P0.d_A_last": 1.4800000000000004, "P0.d_F_last": 1.6300000000000008, "P3.d_A_inc": 1.0538770358898084, "P3.d_A_last": 1.6099999999999994, "P3.d_F_last": 0.2599999999999998}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `7e725366c4bd` |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `bfb309030250` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `bfb309030250` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C025 | a_map_continuity | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 14/20 < |
| C026 | C/transport_composition: nonlinear QMC Jensen-mean closure | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.0178); coverage P0 seed0 6/10 < 8/10 (8 |
| C027 | E/bidirectional_cycle_consistency: adapter-only two-sided BiCyc cycle gradients | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-1.0700); coverage P3 seed0 12/20 < 16/20 |
| C028 | C/transport_composition: frozen-D inverse-consistent QMC projection | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_F_last not > 0 (-0.1700); P3.d_A_inc not > 0 (-1.7549); P |
| C029 | F/open_direction: readout-consistent target-norm spherical A-map regression | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_A_last not > 0 (-0.0300); P3.d_F_last not > 0 (-6.2400);  |
| C030 | pivot: identity-risk-normalized A-map transport objective | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-0.6300); coverage P0 seed0 6/10 < 8/10 ( |
| C031 | pivot: decision-aware inverse QMC state closure | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P3 seed0 13/20 < 16/20 (80%) |
| C032 | C/transport_composition: synchronous raw-moment closure | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < |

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

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0032 | 2026-12-24T01:13:07Z | C023 | 10ep | ALGORITHM_GATE_FAILED | 6 | `d3e55691be80` |
| D0033 | 2026-12-24T02:21:21Z | C024 | 10ep | ALGORITHM_GATE_FAILED | 6 | `64e6dac9d1c6` |
| D0034 | 2026-12-24T03:22:46Z | C025 | 10ep | ALGORITHM_GATE_FAILED | 6 | `07c23c4c78bc` |
| D0035 | 2026-12-24T04:32:47Z | C026 | 10ep | ALGORITHM_GATE_FAILED | 5 | `3c19bfcefafc` |
| D0036 | 2026-12-24T05:36:01Z | C027 | 10ep | ALGORITHM_GATE_FAILED | 5 | `8d65be4e3b8a` |
| D0037 | 2026-12-24T06:31:57Z | C028 | 10ep | ALGORITHM_GATE_FAILED | 2 | `d6221c717800` |
| D0038 | 2026-12-24T07:41:08Z | C029 | 10ep | ALGORITHM_GATE_FAILED | 4 | `b7df2119730f` |
| D0039 | 2026-12-24T08:44:40Z | C030 | 10ep | ALGORITHM_GATE_FAILED | 5 | `65e14b3d015d` |
| D0040 | 2026-12-24T09:52:16Z | C031 | 10ep | ALGORITHM_GATE_FAILED | 6 | `e94a878f1a9e` |
| D0041 | 2026-12-24T11:14:13Z | C032 | 10ep | ALGORITHM_GATE_FAILED | 6 | `7e725366c4bd` |

## Latest events (last 12 of 2387)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 16809 | 2026-12-24T11:13:52Z | EVIDENCE_GENERATING | C032 | 10ep | None | GENERATING |
| 16810 | 2026-12-24T11:13:55Z | EVIDENCE_LOCAL_VALIDATED | C032 | 10ep | None | LOCAL_VALIDATED |
| 16811 | 2026-12-24T11:14:13Z | EVIDENCE_REMOTE_VERIFIED | C032 | 10ep | None | REMOTE_VERIFIED |
| 16812 | 2026-12-24T11:14:13Z | EVIDENCE_ARCHIVED | C032 | 10ep | None | ARCHIVED |
| 16813 | 2026-12-24T11:14:13Z | CELL_ARCHIVED | C032 | 10ep | P0_s0 | ARCHIVED |
| 16814 | 2026-12-24T11:14:13Z | CELL_ARCHIVED | C032 | 10ep | P3_s0 | ARCHIVED |
| 16815 | 2026-12-24T11:14:13Z | GATE_EVALUATED | C032 | 10ep | None | ALGORITHM_GATE_FAILED |
| 16816 | 2026-12-24T11:14:13Z | DECISION_RECORDED | C032 | 10ep | None | ALGORITHM_GATE_FAILED |
| 16817 | 2026-12-24T11:14:13Z | GATE_FAILED | C032 | 10ep | None | ALGORITHM_GATE_FAILED |
| 16818 | 2026-12-24T11:14:14Z | STATE_TRANSITION | C032 | 10ep | None | EVALUATING_10EP_GATE |
| 16819 | 2026-12-24T11:14:14Z | STATE_TRANSITION | C032 | 10ep | None | CREATING_NEXT_CANDIDATE |
| 16820 | 2026-12-24T11:14:14Z | CANDIDATE_ARCHIVED | C032 | 10ep | None | ALGORITHM_GATE_FAILED |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

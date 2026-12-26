# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-26T02:45:35Z

## Controller

| field | value |
|---|---|
| controller_run_id | `c59745de6e954073a97231886b104f1e` |
| controller_status | **DESIGNING_CANDIDATE** |
| heartbeat_utc | 2026-12-26T02:43:50Z |
| heartbeat freshness | **FRESH** (age 15 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `e889ec404e2a` |
| brain hold_requested / stop_requested | False / False |
| controller_error | - |
| current_error (lane A mirror) | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.2294404761904758, "d_A_last": -0.14999999999999858, "d_F_last": -0.34999999999999964}, "P3": {"d_A_inc": 0.3632656032907562, "d_A_last": 1.5300000000000011, "d_F_last": 0.6699999999999999}} |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C051** |
| parent_candidate | C015 |
| candidate_code_sha | `8093fe68a0edf387ae27ce76a1b64125c921d8eb` |
| direction / hypothesis | Autonomous: sample-conditional anchor-dose allocation (L_new2old per-sample supp / The LEBT new->old distillation anchor allocates an equal plasticity cost to every current-task sample although its retention value is concentrated on samples wh |
| current_stage | 30ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-26T02:44:50Z", "candidate": "C051", "decision_id": "D0064", "evidence_commit": "6d86d3bec6c82c387e1f237e2c58253c1d4e71ad", "gate_pass": false, "gate_policy": "v3_strict", "stage": "30ep", "vector": {"P0.d_A_inc": 0.2294404761904687, "P0.d_A_last": -0.14999999999999858, "P0.d_F_last": -0.34999999999999964, "P3.d_A_inc": 0.3632656032907562, "P3.d_A_last": 1.5300000000000011, "P3.d_F_last": 0.6699999999999999}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `6d86d3bec6c8` |

## Lanes

| lane | enabled | state | current_candidate | stage | error |
|---|---|---|---|---|---|
| A | True | POSTMORTEM | C051 | 30ep | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.2294404761904758, "d_A_last": -0.14999999999999858, "d_F_last": -0.3 |
| B | False | IDLE | - | - | - |

### Cells (30ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `8093fe68a0ed` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `8093fe68a0ed` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C045 | Training-path feature-gradient geometry: bypass-detached spectral new-to-old dis | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-1.0000); coverage P3 seed0 14/20 < 16/20 |
| C046 | Eval-only readout decision metric: per-class precision-trace equalization on sel | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%) |
| C047 | Autonomous pivot: AFQC - affine-frame-quotient feature consistency in the LEBT n | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-3.8300); coverage P3 seed0 12/20 < 16/20 |
| C048 | Autonomous pivot: SFPC - spherical Frechet prototype closure for transported old | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.1503); P0.d_F_last not > 0 (-2.1900); P |
| C049 | Direction D (LEBT basis/routing dynamics), autonomously refined to actual-column | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-0.0600); coverage P0 seed0 7/10 < 8/10 ( |
| C050 | Direction D (LEBT spectral transport dynamics), autonomously focused on branch p | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-0.4900); coverage P0 seed0 5/10 < 8/10 ( |
| C051 | Autonomous: sample-conditional anchor-dose allocation (L_new2old per-sample supp | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.2294404761904758, "d_A_last": -0.14999 |
| C052 | Autonomous: within-task frame tracking of the old-class protection subspace (ort | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 14/20 < |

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

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0055 | 2026-12-25T18:40:32Z | C043 | 10ep | ALGORITHM_GATE_FAILED | 3 | `09664743511c` |
| D0056 | 2026-12-25T20:05:12Z | C046 | 10ep | ALGORITHM_GATE_FAILED | 6 | `b7e337313742` |
| D0057 | 2026-12-25T20:06:58Z | C045 | 10ep | ALGORITHM_GATE_FAILED | 5 | `7c62d8027fae` |
| D0058 | 2026-12-25T22:36:37Z | C048 | 10ep | ALGORITHM_GATE_FAILED | 1 | `18a9081afea9` |
| D0059 | 2026-12-25T22:52:08Z | C047 | 10ep | ALGORITHM_GATE_FAILED | 5 | `6e7f05e4aabe` |
| D0060 | 2026-12-26T00:35:34Z | C050 | 10ep | ALGORITHM_GATE_FAILED | 5 | `ebd23dd4383d` |
| D0061 | 2026-12-26T00:37:31Z | C049 | 10ep | ALGORITHM_GATE_FAILED | 5 | `eb80ab8cc431` |
| D0062 | 2026-12-26T01:51:07Z | C052 | 10ep | ALGORITHM_GATE_FAILED | 6 | `7b5d93e7631a` |
| D0063 | 2026-12-26T01:52:57Z | C051 | 10ep | STAGE_PASSED | 6 | `59dbf8cbee09` |
| D0064 | 2026-12-26T02:44:50Z | C051 | 30ep | ALGORITHM_GATE_FAILED | 4 | `6d86d3bec6c8` |

## Latest events (last 12 of 3359)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 17781 | 2026-12-26T02:44:50Z | EVIDENCE_ARCHIVED | C051 | 30ep | None | ARCHIVED |
| 17782 | 2026-12-26T02:44:50Z | STATE_TRANSITION | C051 | 30ep | None | EVALUATING_30EP_GATE |
| 17783 | 2026-12-26T02:44:50Z | CELL_ARCHIVED | C051 | 30ep | P0_s0 | ARCHIVED |
| 17784 | 2026-12-26T02:44:50Z | CELL_ARCHIVED | C051 | 30ep | P3_s0 | ARCHIVED |
| 17785 | 2026-12-26T02:44:50Z | GATE_EVALUATED | C051 | 30ep | None | ALGORITHM_GATE_FAILED |
| 17786 | 2026-12-26T02:44:50Z | DECISION_RECORDED | C051 | 30ep | None | ALGORITHM_GATE_FAILED |
| 17787 | 2026-12-26T02:44:50Z | GATE_FAILED | C051 | 30ep | None | ALGORITHM_GATE_FAILED |
| 17788 | 2026-12-26T02:44:50Z | DECISION_PUBLISHED | C051 | 30ep | None | ALGORITHM_GATE_FAILED |
| 17789 | 2026-12-26T02:44:50Z | STATE_TRANSITION | C051 | 30ep | None | CREATING_NEXT_CANDIDATE |
| 17790 | 2026-12-26T02:44:50Z | CANDIDATE_ARCHIVED | C051 | 30ep | None | ALGORITHM_GATE_FAILED |
| 17791 | 2026-12-26T02:45:34Z | RESEARCH_MEMORY_SYNCED | C051 | 30ep | None | SYNCED |
| 17792 | 2026-12-26T02:45:35Z | STATE_TRANSITION | C051 | 30ep | None | DESIGNING_CANDIDATE |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

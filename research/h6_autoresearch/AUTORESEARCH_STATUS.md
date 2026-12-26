# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-26T01:16:42Z

## Controller

| field | value |
|---|---|
| controller_run_id | `c59745de6e954073a97231886b104f1e` |
| controller_status | **IMPLEMENTING_CANDIDATE** |
| heartbeat_utc | 2026-12-26T01:15:14Z |
| heartbeat freshness | **FRESH** (age 28 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `090bf57e1e64` |
| brain hold_requested / stop_requested | False / False |
| controller_error | git push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git 236b8c9ee4e06cc0d0c0f47b492538a9c92809de:refs/heads/autoresearch-live failed (128): fatal: unable to access 'https://github.com/HUX3273/glial-bicyc.git/': OpenSSL SSL_connect: SSL_ERROR_SYSCALL in connection to github.com:443 
 |
| current_error (lane A mirror) | git push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git 236b8c9ee4e06cc0d0c0f47b492538a9c92809de:refs/heads/autoresearch-live failed (128): fatal: unable to access 'https://github.com/HUX3273/glial-bicyc.git/': OpenSSL SSL_connect: SSL_ERROR_SYSCALL in connection to github.com:443 
 |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C049** |
| parent_candidate | C015 |
| candidate_code_sha | `011f30d245cc738027e623127243b9f7bf09fc50` |
| direction / hypothesis | Direction D (LEBT basis/routing dynamics), autonomously refined to actual-column / The LEBT old-space routing mask in H6-AR is misallocated in metric: the active build path scores the D-mask consolidation (ca_old) from the raw within-class cov |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-26T00:37:31Z", "candidate": "C049", "decision_id": "D0061", "evidence_commit": "eb80ab8cc43174c237f968ba16745aa896fb6207", "gate_pass": false, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": 0.5395357142857158, "P0.d_A_last": 1.5199999999999996, "P0.d_F_last": 1.6799999999999997, "P3.d_A_inc": 1.0083306752586942, "P3.d_A_last": 1.8200000000000003, "P3.d_F_last": -0.0600000000000005}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `eb80ab8cc431` |

## Lanes

| lane | enabled | state | current_candidate | stage | error |
|---|---|---|---|---|---|
| A | True | POSTMORTEM | C049 | 10ep | - |
| B | False | IDLE | - | - | - |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `011f30d245cc` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `011f30d245cc` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C045 | Training-path feature-gradient geometry: bypass-detached spectral new-to-old dis | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-1.0000); coverage P3 seed0 14/20 < 16/20 |
| C046 | Eval-only readout decision metric: per-class precision-trace equalization on sel | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%) |
| C047 | Autonomous pivot: AFQC - affine-frame-quotient feature consistency in the LEBT n | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-3.8300); coverage P3 seed0 12/20 < 16/20 |
| C048 | Autonomous pivot: SFPC - spherical Frechet prototype closure for transported old | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.1503); P0.d_F_last not > 0 (-2.1900); P |
| C049 | Direction D (LEBT basis/routing dynamics), autonomously refined to actual-column | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-0.0600); coverage P0 seed0 7/10 < 8/10 ( |
| C050 | Direction D (LEBT spectral transport dynamics), autonomously focused on branch p | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-0.4900); coverage P0 seed0 5/10 < 8/10 ( |
| C051 | Autonomous: sample-conditional anchor-dose allocation (L_new2old per-sample supp | stage10_running | - | - | - |  |
| C052 | Autonomous: within-task frame tracking of the old-class protection subspace (ort | stage10_running | - | - | - |  |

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

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0052 | 2026-12-25T16:53:36Z | C041 | 10ep | ALGORITHM_GATE_FAILED | 6 | `1d918749d21e` |
| D0053 | 2026-12-25T17:29:55Z | C042 | 10ep | ALGORITHM_GATE_FAILED | 6 | `5c19eec6b2b5` |
| D0054 | 2026-12-25T18:35:53Z | C044 | 10ep | ALGORITHM_GATE_FAILED | 4 | `d47193155ebc` |
| D0055 | 2026-12-25T18:40:32Z | C043 | 10ep | ALGORITHM_GATE_FAILED | 3 | `09664743511c` |
| D0056 | 2026-12-25T20:05:12Z | C046 | 10ep | ALGORITHM_GATE_FAILED | 6 | `b7e337313742` |
| D0057 | 2026-12-25T20:06:58Z | C045 | 10ep | ALGORITHM_GATE_FAILED | 5 | `7c62d8027fae` |
| D0058 | 2026-12-25T22:36:37Z | C048 | 10ep | ALGORITHM_GATE_FAILED | 1 | `18a9081afea9` |
| D0059 | 2026-12-25T22:52:08Z | C047 | 10ep | ALGORITHM_GATE_FAILED | 5 | `6e7f05e4aabe` |
| D0060 | 2026-12-26T00:35:34Z | C050 | 10ep | ALGORITHM_GATE_FAILED | 5 | `ebd23dd4383d` |
| D0061 | 2026-12-26T00:37:31Z | C049 | 10ep | ALGORITHM_GATE_FAILED | 5 | `eb80ab8cc431` |

## Latest events (last 12 of 3280)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 17702 | 2026-12-26T00:38:14Z | RESEARCH_MEMORY_SYNCED | C049 | 10ep | None | SYNCED |
| 17703 | 2026-12-26T00:38:16Z | STATE_TRANSITION | C049 | 10ep | None | DESIGNING_CANDIDATE |
| 17704 | 2026-12-26T00:38:16Z | STATE_TRANSITION | C049 | 10ep | None | IMPLEMENTING_CANDIDATE |
| 17705 | 2026-12-26T00:38:16Z | CANDIDATE_CREATED | C051 | 10ep | None | created |
| 17706 | 2026-12-26T00:38:20Z | EVOLVE_TASK_QUEUED | C051 | 10ep | None | WAITING |
| 17707 | 2026-12-26T00:38:54Z | RESEARCH_MEMORY_SYNCED | C051 | 10ep | None | SYNCED |
| 17708 | 2026-12-26T00:38:55Z | EVOLVE_TASK_WAITING | C051 | 10ep | None | WAITING |
| 17709 | 2026-12-26T00:45:02Z | LIVE_SYNC_PENDING | C051 | 10ep | None | SYNC_PENDING |
| 17710 | 2026-12-26T00:45:09Z | EVOLVE_TASK_WAITING | C051 | 10ep | None | WAITING |
| 17711 | 2026-12-26T00:53:24Z | LIVE_SYNC_VERIFIED | C051 | 10ep | None | SYNCED |
| 17712 | 2026-12-26T01:16:42Z | RESEARCH_MEMORY_SYNCED | C051 | 10ep | None | SYNCED |
| 17713 | 2026-12-26T01:16:42Z | POSTMORTEM_RECORDED | C049 | 10ep | None | KNOWLEDGE_APPENDED |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

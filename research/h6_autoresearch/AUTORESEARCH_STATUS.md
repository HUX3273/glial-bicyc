# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-26T00:35:10Z

## Controller

| field | value |
|---|---|
| controller_run_id | `c59745de6e954073a97231886b104f1e` |
| controller_status | **ARCHIVING_10EP** |
| heartbeat_utc | 2026-12-26T00:34:12Z |
| heartbeat freshness | **FRESH** (age 13 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNC_PENDING |
| last_verified_live_commit (previous) | `cfca57ea282a` |
| brain hold_requested / stop_requested | False / False |
| controller_error | git push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git 1256e3234644cfb9fc56f45b5ba368502ee0a7d1:refs/heads/autoresearch-live failed (128): fatal: unable to access 'https://github.com/HUX3273/glial-bicyc.git/': OpenSSL SSL_connect: SSL_ERROR_SYSCALL in connection to github.com:443 
 |
| current_error (lane A mirror) | git push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git fe2e163d0efba378291f8fe96eb6fd5e950e0c27:refs/heads/autoresearch-evidence failed (128): fatal: unable to access 'https://github.com/HUX3273/glial-bicyc.git/': OpenSSL SSL_connect: SSL_ERROR_SYSCALL in connection to github.com:443 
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
| current_cell_status | COMPLETED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-25T22:52:08Z", "candidate": "C047", "decision_id": "D0059", "evidence_commit": "6e7f05e4aabe958ad25595463caa2d37abdbefe6", "gate_pass": false, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": 0.49946031746032205, "P0.d_A_last": 1.6499999999999986, "P0.d_F_last": 0.45000000000000107, "P3.d_A_inc": 1.3482309636957481, "P3.d_A_last": 1.8900000000000006, "P3.d_F_last": -3.83}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **LOCAL_VALIDATED** |
| last_verified_evidence_commit | `6e7f05e4aabe` |

## Lanes

| lane | enabled | state | current_candidate | stage | error |
|---|---|---|---|---|---|
| A | True | 10EP | C049 | 10ep | git push --quiet https://x-access-token:[REDACTED]@github.com/HUX3273/glial-bicyc.git fe2e163d0efba378291f8fe96eb6fd5e95 |
| B | False | IDLE | - | - | - |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | COMPLETED | 1 | `011f30d245cc` |  |
| P3_s0 | P3 | 0 | COMPLETED | 1 | `011f30d245cc` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C043 | Retention-side covariance representation: cross-class pooled correlation-shape s | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.2954); P0.d_A_last not > 0 (-0.1100); P |
| C044 | Transport-map estimator variance: within-boundary Polyak-Ruppert tail EMA of bou | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_A_inc not > 0 (-0.2732); P3.d_F_last not > 0 (-2.9200); c |
| C045 | Training-path feature-gradient geometry: bypass-detached spectral new-to-old dis | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-1.0000); coverage P3 seed0 14/20 < 16/20 |
| C046 | Eval-only readout decision metric: per-class precision-trace equalization on sel | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%) |
| C047 | Autonomous pivot: AFQC - affine-frame-quotient feature consistency in the LEBT n | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P3.d_F_last not > 0 (-3.8300); coverage P3 seed0 12/20 < 16/20 |
| C048 | Autonomous pivot: SFPC - spherical Frechet prototype closure for transported old | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: P0.d_A_inc not > 0 (-0.1503); P0.d_F_last not > 0 (-2.1900); P |
| C049 | Direction D (LEBT basis/routing dynamics), autonomously refined to actual-column | stage10_sync_pending | - | - | - |  |
| C050 | Direction D (LEBT spectral transport dynamics), autonomously focused on branch p | stage10_sync_pending | - | - | - |  |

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
| C049 | 10ep | SYNC_PENDING | False | `None` | 68 |
| C050 | 10ep | SYNC_PENDING | False | `None` | 68 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0050 | 2026-12-25T05:56:44Z | C039 | 10ep | ALGORITHM_GATE_FAILED | 6 | `d595af556c3d` |
| D0051 | 2026-12-25T07:21:33Z | C040 | 10ep | ALGORITHM_GATE_FAILED | 6 | `3dea9c09ec4e` |
| D0052 | 2026-12-25T16:53:36Z | C041 | 10ep | ALGORITHM_GATE_FAILED | 6 | `1d918749d21e` |
| D0053 | 2026-12-25T17:29:55Z | C042 | 10ep | ALGORITHM_GATE_FAILED | 6 | `5c19eec6b2b5` |
| D0054 | 2026-12-25T18:35:53Z | C044 | 10ep | ALGORITHM_GATE_FAILED | 4 | `d47193155ebc` |
| D0055 | 2026-12-25T18:40:32Z | C043 | 10ep | ALGORITHM_GATE_FAILED | 3 | `09664743511c` |
| D0056 | 2026-12-25T20:05:12Z | C046 | 10ep | ALGORITHM_GATE_FAILED | 6 | `b7e337313742` |
| D0057 | 2026-12-25T20:06:58Z | C045 | 10ep | ALGORITHM_GATE_FAILED | 5 | `7c62d8027fae` |
| D0058 | 2026-12-25T22:36:37Z | C048 | 10ep | ALGORITHM_GATE_FAILED | 1 | `18a9081afea9` |
| D0059 | 2026-12-25T22:52:08Z | C047 | 10ep | ALGORITHM_GATE_FAILED | 5 | `6e7f05e4aabe` |

## Latest events (last 12 of 3238)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 17660 | 2026-12-26T00:34:13Z | STAGE_FINALIZED | C049 | 10ep | None | metrics_computed |
| 17661 | 2026-12-26T00:34:13Z | STATE_TRANSITION | C049 | 10ep | None | ARCHIVING_10EP |
| 17662 | 2026-12-26T00:34:13Z | EVIDENCE_GENERATING | C049 | 10ep | None | GENERATING |
| 17663 | 2026-12-26T00:34:17Z | EVIDENCE_LOCAL_VALIDATED | C049 | 10ep | None | LOCAL_VALIDATED |
| 17664 | 2026-12-26T00:34:35Z | EVIDENCE_SYNC_PENDING | C049 | 10ep | None | SYNC_PENDING |
| 17665 | 2026-12-26T00:34:35Z | EVIDENCE_SYNC_PENDING | C049 | 10ep | None | SYNC_PENDING |
| 17666 | 2026-12-26T00:34:40Z | EVIDENCE_GENERATING | C049 | 10ep | None | GENERATING |
| 17667 | 2026-12-26T00:34:44Z | EVIDENCE_LOCAL_VALIDATED | C049 | 10ep | None | LOCAL_VALIDATED |
| 17668 | 2026-12-26T00:35:01Z | EVIDENCE_SYNC_PENDING | C049 | 10ep | None | SYNC_PENDING |
| 17669 | 2026-12-26T00:35:01Z | EVIDENCE_SYNC_PENDING | C049 | 10ep | None | SYNC_PENDING |
| 17670 | 2026-12-26T00:35:06Z | EVIDENCE_GENERATING | C050 | 10ep | None | GENERATING |
| 17671 | 2026-12-26T00:35:10Z | EVIDENCE_LOCAL_VALIDATED | C050 | 10ep | None | LOCAL_VALIDATED |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

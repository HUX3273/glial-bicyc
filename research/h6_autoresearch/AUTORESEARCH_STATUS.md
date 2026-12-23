# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-23T06:07:37Z

## Controller

| field | value |
|---|---|
| controller_run_id | `7efab6ece7e24d9e814827e740cf50ba` |
| controller_status | **IMPLEMENTING_CANDIDATE** |
| heartbeat_utc | 2026-12-23T06:06:11Z |
| heartbeat freshness | **FRESH** (age 10 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `282bcd38a584` |
| brain hold_requested / stop_requested | False / False |
| current_error | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%) |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C011** |
| parent_candidate | C009 |
| candidate_code_sha | `65fee95bb5325aa1ebcc91593894e1c94230e8cc` |
| direction / hypothesis | transport_composition / Repeated QMC-GC Gaussian moment closure discards the dominant signed third-moment (skew) residual produced by each nonlinear boundary A-map, so composition erro |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-23T05:58:20Z", "candidate": "C010", "decision_id": "D0018", "evidence_commit": "2ca43bc4a141473127b386dde87502f9c5e5b145", "gate_pass": false, "gate_policy": "v3_strict", "stage": "10ep", "vector": {"P0.d_A_inc": 0.6613531746031782, "P0.d_A_last": 1.759999999999998, "P0.d_F_last": 1.3000000000000007, "P3.d_A_inc": 0.9994029684625687, "P3.d_A_last": 1.75, "P3.d_F_last": 0.049999999999998934}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `2ca43bc4a141` |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 2 | `084581335a00` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 2 | `084581335a00` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C004 | affine_support_anchor | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.0034623015873052054, "d_A_last": -0.30 |
| C005 | a_map_continuity | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.022277777777777175, "d_A_last": -0.289 |
| C006 | transport_composition | paused_policy_update | - | - | - |  |
| C007 | lebt_basis_geometry | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.2613293650793622, "d_A_last": -0.12000 |
| C008 | apg_long_horizon | stage200_failed | STAGE_PASSED | STAGE_PASSED | ALGORITHM_GATE_FAILED | 200ep final acceptance failed: {"P0": {"d_A_inc": -0.2543115079365208, "d_A_last": -1.4749 |
| C009 | open_direction | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.25755158730158456, "d_A_last": -0.0799 |
| C010 | a_map_continuity | stage10_failed | ALGORITHM_GATE_FAILED | - | - | 10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%) |
| C011 | transport_composition | stage10_running | - | - | - |  |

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

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0009 | 2026-12-22T10:49:35Z | C005 | 30ep | ALGORITHM_GATE_FAILED | 4 | `7ba6945644a3` |
| D0010 | 2026-12-22T13:22:06Z | C007 | 10ep | STAGE_PASSED | 6 | `92bcdb93f966` |
| D0011 | 2026-12-22T14:07:15Z | C007 | 30ep | ALGORITHM_GATE_FAILED | 4 | `4de37f288917` |
| D0012 | 2026-12-22T14:30:01Z | C900 | 30ep | STAGE_PASSED | None | `None` |
| D0013 | 2026-12-22T15:19:08Z | C008 | 10ep | STAGE_PASSED | 6 | `25e9d8e4cd9c` |
| D0014 | 2026-12-22T16:09:30Z | C008 | 30ep | STAGE_PASSED | 4 | `0235ce71b669` |
| D0015 | 2026-12-23T02:13:00Z | C008 | 200ep | ALGORITHM_GATE_FAILED | 2 | `3e7d1833531e` |
| D0016 | 2026-12-23T03:15:04Z | C009 | 10ep | STAGE_PASSED | 6 | `059b6ccbad7d` |
| D0017 | 2026-12-23T04:12:37Z | C009 | 30ep | ALGORITHM_GATE_FAILED | 4 | `022cd58e2e0c` |
| D0018 | 2026-12-23T05:58:20Z | C010 | 10ep | ALGORITHM_GATE_FAILED | 6 | `2ca43bc4a141` |

## Latest events (last 12 of 3918)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 3907 | 2026-12-23T06:06:35Z | EVOLVE_TASK_WAITING | C011 | 10ep | None | WAITING |
| 3908 | 2026-12-23T06:06:35Z | EVOLVE_TASK_WAITING | C011 | 10ep | None | WAITING |
| 3909 | 2026-12-23T06:06:35Z | EVOLVE_TASK_WAITING | C011 | 10ep | None | WAITING |
| 3910 | 2026-12-23T06:06:35Z | EVOLVE_TASK_WAITING | C011 | 10ep | None | WAITING |
| 3911 | 2026-12-23T06:06:35Z | EVOLVE_TASK_WAITING | C011 | 10ep | None | WAITING |
| 3912 | 2026-12-23T06:06:35Z | EVOLVE_TASK_WAITING | C011 | 10ep | None | WAITING |
| 3913 | 2026-12-23T06:06:35Z | EVOLVE_TASK_WAITING | C011 | 10ep | None | WAITING |
| 3914 | 2026-12-23T06:06:35Z | EVOLVE_TASK_WAITING | C011 | 10ep | None | WAITING |
| 3915 | 2026-12-23T06:07:36Z | RESEARCH_MEMORY_SYNCED | C011 | 10ep | None | SYNCED |
| 3916 | 2026-12-23T06:07:36Z | POSTMORTEM_RECORDED | C010 | 10ep | None | KNOWLEDGE_APPENDED |
| 3917 | 2026-12-23T06:07:36Z | AGENT_OUTPUT_RECEIVED | C011 | 10ep | None | structured_output |
| 3918 | 2026-12-23T06:07:37Z | CANDIDATE_CODE_COMMITTED | C011 | 10ep | None | IMPLEMENTATION_READY |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

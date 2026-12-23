# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-23T04:23:26Z

## Controller

| field | value |
|---|---|
| controller_run_id | `06074d05c6544c51aa1efe84af86d061` |
| controller_status | **IMPLEMENTING_CANDIDATE** |
| heartbeat_utc | 2026-12-23T04:23:08Z |
| heartbeat freshness | **FRESH** (age 18 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `5182329d5b0b` |
| brain hold_requested / stop_requested | False / False |
| current_error | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.25755158730158456, "d_A_last": -0.0799999999999983, "d_F_last": -0.3100000000000005}, "P3": {"d_A_inc": 0.3064689008961352, "d_A_last": 1.4100000000000001, "d_F_last": 0.4499999999999993}} |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C010** |
| parent_candidate | C009 |
| candidate_code_sha | `3b9166d167618cfd056efc5d029b71eea9342758` |
| direction / hypothesis | a_map_continuity / Attenuating the boundary-local A-map transport mask on spectral modes where the incoming task energy overlaps consolidated old memory prevents old-class support |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | ARCHIVED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-23T04:12:37Z", "candidate": "C009", "decision_id": "D0017", "evidence_commit": "022cd58e2e0c4b4826daebe64b31d5c86bcc45dc", "gate_pass": false, "gate_policy": "v2", "stage": "30ep", "vector": {"P0.d_A_inc": 0.25755158730157746, "P0.d_A_last": -0.0799999999999983, "P0.d_F_last": -0.3100000000000005, "P3.d_A_inc": 0.3064689008961352, "P3.d_A_last": 1.4100000000000001, "P3.d_F_last": 0.4499999999999993}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **ARCHIVED** |
| last_verified_evidence_commit | `022cd58e2e0c` |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `5fac8b01e595` |  |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `5fac8b01e595` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C003 | affine_support_anchor | superseded | PASS | - | - | superseded by 2-seed policy (2026-12-22): 30ep validation aborted; old validation used see |
| C004 | affine_support_anchor | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.0034623015873052054, "d_A_last": -0.30 |
| C005 | a_map_continuity | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.022277777777777175, "d_A_last": -0.289 |
| C006 | transport_composition | paused_policy_update | - | - | - |  |
| C007 | lebt_basis_geometry | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.2613293650793622, "d_A_last": -0.12000 |
| C008 | apg_long_horizon | stage200_failed | STAGE_PASSED | STAGE_PASSED | ALGORITHM_GATE_FAILED | 200ep final acceptance failed: {"P0": {"d_A_inc": -0.2543115079365208, "d_A_last": -1.4749 |
| C009 | open_direction | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.25755158730158456, "d_A_last": -0.0799 |
| C010 | a_map_continuity | stage10_running | - | - | - |  |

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

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0008 | 2026-12-22T10:49:34Z | C005 | 10ep | STAGE_PASSED | 6 | `4548e75405e5` |
| D0009 | 2026-12-22T10:49:35Z | C005 | 30ep | ALGORITHM_GATE_FAILED | 4 | `7ba6945644a3` |
| D0010 | 2026-12-22T13:22:06Z | C007 | 10ep | STAGE_PASSED | 6 | `92bcdb93f966` |
| D0011 | 2026-12-22T14:07:15Z | C007 | 30ep | ALGORITHM_GATE_FAILED | 4 | `4de37f288917` |
| D0012 | 2026-12-22T14:30:01Z | C900 | 30ep | STAGE_PASSED | None | `None` |
| D0013 | 2026-12-22T15:19:08Z | C008 | 10ep | STAGE_PASSED | 6 | `25e9d8e4cd9c` |
| D0014 | 2026-12-22T16:09:30Z | C008 | 30ep | STAGE_PASSED | 4 | `0235ce71b669` |
| D0015 | 2026-12-23T02:13:00Z | C008 | 200ep | ALGORITHM_GATE_FAILED | 2 | `3e7d1833531e` |
| D0016 | 2026-12-23T03:15:04Z | C009 | 10ep | STAGE_PASSED | 6 | `059b6ccbad7d` |
| D0017 | 2026-12-23T04:12:37Z | C009 | 30ep | ALGORITHM_GATE_FAILED | 4 | `022cd58e2e0c` |

## Latest events (last 12 of 3096)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 3085 | 2026-12-23T04:22:18Z | EVOLVE_TASK_WAITING | C010 | 10ep | None | WAITING |
| 3086 | 2026-12-23T04:22:18Z | EVOLVE_TASK_WAITING | C010 | 10ep | None | WAITING |
| 3087 | 2026-12-23T04:22:18Z | EVOLVE_TASK_WAITING | C010 | 10ep | None | WAITING |
| 3088 | 2026-12-23T04:22:18Z | EVOLVE_TASK_WAITING | C010 | 10ep | None | WAITING |
| 3089 | 2026-12-23T04:22:18Z | EVOLVE_TASK_WAITING | C010 | 10ep | None | WAITING |
| 3090 | 2026-12-23T04:22:18Z | EVOLVE_TASK_WAITING | C010 | 10ep | None | WAITING |
| 3091 | 2026-12-23T04:22:18Z | EVOLVE_TASK_WAITING | C010 | 10ep | None | WAITING |
| 3092 | 2026-12-23T04:22:18Z | EVOLVE_TASK_WAITING | C010 | 10ep | None | WAITING |
| 3093 | 2026-12-23T04:23:06Z | RESEARCH_MEMORY_SYNCED | C010 | 10ep | None | SYNCED |
| 3094 | 2026-12-23T04:23:06Z | POSTMORTEM_RECORDED | C009 | 30ep | None | KNOWLEDGE_APPENDED |
| 3095 | 2026-12-23T04:23:06Z | AGENT_OUTPUT_RECEIVED | C010 | 10ep | None | structured_output |
| 3096 | 2026-12-23T04:23:07Z | CANDIDATE_CODE_COMMITTED | C010 | 10ep | None | IMPLEMENTATION_READY |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

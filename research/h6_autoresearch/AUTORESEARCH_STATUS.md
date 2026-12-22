# H6 Continuous Autoresearch — Status Dashboard

> **Last known synchronized state** (published to branch `autoresearch-live`). A GitHub panel proves
> only the most recent successful sync; it does not by itself prove the controller is
> currently running. Use `heartbeat_utc` age and `process_alive` for the latest known
> process status (FRESH < 900s, STALE otherwise).

Generated (snapshot): 2026-12-22T13:21:43Z

## Controller

| field | value |
|---|---|
| controller_run_id | `ba312416150f4439b5f47fa23192e814` |
| controller_status | **ARCHIVING_10EP** |
| heartbeat_utc | 2026-12-22T13:19:49Z |
| heartbeat freshness | **FRESH** (age 0 s, stale after 900 s) |
| process_alive (as of heartbeat) | True |
| live_sync_status | SYNCED |
| last_verified_live_commit (previous) | `1613f3d54c83` |
| brain hold_requested / stop_requested | False / False |
| current_error | - |

## Current candidate & experiment

| field | value |
|---|---|
| current_candidate | **C007** |
| parent_candidate | foundation+repair |
| candidate_code_sha | `ef8aefd15798877573367f492ba99365395a65df` |
| direction / hypothesis | lebt_basis_geometry / Whitening the stored class-centre between-class scatter by stored within-class covariance yields a stable, information-bearing old-space discriminative basis; c |
| current_stage | 10ep |
| current_protocol / seed | P3 / 0 |
| cells completed / total | **2 / 2** |
| current_cell_status | COMPLETED |
| stage_seed_policy | `{"10ep": [0], "200ep": [0, 1], "30ep": [0]}` |
| last_stage_gate | `{"at": "2026-12-22T08:17:21Z", "candidate": "C005", "decision_id": "D0009", "evidence_commit": "7ba6945644a35bd7d19537e0af843588134b5137", "gate_pass": false, "gate_policy": "v2", "reasons": ["catastrophic coverage P0=0.40 < 0.50", "P0 coverage 0.40 < 0.50"], "stage": "30ep", "vector": {"P0.d_A_inc": 0.022277777777777175, "P0.d_A_last": -0.28999999999999915, "P0.d_F_last": -0.589999999999999, "P3.d_A_inc": 0.3578505601510713, "P3.d_A_last": 0.9599999999999991, "P3.d_F_last": 0.03500000000000014}, "verdict": "ALGORITHM_GATE_FAILED"}` |
| evidence_sync_status | **LOCAL_VALIDATED** |
| last_verified_evidence_commit | `7ba6945644a3` |

### Cells (10ep)

| cell | protocol | seed | state | attempt | trial_sha | error |
|---|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | COMPLETED | 1 | `ef8aefd15798` |  |
| P3_s0 | P3 | 0 | COMPLETED | 1 | `ef8aefd15798` |  |

## Recent candidate outcomes

| candidate | direction | status | 10ep | 30ep | 200ep | failure reason |
|---|---|---|---|---|---|---|
| C001 | affine_support_anchor | stage30_failed | PASS | FAIL | - | 30ep gate failed: {"P0": {"d_A_inc": 0.04369047619047942, "d_A_last": -0.23333333333333428 |
| C002 | affine_support_anchor | stage30_failed | PASS | FAIL | - | 30ep gate failed: {"P0": {"d_A_inc": 0.03138359788360153, "d_A_last": -0.27333333333333343 |
| C003 | affine_support_anchor | superseded | PASS | - | - | superseded by 2-seed policy (2026-12-22): 30ep validation aborted; old validation used see |
| C004 | affine_support_anchor | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.0034623015873052054, "d_A_last": -0.30 |
| C005 | a_map_continuity | stage30_failed | STAGE_PASSED | ALGORITHM_GATE_FAILED | - | 30ep confirmation gate failed: {"P0": {"d_A_inc": 0.022277777777777175, "d_A_last": -0.289 |
| C006 | transport_composition | paused_policy_update | - | - | - |  |
| C007 | lebt_basis_geometry | stage10_running | - | - | - |  |

## Evidence archive (immutable, branch `autoresearch-evidence`)

| candidate | stage | status | remote_verified | commit | files |
|---|---|---|---|---|---|
| C005 | 10ep | SYNCED | True | `4548e75405e5` | 38 |
| C005 | 30ep | SYNCED | True | `7ba6945644a3` | 38 |

## Recent gate decisions

| id | utc | candidate | stage | verdict | positive | evidence commit |
|---|---|---|---|---|---|---|
| D0001 | 2026-12-22T10:49:34Z | C001 | 10ep | STAGE_PASSED | None | `None` |
| D0002 | 2026-12-22T10:49:34Z | C001 | 30ep | ALGORITHM_GATE_FAILED | None | `None` |
| D0003 | 2026-12-22T10:49:34Z | C002 | 10ep | STAGE_PASSED | None | `None` |
| D0004 | 2026-12-22T10:49:34Z | C002 | 30ep | ALGORITHM_GATE_FAILED | None | `None` |
| D0005 | 2026-12-22T10:49:34Z | C003 | 10ep | STAGE_PASSED | None | `None` |
| D0006 | 2026-12-22T10:49:34Z | C004 | 10ep | STAGE_PASSED | 6 | `None` |
| D0007 | 2026-12-22T10:49:34Z | C004 | 30ep | ALGORITHM_GATE_FAILED | 4 | `None` |
| D0008 | 2026-12-22T10:49:34Z | C005 | 10ep | STAGE_PASSED | 6 | `4548e75405e5` |
| D0009 | 2026-12-22T10:49:35Z | C005 | 30ep | ALGORITHM_GATE_FAILED | 4 | `7ba6945644a3` |

## Latest events (last 12 of 65)

| seq | utc | event | candidate | stage | cell | outcome |
|---|---|---|---|---|---|---|
| 54 | 2026-12-22T12:43:06Z | CELL_STARTED | C007 | 10ep | P0_s0 | RUNNING |
| 55 | 2026-12-22T12:43:06Z | CELL_QUEUED | C007 | 10ep | P3_s0 | QUEUED |
| 56 | 2026-12-22T12:43:06Z | CELL_STARTED | C007 | 10ep | P3_s0 | RUNNING |
| 57 | 2026-12-22T12:43:06Z | STAGE_STARTED | C007 | 10ep | None | RUNNING |
| 58 | 2026-12-22T13:21:39Z | STATE_TRANSITION | C007 | 10ep | None | FINALIZING_10EP |
| 59 | 2026-12-22T13:21:39Z | CELL_COMPLETED | C007 | 10ep | P0_s0 | COMPLETED |
| 60 | 2026-12-22T13:21:39Z | CELL_COMPLETED | C007 | 10ep | P3_s0 | COMPLETED |
| 61 | 2026-12-22T13:21:39Z | STAGE_FINALIZED | C007 | 10ep | None | metrics_computed |
| 62 | 2026-12-22T13:21:42Z | PREPROMOTION_GUARD | C007 | 10ep | None | PASS |
| 63 | 2026-12-22T13:21:42Z | STATE_TRANSITION | C007 | 10ep | None | ARCHIVING_10EP |
| 64 | 2026-12-22T13:21:43Z | EVIDENCE_GENERATING | C007 | 10ep | None | GENERATING |
| 65 | 2026-12-22T13:21:43Z | EVIDENCE_LOCAL_VALIDATED | C007 | 10ep | None | LOCAL_VALIDATED |

## Next planned transition / notes

- next planned: auto (controller loop)
- event ledger: `research/h6_autoresearch/LIVE/EVENT_LOG.jsonl` (append-only)
- state snapshot: `research/h6_autoresearch/LIVE/CURRENT_STATE.json`
- heartbeat: `research/h6_autoresearch/LIVE/HEARTBEAT.json`
- evidence bundles: branch `autoresearch-evidence` under `research/h6_autoresearch/candidates/`

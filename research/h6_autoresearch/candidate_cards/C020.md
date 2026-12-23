# Candidate C020

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `a_map_continuity`  gate_policy: `v3_strict`
- parent: `C015` (C020)  parent_sha: `7dfec3241f23`
- branch: `ar/C020-10ep`  candidate_code_sha: `1ab247e5d0069ed1f376a0cc2827978831476437`
- hypothesis: C019's affine covariance replacement caused broad old-task retention loss and is excluded. Returning to C015, C020 tests the direction-A hypothesis that C005's unconditional A-map momentum carry fails when previous terminal SGD velocity conflicts with the new boundary's current-pair objective. Transporting only the positive-cosine fraction should retain useful optimizer continuity while eliminating conflict-driven first-step composition error, without changing QMC-GC, LEBT, APG, losses or readout.
- created_utc: 2026-12-23T16:35:09Z  updated_utc: 2026-12-23T21:03:10Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 2 | `1ab247e5d006` |
| P3_s0 | P3 | 0 | ARCHIVED | 2 | `1ab247e5d006` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0953
- deltas: `{"P0": {"d_A_inc": 0.4541547619047641, "d_A_last": 1.3900000000000006, "d_F_last": 1.7100000000000009}, "P3": {"d_A_inc": 0.8973699639713608, "d_A_last": 1.6600000000000001, "d_F_last": 0.4599999999999991}}`
- coverage: `{"P0": "7/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.4541547619047641, "P0.d_A_last": 1.3900000000000006, "P0.d_F_last": 1.7100000000000009, "P3.d_A_inc": 0.8973699639713608, "P3.d_A_last": 1.6600000000000001, "P3.d_F_last": 0.4599999999999991}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `1ab247e5d006` | keep_or_complete | 1.0953 | ALGORITHM_GATE_FAILED | native Executor candidate |
| 2 | `1ab247e5d006` | keep_or_complete | 1.0953 | ALGORITHM_GATE_FAILED | native Executor candidate |


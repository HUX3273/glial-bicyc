# Candidate C031

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `pivot: decision-aware inverse QMC state closure`  gate_policy: `v3_strict`
- parent: `C015` (C031)  parent_sha: `7dfec3241f23`
- branch: `ar/C031-10ep`  candidate_code_sha: `671664cc791eddff391b555152c2a9d694346cf0`
- hypothesis: C028's frozen-D Euclidean inverse residual can improve coordinate agreement while damaging old-class decisions. Correcting each detached QMC pushforward in the exact official nearest/runner-up Mahalanobis margin geometry, and accepting only real margin improvement with no coordinate-MSE increase, should reduce recursive old-support decision damage without changing A/D training or suppressing plasticity.
- created_utc: 2026-12-24T08:44:43Z  updated_utc: 2026-12-24T09:52:16Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `671664cc791e` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `671664cc791e` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.1116
- deltas: `{"P0": {"d_A_inc": 0.4579007936507935, "d_A_last": 1.4100000000000001, "d_F_last": 1.7400000000000002}, "P3": {"d_A_inc": 0.9118066995783742, "d_A_last": 1.6899999999999995, "d_F_last": 0.4599999999999991}}`
- coverage: `{"P0": "8/10", "P3": "13/20"}`
- vector: `{"P0.d_A_inc": 0.4579007936507935, "P0.d_A_last": 1.4100000000000001, "P0.d_F_last": 1.7400000000000002, "P3.d_A_inc": 0.9118066995783742, "P3.d_A_last": 1.6899999999999995, "P3.d_F_last": 0.4599999999999991}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 13/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `671664cc791e` | keep_or_complete | 1.1116 | ALGORITHM_GATE_FAILED | native Executor candidate |


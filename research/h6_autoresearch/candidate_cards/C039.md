# Candidate C039

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `D/lebt_temporal_geometry: trace-normalized full-support QMC C_slow covariance tr`  gate_policy: `v3_strict`
- parent: `C015` (C039)  parent_sha: `7dfec3241f23`
- branch: `ar/C039-10ep`  candidate_code_sha: `0d53e79455da5545c7373b1584c6bffeec69aa24`
- hypothesis: A trace-one full-support QMC pushforward of persistent LEBT C_slow through the actual routed A_g can remove mixed-frame routing drift while preventing covariance-scale growth from becoming an uncontrolled distillation dose, thereby improving terminal retention without changing training or readout.
- created_utc: 2026-12-25T04:56:59Z  updated_utc: 2026-12-25T05:56:44Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `0d53e79455da` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `0d53e79455da` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.1523
- deltas: `{"P0": {"d_A_inc": 0.5198492063492068, "d_A_last": 1.4899999999999984, "d_F_last": 1.6500000000000004}, "P3": {"d_A_inc": 0.9739113886629376, "d_A_last": 1.7599999999999998, "d_F_last": 0.5199999999999996}}`
- coverage: `{"P0": "7/10", "P3": "17/20"}`
- vector: `{"P0.d_A_inc": 0.5198492063492068, "P0.d_A_last": 1.4899999999999984, "P0.d_F_last": 1.6500000000000004, "P3.d_A_inc": 0.9739113886629376, "P3.d_A_last": 1.7599999999999998, "P3.d_F_last": 0.5199999999999996}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `0d53e79455da` | keep_or_complete | 1.1523 | ALGORITHM_GATE_FAILED | native Executor candidate |


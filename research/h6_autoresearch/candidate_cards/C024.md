# Candidate C024

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `open_direction`  gate_policy: `v3_strict`
- parent: `C015` (C024)  parent_sha: `7dfec3241f23`
- branch: `ar/C024-10ep`  candidate_code_sha: `68926c7eeddae12e00d5d1d3e658e440fb23cf5c`
- hypothesis: C015's additional old-class projector suppresses current-class feature-gradient components in the discriminative span of the classes being acquired. At each eligible boundary, the previous encoder and observable current-task training data provide a same-coordinate class-mean basis N. Replacing only the extra protection matrix R by R_free=(I-N N^T) R (I-N N^T) removes precisely that old/new overlap, so the additional projector is identity on the current-class span while native APG and all orthogonal old protection remain unchanged. This spatial, training-statistic-conditioned mechanism should improve newest-task acquisition and terminal coverage without a global plasticity/retention trade.
- created_utc: 2026-12-24T01:13:09Z  updated_utc: 2026-12-24T02:21:21Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `68926c7eedda` |
| P3_s0 | P3 | 0 | NOT_STARTED | 0 | `` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0589
- deltas: `{"P0": {"d_A_inc": 0.4578055555555629, "d_A_last": 1.3900000000000006, "d_F_last": 1.620000000000001}, "P3": {"d_A_inc": 0.8954419466412524, "d_A_last": 1.5999999999999996, "d_F_last": 0.3899999999999988}}`
- coverage: `{"P0": "7/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.4578055555555629, "P0.d_A_last": 1.3900000000000006, "P0.d_F_last": 1.620000000000001, "P3.d_A_inc": 0.8954419466412524, "P3.d_A_last": 1.5999999999999996, "P3.d_F_last": 0.3899999999999988}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 14/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `68926c7eedda` | keep_or_complete | 1.0589 | ALGORITHM_GATE_FAILED | native Executor candidate |


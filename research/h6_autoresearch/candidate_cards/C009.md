# Candidate C009

- status: `stage30_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `open_direction`  gate_policy: `v2`
- parent: `C007` (C009)  parent_sha: `ef8aefd15798`
- branch: `ar/C009-10ep`  candidate_code_sha: `5fac8b01e595bef63de7927a7129881fb005834d`
- hypothesis: Gating the APG old-class gradient-suppression operator by the relative loss of stored old-class Fisher separability (rather than raw A-map mean displacement), with a bounded gain in [0.5,1], preserves final accuracy A_last/A_inc at 200ep while retaining the old-class retention benefit observed in C008, without protocol-specific tuning.
- created_utc: 2026-12-23T02:13:20Z  updated_utc: 2026-12-23T04:12:37Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `5fac8b01e595` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `5fac8b01e595` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.1114
- deltas: `{"P0": {"d_A_inc": 0.43369841269841913, "d_A_last": 1.3399999999999999, "d_F_last": 1.660000000000002}, "P3": {"d_A_inc": 0.8845648558098205, "d_A_last": 1.8499999999999996, "d_F_last": 0.5}}`
- coverage: `{"P0": "7/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.43369841269841913, "P0.d_A_last": 1.3399999999999999, "P0.d_F_last": 1.660000000000002, "P3.d_A_inc": 0.8845648558098205, "P3.d_A_last": 1.8499999999999996, "P3.d_F_last": 0.5}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `5fac8b01e595` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `5fac8b01e595` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.3390
- deltas: `{"P0": {"d_A_inc": 0.25755158730158456, "d_A_last": -0.0799999999999983, "d_F_last": -0.3100000000000005}, "P3": {"d_A_inc": 0.3064689008961352, "d_A_last": 1.4100000000000001, "d_F_last": 0.4499999999999993}}`
- coverage: `{"P0": "4/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.25755158730157746, "P0.d_A_last": -0.0799999999999983, "P0.d_F_last": -0.3100000000000005, "P3.d_A_inc": 0.3064689008961352, "P3.d_A_last": 1.4100000000000001, "P3.d_F_last": 0.4499999999999993}`

## Failure reason
30ep confirmation gate failed: {"P0": {"d_A_inc": 0.25755158730158456, "d_A_last": -0.0799999999999983, "d_F_last": -0.3100000000000005}, "P3": {"d_A_inc": 0.3064689008961352, "d_A_last": 1.4100000000000001, "d_F_last": 0.4499999999999993}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `5fac8b01e595` | keep | 1.1114 | STAGE_PASSED | native Executor candidate implemented by structured agent |


# Candidate C008

- status: `stage200_running`  stage_status: `INFRA_RETRYING`
- direction: `apg_long_horizon`  gate_policy: `v2`
- parent: `C007` (C008)  parent_sha: `ef8aefd15798`
- branch: `ar/C008-10ep`  candidate_code_sha: `62a49045373393febba2f62e9998c1d801bf4950`
- hypothesis: Conditioning the native APG old-class gradient-suppression operator on the dimensionless A-map displacement of stored old-class support relative to its own Gaussian spread restores late-task plasticity without sacrificing early old-class protection, improving P0 long-horizon coverage and signed-delta stability across P0 and P3 with no protocol-specific tuning.
- created_utc: 2026-12-22T14:19:18Z  updated_utc: 2026-12-22T17:14:21Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `62a490453733` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `62a490453733` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 0.9914
- deltas: `{"P0": {"d_A_inc": 0.41850396825396885, "d_A_last": 1.1699999999999982, "d_F_last": 1.6500000000000021}, "P3": {"d_A_inc": 0.9200324186477431, "d_A_last": 1.5600000000000005, "d_F_last": 0.22999999999999865}}`
- coverage: `{"P0": "6/10", "P3": "13/20"}`
- vector: `{"P0.d_A_inc": 0.41850396825396885, "P0.d_A_last": 1.1699999999999982, "P0.d_F_last": 1.6500000000000021, "P3.d_A_inc": 0.9200324186477431, "P3.d_A_last": 1.5600000000000005, "P3.d_F_last": 0.22999999999999865}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `62a490453733` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `62a490453733` |

- gate_verdict: **STAGE_PASSED**  pass: True  score: 0.3196
- deltas: `{"P0": {"d_A_inc": 0.24966269841269906, "d_A_last": -0.07000000000000028, "d_F_last": -0.40000000000000036}, "P3": {"d_A_inc": 0.3279915813460619, "d_A_last": 1.3900000000000006, "d_F_last": 0.41999999999999993}}`
- coverage: `{"P0": "5/10", "P3": "12/20"}`
- vector: `{"P0.d_A_inc": 0.24966269841269195, "P0.d_A_last": -0.07000000000000028, "P0.d_F_last": -0.40000000000000036, "P3.d_A_inc": 0.3279915813460619, "P3.d_A_last": 1.3900000000000006, "P3.d_F_last": 0.41999999999999993}`

## 200ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | RETRYING | 1 | `` |
| P0_s1 | P0 | 1 | RETRYING | 1 | `` |
| P3_s0 | P3 | 0 | RETRYING | 1 | `` |
| P3_s1 | P3 | 1 | RETRYING | 1 | `` |

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `62a490453733` | keep | 0.9914 | STAGE_PASSED | native Executor candidate implemented by structured agent |


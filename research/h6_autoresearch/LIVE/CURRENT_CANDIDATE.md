# Candidate C007

- status: `stage30_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `lebt_basis_geometry`  gate_policy: `v2`
- parent: `foundation+repair` (C007)  parent_sha: `5aca234927e9`
- branch: `ar/C007-10ep`  candidate_code_sha: `ef8aefd15798877573367f492ba99365395a65df`
- hypothesis: Whitening the stored class-centre between-class scatter by stored within-class covariance yields a stable, information-bearing old-space discriminative basis; cumulative Fisher-energy rank selection reduces P0 long-horizon basis rotation and terminal coverage loss without protocol-specific tuning.
- created_utc: 2026-12-22T12:32:57Z  updated_utc: 2026-12-22T14:07:15Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `ef8aefd15798` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `ef8aefd15798` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.0803
- deltas: `{"P0": {"d_A_inc": 0.4398095238095294, "d_A_last": 1.3900000000000006, "d_F_last": 1.7200000000000006}, "P3": {"d_A_inc": 0.9117752899834954, "d_A_last": 1.6799999999999997, "d_F_last": 0.33999999999999986}}`
- coverage: `{"P0": "7/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.4398095238095294, "P0.d_A_last": 1.3900000000000006, "P0.d_F_last": 1.7200000000000006, "P3.d_A_inc": 0.9117752899834954, "P3.d_A_last": 1.6799999999999997, "P3.d_F_last": 0.33999999999999986}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `ef8aefd15798` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `ef8aefd15798` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.2791
- deltas: `{"P0": {"d_A_inc": 0.2613293650793622, "d_A_last": -0.12000000000000455, "d_F_last": -0.41000000000000014}, "P3": {"d_A_inc": 0.293500478451719, "d_A_last": 1.3099999999999987, "d_F_last": 0.33999999999999986}}`
- coverage: `{"P0": "4/10", "P3": "12/20"}`
- vector: `{"P0.d_A_inc": 0.2613293650793622, "P0.d_A_last": -0.12000000000000455, "P0.d_F_last": -0.41000000000000014, "P3.d_A_inc": 0.293500478451719, "P3.d_A_last": 1.3099999999999987, "P3.d_F_last": 0.33999999999999986}`

## Failure reason
30ep confirmation gate failed: {"P0": {"d_A_inc": 0.2613293650793622, "d_A_last": -0.12000000000000455, "d_F_last": -0.41000000000000014}, "P3": {"d_A_inc": 0.293500478451719, "d_A_last": 1.3099999999999987, "d_F_last": 0.33999999999999986}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `ef8aefd15798` | keep | 1.0803 | STAGE_PASSED | native Executor candidate implemented by structured agent |


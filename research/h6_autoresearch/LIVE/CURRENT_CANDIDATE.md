# Candidate C101

- status: `stage30_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `query-estimator convention completion of the two-view pooled readout (eval-side,`  gate_policy: `v3_strict`
- parent: `C074` (C101)  parent_sha: `3e2b536147e6`
- branch: `ar/C101-10ep`  candidate_code_sha: `08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b`
- hypothesis: H6-AR stores every class prototype and covariance from a two-view pooled sample (f(x) and f(flip(x)) pooled then normalised), but the C074 base (TTFC) scores a query as the mean of the canonical quadratic form over the two separately L2-normalised views. For symmetric PSD P_c, 0.5[q_c(u+)+q_c(u-)] = q_c((u++u-)/2) + 0.25 (u+-u-)^T P_c (u+-u-), so TTFC keeps a class-dependent flip-chord penalty proportional to the class's own view displacement (and normalises views before averaging, which does not commute with the prototype's average-then-normalise convention). Hypothesis (PVQ): scoring the L2-normalised pooled raw query feature z_pool = 0.5(f(x)+f(flip x)) once with the unchanged stored prototypes/precisions removes that class-dependent chord penalty, matches the prototype's estimator convention exactly, and pools within-view query noise before the quadratic form (the mean is the sufficient statistic of two equal-covariance observations), sharpening the true-class margin and lifting the thin cross-task arbitration cells (P3 t8/t13/t14/t19, P0 t5/t9) at zero training cost and zero state change.
- created_utc: 2026-12-28T18:03:07Z  updated_utc: 2026-12-28T20:57:53Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `08d06ee8c598` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `08d06ee8c598` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.3022
- deltas: `{"P0": {"d_A_inc": 0.8277619047619034, "d_A_last": 2.0599999999999987, "d_F_last": 1.5999999999999979}, "P3": {"d_A_inc": 0.9652853061541116, "d_A_last": 1.7699999999999996, "d_F_last": 0.5899999999999999}}`
- coverage: `{"P0": "8/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.8277619047619034, "P0.d_A_last": 2.0599999999999987, "P0.d_F_last": 1.5999999999999979, "P3.d_A_inc": 0.9652853061541116, "P3.d_A_last": 1.7699999999999996, "P3.d_F_last": 0.5899999999999999}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `08d06ee8c598` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `08d06ee8c598` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.8742
- deltas: `{"P0": {"d_A_inc": 1.2150476190476098, "d_A_last": 1.0499999999999972, "d_F_last": -0.9200000000000017}, "P3": {"d_A_inc": 1.3204383476001098, "d_A_last": 2.59, "d_F_last": -0.010000000000001563}}`
- coverage: `{"P0": "6/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 1.2150476190476027, "P0.d_A_last": 1.0499999999999972, "P0.d_F_last": -0.9200000000000017, "P3.d_A_inc": 1.3204383476001098, "P3.d_A_last": 2.59, "P3.d_F_last": -0.010000000000001563}`

## Failure reason
30ep confirmation gate failed: {"P0": {"d_A_inc": 1.2150476190476098, "d_A_last": 1.0499999999999972, "d_F_last": -0.9200000000000017}, "P3": {"d_A_inc": 1.3204383476001098, "d_A_last": 2.59, "d_F_last": -0.010000000000001563}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `08d06ee8c598` | keep | 1.3022 | STAGE_PASSED | native Executor candidate implemented by structured agent |


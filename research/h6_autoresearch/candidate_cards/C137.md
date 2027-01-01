# Candidate C137

- status: `stage200_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `state-side readout-geometry calibration: cohort-referenced newborn correlation t`  gate_policy: `v4_dual_channel`
- parent: `C120` (C137)  parent_sha: `98630fa47059`
- branch: `harness/C137-b2fe1798`  candidate_code_sha: `f738b7b8a973fb97667955c3337cc58919d65eb0`
- hypothesis: The 200ep failure of the C122/C131/C135/C136 lineage is a hop-growing newborn acquisition deficit (per-task diagonal delta positive before the LEBT onset and -10..-25 pp on P3 late hops at 200ep, terminal row mean conserved, old-task retention strongly positive) in which 42-50% of newborn queries are captured by old prototypes. The deployed readout is bicyc.Appr.eval (patch_eval_official): L2-normalised queries and prototypes scored by P_c = inv(norm_cov(shrink_cov(Sigma_c, 3))). C126's synthetic calibration of this exact readout gives newborn accuracy 0.515 / 0.343 / 0.167 for newborn covariance condition number 1 / 50 / 400, and the C074 200ep telemetry shows the stored covariance condition number is highest on the newborn cohort (~395 median at birth) and falls to ~80 as classes age through the boundary transport map. The newborn cohort therefore carries a self-precision handicap relative to the aged cohort it competes with, and the gap grows with hop count. C137 removes that excess at birth: each newborn class's correlation matrix is shrunk toward the identity (convex combination, unit diagonal and marginal variances preserved) until its *deployed* condition number matches the median of the already stored old cohort, scaled by the mastery dose g(D) = min(1, (D/20)^2) so the gauge is mild at 10ep and full at 30ep/200ep. It never sharpens and is an exact no-op when the cohorts match.
- created_utc: 2026-12-31T19:29:39Z  updated_utc: 2027-01-01T18:05:48Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `b2fe1798b6be` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `b2fe1798b6be` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.5513
- deltas: `{"P0": {"d_A_inc": 0.8889246031746083, "d_A_last": 2.5799999999999983, "d_F_last": 1.3999999999999986}, "P3": {"d_A_inc": 1.35898988438462, "d_A_last": 2.41, "d_F_last": 0.6699999999999999}}`
- coverage: `{"P0": "9/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.8889246031746083, "P0.d_A_last": 2.5799999999999983, "P0.d_F_last": 1.3999999999999986, "P3.d_A_inc": 1.35898988438462, "P3.d_A_last": 2.41, "P3.d_F_last": 0.6699999999999999}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `b2fe1798b6be` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `b2fe1798b6be` |

- gate_verdict: **STAGE_PASSED**  pass: True  score: 0.8906
- deltas: `{"P0": {"d_A_inc": 1.079555555555558, "d_A_last": 1.5300000000000011, "d_F_last": 0.5499999999999989}, "P3": {"d_A_inc": 0.8240114253221833, "d_A_last": 1.3999999999999986, "d_F_last": -0.040000000000000924}}`
- coverage: `{"P0": "9/10", "P3": "12/20"}`
- vector: `{"P0.d_A_inc": 1.079555555555551, "P0.d_A_last": 1.5300000000000011, "P0.d_F_last": 0.5499999999999989, "P3.d_A_inc": 0.8240114253221833, "P3.d_A_last": 1.3999999999999986, "P3.d_F_last": -0.040000000000000924}`

## 200ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 4 | `f738b7b8a973` |
| P0_s1 | P0 | 1 | ARCHIVED | 4 | `f738b7b8a973` |
| P3_s0 | P3 | 0 | ARCHIVED | 4 | `f738b7b8a973` |
| P3_s1 | P3 | 1 | ARCHIVED | 4 | `f738b7b8a973` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 2.1470
- deltas: `{"P0": {"d_A_inc": 1.3781646825396834, "d_A_last": 1.9550000000000018, "d_F_last": 1.9449999999999976}, "P3": {"d_A_inc": 0.7439034842221801, "d_A_last": 0.8049999999999997, "d_F_last": 6.055}}`
- coverage: `{"P0": "6/10", "P3": "12/20"}`
- vector: `{"P0.d_A_inc": 1.3781646825396834, "P0.d_A_last": 1.9550000000000018, "P0.d_F_last": 1.9449999999999976, "P3.d_A_inc": 0.7439034842221801, "P3.d_A_last": 0.8049999999999997, "P3.d_F_last": 6.055}`

## Failure reason
200ep final acceptance failed: {"P0": {"d_A_inc": 1.3781646825396834, "d_A_last": 1.9550000000000018, "d_F_last": 1.9449999999999976}, "P3": {"d_A_inc": 0.7439034842221801, "d_A_last": 0.8049999999999997, "d_F_last": 6.055}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `b2fe1798b6be` | keep | 1.5513 | STAGE_PASSED | native Executor candidate implemented by structured agent |


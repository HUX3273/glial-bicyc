# Candidate C142

- status: `stage30_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `state-geometry correction (tangent-radial covariance isotropy at write time)`  gate_policy: `v4_dual_channel`
- parent: `C120` (C142)  parent_sha: `98630fa47059`
- branch: `ar/C142-10ep`  candidate_code_sha: `2c923832515f55a9634f34105efac9fe77a068c9`
- hypothesis: The deployed readout L2-normalises queries and prototypes, so the radial direction (along each class mean) of a stored class covariance is a readout-null mode; yet the stored covariances are raw-feature covariances whose variance along the class mean is 2.14x (P3 seed0 200ep) / 6.61x (P0 seed0) the mean tangential variance for the aged cohort versus 1.31x / 5.16x for the newborn cohort, with a nonzero radial-tangential cross term. That radial mode enters the readout precision as the query-independent class constant s_c = m_c^T P_c m_c (aged 0.84-0.86 vs newborn ~1.00 on P3), biasing the old/newborn competition. Writing every stored covariance in the readout's tangent-at-mean frame, Sigma~ = Q Sigma Q + tau m m^T with tau = tr(Q Sigma Q)/(S-1), preserves the tangential block, equalises the radial variance and removes the bias at its source.
- created_utc: None  updated_utc: 2027-01-02T04:49:16Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `2c923832515f` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `2c923832515f` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 0.8730
- deltas: `{"P0": {"d_A_inc": 0.7358690476190475, "d_A_last": 2.1199999999999974, "d_F_last": -0.25}, "P3": {"d_A_inc": 1.1419206697155566, "d_A_last": 2.3599999999999994, "d_F_last": -0.870000000000001}}`
- coverage: `{"P0": "9/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.7358690476190475, "P0.d_A_last": 2.1199999999999974, "P0.d_F_last": -0.25, "P3.d_A_inc": 1.1419206697155566, "P3.d_A_last": 2.3599999999999994, "P3.d_F_last": -0.870000000000001}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `2c923832515f` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `2c923832515f` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.1200
- deltas: `{"P0": {"d_A_inc": 1.1976031746031737, "d_A_last": 1.3399999999999963, "d_F_last": -2.2500000000000018}, "P3": {"d_A_inc": 1.482526407330198, "d_A_last": 1.9600000000000009, "d_F_last": -3.0100000000000016}}`
- coverage: `{"P0": "8/10", "P3": "11/20"}`
- vector: `{"P0.d_A_inc": 1.1976031746031666, "P0.d_A_last": 1.3399999999999963, "P0.d_F_last": -2.2500000000000018, "P3.d_A_inc": 1.482526407330198, "P3.d_A_last": 1.9600000000000009, "P3.d_F_last": -3.0100000000000016}`

## Failure reason
30ep confirmation gate failed: {"P0": {"d_A_inc": 1.1976031746031737, "d_A_last": 1.3399999999999963, "d_F_last": -2.2500000000000018}, "P3": {"d_A_inc": 1.482526407330198, "d_A_last": 1.9600000000000009, "d_F_last": -3.0100000000000016}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `2c923832515f` | keep | 0.8730 | STAGE_PASSED | native Executor candidate implemented by structured agent |


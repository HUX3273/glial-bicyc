# Candidate C141

- status: `stage30_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `readout metric normalization (prototype-referenced precision normalization)`  gate_policy: `v4_dual_channel`
- parent: `C120` (C141)  parent_sha: `98630fa47059`
- branch: `ar/C141-10ep`  candidate_code_sha: `3c5a7afd9ed20b0c15fe736836d768a3f670f000`
- hypothesis: The deployed L2-normalised Mahalanobis readout d_c(u) = (u - m_c)^T P_c (u - m_c) contains the query-independent class constant s_c = m_c^T P_c m_c. Because the stored precisions are anisotropic, s_c is 0.84-0.86 for the aged cohort (radially inflated transported covariance, radial/tangential variance ratio 2.14 vs 1.31 newborn on P3 seed0 200ep; 6.61 vs 5.16 on P0 seed0) and ~1.00 for the newborn cohort, so s_c acts as a hidden class prior of size 0.14 (P3) / 0.05 (P0) equal to the newborn decision margin, and the wrong newborn predictions are exactly the classes with the smaller s_c (s_pred - s_true = -0.14). Normalising each stored precision by its prototype's Mahalanobis norm (P_c -> P_c / s_c) removes the constant from the ranking and restores the newborn/old competition at long horizons without touching training, prototypes, transport or view convention.
- created_utc: 2027-01-02T00:38:36Z  updated_utc: 2027-01-02T03:47:51Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `3c5a7afd9ed2` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `3c5a7afd9ed2` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: -0.7491
- deltas: `{"P0": {"d_A_inc": 0.22012301587301764, "d_A_last": 1.8699999999999974, "d_F_last": -4.77}, "P3": {"d_A_inc": 1.0353477712088406, "d_A_last": 3.0, "d_F_last": -5.85}}`
- coverage: `{"P0": "7/10", "P3": "17/20"}`
- vector: `{"P0.d_A_inc": 0.22012301587301764, "P0.d_A_last": 1.8699999999999974, "P0.d_F_last": -4.77, "P3.d_A_inc": 1.0353477712088406, "P3.d_A_last": 3.0, "P3.d_F_last": -5.85}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `3c5a7afd9ed2` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `3c5a7afd9ed2` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: -4.1405
- deltas: `{"P0": {"d_A_inc": -3.6798730158730137, "d_A_last": -0.3100000000000023, "d_F_last": -10.810000000000002}, "P3": {"d_A_inc": -1.1831815038246987, "d_A_last": 1.0199999999999996, "d_F_last": -9.879999999999999}}`
- coverage: `{"P0": "7/10", "P3": "11/20"}`
- vector: `{"P0.d_A_inc": -3.679873015873021, "P0.d_A_last": -0.3100000000000023, "P0.d_F_last": -10.810000000000002, "P3.d_A_inc": -1.1831815038246987, "P3.d_A_last": 1.0199999999999996, "P3.d_F_last": -9.879999999999999}`

## Failure reason
30ep confirmation gate failed: {"P0": {"d_A_inc": -3.6798730158730137, "d_A_last": -0.3100000000000023, "d_F_last": -10.810000000000002}, "P3": {"d_A_inc": -1.1831815038246987, "d_A_last": 1.0199999999999996, "d_F_last": -9.879999999999999}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `3c5a7afd9ed2` | keep | -0.7491 | STAGE_PASSED | native Executor candidate implemented by structured agent |


# Candidate C143

- status: `stage30_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `state-side readout-geometry calibration: cohort-referenced radial birth covarian`  gate_policy: `v4_dual_channel`
- parent: `C120` (C143)  parent_sha: `98630fa47059`
- branch: `ar/C143-10ep`  candidate_code_sha: `6f2ef976fb8d03ad8fde46add72578a735fa0b62`
- hypothesis: The late-hop newborn acquisition deficit of the H6-AR lineage at 200ep is driven by a cohort asymmetry of the query-independent readout class constant s_c = m_c^T P_c m_c: repeated boundary transports inflate the aged stored covariance along its mean direction (aged radial/tangential ratio median 2.06 vs newborn 1.23-1.64), lowering the aged constant to ~0.86 while the newborn cohort sits at ~1.00; with a median newborn decision margin of 0.006 this 0.14 offset is a first-order handicap. Writing every newborn covariance at birth with the aged cohort's own measured median radial/tangential ratio equalises s_c from the newborn side only, preserving the aged geometry that carries the retention surplus (C141/C142 showed removing the aged constant costs 2-11 pp of d_F_last at 30ep).
- created_utc: 2027-01-02T04:50:32Z  updated_utc: 2027-01-02T08:19:22Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `6f2ef976fb8d` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `6f2ef976fb8d` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 0.7169
- deltas: `{"P0": {"d_A_inc": 1.5133571428571422, "d_A_last": 2.9299999999999997, "d_F_last": -2.0600000000000005}, "P3": {"d_A_inc": 1.7078110388923093, "d_A_last": 2.49, "d_F_last": -2.280000000000001}}`
- coverage: `{"P0": "8/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 1.5133571428571422, "P0.d_A_last": 2.9299999999999997, "P0.d_F_last": -2.0600000000000005, "P3.d_A_inc": 1.7078110388923093, "P3.d_A_last": 2.49, "P3.d_F_last": -2.280000000000001}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `6f2ef976fb8d` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `6f2ef976fb8d` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: -0.6793
- deltas: `{"P0": {"d_A_inc": 1.8808849206349265, "d_A_last": 2.0899999999999963, "d_F_last": -4.670000000000002}, "P3": {"d_A_inc": 2.1131901389803858, "d_A_last": 2.219999999999999, "d_F_last": -7.710000000000001}}`
- coverage: `{"P0": "8/10", "P3": "11/20"}`
- vector: `{"P0.d_A_inc": 1.8808849206349194, "P0.d_A_last": 2.0899999999999963, "P0.d_F_last": -4.670000000000002, "P3.d_A_inc": 2.1131901389803858, "P3.d_A_last": 2.219999999999999, "P3.d_F_last": -7.710000000000001}`

## Failure reason
30ep confirmation gate failed: {"P0": {"d_A_inc": 1.8808849206349265, "d_A_last": 2.0899999999999963, "d_F_last": -4.670000000000002}, "P3": {"d_A_inc": 2.1131901389803858, "d_A_last": 2.219999999999999, "d_F_last": -7.710000000000001}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `6f2ef976fb8d` | keep | 0.7169 | STAGE_PASSED | native Executor candidate implemented by structured agent |


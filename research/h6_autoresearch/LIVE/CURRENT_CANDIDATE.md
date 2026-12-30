# Candidate C130

- status: `stage200_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `state-side boundary transport geometry: scale-consistent cohort covariance gauge`  gate_policy: `v4_dual_channel`
- parent: `C120` (C130)  parent_sha: `98630fa47059`
- branch: `ar/C130-10ep`  candidate_code_sha: `92599602ee7f75d86e7c43773a0a02b53c1b5410`
- hypothesis: The hop-growing newborn acquisition deficit at 200ep on the LEBT lineage is driven by a cohort precision-scale drift in the boundary transport write. The deployed readout (bicyc.Appr.eval via patch_eval_official: official L2-normalised Mahalanobis with C074 TTFC two-view averaging, P_c = inv(Sigma_c + 3 mean_diag(Sigma_c) I)) applies a raw-covariance precision to unit vectors, so each class carries an effective inverse temperature 1/(4 mean_diag(Sigma_c)) and a class with a larger stored covariance trace gets a broader basin in the argmin competition. At every boundary the old-class covariances are pushed through the routed map A_g (QMC-GC) and re-estimated from the pushed cloud; that pushforward is not tied to the model's actual feature-scale change r = E||z_new||^2/E||z_old||^2, so over hops the old cohort's covariance trace (and precision scale) drifts away from the newborn cohort's, which is measured directly in the current scale. When the old cohort is dilated relative to r, its precision is too small and old prototypes capture newborn queries (C074 200ep: newborn queries classified as old rise 13.4% -> 42-50%). Rescaling the transported old cohort by one scalar per boundary so its trace follows r (dead zone 5%) removes the drift at its source and is an exact no-op when the transport is already scale-consistent.
- created_utc: None  updated_utc: 2026-12-30T23:05:39Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `92599602ee7f` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `92599602ee7f` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.5503
- deltas: `{"P0": {"d_A_inc": 0.8871468253968366, "d_A_last": 2.6400000000000006, "d_F_last": 1.4699999999999989}, "P3": {"d_A_inc": 1.3448681499529016, "d_A_last": 2.2300000000000004, "d_F_last": 0.7299999999999986}}`
- coverage: `{"P0": "10/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.8871468253968366, "P0.d_A_last": 2.6400000000000006, "P0.d_F_last": 1.4699999999999989, "P3.d_A_inc": 1.3448681499529016, "P3.d_A_last": 2.2300000000000004, "P3.d_F_last": 0.7299999999999986}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `92599602ee7f` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `92599602ee7f` |

- gate_verdict: **STAGE_PASSED**  pass: True  score: 0.8613
- deltas: `{"P0": {"d_A_inc": 1.0849523809523802, "d_A_last": 1.5799999999999983, "d_F_last": 0.40999999999999837}, "P3": {"d_A_inc": 0.862786195228928, "d_A_last": 1.4600000000000009, "d_F_last": -0.23000000000000043}}`
- coverage: `{"P0": "8/10", "P3": "12/20"}`
- vector: `{"P0.d_A_inc": 1.0849523809523731, "P0.d_A_last": 1.5799999999999983, "P0.d_F_last": 0.40999999999999837, "P3.d_A_inc": 0.862786195228928, "P3.d_A_last": 1.4600000000000009, "P3.d_F_last": -0.23000000000000043}`

## 200ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `92599602ee7f` |
| P0_s1 | P0 | 1 | ARCHIVED | 1 | `92599602ee7f` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `92599602ee7f` |
| P3_s1 | P3 | 1 | ARCHIVED | 1 | `92599602ee7f` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.7113
- deltas: `{"P0": {"d_A_inc": 0.9020892857142826, "d_A_last": -0.22499999999999787, "d_F_last": 0.6399999999999997}, "P3": {"d_A_inc": -0.48454586493227936, "d_A_last": -0.26500000000000057, "d_F_last": 3.700000000000001}}`
- coverage: `{"P0": "5/10", "P3": "12/20"}`
- vector: `{"P0.d_A_inc": 0.9020892857142826, "P0.d_A_last": -0.22499999999999787, "P0.d_F_last": 0.6399999999999997, "P3.d_A_inc": -0.48454586493227936, "P3.d_A_last": -0.26500000000000057, "P3.d_F_last": 3.700000000000001}`

## Failure reason
200ep final acceptance failed: {"P0": {"d_A_inc": 0.9020892857142826, "d_A_last": -0.22499999999999787, "d_F_last": 0.6399999999999997}, "P3": {"d_A_inc": -0.48454586493227936, "d_A_last": -0.26500000000000057, "d_F_last": 3.700000000000001}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `92599602ee7f` | keep | 1.5503 | STAGE_PASSED | native Executor candidate implemented by structured agent |


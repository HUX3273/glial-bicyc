# Candidate C121

- status: `stage200_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `boundary transport closure: support-trust-region variable projection (direction `  gate_policy: `v4_dual_channel`
- parent: `C120` (C121)  parent_sha: `98630fa47059`
- branch: `harness/C121-d6e0243b`  candidate_code_sha: `d6e0243b3989899d993bd13eeac412f2c5faa7be`
- hypothesis: C120's exact ridge least-squares closure of the boundary adapter's last Linear layer failed at 30ep (P0 d_F_last -4.39, coverage 3/10; P3 d_F_last -1.68, coverage 15/20) although it was applied at every boundary and cut the boundary-pair MSE by 96-99%: the closure solved the UN-ROUTED pair objective and was unconstrained on the deployment support (the stored old-class Gaussians) that the map is actually applied to, inflating the last-layer weight norm 3-4x and displacing old-class transport. Restricting the linear closure to the actual ROUTED refit objective (routed targets U* = x + (y - x) P_A^{-1} plus the quadratic routed support-anchor term) and to the proximal spectral family W(nu) = (HH + lam0 I + nu I)^{-1}(HY* + nu W0) whose displacement on deterministic quadrature probes of the stored old-class Gaussians is at most tau = 0.25 times the parent map's own transport displacement amplitude on the same probes recovers the refit optimisation gain (C116: +1 refit epoch lifted all six 10ep deltas) while bounding the off-support distortion that caused the C120 30ep retention collapse.
- created_utc: 2026-12-29T18:40:42Z  updated_utc: 2026-12-30T01:01:35Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `d6e0243b3989` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `d6e0243b3989` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.5578
- deltas: `{"P0": {"d_A_inc": 0.7536349206349193, "d_A_last": 2.1899999999999977, "d_F_last": 1.8899999999999988}, "P3": {"d_A_inc": 1.313025223572435, "d_A_last": 2.01, "d_F_last": 1.1899999999999995}}`
- coverage: `{"P0": "9/10", "P3": "17/20"}`
- vector: `{"P0.d_A_inc": 0.7536349206349193, "P0.d_A_last": 2.1899999999999977, "P0.d_F_last": 1.8899999999999988, "P3.d_A_inc": 1.313025223572435, "P3.d_A_last": 2.01, "P3.d_F_last": 1.1899999999999995}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `d6e0243b3989` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `d6e0243b3989` |

- gate_verdict: **STAGE_PASSED**  pass: True  score: 1.1012
- deltas: `{"P0": {"d_A_inc": 1.1099722222222255, "d_A_last": 1.3200000000000003, "d_F_last": -0.120000000000001}, "P3": {"d_A_inc": 1.4769965835677965, "d_A_last": 2.3099999999999987, "d_F_last": 0.5099999999999998}}`
- coverage: `{"P0": "7/10", "P3": "18/20"}`
- vector: `{"P0.d_A_inc": 1.1099722222222184, "P0.d_A_last": 1.3200000000000003, "P0.d_F_last": -0.120000000000001, "P3.d_A_inc": 1.4769965835677965, "P3.d_A_last": 2.3099999999999987, "P3.d_F_last": 0.5099999999999998}`

## 200ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `d6e0243b3989` |
| P0_s1 | P0 | 1 | ARCHIVED | 1 | `d6e0243b3989` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `d6e0243b3989` |
| P3_s1 | P3 | 1 | ARCHIVED | 1 | `d6e0243b3989` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.3883
- deltas: `{"P0": {"d_A_inc": 0.9157896825396818, "d_A_last": -0.7399999999999984, "d_F_last": 0.33500000000000263}, "P3": {"d_A_inc": -0.10081895555424936, "d_A_last": -1.0650000000000013, "d_F_last": 2.9849999999999994}}`
- coverage: `{"P0": "5/10", "P3": "9/20"}`
- vector: `{"P0.d_A_inc": 0.9157896825396818, "P0.d_A_last": -0.7399999999999984, "P0.d_F_last": 0.33500000000000263, "P3.d_A_inc": -0.10081895555424936, "P3.d_A_last": -1.0650000000000013, "P3.d_F_last": 2.9849999999999994}`

## Failure reason
200ep final acceptance failed: {"P0": {"d_A_inc": 0.9157896825396818, "d_A_last": -0.7399999999999984, "d_F_last": 0.33500000000000263}, "P3": {"d_A_inc": -0.10081895555424936, "d_A_last": -1.0650000000000013, "d_F_last": 2.9849999999999994}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `d6e0243b3989` | keep | 1.5578 | STAGE_PASSED | native Executor candidate implemented by structured agent |


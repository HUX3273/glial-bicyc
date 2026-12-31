# Candidate C135

- status: `stage200_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `state-side boundary moment transport: linearized (affine-regression) covariance `  gate_policy: `v4_dual_channel`
- parent: `C120` (C135)  parent_sha: `98630fa47059`
- branch: `ar/C135-10ep`  candidate_code_sha: `edc747cb52b0b336ddd2fe0195e6792f65e40969`
- hypothesis: The residual 200ep late-hop newborn deficit of the C122/C131 lineage is a hop-cumulative state-side pathology of the stored old-class Gaussian field created by the boundary moment write. At every boundary the deployed transport map A_g pushes each old-class Gaussian through a nonlinear 64->2048->64 GELU adapter fitted on current-task pairs and the parent re-estimates the covariance from the mapped QMC cloud (Sigma' = Cov(A_g(X))). For a nonlinear map Cov(Y) = Cov(Y,X) Sigma^{-1} Cov(X,Y) + Cov(Y - T(X)): the second term is a PSD curvature residual independent of the class's own shape, and adding it at every hop is an isotropising blur. C074 200ep P3 telemetry shows stored covariance condition-number median 395 -> 80, old-class SNR 0.698 -> 0.192 and newborn->old capture 13.4% (stage 1) -> 36.6% (10) -> 50.2% (17). In the L2-normalised Mahalanobis readout a flattened old correlation shape gives tr(P_c)/S -> 1, i.e. smaller quadratic distances on generic queries than the fresh sharp newborn Gaussian (cond 300-700 from memorised train features), so the newborn loses its own queries. The affine-regression (linear) part of the push-forward removes the curvature residual while keeping the stored shape under the local map. C133 (LCT) proposed precisely this but gated it by a mastery dead zone (g=0 for D <= 10), so on a 10-epoch task the mechanism was an empty op and the guard rejected it (GUARD_FAILED mechanism_evidence); its hypothesis was never tested. C135 keeps the C133 estimator unchanged and removes the dead zone: g(D) = min(1, (D/20)^2), strictly positive for any D > 0, so the 10ep screen actually exercises the mechanism while staying mild there.
- created_utc: 2026-12-31T10:47:01Z  updated_utc: 2026-12-31T17:15:50Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `edc747cb52b0` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `edc747cb52b0` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.5852
- deltas: `{"P0": {"d_A_inc": 0.9064484126984134, "d_A_last": 2.66, "d_F_last": 1.4399999999999995}, "P3": {"d_A_inc": 1.3249345844643798, "d_A_last": 2.42, "d_F_last": 0.7599999999999998}}`
- coverage: `{"P0": "10/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.9064484126984134, "P0.d_A_last": 2.66, "P0.d_F_last": 1.4399999999999995, "P3.d_A_inc": 1.3249345844643798, "P3.d_A_last": 2.42, "P3.d_F_last": 0.7599999999999998}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `edc747cb52b0` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `edc747cb52b0` |

- gate_verdict: **STAGE_PASSED**  pass: True  score: 0.8776
- deltas: `{"P0": {"d_A_inc": 1.0783015873015813, "d_A_last": 1.6199999999999974, "d_F_last": 0.47999999999999865}, "P3": {"d_A_inc": 0.8572852894439578, "d_A_last": 1.4499999999999993, "d_F_last": -0.22000000000000064}}`
- coverage: `{"P0": "8/10", "P3": "13/20"}`
- vector: `{"P0.d_A_inc": 1.0783015873015742, "P0.d_A_last": 1.6199999999999974, "P0.d_F_last": 0.47999999999999865, "P3.d_A_inc": 0.8572852894439578, "P3.d_A_last": 1.4499999999999993, "P3.d_F_last": -0.22000000000000064}`

## 200ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `edc747cb52b0` |
| P0_s1 | P0 | 1 | ARCHIVED | 1 | `edc747cb52b0` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `edc747cb52b0` |
| P3_s1 | P3 | 1 | ARCHIVED | 1 | `edc747cb52b0` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.7174
- deltas: `{"P0": {"d_A_inc": 0.9514206349206304, "d_A_last": 0.045000000000001705, "d_F_last": 0.9849999999999994}, "P3": {"d_A_inc": -0.27196928391955666, "d_A_last": -0.7550000000000026, "d_F_last": 3.3499999999999996}}`
- coverage: `{"P0": "6/10", "P3": "10/20"}`
- vector: `{"P0.d_A_inc": 0.9514206349206304, "P0.d_A_last": 0.045000000000001705, "P0.d_F_last": 0.9849999999999994, "P3.d_A_inc": -0.27196928391955666, "P3.d_A_last": -0.7550000000000026, "P3.d_F_last": 3.3499999999999996}`

## Failure reason
200ep final acceptance failed: {"P0": {"d_A_inc": 0.9514206349206304, "d_A_last": 0.045000000000001705, "d_F_last": 0.9849999999999994}, "P3": {"d_A_inc": -0.27196928391955666, "d_A_last": -0.7550000000000026, "d_F_last": 3.3499999999999996}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `edc747cb52b0` | keep | 1.5852 | STAGE_PASSED | native Executor candidate implemented by structured agent |


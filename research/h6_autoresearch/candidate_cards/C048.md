# Candidate C048

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `Autonomous pivot: SFPC - spherical Frechet prototype closure for transported old`  gate_policy: `v3_strict`
- parent: `C015` (C048)  parent_sha: `7dfec3241f23`
- branch: `ar/C048-10ep`  candidate_code_sha: `8e809b25315a11488a2a79fc79344867e0b01e15`
- hypothesis: Old-class retention failure in H6 is driven by a codomain/metric mismatch in prototype estimation: the canonical readout compares L2-normalized feature directions u_i = Y_i/||Y_i|| against a unit prototype m_c with squared chordal distance, so the optimal single prototype direction is the spherical Frechet mean m* = normalize(mean_i u_i), not normalize(mean_i Y_i). The stored Euclidean pushforward mean of the QMC cloud weight high-norm quadrature points, and H6 systematically inflates radial dispersion through loss_ac's variance floor, the nonlinear boundary MLP and multi-hop covariance trace growth (C015 30ep: P0 2.2x, P3 6.1x). The resulting prototype-direction bias accumulates over hops for early and mid old classes and degrades argmin margins, producing the retention-limited thin-tail failures on P3; replacing the Euclidean mean by the spherical Frechet mean direction of the mapped cloud (norm preserved, cloud and covariances untouched) removes the radial-norm weighting and makes the stored prototype the exact optimum of the readout's chordal geometry.
- created_utc: None  updated_utc: 2026-12-25T22:36:37Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `8e809b25315a` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `8e809b25315a` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: -2.2520
- deltas: `{"P0": {"d_A_inc": -0.1502817460317445, "d_A_last": 0.5499999999999972, "d_F_last": -2.1899999999999995}, "P3": {"d_A_inc": -0.6715651694366827, "d_A_last": -0.9500000000000002, "d_F_last": -10.1}}`
- coverage: `{"P0": "6/10", "P3": "6/20"}`
- vector: `{"P0.d_A_inc": -0.1502817460317445, "P0.d_A_last": 0.5499999999999972, "P0.d_F_last": -2.1899999999999995, "P3.d_A_inc": -0.6715651694366827, "P3.d_A_last": -0.9500000000000002, "P3.d_F_last": -10.1}`

## Failure reason
10ep screening gate failed: P0.d_A_inc not > 0 (-0.1503); P0.d_F_last not > 0 (-2.1900); P3.d_A_inc not > 0 (-0.6716); P3.d_A_last not > 0 (-0.9500); P3.d_F_last not > 0 (-10.1000)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `8e809b25315a` | keep_or_complete | -2.2520 | ALGORITHM_GATE_FAILED | native Executor candidate |


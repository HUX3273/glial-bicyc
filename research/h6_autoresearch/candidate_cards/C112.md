# Candidate C112

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `composition-aware Gaussian transport and moment-closure accumulation (boundary s`  gate_policy: `v3_strict`
- parent: `C074` (C112)  parent_sha: `3e2b536147e6`
- branch: `ar/C112-10ep`  candidate_code_sha: `6269463618e5d3f01990f39cbf901099f41d8c39`
- hypothesis: H6-AR transports each stored old-class Gaussian through the nonlinear routed boundary adapter A_g by writing the deterministic QMC cloud moments (mean(A_g(X)), cov(A_g(X))). For a nonlinear map this moment-matched closure equals the first-order tangent flow plus per-hop curvature terms: a non-negative covariance dispersion Cov(r(X)) and a Jensen mean drift E[r(X)] that are re-created at every hop and compound across the 15-19 LEBT boundaries of P3 (vs 5 of P0), distorting the stored precision and prototype directions consumed by the canonical readout and LEBT/APG state. Replacing the closure rule by the tangent-linear (extended-Kalman) Gaussian closure (A_g(mu_c), sym(J_c Sigma_c J_c^T)) with J_c = dA_g/dz at the class centre removes the per-hop curvature dispersion and Jensen drift and composes exactly for the first-order flow, reducing protocol-length-dependent state drift and improving old-class terminal retention and coverage.
- created_utc: None  updated_utc: 2026-12-29T07:53:11Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `6269463618e5` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `6269463618e5` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.5808
- deltas: `{"P0": {"d_A_inc": 0.5114523809523916, "d_A_last": 1.3299999999999983, "d_F_last": 0.04999999999999716}, "P3": {"d_A_inc": -0.06679853024512639, "d_A_last": 0.5300000000000002, "d_F_last": 1.129999999999999}}`
- coverage: `{"P0": "7/10", "P3": "13/20"}`
- vector: `{"P0.d_A_inc": 0.5114523809523916, "P0.d_A_last": 1.3299999999999983, "P0.d_F_last": 0.04999999999999716, "P3.d_A_inc": -0.06679853024512639, "P3.d_A_last": 0.5300000000000002, "P3.d_F_last": 1.129999999999999}`

## Failure reason
10ep screening gate failed: P3.d_A_inc not > 0 (-0.0668); coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 13/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `6269463618e5` | keep_or_complete | 0.5808 | ALGORITHM_GATE_FAILED | native Executor candidate |


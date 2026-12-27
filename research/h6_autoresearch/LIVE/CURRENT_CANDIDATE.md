# Candidate C071

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous (open direction): canonical readout discriminant completion (log-volu`  gate_policy: `v3_strict`
- parent: `C015` (C071)  parent_sha: `7dfec3241f23`
- branch: `ar/C071-10ep`  candidate_code_sha: `6588746eee7560dad3c11cd1565f4b69831d4674`
- hypothesis: The canonical H6-AR readout (bicyc.Appr.eval) scores class c by the quadratic form d_c(u) = (u - m_c)^T P_c (u - m_c) with u = normalize(feature), m_c = normalize(mu_c) and P_c = C_c^{-1} where C_c = norm_cov(sym(shrink_cov(Sigma_c, 3))) is the stored unit-diagonal correlation metric. This is the negative log-density of the class-conditional Gaussian u | y=c ~ N(m_c, C_c) with the normalisation constant log det C_c dropped: the exact Bayes rule for heteroscedastic classes is argmin_c [d_c(u) + log det C_c]. H6-AR's stored covariances are heteroscedastic and cohort dependent (newborn classes carry a raw feature covariance, old classes the covariance of a composition of nonlinear QMC-GC boundary transports), so the omitted log det C_c is an uncontrolled class-specific prior term. Completing the discriminant with b_c = log det C_c = -log det P_c (mean-centred over classes, computed once per stage from covs_inverted) restores the exact Gaussian Bayes rule on the very same stored statistics; it is scale-free, parameter-free, task- and protocol-agnostic and changes only the readout score (no training loss, prototype, transport, covariance, metric P_c or hyper-parameter is modified).
- created_utc: 2026-12-27T00:48:13Z  updated_utc: 2026-12-27T02:46:36Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `6588746eee75` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `6588746eee75` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: -5.5391
- deltas: `{"P0": {"d_A_inc": -24.517888888888884, "d_A_last": -11.96, "d_F_last": 10.030000000000001}, "P3": {"d_A_inc": -11.54680653273455, "d_A_last": -3.21, "d_F_last": 7.97}}`
- coverage: `{"P0": "0/10", "P3": "3/20"}`
- vector: `{"P0.d_A_inc": -24.517888888888884, "P0.d_A_last": -11.96, "P0.d_F_last": 10.030000000000001, "P3.d_A_inc": -11.54680653273455, "P3.d_A_last": -3.21, "P3.d_F_last": 7.97}`

## Failure reason
10ep screening gate failed: P0.d_A_inc not > 0 (-24.5179); P0.d_A_last not > 0 (-11.9600); P3.d_A_inc not > 0 (-11.5468); P3.d_A_last not > 0 (-3.2100); coverage P0 seed0 0/10 < 8/10 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `6588746eee75` | keep_or_complete | -5.5391 | ALGORITHM_GATE_FAILED | native Executor candidate |


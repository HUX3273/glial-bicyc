# Candidate C026

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `C/transport_composition: nonlinear QMC Jensen-mean closure`  gate_policy: `v3_strict`
- parent: `C015` (C026)  parent_sha: `7dfec3241f23`
- branch: `ar/C026-10ep`  candidate_code_sha: `e17aab53bcdf5b41f554ab1d110deca33378c1b9`
- hypothesis: Repeated QMC-GC writes E_QMC[A(X)] into each old-class mean. For nonlinear A this differs from A(mu) by a curvature-dependent Jensen residual, which is re-Gaussianised and can compound across boundaries. C026 tests whether removing only that first-moment increment reduces old-centre composition drift and terminal coverage loss while preserving nonlinear covariance/support information and current-task plasticity. This is a curvature-free closure hypothesis, not an assertion that A(mu) is the exact probabilistic mean for general nonlinear A.
- created_utc: 2026-12-24T03:22:48Z  updated_utc: 2026-12-24T04:32:47Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `e17aab53bcdf` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `e17aab53bcdf` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.6681
- deltas: `{"P0": {"d_A_inc": -0.017833333333335588, "d_A_last": 0.5399999999999991, "d_F_last": 1.2300000000000004}, "P3": {"d_A_inc": 0.05668575765479744, "d_A_last": 0.4299999999999997, "d_F_last": 1.7699999999999996}}`
- coverage: `{"P0": "6/10", "P3": "9/20"}`
- vector: `{"P0.d_A_inc": -0.017833333333335588, "P0.d_A_last": 0.5399999999999991, "P0.d_F_last": 1.2300000000000004, "P3.d_A_inc": 0.05668575765479744, "P3.d_A_last": 0.4299999999999997, "P3.d_F_last": 1.7699999999999996}`

## Failure reason
10ep screening gate failed: P0.d_A_inc not > 0 (-0.0178); coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 9/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `e17aab53bcdf` | keep_or_complete | 0.6681 | ALGORITHM_GATE_FAILED | native Executor candidate |


# Candidate C076

- status: `stage30_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous: view-conditioned mixture prototype state and matched-view readout (C`  gate_policy: `v3_strict`
- parent: `C074` (C076)  parent_sha: `3e2b536147e6`
- branch: `ar/C076-10ep`  candidate_code_sha: `6cbba1d98c55f1ba7178ab6be4ef6823d5005454`
- hypothesis: H6-AR's class memory collapses two deterministic view-conditioned feature distributions (f(x) and f(flip(x))) into one pooled Gaussian, so the pooled mean mixes the two view modes and the pooled covariance adds 0.25*d*d^T flip-dispersion; C074's two-view query averaging cancels the first-order offset but still scores a unimodal pooled object and transports only that pooled Gaussian across boundaries. Representing each class as a two-component view mixture, transporting both view components through every boundary A-map, and scoring a query by matching its unflipped/flipped views to the corresponding components with the canonical normalized Mahalanobis form removes the single-Gaussian view bias and tracks view-specific long-horizon drift without changing the pooled training state or backbone trajectory.
- created_utc: None  updated_utc: 2026-12-27T13:07:22Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `6cbba1d98c55` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `6cbba1d98c55` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.3018
- deltas: `{"P0": {"d_A_inc": 0.7671111111111131, "d_A_last": 1.9399999999999977, "d_F_last": 1.7699999999999996}, "P3": {"d_A_inc": 0.973751166875779, "d_A_last": 1.7699999999999996, "d_F_last": 0.5899999999999999}}`
- coverage: `{"P0": "8/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.7671111111111131, "P0.d_A_last": 1.9399999999999977, "P0.d_F_last": 1.7699999999999996, "P3.d_A_inc": 0.973751166875779, "P3.d_A_last": 1.7699999999999996, "P3.d_F_last": 0.5899999999999999}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 2 | `6cbba1d98c55` |
| P3_s0 | P3 | 0 | ARCHIVED | 2 | `6cbba1d98c55` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.9821
- deltas: `{"P0": {"d_A_inc": 1.174555555555557, "d_A_last": 1.1599999999999966, "d_F_last": -0.34999999999999964}, "P3": {"d_A_inc": 1.1381680027059247, "d_A_last": 2.289999999999999, "d_F_last": 0.47999999999999865}}`
- coverage: `{"P0": "7/10", "P3": "18/20"}`
- vector: `{"P0.d_A_inc": 1.1745555555555498, "P0.d_A_last": 1.1599999999999966, "P0.d_F_last": -0.34999999999999964, "P3.d_A_inc": 1.1381680027059247, "P3.d_A_last": 2.289999999999999, "P3.d_F_last": 0.47999999999999865}`

## 200ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | RETRYING | 1 | `` |
| P0_s1 | P0 | 1 | RETRYING | 1 | `` |
| P3_s0 | P3 | 0 | RETRYING | 1 | `` |
| P3_s1 | P3 | 1 | RETRYING | 1 | `` |

## Failure reason
30ep confirmation gate failed: {"P0": {"d_A_inc": 1.174555555555557, "d_A_last": 1.1599999999999966, "d_F_last": -0.34999999999999964}, "P3": {"d_A_inc": 1.1381680027059247, "d_A_last": 2.289999999999999, "d_F_last": 0.47999999999999865}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `6cbba1d98c55` | keep | 1.3018 | STAGE_PASSED | native Executor candidate implemented by structured agent |


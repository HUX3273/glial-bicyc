# Candidate C054

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `Autonomous: tangent-projected readout covariance (TPRC, marginal tangent precisi`  gate_policy: `v3_strict`
- parent: `C015` (C054)  parent_sha: `7dfec3241f23`
- branch: `ar/C054-10ep`  candidate_code_sha: `b7cf3414f9ed4652a25f09ebe9a9e787836a9ccc`
- hypothesis: The canonical BiCyC readout compares L2-normalised features with L2-normalised prototypes, so its quadratic form only evaluates the tangent block of the precision matrix; yet that precision is built from the stored RAW-feature covariance, whose radial component (feature-norm variance and radial-tangent covariance along the class mean direction) the readout never compares. In the parent metric that radial component enters the tangent block of the inverse as a Schur-complement term (the precision conditioned on the discarded radial coordinate), and boundary transport inflates it along a task chain (mean within-class trace P0 273.6->605.2, P3 325.8->1984.6 at 30ep). Replacing the stored covariance by its tangent projection Pi Sigma Pi (Pi = I - u u^T at the class mean direction) before the unchanged shrink_cov -> norm_cov -> inv pipeline gives the marginal tangent precision, preserves the tangent second moment exactly, and makes the old-class readout metric exactly invariant to radial covariance inflation, so terminal retention of transported old tasks is no longer eroded by norm drift.
- created_utc: None  updated_utc: 2026-12-26T04:09:32Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `b7cf3414f9ed` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `b7cf3414f9ed` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.6129
- deltas: `{"P0": {"d_A_inc": 0.3119285714285738, "d_A_last": 1.0599999999999987, "d_F_last": 0.370000000000001}, "P3": {"d_A_inc": 0.5655481590562879, "d_A_last": 1.3000000000000007, "d_F_last": 0.06999999999999851}}`
- coverage: `{"P0": "8/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.3119285714285738, "P0.d_A_last": 1.0599999999999987, "P0.d_F_last": 0.370000000000001, "P3.d_A_inc": 0.5655481590562879, "P3.d_A_last": 1.3000000000000007, "P3.d_F_last": 0.06999999999999851}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `b7cf3414f9ed` | keep_or_complete | 0.6129 | ALGORITHM_GATE_FAILED | native Executor candidate |


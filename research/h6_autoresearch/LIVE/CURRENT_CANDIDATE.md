# Candidate C122

- status: `stage200_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `boundary transport closure: alternating variable projection of the refit (direct`  gate_policy: `v4_dual_channel`
- parent: `C120` (C122)  parent_sha: `98630fa47059`
- branch: `harness/C122-4befe30f`  candidate_code_sha: `4befe30fe9cf7be8c81ec36f68a35e951c78aa6d`
- hypothesis: C120's exact ridge least-squares closure of the boundary adapter's last Linear layer failed at 30ep (P0 d_F_last -4.39, coverage 3/10; P3 d_F_last -1.68, coverage 15/20) despite cutting the boundary-pair MSE by 96-99% and tripling the last-layer weight norm (6.5 -> 19.5/27.9). The residual pair MSE after the exact linear solve is non-zero (0.034/0.033), i.e. the nonlinear trunk is still underfit at the fixed refit budget: the closure forced the 2049 x 64 linear block to absorb that residual on low-variance hidden directions, producing a high-norm map that extrapolates badly to the stored old-class Gaussian support. Alternating variable projection on the routed refit objective (exact routed ridge solves of the last layer interleaved with trunk-only SGD epochs, last layer frozen at the current solve) moves the fit into the smooth hidden features, so the deployed transport map improves on the routed refit objective without the weight inflation and old-support extrapolation damage.
- created_utc: None  updated_utc: 2026-12-30T03:31:42Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `4befe30fe9cf` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `4befe30fe9cf` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.5869
- deltas: `{"P0": {"d_A_inc": 0.8871468253968366, "d_A_last": 2.6400000000000006, "d_F_last": 1.4699999999999989}, "P3": {"d_A_inc": 1.364168722058814, "d_A_last": 2.4700000000000006, "d_F_last": 0.6899999999999995}}`
- coverage: `{"P0": "10/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.8871468253968366, "P0.d_A_last": 2.6400000000000006, "P0.d_F_last": 1.4699999999999989, "P3.d_A_inc": 1.364168722058814, "P3.d_A_last": 2.4700000000000006, "P3.d_F_last": 0.6899999999999995}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `4befe30fe9cf` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `4befe30fe9cf` |

- gate_verdict: **STAGE_PASSED**  pass: True  score: 0.8251
- deltas: `{"P0": {"d_A_inc": 1.1197063492063464, "d_A_last": 1.6199999999999974, "d_F_last": 0.389999999999997}, "P3": {"d_A_inc": 0.8506470998471798, "d_A_last": 1.3200000000000003, "d_F_last": -0.3500000000000014}}`
- coverage: `{"P0": "9/10", "P3": "12/20"}`
- vector: `{"P0.d_A_inc": 1.1197063492063393, "P0.d_A_last": 1.6199999999999974, "P0.d_F_last": 0.389999999999997, "P3.d_A_inc": 0.8506470998471798, "P3.d_A_last": 1.3200000000000003, "P3.d_F_last": -0.3500000000000014}`

## 200ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `4befe30fe9cf` |
| P0_s1 | P0 | 1 | ARCHIVED | 1 | `4befe30fe9cf` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `4befe30fe9cf` |
| P3_s1 | P3 | 1 | ARCHIVED | 1 | `4befe30fe9cf` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.9917
- deltas: `{"P0": {"d_A_inc": 1.0201825396825441, "d_A_last": 0.23500000000000298, "d_F_last": 1.174999999999999}, "P3": {"d_A_inc": 0.030123596991238344, "d_A_last": -0.4299999999999997, "d_F_last": 3.92}}`
- coverage: `{"P0": "6/10", "P3": "12/20"}`
- vector: `{"P0.d_A_inc": 1.0201825396825441, "P0.d_A_last": 0.23500000000000298, "P0.d_F_last": 1.174999999999999, "P3.d_A_inc": 0.030123596991238344, "P3.d_A_last": -0.4299999999999997, "P3.d_F_last": 3.92}`

## Failure reason
200ep final acceptance failed: {"P0": {"d_A_inc": 1.0201825396825441, "d_A_last": 0.23500000000000298, "d_F_last": 1.174999999999999}, "P3": {"d_A_inc": 0.030123596991238344, "d_A_last": -0.4299999999999997, "d_F_last": 3.92}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `4befe30fe9cf` | keep | 1.5869 | STAGE_PASSED | native Executor candidate implemented by structured agent |


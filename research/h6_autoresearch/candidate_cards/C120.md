# Candidate C120

- status: `stage30_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `transport_composition (hint, binding false) -> pivot: boundary-refit linear-bloc`  gate_policy: `v4_dual_channel`
- parent: `C074` (C120)  parent_sha: `3e2b536147e6`
- branch: `harness/C120-98630fa4`  candidate_code_sha: `98630fa470593443708fd9c676bf51085263d65a`
- hypothesis: The H6-AR boundary transport refit of the 64->2048->64 GELU adapter is optimization-limited at the fixed step budget (45/95 clipped-SGD steps at 10ep for P3/P0; C116 showed that one extra refit epoch lifts all six 10ep signed deltas while its plateau rule never fired). Because the adapter's output layer is linear in its hidden features, replacing the SGD-endpoint last Linear layer by the exact ridge least-squares (variable-projection) solution given the SGD-trained hidden features - computed in float64 from one deterministic streamed pass of normal equations over the boundary pairs with a scale-free ridge and a monotone guard - attains the exact least-squares optimum of the linear block of the refit objective in zero extra optimizer steps, producing a strictly better fit of the deployed transport map to the same objective without changing the trunk, pairs, losses, epochs, optimizer, masks, state write or readout.
- created_utc: None  updated_utc: 2026-12-29T18:39:09Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `98630fa47059` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `98630fa47059` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.4781
- deltas: `{"P0": {"d_A_inc": 0.6065555555555626, "d_A_last": 2.259999999999998, "d_F_last": 1.8800000000000008}, "P3": {"d_A_inc": 1.8217869314637873, "d_A_last": 2.42, "d_F_last": -0.120000000000001}}`
- coverage: `{"P0": "9/10", "P3": "13/20"}`
- vector: `{"P0.d_A_inc": 0.6065555555555626, "P0.d_A_last": 2.259999999999998, "P0.d_F_last": 1.8800000000000008, "P3.d_A_inc": 1.8217869314637873, "P3.d_A_last": 2.42, "P3.d_F_last": -0.120000000000001}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `98630fa47059` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `98630fa47059` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: -0.6180
- deltas: `{"P0": {"d_A_inc": 0.339234126984131, "d_A_last": -0.8200000000000003, "d_F_last": -4.390000000000001}, "P3": {"d_A_inc": 0.8825528323156107, "d_A_last": 1.9600000000000009, "d_F_last": -1.6800000000000015}}`
- coverage: `{"P0": "3/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.3392341269841239, "P0.d_A_last": -0.8200000000000003, "P0.d_F_last": -4.390000000000001, "P3.d_A_inc": 0.8825528323156107, "P3.d_A_last": 1.9600000000000009, "P3.d_F_last": -1.6800000000000015}`

## Failure reason
30ep confirmation gate failed: {"P0": {"d_A_inc": 0.339234126984131, "d_A_last": -0.8200000000000003, "d_F_last": -4.390000000000001}, "P3": {"d_A_inc": 0.8825528323156107, "d_A_last": 1.9600000000000009, "d_F_last": -1.6800000000000015}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `98630fa47059` | keep | 1.4781 | STAGE_PASSED | native Executor candidate implemented by structured agent |


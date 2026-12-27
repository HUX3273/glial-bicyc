# Candidate C074

- status: `stage200_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous (open): query/prototype view-convention alignment (two-view flip-cons`  gate_policy: `v3_strict`
- parent: `C015` (C074)  parent_sha: `7dfec3241f23`
- branch: `ar/C074-10ep`  candidate_code_sha: `3e2b536147e670a70c746673df5307fc30363518`
- hypothesis: H6-AR's stored class prototypes are built by bicyc.Appr.create_distributions from the pooled two-view features of the training images (f(x) and f(flip(x)) in the same per-class buffer: mu_pool = mu0 - d/2, d = E[f(flip x)] - E[f(x)]), while the canonical readout (bicyc.Appr.eval via patch_eval_official) classifies each query with a single unflipped view f(x). Query and prototype therefore live in different view conventions, so every class with a nonzero flip displacement d_c carries a systematic query-prototype view offset (the -d/2 centre correction) and the full single-view query variance in the cross-task decision competition (dtaw > 0, dgap < 0). Scoring each query by the mean of the parent quadratic form over its two views — 0.5*(d_c(u_+) + d_c(u_-)) with the same stored prototypes, metric matrices and quadratic form — aligns the query convention with the stored prototype convention, parameter-free, task/protocol agnostic, readout-only.
- created_utc: None  updated_utc: 2026-12-27T10:32:19Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `3e2b536147e6` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `3e2b536147e6` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.3134
- deltas: `{"P0": {"d_A_inc": 0.7665992063492126, "d_A_last": 1.9899999999999984, "d_F_last": 1.7399999999999984}, "P3": {"d_A_inc": 0.9239747554217317, "d_A_last": 1.7799999999999994, "d_F_last": 0.6799999999999979}}`
- coverage: `{"P0": "8/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.7665992063492126, "P0.d_A_last": 1.9899999999999984, "P0.d_F_last": 1.7399999999999984, "P3.d_A_inc": 0.9239747554217317, "P3.d_A_last": 1.7799999999999994, "P3.d_F_last": 0.6799999999999979}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `3e2b536147e6` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `3e2b536147e6` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0751
- deltas: `{"P0": {"d_A_inc": 1.1979404761904746, "d_A_last": 1.3599999999999994, "d_F_last": -0.23000000000000043}, "P3": {"d_A_inc": 1.192374699346061, "d_A_last": 2.41, "d_F_last": 0.5199999999999996}}`
- coverage: `{"P0": "7/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 1.1979404761904675, "P0.d_A_last": 1.3599999999999994, "P0.d_F_last": -0.23000000000000043, "P3.d_A_inc": 1.192374699346061, "P3.d_A_last": 2.41, "P3.d_F_last": 0.5199999999999996}`

## 200ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `3e2b536147e6` |
| P0_s1 | P0 | 1 | ARCHIVED | 1 | `3e2b536147e6` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `3e2b536147e6` |
| P3_s1 | P3 | 1 | ARCHIVED | 1 | `3e2b536147e6` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.2049
- deltas: `{"P0": {"d_A_inc": 0.8974484126984095, "d_A_last": -0.1599999999999966, "d_F_last": 0.8250000000000011}, "P3": {"d_A_inc": 0.27716623497331483, "d_A_last": 0.1999999999999993, "d_F_last": 5.1899999999999995}}`
- coverage: `{"P0": "5/10", "P3": "10/20"}`
- vector: `{"P0.d_A_inc": 0.8974484126984095, "P0.d_A_last": -0.1599999999999966, "P0.d_F_last": 0.8250000000000011, "P3.d_A_inc": 0.27716623497331483, "P3.d_A_last": 0.1999999999999993, "P3.d_F_last": 5.1899999999999995}`

## Failure reason
200ep final acceptance failed: {"P0": {"d_A_inc": 0.8974484126984095, "d_A_last": -0.1599999999999966, "d_F_last": 0.8250000000000011}, "P3": {"d_A_inc": 0.27716623497331483, "d_A_last": 0.1999999999999993, "d_F_last": 5.1899999999999995}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `3e2b536147e6` | keep | 1.3134 | STAGE_PASSED | native Executor candidate implemented by structured agent |


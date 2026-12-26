# Candidate C051

- status: `stage30_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `Autonomous: sample-conditional anchor-dose allocation (L_new2old per-sample supp`  gate_policy: `v3_strict`
- parent: `C015` (C051)  parent_sha: `7dfec3241f23`
- branch: `ar/C051-10ep`  candidate_code_sha: `8093fe68a0edf387ae27ce76a1b64125c921d8eb`
- hypothesis: The LEBT new->old distillation anchor allocates an equal plasticity cost to every current-task sample although its retention value is concentrated on samples whose frozen old-frame feature is aligned with a stored old-class prototype direction; re-allocating the same total anchor dose by old-support relevance (unit-mean per-sample weights from the max cosine between z_old and stored old means) keeps the old-class readout geometry where it is exposed and returns plasticity to unsupported directions, improving LEBT-era terminal coverage without altering the anchor's mean strength.
- created_utc: 2026-12-26T00:38:16Z  updated_utc: 2026-12-26T02:44:50Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `8093fe68a0ed` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `8093fe68a0ed` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.1613
- deltas: `{"P0": {"d_A_inc": 0.46913492063491447, "d_A_last": 1.4399999999999977, "d_F_last": 1.790000000000001}, "P3": {"d_A_inc": 0.8784595164467461, "d_A_last": 1.6999999999999993, "d_F_last": 0.6899999999999995}}`
- coverage: `{"P0": "8/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.46913492063491447, "P0.d_A_last": 1.4399999999999977, "P0.d_F_last": 1.790000000000001, "P3.d_A_inc": 0.8784595164467461, "P3.d_A_last": 1.6999999999999993, "P3.d_F_last": 0.6899999999999995}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `8093fe68a0ed` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `8093fe68a0ed` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.3821
- deltas: `{"P0": {"d_A_inc": 0.2294404761904758, "d_A_last": -0.14999999999999858, "d_F_last": -0.34999999999999964}, "P3": {"d_A_inc": 0.3632656032907562, "d_A_last": 1.5300000000000011, "d_F_last": 0.6699999999999999}}`
- coverage: `{"P0": "5/10", "P3": "13/20"}`
- vector: `{"P0.d_A_inc": 0.2294404761904687, "P0.d_A_last": -0.14999999999999858, "P0.d_F_last": -0.34999999999999964, "P3.d_A_inc": 0.3632656032907562, "P3.d_A_last": 1.5300000000000011, "P3.d_F_last": 0.6699999999999999}`

## Failure reason
30ep confirmation gate failed: {"P0": {"d_A_inc": 0.2294404761904758, "d_A_last": -0.14999999999999858, "d_F_last": -0.34999999999999964}, "P3": {"d_A_inc": 0.3632656032907562, "d_A_last": 1.5300000000000011, "d_F_last": 0.6699999999999999}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `8093fe68a0ed` | keep | 1.1613 | STAGE_PASSED | native Executor candidate implemented by structured agent |


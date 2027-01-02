# Candidate C144

- status: `stage200_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `boundary transport refit regularisation: competition damping of old-prototype / `  gate_policy: `v4_dual_channel`
- parent: `C120` (C144)  parent_sha: `98630fa47059`
- branch: `ar/C144-10ep`  candidate_code_sha: `3bd0838a4602f2e61729b3f0d49fc40e2821ad29`
- hypothesis: The late-hop newborn acquisition deficit of the H6-AR lineage at 200ep is partly produced by the boundary transport map itself: the adapter refit is fitted only on the current task's pairs, which lie inside the old-class support because the frozen old model maps new-task images into old-class regions, so the refit is free to increase the alignment between stored old prototypes and the current task's class centroids beyond the alignment the old model already had (measured old-newborn prototype cosine 0.677 vs old-old 0.593; newborn queries captured by old classes 121/250; median decision margin 0.006). Damping exactly this alignment increase in the refit objective keeps stored old prototypes out of the newborn cluster without touching the pair fit, the distiller, the state write or the readout.
- created_utc: None  updated_utc: 2027-01-02T13:10:14Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `3bd0838a4602` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `3bd0838a4602` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.5781
- deltas: `{"P0": {"d_A_inc": 0.890043650793654, "d_A_last": 2.59, "d_F_last": 1.3900000000000006}, "P3": {"d_A_inc": 1.3783935058319727, "d_A_last": 2.4800000000000004, "d_F_last": 0.7400000000000002}}`
- coverage: `{"P0": "8/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.890043650793654, "P0.d_A_last": 2.59, "P0.d_F_last": 1.3900000000000006, "P3.d_A_inc": 1.3783935058319727, "P3.d_A_last": 2.4800000000000004, "P3.d_F_last": 0.7400000000000002}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `3bd0838a4602` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `3bd0838a4602` |

- gate_verdict: **STAGE_PASSED**  pass: True  score: 0.9393
- deltas: `{"P0": {"d_A_inc": 1.0110515873015942, "d_A_last": 1.5599999999999952, "d_F_last": 0.5399999999999991}, "P3": {"d_A_inc": 0.9848773492159708, "d_A_last": 1.6799999999999997, "d_F_last": -0.14000000000000057}}`
- coverage: `{"P0": "8/10", "P3": "13/20"}`
- vector: `{"P0.d_A_inc": 1.011051587301587, "P0.d_A_last": 1.5599999999999952, "P0.d_F_last": 0.5399999999999991, "P3.d_A_inc": 0.9848773492159708, "P3.d_A_last": 1.6799999999999997, "P3.d_F_last": -0.14000000000000057}`

## 200ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `3bd0838a4602` |
| P0_s1 | P0 | 1 | ARCHIVED | 1 | `3bd0838a4602` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `3bd0838a4602` |
| P3_s1 | P3 | 1 | ARCHIVED | 1 | `3bd0838a4602` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 2.1245
- deltas: `{"P0": {"d_A_inc": 1.077341269841277, "d_A_last": 1.3450000000000024, "d_F_last": 0.924999999999998}, "P3": {"d_A_inc": 1.0398704292997962, "d_A_last": 1.5199999999999996, "d_F_last": 6.84}}`
- coverage: `{"P0": "7/10", "P3": "12/20"}`
- vector: `{"P0.d_A_inc": 1.077341269841277, "P0.d_A_last": 1.3450000000000024, "P0.d_F_last": 0.924999999999998, "P3.d_A_inc": 1.0398704292997962, "P3.d_A_last": 1.5199999999999996, "P3.d_F_last": 6.84}`

## Failure reason
200ep final acceptance failed: {"P0": {"d_A_inc": 1.077341269841277, "d_A_last": 1.3450000000000024, "d_F_last": 0.924999999999998}, "P3": {"d_A_inc": 1.0398704292997962, "d_A_last": 1.5199999999999996, "d_F_last": 6.84}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `3bd0838a4602` | keep | 1.5781 | STAGE_PASSED | native Executor candidate implemented by structured agent |


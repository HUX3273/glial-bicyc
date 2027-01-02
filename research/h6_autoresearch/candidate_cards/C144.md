# Candidate C144

- status: `stage30_running`  stage_status: `30ep_confirmation`
- direction: `boundary transport refit regularisation: competition damping of old-prototype / `  gate_policy: `v4_dual_channel`
- parent: `C120` (C144)  parent_sha: `98630fa47059`
- branch: `ar/C144-10ep`  candidate_code_sha: `3bd0838a4602f2e61729b3f0d49fc40e2821ad29`
- hypothesis: The late-hop newborn acquisition deficit of the H6-AR lineage at 200ep is partly produced by the boundary transport map itself: the adapter refit is fitted only on the current task's pairs, which lie inside the old-class support because the frozen old model maps new-task images into old-class regions, so the refit is free to increase the alignment between stored old prototypes and the current task's class centroids beyond the alignment the old model already had (measured old-newborn prototype cosine 0.677 vs old-old 0.593; newborn queries captured by old classes 121/250; median decision margin 0.006). Damping exactly this alignment increase in the refit objective keeps stored old prototypes out of the newborn cluster without touching the pair fit, the distiller, the state write or the readout.
- created_utc: None  updated_utc: 2027-01-02T07:16:27Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `3bd0838a4602` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `3bd0838a4602` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.5781
- deltas: `{"P0": {"d_A_inc": 0.890043650793654, "d_A_last": 2.59, "d_F_last": 1.3900000000000006}, "P3": {"d_A_inc": 1.3783935058319727, "d_A_last": 2.4800000000000004, "d_F_last": 0.7400000000000002}}`
- coverage: `{"P0": "8/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.890043650793654, "P0.d_A_last": 2.59, "P0.d_F_last": 1.3900000000000006, "P3.d_A_inc": 1.3783935058319727, "P3.d_A_last": 2.4800000000000004, "P3.d_F_last": 0.7400000000000002}`

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `3bd0838a4602` | keep | 1.5781 | STAGE_PASSED | native Executor candidate implemented by structured agent |


# Candidate C146

- status: `stage30_running`  stage_status: `30ep_confirmation`
- direction: `autonomous (task direction D hint non-binding): boundary-transport / training-ob`  gate_policy: `v4_dual_channel`
- parent: `C120` (C146)  parent_sha: `98630fa47059`
- branch: `ar/C146-10ep`  candidate_code_sha: `4aa0d88af1e467927cdbda898fcbeb92bf8154cc`
- hypothesis: On LEBT-active tasks the only backbone-reaching distillation term is L_new2old = mean_i ||D_g(z_new_i) - z_old_i||^2 / S. With the batch's own CE labels the residual splits exactly into a class-centroid component L_cc and a within-class component L_within (L_inst = L_cc + L_within). The frozen old model has never seen the current task's classes and maps their images onto arbitrary old-class regions (pre-transport old-prototype/current-centroid alignment 0.689; newborn prototypes sit at cosine 0.692-0.894 from their nearest old prototype vs old-old 0.593), so L_cc is the force that pins each new class's cluster centroid onto that captured placement. C138 BCA removed the complementary within-class component from the backbone after mastery and the 200ep run collapsed (P0 -1.638/-8.395/-14.180, coverage 2/10), showing L_within is load-bearing for the frame and covariance consistency the boundary transport relies on, while leaving the centroid half untested (its measured share is 0.92-0.94 within-class, i.e. 6-8 % centroid). CFA removes only the centroid component from the backbone after mastery (mastery dose g(D) = min(1,(D/20)^2)), keeps the within-class anchor on the backbone and gives the distiller the full anchor; the new clusters are then no longer pinned to the old model's arbitrary placement while the frame structure stays anchored.
- created_utc: None  updated_utc: 2027-01-02T15:30:29Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `4aa0d88af1e4` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `4aa0d88af1e4` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.5964
- deltas: `{"P0": {"d_A_inc": 0.8915079365079386, "d_A_last": 2.66, "d_F_last": 1.4699999999999989}, "P3": {"d_A_inc": 1.3570355866184087, "d_A_last": 2.4399999999999995, "d_F_last": 0.7599999999999998}}`
- coverage: `{"P0": "9/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.8915079365079386, "P0.d_A_last": 2.66, "P0.d_F_last": 1.4699999999999989, "P3.d_A_inc": 1.3570355866184087, "P3.d_A_last": 2.4399999999999995, "P3.d_F_last": 0.7599999999999998}`

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `4aa0d88af1e4` | keep | 1.5964 | STAGE_PASSED | native Executor candidate implemented by structured agent |


# Candidate C138

- status: `stage30_running`  stage_status: `30ep_confirmation`
- direction: `training-objective side: class-conditional (centroid) anchor decomposition with `  gate_policy: `v4_dual_channel`
- parent: `C120` (C138)  parent_sha: `98630fa47059`
- branch: `ar/C138-10ep`  candidate_code_sha: `8e04aeb6ca03b2c574866e8b2678e16b04aeb235`
- hypothesis: The 200ep failure of the C122/C131/C135/C136 lineage is a hop-growing newborn acquisition deficit (diagonal delta negative from the LEBT onset, deepening with hops to -10..-25 pp on P3 late tasks at 200ep, terminal row mean conserved, retention strongly positive). Releasing the anchor gate P_D (C131), the bypass Jacobian (C129) or the APG old-class projection (C136) each moved the late diagonal by at most ~4 pp. On LEBT-active tasks the only backbone-reaching distillation term is the instance-wise anchor L_inst = MSE(D_g(z_new), z_old). With the batch's own CE labels it decomposes exactly into a class-conditional centroid part L_cc and a within-class part L_within. The deployed readout is a class-conditional Gaussian classifier (class means and covariances, not instance coordinates), so L_cc is the part that anchors what the readout uses; L_within additionally pins every sample's deviation from its class centroid to the previous model's deviation on the same image. At 200ep the task-local CE saturates by epoch ~20 (~81% train accuracy, ~87% by epoch 199) and the backbone then spends ~170 epochs in the anchor-dominated regime. C138 keeps the full instance anchor for the distiller and scales only the backbone's within-class anchor component by (1 - g(D)) with g(D) = min(1, (D/20)^2), so after mastery the backbone is anchored to the class-conditional centroids only.
- created_utc: None  updated_utc: 2026-12-31T21:00:07Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `8e04aeb6ca03` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `8e04aeb6ca03` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.5326
- deltas: `{"P0": {"d_A_inc": 0.8964920634920688, "d_A_last": 2.539999999999999, "d_F_last": 1.3399999999999999}, "P3": {"d_A_inc": 1.3588475224465917, "d_A_last": 2.369999999999999, "d_F_last": 0.6899999999999995}}`
- coverage: `{"P0": "9/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.8964920634920688, "P0.d_A_last": 2.539999999999999, "P0.d_F_last": 1.3399999999999999, "P3.d_A_inc": 1.3588475224465917, "P3.d_A_last": 2.369999999999999, "P3.d_F_last": 0.6899999999999995}`

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `8e04aeb6ca03` | keep | 1.5326 | STAGE_PASSED | native Executor candidate implemented by structured agent |


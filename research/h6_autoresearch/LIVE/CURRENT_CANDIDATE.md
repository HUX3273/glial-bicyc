# Candidate C131

- status: `stage200_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `training-side routed anchor map: mastery-gated opening of the distiller gate P_D`  gate_policy: `v4_dual_channel`
- parent: `C120` (C131)  parent_sha: `98630fa47059`
- branch: `harness/C131-32e8ad6e`  candidate_code_sha: `7f4e8d9ebcefb4ea68c31b87a91651b57e2b892c`
- hypothesis: At long budgets the routed new->old anchor L_new2old = mean ||D_g(z_new) - z_old||^2 pins the backbone not only through the identity bypass (I - P_D) that C129 released, but also through the distiller gate P_D itself. On the ~52 non-discriminative complement modes D_g(x) = 0.85 x + 0.15 D(x), so once the bypass is released the whole anchor residual must still be absorbed by the 0.15-weighted distiller branch: D(z_new) ~ (z_old - 0.85 z_new)/0.15 ~ 6.7x the residual, its input Jacobian J_D grows by the same factor, and the anchor's backbone gradient keeps the term 0.15 J_D^T (D_g(z_new) - z_old) ~ O(1) even when the bypass factor m -> 0 (C129 200ep telemetry: release active in 93% of batches, dose at the 0.2 floor, yet the P3 late-hop newborn diagonal delta stayed -10..-23pp). C129's own failure therefore identifies the binding channel as the gate P_D of the map, not the bypass Jacobian: opening the gate itself after CE mastery, P_D^(m) = (1-m) P_D + m I, turns D_g into the official free-MLP distiller at m = 1 (D_g(x) = D(x), backbone gradient J_D^T (D(z_new) - z_old) -> 0 as D fits), so the distiller absorbs the frame drift with O(1) weights while the backbone is no longer pinned. The opening is a function of the task's own mastery-integrated training time D with a dead zone D <= 10 mastery-epochs, which makes the 10ep regime an exact bit-identical no-op and activates only the long post-saturation phase the hypothesis targets.
- created_utc: 2026-12-31T02:02:16Z  updated_utc: 2026-12-31T08:59:47Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `32e8ad6e78a4` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `32e8ad6e78a4` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.5869
- deltas: `{"P0": {"d_A_inc": 0.8871468253968366, "d_A_last": 2.6400000000000006, "d_F_last": 1.4699999999999989}, "P3": {"d_A_inc": 1.364168722058814, "d_A_last": 2.4700000000000006, "d_F_last": 0.6899999999999995}}`
- coverage: `{"P0": "10/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.8871468253968366, "P0.d_A_last": 2.6400000000000006, "P0.d_F_last": 1.4699999999999989, "P3.d_A_inc": 1.364168722058814, "P3.d_A_last": 2.4700000000000006, "P3.d_F_last": 0.6899999999999995}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `32e8ad6e78a4` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `32e8ad6e78a4` |

- gate_verdict: **STAGE_PASSED**  pass: True  score: 0.7885
- deltas: `{"P0": {"d_A_inc": 1.0931507936507927, "d_A_last": 1.509999999999998, "d_F_last": 0.34999999999999964}, "P3": {"d_A_inc": 0.8376763519847898, "d_A_last": 1.3099999999999987, "d_F_last": -0.3699999999999992}}`
- coverage: `{"P0": "8/10", "P3": "12/20"}`
- vector: `{"P0.d_A_inc": 1.0931507936507856, "P0.d_A_last": 1.509999999999998, "P0.d_F_last": 0.34999999999999964, "P3.d_A_inc": 0.8376763519847898, "P3.d_A_last": 1.3099999999999987, "P3.d_F_last": -0.3699999999999992}`

## 200ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 2 | `7f4e8d9ebcef` |
| P0_s1 | P0 | 1 | ARCHIVED | 2 | `7f4e8d9ebcef` |
| P3_s0 | P3 | 0 | ARCHIVED | 2 | `7f4e8d9ebcef` |
| P3_s1 | P3 | 1 | ARCHIVED | 2 | `7f4e8d9ebcef` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 2.1496
- deltas: `{"P0": {"d_A_inc": 1.3766746031746067, "d_A_last": 1.8900000000000041, "d_F_last": 1.8100000000000005}, "P3": {"d_A_inc": 0.7960537165363029, "d_A_last": 0.9800000000000004, "d_F_last": 6.045}}`
- coverage: `{"P0": "7/10", "P3": "13/20"}`
- vector: `{"P0.d_A_inc": 1.3766746031746067, "P0.d_A_last": 1.8900000000000041, "P0.d_F_last": 1.8100000000000005, "P3.d_A_inc": 0.7960537165363029, "P3.d_A_last": 0.9800000000000004, "P3.d_F_last": 6.045}`

## Failure reason
200ep final acceptance failed: {"P0": {"d_A_inc": 1.3766746031746067, "d_A_last": 1.8900000000000041, "d_F_last": 1.8100000000000005}, "P3": {"d_A_inc": 0.7960537165363029, "d_A_last": 0.9800000000000004, "d_F_last": 6.045}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `32e8ad6e78a4` | keep | 1.5869 | STAGE_PASSED | native Executor candidate implemented by structured agent |


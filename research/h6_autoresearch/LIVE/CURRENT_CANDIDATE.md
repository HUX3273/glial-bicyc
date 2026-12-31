# Candidate C129

- status: `stage200_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `training-side routed anchor dynamics: post-saturation mastery-gated release of t`  gate_policy: `v4_dual_channel`
- parent: `C120` (C129)  parent_sha: `98630fa47059`
- branch: `ar/C129-10ep`  candidate_code_sha: `f994be89b379bcbeddc46bd494caf954fc96951a`
- hypothesis: The hop-growing newborn acquisition collapse at long budgets on the LEBT-active tasks is driven by the post-saturation dominance of the routed anchor's raw-coordinate identity bypass. On LEBT-active tasks the backbone-reaching distillation anchor is L_new2old = mean ||D_g(z_new) - z_old||^2 with D_g(x) = x + (D(x)-x) P_D, whose input Jacobian (I - P_D) + J_D P_D pins z_new directly to z_old with stiffness ~(1-0.15)*2.95 ~ 2.5 on the ~52 dimensions outside the 8-12-dim old-class discriminative subspace. The task-local CE head (5 or 10 classes) saturates early in a task, after which the CE feature gradient decays while the anchor gradient does not; at 200ep the backbone therefore spends ~170 epochs per task in the anchor-dominated regime and the newborn features are pulled back into the old frame, so newborn prototypes crowd the old-class subspace and newborn test queries are captured by old prototypes (C122/C128 200ep P0 s0 diagonal delta is positive on pre-LEBT t0..t4 and negative from the LEBT onset t5 on, deepening with hops; the same candidate is healthy at 30ep). Releasing only the identity-bypass Jacobian progressively as a function of the task's own mastery-integrated training time D (from the observed CE loss) keeps the pin at full strength during acquisition and removes it only in the post-saturation phase; the dose is exactly 1 while D <= 8 mastery-epochs, so the short-budget regime is a bit-identical no-op.
- created_utc: 2026-12-30T16:55:35Z  updated_utc: 2026-12-31T02:00:24Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `f994be89b379` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `f994be89b379` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.5869
- deltas: `{"P0": {"d_A_inc": 0.8871468253968366, "d_A_last": 2.6400000000000006, "d_F_last": 1.4699999999999989}, "P3": {"d_A_inc": 1.364168722058814, "d_A_last": 2.4700000000000006, "d_F_last": 0.6899999999999995}}`
- coverage: `{"P0": "10/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.8871468253968366, "P0.d_A_last": 2.6400000000000006, "P0.d_F_last": 1.4699999999999989, "P3.d_A_inc": 1.364168722058814, "P3.d_A_last": 2.4700000000000006, "P3.d_F_last": 0.6899999999999995}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `f994be89b379` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `f994be89b379` |

- gate_verdict: **STAGE_PASSED**  pass: True  score: 0.8176
- deltas: `{"P0": {"d_A_inc": 1.0894325396825408, "d_A_last": 1.5499999999999972, "d_F_last": 0.35999999999999766}, "P3": {"d_A_inc": 0.8163172516338193, "d_A_last": 1.3599999999999994, "d_F_last": -0.27000000000000135}}`
- coverage: `{"P0": "8/10", "P3": "12/20"}`
- vector: `{"P0.d_A_inc": 1.0894325396825337, "P0.d_A_last": 1.5499999999999972, "P0.d_F_last": 0.35999999999999766, "P3.d_A_inc": 0.8163172516338193, "P3.d_A_last": 1.3599999999999994, "P3.d_F_last": -0.27000000000000135}`

## 200ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `f994be89b379` |
| P0_s1 | P0 | 1 | ARCHIVED | 1 | `f994be89b379` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `f994be89b379` |
| P3_s1 | P3 | 1 | ARCHIVED | 1 | `f994be89b379` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0177
- deltas: `{"P0": {"d_A_inc": 1.2403908730158761, "d_A_last": 1.1600000000000001, "d_F_last": 0.41999999999999993}, "P3": {"d_A_inc": 0.6359819016767538, "d_A_last": 0.25, "d_F_last": 2.3999999999999986}}`
- coverage: `{"P0": "7/10", "P3": "10/20"}`
- vector: `{"P0.d_A_inc": 1.2403908730158761, "P0.d_A_last": 1.1600000000000001, "P0.d_F_last": 0.41999999999999993, "P3.d_A_inc": 0.6359819016767538, "P3.d_A_last": 0.25, "P3.d_F_last": 2.3999999999999986}`

## Failure reason
200ep final acceptance failed: {"P0": {"d_A_inc": 1.2403908730158761, "d_A_last": 1.1600000000000001, "d_F_last": 0.41999999999999993}, "P3": {"d_A_inc": 0.6359819016767538, "d_A_last": 0.25, "d_F_last": 2.3999999999999986}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `f994be89b379` | keep | 1.5869 | STAGE_PASSED | native Executor candidate implemented by structured agent |


# Candidate C132

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `newborn prototype state estimation: held-out validation-split prototype (C132 VS`  gate_policy: `v4_dual_channel`
- parent: `C120` (C132)  parent_sha: `98630fa47059`
- branch: `ar/C132-10ep`  candidate_code_sha: `b193c62deb5d95e931d7b07233fb1a2a1ff95574`
- hypothesis: At long budgets the newborn class prototypes stored by the deployed readout are displaced by training-split memorisation. create_distributions estimates each new class's Gaussian (mean and covariance) from the backbone's features on the current task's training split; at 200ep the backbone is optimised on the same 450 images per class for up to 200 epochs with a task-local linear CE head, so the training features move to satisfy the CE margins while the features of unseen queries do not. The training-split prototype mu_train is therefore displaced from the query distribution by delta, which lowers cos(u_query, m_new) while the 50-95 transported old prototypes provide a dense competitor field, so newborn queries are captured by old prototypes and the newborn diagonal delta collapses with hop count (C129 200ep P3 s0 diag -8.0/-12.2/-6.6/-10.0/-15.8/-11.4 at t14..t19; C129/C122/C074 all fail coverage at 200ep while passing 10ep/30ep). Estimating the newborn sufficient statistics on the task's held-out validation split (val_loader: 10% per-class split of the current task's training images that the CE optimiser never sees) removes the displacement and restores the newborn cohort's competition margin. The displacement grows with the number of training epochs, so the effect is small at 10ep and largest at 200ep, while the val estimator's own noise floor is budget-independent and is measured online.
- created_utc: None  updated_utc: 2026-12-31T03:55:45Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `b193c62deb5d` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `b193c62deb5d` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.7913
- deltas: `{"P0": {"d_A_inc": -1.0548730158730137, "d_A_last": 0.4800000000000004, "d_F_last": 1.3100000000000005}, "P3": {"d_A_inc": 1.2327757435632876, "d_A_last": 2.3200000000000003, "d_F_last": 0.4599999999999991}}`
- coverage: `{"P0": "8/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": -1.0548730158730137, "P0.d_A_last": 0.4800000000000004, "P0.d_F_last": 1.3100000000000005, "P3.d_A_inc": 1.2327757435632876, "P3.d_A_last": 2.3200000000000003, "P3.d_F_last": 0.4599999999999991}`

## Failure reason
10ep screening gate failed: P0.d_A_inc not > 0 (-1.0549)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `b193c62deb5d` | keep_or_complete | 0.7913 | ALGORITHM_GATE_FAILED | native Executor candidate |


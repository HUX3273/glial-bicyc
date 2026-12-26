# Candidate C067

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous (open direction): teacher-evaluation-frame hypothesis`  gate_policy: `v3_strict`
- parent: `C015` (C067)  parent_sha: `7dfec3241f23`
- branch: `ar/C067-10ep`  candidate_code_sha: `9c3ca4a67505d3d261e2b72e465a79a32359d7d3`
- hypothesis: A significant part of the persistent LEBT-era acquisition deficit (newest-task diag deficits P0 t9 -2.0, P3 t19 -2.6, P3 t14-class birth deficits) is caused by a normalization-frame mismatch between the frozen old_model teacher and the current model in the routed distillation anchor: z_old = old_model(images) is evaluated in eval mode with the stale BatchNorm running statistics accumulated through the end of the previous task (momentum 0.1, only the last ~10 batches of task t-1 retained), while z_new = features is computed in train mode with the current batch's statistics. L_new2old = ||D_g(z_new) - z_old||^2 therefore contains a systematic frame-offset component unrelated to representation drift, and the backbone and distiller spend acquisition gradient budget reproducing the stale frame instead of learning the new task. Re-expressing the SAME frozen teacher under the same train-mode batch-statistic regime as the student (a pure inference-side re-parameterization of the same function; the student path, masks, losses, transport and readout untouched) removes the frame-offset component from the anchor error and should recover LEBT-era and newest-task acquisition without weakening retention, which is a different direction from C066 (which changed the student's own BN estimator and collapsed both protocols catastrophically).
- created_utc: 2026-12-26T17:34:32Z  updated_utc: 2026-12-26T23:15:55Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `9c3ca4a67505` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `9c3ca4a67505` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.6848
- deltas: `{"P0": {"d_A_inc": 0.4392023809523877, "d_A_last": 1.4499999999999993, "d_F_last": 1.2200000000000006}, "P3": {"d_A_inc": 0.4393257098508663, "d_A_last": 0.9299999999999997, "d_F_last": -0.370000000000001}}`
- coverage: `{"P0": "7/10", "P3": "10/20"}`
- vector: `{"P0.d_A_inc": 0.4392023809523877, "P0.d_A_last": 1.4499999999999993, "P0.d_F_last": 1.2200000000000006, "P3.d_A_inc": 0.4393257098508663, "P3.d_A_last": 0.9299999999999997, "P3.d_F_last": -0.370000000000001}`

## Failure reason
10ep screening gate failed: P3.d_F_last not > 0 (-0.3700); coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 10/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `9c3ca4a67505` | keep_or_complete | 0.6848 | ALGORITHM_GATE_FAILED | native Executor candidate |


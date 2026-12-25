# Candidate C041

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `F/open_direction: task-agnostic prototype-geometry acquisition objective`  gate_policy: `v3_strict`
- parent: `C015` (C041)  parent_sha: `7dfec3241f23`
- branch: `ar/C041-10ep`  candidate_code_sha: `505a1652de797f3a58b59010db4d696d0961e23e`
- hypothesis: Task-local CE 只对当前任务 local_C 类的随机线性头优化未归一化特征，不惩罚新类特征与旧类原型的角度拥挤，而 canonical acc_tag 是在全部已见类上计算 L2-normalized Mahalanobis 分数的 argmax；这造成 C015 最新任务在 forgetting=0 时仍落后 B0（P0 -2.0、P3 -2.6）及多个薄覆盖任务。C041 假设：在当前特征空间对当前 batch 特征和 detach 的旧类原型均值施加有界、温度归一化的跨集合 log-mean-exp 角度势，可降低跨任务原型拥挤并提高逐任务终态覆盖，而不削弱 LEBT/APG 路由。
- created_utc: 2026-12-25T07:21:55Z  updated_utc: 2026-12-25T16:53:36Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `505a1652de79` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `505a1652de79` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0203
- deltas: `{"P0": {"d_A_inc": 0.5685357142857228, "d_A_last": 1.2099999999999973, "d_F_last": 1.2699999999999996}, "P3": {"d_A_inc": 0.9235241443283257, "d_A_last": 1.7300000000000004, "d_F_last": 0.41999999999999993}}`
- coverage: `{"P0": "7/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.5685357142857228, "P0.d_A_last": 1.2099999999999973, "P0.d_F_last": 1.2699999999999996, "P3.d_A_inc": 0.9235241443283257, "P3.d_A_last": 1.7300000000000004, "P3.d_F_last": 0.41999999999999993}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `505a1652de79` | keep_or_complete | 1.0203 | ALGORITHM_GATE_FAILED | native Executor candidate |


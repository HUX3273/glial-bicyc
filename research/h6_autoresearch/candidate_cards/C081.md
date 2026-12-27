# Candidate C081

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous (training-path anchor metric): spectral-mask-aligned new->old distill`  gate_policy: `v3_strict`
- parent: `C074` (C081)  parent_sha: `3e2b536147e6`
- branch: `ar/C081-10ep`  candidate_code_sha: `b95457ee4e68863215951f566da9d6da7f1b968e`
- hypothesis: On H6-AR's LEBT-active tasks the new-to-old distillation anchor L_new2old = mean_b ||D_g(z_new) - z_old||^2 is measured in the raw Euclidean feature metric over all S modes, while the transport operator D_g(x) = x + (D(x)-x) P_D can only move features where the LEBT D-router mask P_D has mass (eigenvalues in [0.15, 1]). On the plastic majority of modes (M_D ~ floor_D = 0.15) D_g = 0.85x + 0.15 D(x) degenerates to a raw coordinate pin z_new ~ z_old: the Euclidean anchor penalises those directions with full weight even though the LEBT mask itself declares them free, and under-weights the consolidated modes relative to their protection. Measuring the same anchor error in the operator's own PSD spectral metric, L_SPMA = (S / tr P_D) * mean_b [e_b^T P_D e_b] with e = D_g(z_new) - z_old, keeps the scalar anchor dose identical (mean mode weight = 1) and reallocates it in proportion to the operator's reach: consolidated modes are anchored more strongly and the plastic complement is released in proportion to m_j, which should improve new-task acquisition on LEBT-active tasks (the 200ep immediate-accuracy collapse that starts exactly at LEBT onset and deepens with task index) while preserving or improving consolidation.
- created_utc: 2026-12-27T14:14:18Z  updated_utc: 2026-12-27T15:34:58Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `b95457ee4e68` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `b95457ee4e68` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.9217
- deltas: `{"P0": {"d_A_inc": 0.6431031746031834, "d_A_last": 1.259999999999998, "d_F_last": 1.5500000000000007}, "P3": {"d_A_inc": 0.5672738459940447, "d_A_last": 1.0099999999999998, "d_F_last": 0.5}}`
- coverage: `{"P0": "6/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.6431031746031834, "P0.d_A_last": 1.259999999999998, "P0.d_F_last": 1.5500000000000007, "P3.d_A_inc": 0.5672738459940447, "P3.d_A_last": 1.0099999999999998, "P3.d_F_last": 0.5}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 14/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `b95457ee4e68` | keep_or_complete | 0.9217 | ALGORITHM_GATE_FAILED | native Executor candidate |


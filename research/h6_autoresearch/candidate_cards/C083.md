# Candidate C083

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous: training-path anchor-bypass geometry (subspace-selective release)`  gate_policy: `v3_strict`
- parent: `C074` (C083)  parent_sha: `3e2b536147e6`
- branch: `ar/C083-10ep`  candidate_code_sha: `b19f9be15545218b8bad0b6f23497793c8005fe6`
- hypothesis: On H6-AR's LEBT-active tasks the new->old distillation anchor D_g(x) = x + (D(x)-x)P_D has a bypass term (I-P_D) that pins the current-task feature z_new to the previous-frame feature z_old on every mode with M_D < 1 (M_D = 0.15 + 0.85 core + 0.55 bridge lies in ~[0.4, 0.9] on most modes). The pin is useful at short horizon (it stabilises the frame so the transported old-class Gaussians stay valid: C045/C047 removed it and lost P3 retention) but it biases the stationary point of the current task: minimising CE + lambda_bi * ||(z_new - z_old)(I-P_D)||^2 trades current-task separation for frame proximity, and the displacement needed to carve a new task out of a feature space already occupied by 50-95 old classes grows with task index. This is the budget-growing LEBT-era acquisition collapse observed at 200ep (P3 seed0 diagonal t5 -3.2 -> t18 -22.4; P0 t5 -1.2 -> t7 -5.7; B0 flat). A C-class linear head needs at most C-1 directions: releasing the bypass pin only on the current task's online between-class discriminant subspace Q (rank <= C-1, from the live training features and labels) via P_D^rel = P_D + (I-P_D)^{1/2} Q (I-P_D)^{1/2} lets the CE separate the current task using Q exactly as in B0 while the remaining S-(C-1) modes keep the frame pin that carries H6's retention advantage.
- created_utc: 2026-12-27T15:47:44Z  updated_utc: 2026-12-27T17:56:28Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `b19f9be15545` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `b19f9be15545` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0091
- deltas: `{"P0": {"d_A_inc": 0.7471984126984168, "d_A_last": 1.7699999999999996, "d_F_last": 1.6499999999999986}, "P3": {"d_A_inc": 0.7676220420016833, "d_A_last": 1.1999999999999993, "d_F_last": -0.08000000000000007}}`
- coverage: `{"P0": "8/10", "P3": "13/20"}`
- vector: `{"P0.d_A_inc": 0.7471984126984168, "P0.d_A_last": 1.7699999999999996, "P0.d_F_last": 1.6499999999999986, "P3.d_A_inc": 0.7676220420016833, "P3.d_A_last": 1.1999999999999993, "P3.d_F_last": -0.08000000000000007}`

## Failure reason
10ep screening gate failed: P3.d_F_last not > 0 (-0.0800); coverage P3 seed0 13/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `b19f9be15545` | keep_or_complete | 1.0091 | ALGORITHM_GATE_FAILED | native Executor candidate |


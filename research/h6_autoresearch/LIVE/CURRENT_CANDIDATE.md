# Candidate C102

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `metric geometry of the paired backbone-reaching new->old anchor (training-side, `  gate_policy: `v3_strict`
- parent: `C074` (C102)  parent_sha: `3e2b536147e6`
- branch: `ar/C102-10ep`  candidate_code_sha: `33db17df462f68aece479bc28680c5efe02a3f12`
- hypothesis: On LEBT-active tasks H6-AR's only backbone-reaching KD term is the paired new->old anchor L_new2old = mean_b ||D_g(z_new_b) - z_old_b||^2 weighted by lambda_bi = 2.95 and measured in the isotropic Euclidean metric. The frozen teacher batch Z_old has a strongly anisotropic empirical covariance whose scale grows 2-4x along P3 chains (C097/C100 telemetry: teacher feature power 16.4 P0 vs 121.3 P3; parent anchor MSE 2.1 vs 38.4), so coordinate MSE spends the largest anchor penalty on the broad current-task between-class directions where CE needs to move and the least on the narrow directions the canonical normalized readout resolves most sharply. Hypothesis (WCA): measuring the same paired residual in the Mahalanobis metric of the frozen teacher batch distribution, built with the canonical readout covariance transform (shrink 3, correlation-normalised) and trace-normalised to mean eigenvalue 1, releases anchor pressure on the broad current-task directions (acquisition-shaped cells t14/t19, P0 t9) while increasing paired per-instance protection on the narrow complement (retention-shaped cells t8/t13, F_last), at unchanged lambda_bi and unchanged pairing.
- created_utc: None  updated_utc: 2026-12-28T20:03:25Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `33db17df462f` |
| P3_s0 | P3 | 0 | NOT_STARTED | 0 | `` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.1519
- deltas: `{"P0": {"d_A_inc": 0.8535674603174641, "d_A_last": 2.219999999999999, "d_F_last": 1.700000000000001}, "P3": {"d_A_inc": 1.0779364031221625, "d_A_last": 1.1899999999999995, "d_F_last": -0.13000000000000078}}`
- coverage: `{"P0": "8/10", "P3": "13/20"}`
- vector: `{"P0.d_A_inc": 0.8535674603174641, "P0.d_A_last": 2.219999999999999, "P0.d_F_last": 1.700000000000001, "P3.d_A_inc": 1.0779364031221625, "P3.d_A_last": 1.1899999999999995, "P3.d_F_last": -0.13000000000000078}`

## Failure reason
10ep screening gate failed: P3.d_F_last not > 0 (-0.1300); coverage P3 seed0 13/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `33db17df462f` | keep_or_complete | 1.1519 | ALGORITHM_GATE_FAILED | native Executor candidate |


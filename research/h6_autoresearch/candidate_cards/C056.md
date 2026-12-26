# Candidate C056

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous: cycle-closed feature gradient on LEBT new-space cycle (CCFG)`  gate_policy: `v3_strict`
- parent: `C015` (C056)  parent_sha: `7dfec3241f23`
- branch: `ar/C056-10ep`  candidate_code_sha: `7218be86dadeaac8152d015c6e9313711eac375b`
- hypothesis: In H6-AR the new-space cycle residual r_new = A_g(D_g(z_new)) - z_new is computed on live backbone features but its inner map z_old_hat = D_g(z_new) is detached before entering A_g, so L_cycle_new sends gradient only to outer adapter A while live backbone features z_new and inner distiller D receive exactly zero cycle gradient. Live features can therefore drift off the fixed-point manifold of C = A_g o D_g while stored prototypes are placed at A_g(u), creating a frame mismatch between live features and transported prototypes. Removing only the inner detach keeps the forward loss value and every hyperparameter bit-identical while closing the cycle gradient on z_new and D: gradient descent moves z_new toward fixed points A_g(D_g(z)) = z, which contain forward-transported old prototypes A_g(u) whenever D_g(A_g(u)) = u (trained by L_cycle_old), and vanishes identically on cycle-consistent features instead of imposing L_new2old's permanent coordinate pull.
- created_utc: None  updated_utc: 2026-12-26T05:54:24Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `7218be86dade` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `7218be86dade` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.3049
- deltas: `{"P0": {"d_A_inc": 0.18270238095238156, "d_A_last": 0.5599999999999987, "d_F_last": 1.5099999999999998}, "P3": {"d_A_inc": -0.07306914495033112, "d_A_last": -0.1299999999999999, "d_F_last": -0.22000000000000064}}`
- coverage: `{"P0": "7/10", "P3": "9/20"}`
- vector: `{"P0.d_A_inc": 0.18270238095238156, "P0.d_A_last": 0.5599999999999987, "P0.d_F_last": 1.5099999999999998, "P3.d_A_inc": -0.07306914495033112, "P3.d_A_last": -0.1299999999999999, "P3.d_F_last": -0.22000000000000064}`

## Failure reason
10ep screening gate failed: P3.d_A_inc not > 0 (-0.0731); P3.d_A_last not > 0 (-0.1300); P3.d_F_last not > 0 (-0.2200); coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 9/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `7218be86dade` | keep_or_complete | 0.3049 | ALGORITHM_GATE_FAILED | native Executor candidate |


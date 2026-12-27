# Candidate C084

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `transport_composition (direction C): frame-decomposed boundary transport`  gate_policy: `v3_strict`
- parent: `C074` (C084)  parent_sha: `3e2b536147e6`
- branch: `ar/C084-10ep`  candidate_code_sha: `c6455cdf17a3f9c69c1bc4acf73c7c61df342e82`
- hypothesis: At every boundary the stored old-class Gaussians are transported by the routed adapter A_g(x) = x + (A(x)-x)P_A with P_A = U_new diag(M_A) U_new^T and M_A = 0.15 + 0.85 ca_new. On the P_A-closed modes (ca_new <= 0.5, M_A down to 0.15) the adapter displacement is damped to 15%, and the adapter itself is trained only through the routed map, so its output there is (nearly) untrained: the transported prototype follows 0.85x + 0.15(untrained MLP) ~ x and lags the global frame motion. The frame map f_t o f_{t-1}^{-1} is dominated by a global affine motion R_t that the code already fits on current-task pairs (ridge-affine teacher) but uses only as a weak loss anchor. The per-hop lag compounds as prod_u (1 - (1-m)(g_u - 1)) over hops (15 on P3 vs 5 on P0) and grows with the per-hop frame expansion (budget), distorting old-class prototype directions and covariances. Decomposing the transport map into the affine frame carrier carried with unit gain on every mode plus the P_A-routed nonlinear residual, A_g^FDT(x) = R_t(x) + (A(x) - R_t(x)) P_A, removes the under-transport while leaving the training trajectory, masks, D-anchor, cycles and readout untouched.
- created_utc: None  updated_utc: 2026-12-27T17:54:46Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `c6455cdf17a3` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `c6455cdf17a3` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.8013
- deltas: `{"P0": {"d_A_inc": 0.701722222222223, "d_A_last": 1.6199999999999974, "d_F_last": 0.7399999999999984}, "P3": {"d_A_inc": 0.8658677245956667, "d_A_last": 1.540000000000001, "d_F_last": -0.6600000000000001}}`
- coverage: `{"P0": "7/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.701722222222223, "P0.d_A_last": 1.6199999999999974, "P0.d_F_last": 0.7399999999999984, "P3.d_A_inc": 0.8658677245956667, "P3.d_A_last": 1.540000000000001, "P3.d_F_last": -0.6600000000000001}`

## Failure reason
10ep screening gate failed: P3.d_F_last not > 0 (-0.6600); coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `c6455cdf17a3` | keep_or_complete | 0.8013 | ALGORITHM_GATE_FAILED | native Executor candidate |


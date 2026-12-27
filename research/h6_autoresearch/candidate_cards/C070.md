# Candidate C070

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous (open direction): section 5B root-cause repair of the crashed C058 cy`  gate_policy: `v3_strict`
- parent: `C015` (C070)  parent_sha: `7dfec3241f23`
- branch: `ar/C070-10ep`  candidate_code_sha: `b57061efb2afeb7d0c479d3a55c548a4267bf491`
- hypothesis: The boundary A-map refit (bicyc_lebt._adapt_routed) drops the cycle terms of the joint objective (lambda_cycle=2.0) and optimises only current-task pair MSE plus a tiny affine support anchor (weight n_centres/n_pairs ~ 0.01-0.04), so the map that transports every stored old-class Gaussian is unconstrained on the old-class support and the transported prototypes drift in DIRECTION per hop; the canonical L2-normalised correlation-normalised readout consumes only prototype directions, so this drift degrades the cross-task decision competition (dgap < 0 with dtaw > 0) while leaving within-task accuracy intact. Replacing C058's crashed raw-coordinate cycle-closure penalty by the exact scale-free angular closure L_GACC = w * mean_c [1 - cos(D_g(A_g(mu_c)), mu_c)] with the frozen task-trained routed distiller D_g and w = lambda_cycle / lambda_bi closes the radial descent path identically (the loss is invariant to positive rescaling of the distiller output and its gradient is orthogonal to that output) and pins transported prototype directions onto the distiller-consistent rays, lifting the thin retention/competition cells without the coverage collapse of dose/anchor interventions.
- created_utc: None  updated_utc: 2026-12-27T00:44:55Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `b57061efb2af` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `b57061efb2af` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.9159
- deltas: `{"P0": {"d_A_inc": 0.4209960317460322, "d_A_last": 1.3099999999999987, "d_F_last": 1.3500000000000014}, "P3": {"d_A_inc": 0.7845565799010075, "d_A_last": 1.5899999999999999, "d_F_last": 0.03999999999999915}}`
- coverage: `{"P0": "6/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.4209960317460322, "P0.d_A_last": 1.3099999999999987, "P0.d_F_last": 1.3500000000000014, "P3.d_A_inc": 0.7845565799010075, "P3.d_A_last": 1.5899999999999999, "P3.d_F_last": 0.03999999999999915}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 14/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `b57061efb2af` | keep_or_complete | 0.9159 | ALGORITHM_GATE_FAILED | native Executor candidate |


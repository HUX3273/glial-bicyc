# Candidate C057

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `Direction A (followed): boundary-local A-map dynamics / optimizer-state continui`  gate_policy: `v3_strict`
- parent: `C015` (C057)  parent_sha: `7dfec3241f23`
- branch: `ar/C057-10ep`  candidate_code_sha: `123d95c8bcf114d537735dbd6198d316a260dcdf`
- hypothesis: The boundary-local A-map refit is the only optimization phase in H6-AR whose learning-rate schedule is not horizon-relative: bicyc.Appr.get_adapter_optimizer hard-codes MultiStepLR milestones (30, 60, 90), which equal 0.3/0.6/0.9 of the 200-episode boundary horizon (200//2 = 100) written as absolute epoch numbers. Because the boundary refit runs H = nepochs//2 epochs, the milestones are never reached at 10ep (H=5) or 30ep (H=15): the refit runs at constant lr 0.01 with fresh momentum 0.9 for 95/285 steps on P0 (45/135 on P3) directly after the backbone has annealed to 1e-5, applying an integrated LR of 1.5x the entire backbone task's integrated LR at 10/30ep versus 0.5x at 200ep (a 3x budget-dependent boundary dose). The over-driven, unannealed refit moves the adapter off the jointly trained map (which balanced MSE with cycle consistency and old-prototype geometry) and applies a high-LR momentum iterate to every stored old-class Gaussian at every boundary; the resulting per-hop transport drift compounds with the number of boundaries (P3 19 vs P0 9; per-hop covariance trace factor 1.092 P0 vs 1.100 P3) and produces the 30ep retention loss (C015 30ep P0 F_last -0.43 / cov 5/10; P3 cov 13/20 with early-task erosion). Making the boundary refit schedule horizon-relative with the backbone's own fractional convention removes the 3x budget discontinuity, restores an annealed boundary map at 10/30ep, leaves the 200ep trajectory bit-identical, and improves long-horizon old-task retention without touching acquisition.
- created_utc: 2026-12-26T05:55:21Z  updated_utc: 2026-12-26T07:01:11Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `123d95c8bcf1` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `123d95c8bcf1` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: -2.7848
- deltas: `{"P0": {"d_A_inc": -0.5521944444444387, "d_A_last": 0.129999999999999, "d_F_last": -1.2300000000000004}, "P3": {"d_A_inc": -2.7464960740583777, "d_A_last": -1.29, "d_F_last": -11.020000000000001}}`
- coverage: `{"P0": "5/10", "P3": "8/20"}`
- vector: `{"P0.d_A_inc": -0.5521944444444387, "P0.d_A_last": 0.129999999999999, "P0.d_F_last": -1.2300000000000004, "P3.d_A_inc": -2.7464960740583777, "P3.d_A_last": -1.29, "P3.d_F_last": -11.020000000000001}`

## Failure reason
10ep screening gate failed: P0.d_A_inc not > 0 (-0.5522); P0.d_F_last not > 0 (-1.2300); P3.d_A_inc not > 0 (-2.7465); P3.d_A_last not > 0 (-1.2900); P3.d_F_last not > 0 (-11.0200)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `123d95c8bcf1` | keep_or_complete | -2.7848 | ALGORITHM_GATE_FAILED | native Executor candidate |


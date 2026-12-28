# Candidate C093

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `manual research MR-20261228T092122Z-794da3: DABC dominance-aware block clipping `  gate_policy: `v3_strict`
- parent: `C074` (C093)  parent_sha: `3e2b536147e6`
- branch: `ar/C093-10ep`  candidate_code_sha: `a951d35178dbac8d5bd0c2b079936d4b230e1f2d`
- hypothesis: H6-AR's single global L2 gradient clip over the concatenated shared block (model + criterion) and private block (distiller + adapter) couples the two blocks: on P3 late tasks private KD gradients dominate the norm (private > shared on ~95% of profile rows), so the shared representation's update budget is scaled to ~0.25-0.5 post-clip norm and immediate acquisition is starved. Reallocating the same global trust-region bound only when the private block dominates (equal 1/sqrt(2) block radii) restores the shared update budget without increasing the total step budget, while falling back to the exact parent global clip whenever the shared block dominates or the combined norm is inside the ball.
- created_utc: 2026-12-28T11:07:55Z  updated_utc: 2026-12-28T13:07:34Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `a951d35178db` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `a951d35178db` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: -1.3750
- deltas: `{"P0": {"d_A_inc": -1.9737420634920646, "d_A_last": -2.3200000000000003, "d_F_last": 0.3800000000000008}, "P3": {"d_A_inc": -3.196367534340446, "d_A_last": -2.4299999999999997, "d_F_last": 1.2899999999999991}}`
- coverage: `{"P0": "1/10", "P3": "6/20"}`
- vector: `{"P0.d_A_inc": -1.9737420634920646, "P0.d_A_last": -2.3200000000000003, "P0.d_F_last": 0.3800000000000008, "P3.d_A_inc": -3.196367534340446, "P3.d_A_last": -2.4299999999999997, "P3.d_F_last": 1.2899999999999991}`

## Failure reason
10ep screening gate failed: P0.d_A_inc not > 0 (-1.9737); P0.d_A_last not > 0 (-2.3200); P3.d_A_inc not > 0 (-3.1964); P3.d_A_last not > 0 (-2.4300); coverage P0 seed0 1/10 < 8/10 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `a951d35178db` | keep_or_complete | -1.3750 | ALGORITHM_GATE_FAILED | native Executor candidate |


# Candidate C059

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `Autonomous (cross-task prototype interference in boundary transport map geometry`  gate_policy: `v3_strict`
- parent: `C015` (C059)  parent_sha: `7dfec3241f23`
- branch: `ar/C059-10ep`  candidate_code_sha: `098e865b1b19b8a2aa53cd553d409bbaf7559455`
- hypothesis: Cross-task prototype interference (worsening tag-minus-taw gap relative to B0, which cancels C015's positive within-task taw gains on failing tasks such as P0 t5/t7/t8/t9 and P3 t8/t13/t14/t19) arises in part because the boundary adapter refit constrains A_g pointwise only on narrow current-task pairs, leaving the relative Gram shape of the stored old-prototype constellation warped off pair support as it is composed across boundaries. Adding a gauge-free (exactly invariant to global translation, orthogonal rotation and global scale) centered trace-normalized Gram shape penalty w*||G(A_map(M)) - G(M)||_F^2 / ||G(M)||_F^2 with a single fixed weight w=2.0 to boundary refit constrains only anisotropic off-support shape deformation of the deployed transport map, without opposing global frame tracking, without touching backbone losses/gradients, QMC moment writes, optimizer schedule, masks or readout state. This reduces cross-task interference while preserving C015's within-task separability gains and improves terminal coverage on both P0 and P3 under one shared configuration.
- created_utc: 2026-12-26T09:31:46Z  updated_utc: 2026-12-26T11:26:00Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `098e865b1b19` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `098e865b1b19` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.7767
- deltas: `{"P0": {"d_A_inc": 0.3642698412698486, "d_A_last": 1.2300000000000004, "d_F_last": 1.3399999999999999}, "P3": {"d_A_inc": 0.6456576073994817, "d_A_last": 1.4700000000000006, "d_F_last": -0.39000000000000057}}`
- coverage: `{"P0": "6/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.3642698412698486, "P0.d_A_last": 1.2300000000000004, "P0.d_F_last": 1.3399999999999999, "P3.d_A_inc": 0.6456576073994817, "P3.d_A_last": 1.4700000000000006, "P3.d_F_last": -0.39000000000000057}`

## Failure reason
10ep screening gate failed: P3.d_F_last not > 0 (-0.3900); coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `098e865b1b19` | keep_or_complete | 0.7767 | ALGORITHM_GATE_FAILED | native Executor candidate |


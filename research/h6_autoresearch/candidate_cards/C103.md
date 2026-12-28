# Candidate C103

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `affine_support_anchor`  gate_policy: `v3_strict`
- parent: `C074` (C103)  parent_sha: `3e2b536147e6`
- branch: `ar/C103-10ep`  candidate_code_sha: `af0f3e6c171b0929b9eb5e330b6021d13c405520`
- hypothesis: H6-AR's only backbone-reaching KD term, the paired coordinate anchor L_new2old = mean_b ||D_g(z_new_b) - z_old_b||^2, protects raw feature coordinates that the scale-invariant canonical readout never consumes, and its unnormalised Euclidean dose grows along the chain (teacher feature power 2.16x P0 / 4.13x P3; anchor MSE 2.10 vs 38.36), crowding out acquisition. Replacing the coordinate target by a per-instance decision-margin anchor that requires D_g(z_new) to keep the same old-class argmin decision as the frozen teacher response z_old under the stored readout statistics, with a fixed margin, preserves exactly the decision invariant retention needs, is scale-invariant by construction, keeps the load-bearing per-instance pairing, and frees the radial/coordinate KD budget for acquisition and long-horizon coverage.
- created_utc: 2026-12-28T20:59:26Z  updated_utc: 2026-12-28T21:57:44Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | COMPLETED | 1 | `af0f3e6c171b` |
| P3_s0 | P3 | 0 | COMPLETED | 1 | `af0f3e6c171b` |

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `af0f3e6c171b` | keep_or_complete | 0.1250 | ALGORITHM_GATE_FAILED | native Executor candidate |


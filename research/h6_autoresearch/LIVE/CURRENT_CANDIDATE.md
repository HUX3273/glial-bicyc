# Candidate C119

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `transport_composition (hint, binding false) -> pivot: anchor influence shape on `  gate_policy: `v4_dual_channel`
- parent: `C074` (C119)  parent_sha: `3e2b536147e6`
- branch: `harness/C119-8dd3d15f`  candidate_code_sha: `8dd3d15f5e3d5a8f259b492520c6e1388ffc147a`
- hypothesis: The H6-AR backbone-reaching anchor L_new2old = mean_i ||D_g(z_new_i) - z_old_i||^2 has a linear (MSE) influence function in the residual norm, so a heavy tail of large-residual current-task samples dominates the batch anchor gradient; those samples are exactly the acquisition-conflict samples whose new-model features deviate most from the frozen old frame, and their unbounded pull is the channel by which the anchor's equal-dimension sufficiency conflict drives the 200ep diagonal collapse on LEBT-active tasks. Replacing the linear influence by a concave, monotone, scale-free Huberized surrogate rho(r) = 2*kappa*s^2*(sqrt(1 + r/(kappa*s^2)) - 1) with detached batch scale s^2 = mean_i r_i and fixed kappa = 4 keeps the parent MSE dose on the bulk (samples with r <= mean(r) keep gradient weight >= 0.894) while capping the per-sample influence at 2*sqrt(kappa) times the RMS residual, reducing the acquisition tax of the anchor on LEBT-active tasks without giving up its retention protection across P0 and P3 and at every budget.
- created_utc: 2026-12-29T16:18:34Z  updated_utc: 2026-12-29T17:40:11Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `8dd3d15f5e3d` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `8dd3d15f5e3d` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.1965
- deltas: `{"P0": {"d_A_inc": 0.7164563492063607, "d_A_last": 1.7099999999999973, "d_F_last": 1.5999999999999996}, "P3": {"d_A_inc": 0.9426577058991903, "d_A_last": 1.6600000000000001, "d_F_last": 0.5499999999999989}}`
- coverage: `{"P0": "7/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.7164563492063607, "P0.d_A_last": 1.7099999999999973, "P0.d_F_last": 1.5999999999999996, "P3.d_A_inc": 0.9426577058991903, "P3.d_A_last": 1.6600000000000001, "P3.d_F_last": 0.5499999999999989}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `8dd3d15f5e3d` | keep_or_complete | 1.1965 | ALGORITHM_GATE_FAILED | native Executor candidate |


# Candidate C097

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `feature-scale gauge of the stability anchor (acquisition-side, training dynamics`  gate_policy: `v3_strict`
- parent: `C074` (C097)  parent_sha: `3e2b536147e6`
- branch: `ar/C097-10ep`  candidate_code_sha: `ff3b4d0e093d71e6799f605802d3e44504ee87c5`
- hypothesis: The H6-AR new->old anchor L_new2old = MSE(D_g(z_new), z_old) is a raw-coordinate MSE weighted by the frozen lambda_bi=2.95, while the canonical readout (L2-normalised prototypes and queries) and the CE term are invariant to a global positive rescaling of the feature frame (the anchor scales as alpha^2). The stored old-class statistics are dilated ~1.09-1.15x per LEBT hop (P3 10ep: mean within-class energy 160.79 at t5 -> 1078.25 at t19, 6.7x over 14 hops), so the anchor's stiffness relative to CE grows with the accumulated feature-scale gauge, and much more on P3 (15 LEBT hops) than on P0 (5 hops). This gauge drift over-constrains late tasks (P0 t9, P3 t14/t19 acquisition deficits and the long-horizon late-task acquisition collapse). Expressing the anchor in feature-scale-relative units with a run-fixed reference captured at the first routed batch (f_t = min(1, s_ref^2/s_t^2), s_t^2 = frozen teacher batch feature power) restores a gauge-invariant, protocol-generic stability/plasticity balance.
- created_utc: 2026-12-28T14:47:34Z  updated_utc: 2026-12-28T16:19:25Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `ff3b4d0e093d` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `ff3b4d0e093d` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.2278
- deltas: `{"P0": {"d_A_inc": 0.7235873015873082, "d_A_last": 1.6699999999999982, "d_F_last": 1.4899999999999984}, "P3": {"d_A_inc": 1.0532986597166207, "d_A_last": 1.9600000000000009, "d_F_last": 0.46999999999999886}}`
- coverage: `{"P0": "7/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.7235873015873082, "P0.d_A_last": 1.6699999999999982, "P0.d_F_last": 1.4899999999999984, "P3.d_A_inc": 1.0532986597166207, "P3.d_A_last": 1.9600000000000009, "P3.d_F_last": 0.46999999999999886}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `ff3b4d0e093d` | keep_or_complete | 1.2278 | ALGORITHM_GATE_FAILED | native Executor candidate |


# Candidate C099

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `manual research MR-20261228T151336Z-aabfdb: CE/KD directional conflict at the sh`  gate_policy: `v3_strict`
- parent: `C074` (C099)  parent_sha: `3e2b536147e6`
- branch: `ar/C099-10ep`  candidate_code_sha: `6a7d402fc6188e788eda54839644c934d500e605`
- hypothesis: The routed CE gradient g_CE = dL_CE/dz (APG plastic channel) and the identity-path KD gradient g_KD = dL_KD/dz (only L_new2old reaches the backbone in H6-AR) meet additively at the shared 64-D feature tensor. On LEBT-active tasks the KD feature-gradient norm dominates CE by roughly 8-12x (C089 probes). When <g_CE,g_KD> < 0 the raw sum partially cancels descent directions for one or both objectives: KD can cancel useful CE descent on under-acquisition tasks (P3 t14/t19, P0 t9) and CE can cancel KD's retention descent on relative-erosion tasks (P3 t8/t13). Replacing a conflicting sum by the minimum-norm convex combination (two-objective MGDA direction) rescaled to the original combined-norm budget gives a common first-order descent direction (<g_new,g_c> >= 0 and <g_new,g_k> >= 0) without changing private/classifier parameter gradients, losses, weights, masks, state transport, readout or the global clip; non-conflicting batches are an exact identity. This arbitration is parameter-free and protocol-generic, so it should address both I (own-task acquisition) and R (relative retention) failure families identified by the manual research.
- created_utc: 2026-12-28T16:24:47Z  updated_utc: 2026-12-28T17:57:41Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `6a7d402fc618` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `6a7d402fc618` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.1413
- deltas: `{"P0": {"d_A_inc": 0.1959801587301655, "d_A_last": 1.5399999999999991, "d_F_last": 1.950000000000001}, "P3": {"d_A_inc": 0.9118555497220378, "d_A_last": 1.9100000000000001, "d_F_last": 0.33999999999999986}}`
- coverage: `{"P0": "6/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.1959801587301655, "P0.d_A_last": 1.5399999999999991, "P0.d_F_last": 1.950000000000001, "P3.d_A_inc": 0.9118555497220378, "P3.d_A_last": 1.9100000000000001, "P3.d_F_last": 0.33999999999999986}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `6a7d402fc618` | keep_or_complete | 1.1413 | ALGORITHM_GATE_FAILED | native Executor candidate |


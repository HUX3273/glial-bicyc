# Candidate C025

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `a_map_continuity`  gate_policy: `v3_strict`
- parent: `C015` (C025)  parent_sha: `7dfec3241f23`
- branch: `ar/C025-10ep`  candidate_code_sha: `b9678c46573e6a572f5d1bfbaf1c94dea37386dc`
- hypothesis: C005's unconditional A-map momentum carry and C020's scalar-gated carry both failed because a direction-uniform transported velocity acts on every feature direction, including well-protected old-class directions. C025 transports only the support-released component of the terminal A-map SGD momentum: the C015 complement projector S_c=I-Q diag(c) Q^T is a PSD contraction that is near identity on weakly supported directions and near zero on well-protected old directions. Carrying v_carried=S_c v preserves beneficial optimizer continuity exactly where the previous velocity cannot harm well-kept old classes while discarding the velocity components that would drag protected old Gaussians, improving terminal task coverage without a global plasticity/retention trade.
- created_utc: 2026-12-24T02:21:23Z  updated_utc: 2026-12-24T03:22:46Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `b9678c46573e` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `b9678c46573e` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0294
- deltas: `{"P0": {"d_A_inc": 0.4582103174603205, "d_A_last": 1.3499999999999979, "d_F_last": 1.67}, "P3": {"d_A_inc": 0.8581430318907124, "d_A_last": 1.5, "d_F_last": 0.33999999999999986}}`
- coverage: `{"P0": "6/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.4582103174603205, "P0.d_A_last": 1.3499999999999979, "P0.d_F_last": 1.67, "P3.d_A_inc": 0.8581430318907124, "P3.d_A_last": 1.5, "P3.d_F_last": 0.33999999999999986}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 14/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `b9678c46573e` | keep_or_complete | 1.0294 | ALGORITHM_GATE_FAILED | native Executor candidate |


# Candidate C033

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `D/lebt_temporal_geometry: boundary-covariant C_slow transport`  gate_policy: `v3_strict`
- parent: `C015` (C033)  parent_sha: `7dfec3241f23`
- branch: `ar/C033-10ep`  candidate_code_sha: `696e31158e54846dc65f31251bd2b582de1203c1`
- hypothesis: LEBT's persistent C_slow should be transported into the current feature frame before it is blended with current within-class scatter. A deterministic QMC second-moment pushforward using the current boundary adapter's centre Jacobians can reduce coordinate-composition error and improve old-task terminal retention without altering C015's plasticity mechanisms.
- created_utc: 2026-12-24T11:14:16Z  updated_utc: 2026-12-24T12:30:22Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `696e31158e54` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `696e31158e54` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0823
- deltas: `{"P0": {"d_A_inc": 0.518976190476188, "d_A_last": 1.4899999999999984, "d_F_last": 1.75}, "P3": {"d_A_inc": 0.9049097528718306, "d_A_last": 1.5, "d_F_last": 0.33000000000000007}}`
- coverage: `{"P0": "8/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.518976190476188, "P0.d_A_last": 1.4899999999999984, "P0.d_F_last": 1.75, "P3.d_A_inc": 0.9049097528718306, "P3.d_A_last": 1.5, "P3.d_F_last": 0.33000000000000007}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 14/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `696e31158e54` | keep_or_complete | 1.0823 | ALGORITHM_GATE_FAILED | native Executor candidate |


# Candidate C109

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `manual_research: strict manual target C101 H6-AR-SCC (Symmetric Conflict-Compone`  gate_policy: `v3_strict`
- parent: `C074` (C109)  parent_sha: `3e2b536147e6`
- branch: `ar/C109-10ep`  candidate_code_sha: `fb8c6940be1fbfbb8638206e83d233ab4d0f524a`
- hypothesis: H6-AR composes its only two backbone-reaching objectives at the shared 64-D feature tensor as the APG-routed CE gradient g_c = P^T dL_CE/d(Pz) and the identity-path KD gradient g_k = dL_new2old/dz. C099's norm-preserving minimum-norm convex combination reweights CE/KD by their gradient-norm ratio, producing a protocol-dependent mixture coefficient that damaged P0 acquisition. The actionable defect is instead the mutually opposing component of each gradient: removing only those opposing components symmetrically from both objectives, without any norm-ratio convex coefficient, and rescaling the sum to the original ||g_c+g_k|| removes destructive cancellation while preserving each objective's non-conflicting contribution and the shared-feature gradient budget; near-antiparallel or degenerate inputs fail closed to the original sum. This is the strict manual target H6-AR-SCC from branch candidate/H6-AR-SymmetricConflict @ 57dd9d829f077b90cc83b89af66510c5b863b66c, config H6-AR-SCC, module src/approach/h6_symmetric_conflict.py, telemetry h6_symmetric_conflict.
- created_utc: 2026-12-29T05:12:21Z  updated_utc: 2026-12-29T06:33:21Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `fb8c6940be1f` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `fb8c6940be1f` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.1362
- deltas: `{"P0": {"d_A_inc": 0.6897500000000072, "d_A_last": 1.6699999999999982, "d_F_last": 1.5299999999999994}, "P3": {"d_A_inc": 0.947511685768653, "d_A_last": 1.5, "d_F_last": 0.47999999999999865}}`
- coverage: `{"P0": "8/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.6897500000000072, "P0.d_A_last": 1.6699999999999982, "P0.d_F_last": 1.5299999999999994, "P3.d_A_inc": 0.947511685768653, "P3.d_A_last": 1.5, "P3.d_F_last": 0.47999999999999865}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 14/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `fb8c6940be1f` | keep_or_complete | 1.1362 | ALGORITHM_GATE_FAILED | native Executor candidate |


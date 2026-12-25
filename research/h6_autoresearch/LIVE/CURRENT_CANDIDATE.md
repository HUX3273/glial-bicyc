# Candidate C038

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `C/transport_composition: target-residual augmented QMC Gaussian closure (RACE)`  gate_policy: `v3_strict`
- parent: `C015` (C038)  parent_sha: `7dfec3241f23`
- branch: `ar/C038-10ep`  candidate_code_sha: `e15c7d1de77ac4e04d2696d5739d369c924338f6`
- hypothesis: A bounded correction from the final raw adapter's residual against current new-backbone targets can improve old-class Gaussian transport while preserving QMC-GC's nonlinear mapped support. A quarter residual mean shift and PSD, retained-top-r-trace-preserving covariance augmentation should reduce terminal old-task drift without modifying plasticity or the readout.
- created_utc: 2026-12-25T03:34:22Z  updated_utc: 2026-12-25T04:56:42Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `e15c7d1de77a` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `e15c7d1de77a` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.8210
- deltas: `{"P0": {"d_A_inc": 0.32132539682540084, "d_A_last": 1.1600000000000001, "d_F_last": 1.120000000000001}, "P3": {"d_A_inc": 0.8044937397913401, "d_A_last": 1.42, "d_F_last": 0.09999999999999964}}`
- coverage: `{"P0": "8/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.32132539682540084, "P0.d_A_last": 1.1600000000000001, "P0.d_F_last": 1.120000000000001, "P3.d_A_inc": 0.8044937397913401, "P3.d_A_last": 1.42, "P3.d_F_last": 0.09999999999999964}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `e15c7d1de77a` | keep_or_complete | 0.8210 | ALGORITHM_GATE_FAILED | native Executor candidate |


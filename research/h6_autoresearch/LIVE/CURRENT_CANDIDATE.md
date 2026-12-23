# Candidate C016

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `transport_composition`  gate_policy: `v3_strict`
- parent: `C015` (C016)  parent_sha: `7dfec3241f23`
- branch: `ar/C016-10ep`  candidate_code_sha: `1bb0b11cc14f75e7fe03ae6ace0679b1cccb4a23`
- hypothesis: The deployed per-class normalized Mahalanobis readout is exactly invariant to a positive scalar covariance multiple, so repeated QMC-GC closure can accumulate scalar covariance-scale drift as an unobservable gauge artifact that nevertheless feeds an enlarged sampling cloud into the nonlinear A_g map at the next boundary. Holding each old class's covariance trace fixed at its birth value for the covariance passed to the next closure should reduce accumulated transport feedback and old-class decision drift, improving terminal coverage while leaving stored readout/LEBT/APG covariance shapes and current-task plasticity untouched.
- created_utc: 2026-12-23T12:21:35Z  updated_utc: 2026-12-23T13:16:39Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `1bb0b11cc14f` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `1bb0b11cc14f` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.8031
- deltas: `{"P0": {"d_A_inc": 0.2166706349206322, "d_A_last": 1.2399999999999984, "d_F_last": 0.8100000000000005}, "P3": {"d_A_inc": 0.34210429096187767, "d_A_last": 0.9299999999999997, "d_F_last": 1.2799999999999994}}`
- coverage: `{"P0": "7/10", "P3": "12/20"}`
- vector: `{"P0.d_A_inc": 0.2166706349206322, "P0.d_A_last": 1.2399999999999984, "P0.d_F_last": 0.8100000000000005, "P3.d_A_inc": 0.34210429096187767, "P3.d_A_last": 0.9299999999999997, "P3.d_F_last": 1.2799999999999994}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 12/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `1bb0b11cc14f` | keep_or_complete | 0.8031 | ALGORITHM_GATE_FAILED | native Executor candidate |


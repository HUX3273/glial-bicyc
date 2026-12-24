# Candidate C032

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `C/transport_composition: synchronous raw-moment closure`  gate_policy: `v3_strict`
- parent: `C015` (C032)  parent_sha: `7dfec3241f23`
- branch: `ar/C032-10ep`  candidate_code_sha: `bfb30903025057e1a1683ecf45e2d8ba07811b37`
- hypothesis: Pre-onset QMC-GC transports means and covariances but leaves covs_raw at stale coordinates, causing later LEBT Fisher and C_slow computations to mix current means with stale within-class scatter. Writing exactly the unbiased covariance of the same transported cloud into covs_raw should restore a coherent sufficient-statistic tuple and improve terminal retention without suppressing plasticity. This is a falsifiable mechanism hypothesis, not a demonstrated accuracy claim.
- created_utc: 2026-12-24T09:52:18Z  updated_utc: 2026-12-24T11:14:13Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `bfb309030250` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `bfb309030250` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0980
- deltas: `{"P0": {"d_A_inc": 0.5541468253968276, "d_A_last": 1.4800000000000004, "d_F_last": 1.6300000000000008}, "P3": {"d_A_inc": 1.0538770358898084, "d_A_last": 1.6099999999999994, "d_F_last": 0.2599999999999998}}`
- coverage: `{"P0": "7/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.5541468253968276, "P0.d_A_last": 1.4800000000000004, "P0.d_F_last": 1.6300000000000008, "P3.d_A_inc": 1.0538770358898084, "P3.d_A_last": 1.6099999999999994, "P3.d_F_last": 0.2599999999999998}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `bfb309030250` | keep_or_complete | 1.0980 | ALGORITHM_GATE_FAILED | native Executor candidate |


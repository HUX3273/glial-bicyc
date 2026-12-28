# Candidate C098

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `gauge consistency of the APG separability exposure gate (retention/protection-si`  gate_policy: `v3_strict`
- parent: `C074` (C098)  parent_sha: `3e2b536147e6`
- branch: `ar/C098-10ep`  candidate_code_sha: `fbae807f5fd4b33413646c89dcd9d861bb7494e1`
- hypothesis: The H6-AR APG exposure gate (exposure_gain = 1/(1+sep_loss), multiplying apg_old_proj inside the composite APG operator) is specified in mixed feature-scale gauges: amap_separability_loss compares the post-transport between-class scatter sbn with the pre-transport within-class scatter sw, so the ~1.09-1.15x/hop transport dilation inflates r_after = sbn/(sbn+sw) by the gauge factor and clips sep_loss to 0. The gate that should release APG old-class protection when the transport damages separability is therefore silently disabled at late tasks (observed exposure_gain = 1.0 while P3 stored SNR falls 0.666 -> 0.422). Evaluating both ratios in a common gauge (transported within-class scatter sw' in the post-transport denominator) makes sep_loss exactly invariant to pure dilation and sensitive to the true SNR loss, restoring the gate along the chain.
- created_utc: None  updated_utc: 2026-12-28T16:23:24Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `fbae807f5fd4` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `fbae807f5fd4` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.2552
- deltas: `{"P0": {"d_A_inc": 0.7602380952380976, "d_A_last": 1.9499999999999993, "d_F_last": 1.7599999999999998}, "P3": {"d_A_inc": 0.9109544235434335, "d_A_last": 1.6300000000000008, "d_F_last": 0.5199999999999996}}`
- coverage: `{"P0": "8/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.7602380952380976, "P0.d_A_last": 1.9499999999999993, "P0.d_F_last": 1.7599999999999998, "P3.d_A_inc": 0.9109544235434335, "P3.d_A_last": 1.6300000000000008, "P3.d_F_last": 0.5199999999999996}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `fbae807f5fd4` | keep_or_complete | 1.2552 | ALGORITHM_GATE_FAILED | native Executor candidate |


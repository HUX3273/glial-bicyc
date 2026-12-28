# Candidate C086

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous: drift-triggered APG operator refresh (same-probe frame-motion chord `  gate_policy: `v3_strict`
- parent: `C074` (C086)  parent_sha: `3e2b536147e6`
- branch: `ar/C086-10ep`  candidate_code_sha: `2b3ac986702e29df05493e704b8df0554a241a06`
- hypothesis: The APG plastic-channel operator P = (I + beta K)^(-1/2) + free_gain F(K) is rebuilt from the accumulated activity covariance K only on a fixed 10-batch cadence while the 64-D feature frame drifts during training. Between rebuilds the shield direction U_topk and the metric (I + beta K)^(-1/2) describe an older iterate, not the batch whose CE gradient is being routed; on P3 (19 boundaries, 15 LEBT-routed, longer chain and larger accumulated frame motion) the operator is more often stale than on P0. The repository carries a DriftAdaptiveRefresher and a use_drift_refresh switch that have no caller in src/ (dead code). Measuring the same-probe frame-motion chord drift d_b = mean_i ||normalize(f_theta(x_probe)) - normalize(f_theta_ref(x_probe))|| on a fixed task probe and rebuilding P when the accumulated drift since the last rebuild crosses a threshold (after a min-step guard, bounded by max steps) keeps the plastic-channel operator aligned with the current frame without touching the APG state law, the support prior, the routing equation, the losses, the LEBT routers or the readout.
- created_utc: None  updated_utc: 2026-12-28T00:02:05Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `2b3ac986702e` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `2b3ac986702e` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.2345
- deltas: `{"P0": {"d_A_inc": 0.7565992063492146, "d_A_last": 1.8900000000000006, "d_F_last": 1.6399999999999988}, "P3": {"d_A_inc": 1.0005046695650428, "d_A_last": 1.6799999999999997, "d_F_last": 0.4399999999999995}}`
- coverage: `{"P0": "8/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.7565992063492146, "P0.d_A_last": 1.8900000000000006, "P0.d_F_last": 1.6399999999999988, "P3.d_A_inc": 1.0005046695650428, "P3.d_A_last": 1.6799999999999997, "P3.d_F_last": 0.4399999999999995}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `2b3ac986702e` | keep_or_complete | 1.2345 | ALGORITHM_GATE_FAILED | native Executor candidate |


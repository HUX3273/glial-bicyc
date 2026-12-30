# Candidate C126

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `newborn readout metric conditioning: precision-conditioning tempering of the new`  gate_policy: `v4_dual_channel`
- parent: `C122` (C126)  parent_sha: `4befe30fe9cf`
- branch: `harness/C126-1265d30c`  candidate_code_sha: `db16338d501bbac1f4f08fe79c2b2ec1fb70663d`
- hypothesis: The C122 lineage passes 10ep/30ep and fails the 200ep two-seed gate on a newborn-task acquisition collapse: the diagonal accuracy of each LEBT-active task falls with hop count (C122 200ep P3 s0 t5 -2.0 -> t18 -19.6; P0 s0 t5 -1.1 -> t9 -4.3), row-mean accuracy is conserved, old-task retention improves, and a task's own accuracy recovers one boundary later (t15 45.8 -> 60.4, t16 49.4 -> 60.4, t18 42.2 -> 51.0). The canonical readout precision P_c = inv(norm_cov(shrink_cov(cov_c, 3))) is built from a correlation matrix C_c (unit diagonal, trace S=64), so tr(P_c)/S = mean_i 1/lambda_i(C_c) >= 1 with equality iff C_c = I; an anisotropic covariance therefore gives a sharpened metric whose trace exceeds S, and the correct-class query score E[q_c(u)] = tr(P_c Sigma_query) carries a systematic self-score handicap proportional to tr(P_c)/S - 1 in the argmin competition against milder classes. Newborn classes are the most anisotropic cohort at 200ep (their covariance is estimated once from the current model's memorised training features; C074 200ep telemetry shows stored covariance condition numbers 300-720, median 395 at 5 newborn classes falling to 80 at 95 classes as classes age through the transport map), so the newborn cohort is handicapped at birth and the handicap relaxes one boundary later - which is the linear-in-hop newborn diagonal collapse and its one-hop recovery.
- created_utc: None  updated_utc: 2026-12-30T10:35:16Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 9 | `db16338d501b` |
| P3_s0 | P3 | 0 | ARCHIVED | 9 | `db16338d501b` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.5673
- deltas: `{"P0": {"d_A_inc": -1.1396349206349186, "d_A_last": 0.10999999999999943, "d_F_last": 5.0200000000000005}, "P3": {"d_A_inc": -0.42650252933341193, "d_A_last": 0.4500000000000002, "d_F_last": 5.39}}`
- coverage: `{"P0": "5/10", "P3": "12/20"}`
- vector: `{"P0.d_A_inc": -1.1396349206349186, "P0.d_A_last": 0.10999999999999943, "P0.d_F_last": 5.0200000000000005, "P3.d_A_inc": -0.42650252933341193, "P3.d_A_last": 0.4500000000000002, "P3.d_F_last": 5.39}`

## Failure reason
10ep screening gate failed: P0.d_A_inc not > 0 (-1.1396); P3.d_A_inc not > 0 (-0.4265); coverage P0 seed0 5/10 < 8/10 (80%); coverage P3 seed0 12/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 9 | `db16338d501b` | keep_or_complete | 1.5673 | ALGORITHM_GATE_FAILED | native Executor candidate |


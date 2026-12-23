# Candidate C011

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `transport_composition`  gate_policy: `v3_strict`
- parent: `C009` (C011)  parent_sha: `5fac8b01e595`
- branch: `ar/C011-10ep`  candidate_code_sha: `65fee95bb5325aa1ebcc91593894e1c94230e8cc`
- hypothesis: Repeated QMC-GC Gaussian moment closure discards the dominant signed third-moment (skew) residual produced by each nonlinear boundary A-map, so composition error and old-class decision drift accumulate with hop count; carrying that bounded skew residual into the next deterministic Gaussian cloud with a moment-preserving Cornish-Fisher correction reduces old-class terminal drift and increases P0/P3 coverage without damaging the six signed deltas.
- created_utc: 2026-12-23T05:58:47Z  updated_utc: 2026-12-23T06:44:20Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `65fee95bb532` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `65fee95bb532` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.1004
- deltas: `{"P0": {"d_A_inc": 0.4292817460317444, "d_A_last": 1.2999999999999972, "d_F_last": 1.7300000000000004}, "P3": {"d_A_inc": 0.9232616031199647, "d_A_last": 1.6999999999999993, "d_F_last": 0.5199999999999996}}`
- coverage: `{"P0": "7/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.4292817460317444, "P0.d_A_last": 1.2999999999999972, "P0.d_F_last": 1.7300000000000004, "P3.d_A_inc": 0.9232616031199647, "P3.d_A_last": 1.6999999999999993, "P3.d_F_last": 0.5199999999999996}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `65fee95bb532` | keep_or_complete | 1.1004 | ALGORITHM_GATE_FAILED | native Executor candidate |


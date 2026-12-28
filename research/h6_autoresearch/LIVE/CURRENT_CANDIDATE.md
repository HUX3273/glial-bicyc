# Candidate C096

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `manual research MR-20261228T133132Z-558498: paired fixed-unit-cardinality ablati`  gate_policy: `v3_strict`
- parent: `C074` (C096)  parent_sha: `3e2b536147e6`
- branch: `ar/C096-10ep`  candidate_code_sha: `33bb31f15a9aa3e07a30e3204c59f443d1f16f37`
- hypothesis: Ablation/null-control hypothesis for C095 MRAA-CC: the late-stream retention shortfall of C094 MRAA is not caused by old-class cardinality dilution of its feature gradient. With the applied cardinality multiplier fixed at exactly 1.0 and paired counterfactual telemetry, C096 should reproduce C094's 10ep trajectory while exposing whether the uncompensated analytical feature-gradient norm actually decays as ~1/sqrt(C) with growing stored old-class count; any canonical-metric difference between C095 and C096 then isolates the effect of the sqrt(C/C0) compensation rather than a different base objective or telemetry.
- created_utc: None  updated_utc: 2026-12-28T14:42:53Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `33bb31f15a9a` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `33bb31f15a9a` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.2461
- deltas: `{"P0": {"d_A_inc": 0.7560992063492158, "d_A_last": 1.8599999999999994, "d_F_last": 1.7499999999999982}, "P3": {"d_A_inc": 0.9406738620426651, "d_A_last": 1.58, "d_F_last": 0.5899999999999963}}`
- coverage: `{"P0": "8/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.7560992063492158, "P0.d_A_last": 1.8599999999999994, "P0.d_F_last": 1.7499999999999982, "P3.d_A_inc": 0.9406738620426651, "P3.d_A_last": 1.58, "P3.d_F_last": 0.5899999999999963}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `33bb31f15a9a` | keep_or_complete | 1.2461 | ALGORITHM_GATE_FAILED | native Executor candidate |


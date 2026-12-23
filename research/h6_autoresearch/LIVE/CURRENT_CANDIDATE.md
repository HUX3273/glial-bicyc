# Candidate C017

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `lebt_basis_geometry`  gate_policy: `v3_strict`
- parent: `C015` (C017)  parent_sha: `7dfec3241f23`
- branch: `ar/C017-10ep`  candidate_code_sha: `7eb00c99870205dc86a5b1050f6b868b77988f76`
- hypothesis: C003's class-centre LEBT routing basis is rebuilt independently from current stored centres at every boundary; under long-horizon feature drift its eigenbasis can rotate and its spectral rank/entropy can diffuse, making P_D protection directions temporally inconsistent even though each boundary's basis is individually valid. Transporting the previous active routing basis through a ridge affine map fitted on the maturing old-class centres and blending a trace-matched prior into the current class-centre scatter should stabilise basis orientation/rank and recover C015's 30ep terminal coverage while preserving its 10ep v3_strict pass.
- created_utc: 2026-12-23T13:17:08Z  updated_utc: 2026-12-23T14:08:13Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `7eb00c998702` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `7eb00c998702` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0759
- deltas: `{"P0": {"d_A_inc": 0.4065277777777787, "d_A_last": 1.2300000000000004, "d_F_last": 1.6500000000000004}, "P3": {"d_A_inc": 0.8691642275423241, "d_A_last": 1.7599999999999998, "d_F_last": 0.5399999999999991}}`
- coverage: `{"P0": "7/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.4065277777777787, "P0.d_A_last": 1.2300000000000004, "P0.d_F_last": 1.6500000000000004, "P3.d_A_inc": 0.8691642275423241, "P3.d_A_last": 1.7599999999999998, "P3.d_F_last": 0.5399999999999991}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `7eb00c998702` | keep_or_complete | 1.0759 | ALGORITHM_GATE_FAILED | native Executor candidate |


# Candidate C015

- status: `stage30_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `a_map_continuity`  gate_policy: `v3_strict`
- parent: `C009` (C015)  parent_sha: `5fac8b01e595`
- branch: `ar/C015-10ep`  candidate_code_sha: `7dfec3241f237c271ae61f773497d01d52c36b6f`
- hypothesis: C014's per-direction historical-support confidence ordering is informative, but its absolute Fisher ratio systematically under-scales APG's old-class protection multiplier (late means 0.15-0.19), causing P3 retention loss and leaving coverage at 15/20. Keeping C014's raw confidence for the small APG free-gain contraction and using max-normalized relative confidence w_j=c_j/max_l c_l only for P_old should restore full protection on the best-supported old direction while still releasing relatively uncertain directions, recovering at least one P3 terminal task and preserving P0 coverage >=8/10 and all six positive signed deltas.
- created_utc: 2026-12-23T10:26:53Z  updated_utc: 2026-12-23T12:20:45Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `7dfec3241f23` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `7dfec3241f23` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.2047
- deltas: `{"P0": {"d_A_inc": 0.46909523809523535, "d_A_last": 1.4399999999999977, "d_F_last": 1.7300000000000004}, "P3": {"d_A_inc": 0.9093623930678909, "d_A_last": 1.9399999999999995, "d_F_last": 0.7400000000000002}}`
- coverage: `{"P0": "8/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.46909523809523535, "P0.d_A_last": 1.4399999999999977, "P0.d_F_last": 1.7300000000000004, "P3.d_A_inc": 0.9093623930678909, "P3.d_A_last": 1.9399999999999995, "P3.d_F_last": 0.7400000000000002}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `7dfec3241f23` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `7dfec3241f23` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.3057
- deltas: `{"P0": {"d_A_inc": 0.26818650793650534, "d_A_last": 0.01999999999999602, "d_F_last": -0.4299999999999997}, "P3": {"d_A_inc": 0.3458424192336693, "d_A_last": 1.3499999999999979, "d_F_last": 0.27999999999999936}}`
- coverage: `{"P0": "5/10", "P3": "13/20"}`
- vector: `{"P0.d_A_inc": 0.26818650793649823, "P0.d_A_last": 0.01999999999999602, "P0.d_F_last": -0.4299999999999997, "P3.d_A_inc": 0.3458424192336693, "P3.d_A_last": 1.3499999999999979, "P3.d_F_last": 0.27999999999999936}`

## Failure reason
30ep confirmation gate failed: {"P0": {"d_A_inc": 0.26818650793650534, "d_A_last": 0.01999999999999602, "d_F_last": -0.4299999999999997}, "P3": {"d_A_inc": 0.3458424192336693, "d_A_last": 1.3499999999999979, "d_F_last": 0.27999999999999936}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `7dfec3241f23` | keep | 1.2047 | STAGE_PASSED | native Executor candidate implemented by structured agent |


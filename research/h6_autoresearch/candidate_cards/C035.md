# Candidate C035

- status: `stage30_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `F/open_direction: neutral-birth reactivation-Ca readout`  gate_policy: `v3_strict`
- parent: `C015` (C035)  parent_sha: `7dfec3241f23`
- branch: `ar/C035-10ep`  candidate_code_sha: `5dbac51ba52e30faeefcef7210dc7f1f765ca75a`
- hypothesis: Recomputing old-class Ca from native current-feature pattern completion and assigning every newborn class the lower-median existing Ca will activate H6's dormant bounded readout in a neutral way, improving broad terminal retention without changing acquisition gradients or systematically penalizing new tasks.
- created_utc: 2026-12-24T14:21:13Z  updated_utc: 2026-12-24T16:35:58Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `5dbac51ba52e` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `5dbac51ba52e` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.2047
- deltas: `{"P0": {"d_A_inc": 0.46909523809523535, "d_A_last": 1.4399999999999977, "d_F_last": 1.7300000000000004}, "P3": {"d_A_inc": 0.9093623930678909, "d_A_last": 1.9399999999999995, "d_F_last": 0.7400000000000002}}`
- coverage: `{"P0": "8/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.46909523809523535, "P0.d_A_last": 1.4399999999999977, "P0.d_F_last": 1.7300000000000004, "P3.d_A_inc": 0.9093623930678909, "P3.d_A_last": 1.9399999999999995, "P3.d_F_last": 0.7400000000000002}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `5dbac51ba52e` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `5dbac51ba52e` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.3057
- deltas: `{"P0": {"d_A_inc": 0.26818650793650534, "d_A_last": 0.01999999999999602, "d_F_last": -0.4299999999999997}, "P3": {"d_A_inc": 0.3458424192336693, "d_A_last": 1.3499999999999979, "d_F_last": 0.27999999999999936}}`
- coverage: `{"P0": "5/10", "P3": "13/20"}`
- vector: `{"P0.d_A_inc": 0.26818650793649823, "P0.d_A_last": 0.01999999999999602, "P0.d_F_last": -0.4299999999999997, "P3.d_A_inc": 0.3458424192336693, "P3.d_A_last": 1.3499999999999979, "P3.d_F_last": 0.27999999999999936}`

## Failure reason
30ep confirmation gate failed: {"P0": {"d_A_inc": 0.26818650793650534, "d_A_last": 0.01999999999999602, "d_F_last": -0.4299999999999997}, "P3": {"d_A_inc": 0.3458424192336693, "d_A_last": 1.3499999999999979, "d_F_last": 0.27999999999999936}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `5dbac51ba52e` | keep | 1.2047 | STAGE_PASSED | native Executor candidate implemented by structured agent |


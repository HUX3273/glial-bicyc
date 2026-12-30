# Candidate C128

- status: `stage200_running`  stage_status: `STAGE_PASSED`
- direction: `open_direction`  gate_policy: `v4_dual_channel`
- parent: `C120` (C128)  parent_sha: `98630fa47059`
- branch: `ar/C128-10ep`  candidate_code_sha: `443217c7f49f08dd53243633c3630ddef948071c`
- hypothesis: The hop-growing newborn acquisition collapse at long budgets is driven by a scale-covariant distillation anchor: L_new2old, L_old2new and the cycle terms are raw-coordinate squared distances, homogeneous of degree 2 in the feature scale and degree 1 in their feature gradient, while the CE channel is a softmax objective. At 200ep the feature second moment drifts upward across hops (C074 telemetry: APG K_trace 1.10e5 at t4 -> 4.45e6 at t19 on P3; 1.35e5 -> 2.49e5 on P0) and the measured distillation/classification feature-gradient ratio drifts with it (0.38 -> 1.14 P3 t6..t19; 0.43 -> 0.87 P0 t6..t9), so the anchor overtakes the plastic channel on the late tasks and pins the newborn task's features into the old coordinate geometry (newborn queries captured by old prototypes: 13% -> 42-50%). Renormalising only the anchor/cycle squared-distance block by s = clip(sqrt(E_ref / E_ema), 0.1, 1.0) - E_ema a running mean squared feature norm, E_ref its value at the first end-of-task boundary - makes the anchor force scale-equivariant, restores the first-task KD/CE operating point on late tasks, is an exact no-op (s = 1) whenever the feature scale has not drifted above the reference, and does not touch the CE loss, the angular SCC term, the boundary refit, the state write or the readout.
- created_utc: None  updated_utc: 2026-12-30T13:12:31Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `443217c7f49f` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `443217c7f49f` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.6502
- deltas: `{"P0": {"d_A_inc": 0.9543055555555604, "d_A_last": 2.6899999999999977, "d_F_last": 1.3399999999999999}, "P3": {"d_A_inc": 1.3470091752932305, "d_A_last": 2.6500000000000004, "d_F_last": 0.9199999999999999}}`
- coverage: `{"P0": "8/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.9543055555555604, "P0.d_A_last": 2.6899999999999977, "P0.d_F_last": 1.3399999999999999, "P3.d_A_inc": 1.3470091752932305, "P3.d_A_last": 2.6500000000000004, "P3.d_F_last": 0.9199999999999999}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `443217c7f49f` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `443217c7f49f` |

- gate_verdict: **STAGE_PASSED**  pass: True  score: 1.2602
- deltas: `{"P0": {"d_A_inc": 1.4067182539682506, "d_A_last": 2.469999999999999, "d_F_last": 0.33999999999999986}, "P3": {"d_A_inc": 1.2444175592209632, "d_A_last": 2.34, "d_F_last": -0.23999999999999844}}`
- coverage: `{"P0": "10/10", "P3": "13/20"}`
- vector: `{"P0.d_A_inc": 1.4067182539682435, "P0.d_A_last": 2.469999999999999, "P0.d_F_last": 0.33999999999999986, "P3.d_A_inc": 1.2444175592209632, "P3.d_A_last": 2.34, "P3.d_F_last": -0.23999999999999844}`

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `443217c7f49f` | keep | 1.6502 | STAGE_PASSED | native Executor candidate implemented by structured agent |


# Candidate C127

- status: `stage10_failed`  stage_status: `GUARD_FAILED`
- direction: `open_direction`  gate_policy: `v4_dual_channel`
- parent: `C120` (C127)  parent_sha: `98630fa47059`
- branch: `ar/C127-10ep`  candidate_code_sha: `d28ebcdc2423248e0f31db42b3bd73075e41d91b`
- hypothesis: On the LEBT-active tasks the deployed readout (bicyc_lebt.Appr._evaluate_raw_gate) scores a single unflipped query with raw unnormalised features against stored prototypes that are two-view pooled means (create_distributions pools f(x) and f(flip(x))). For a class with flip displacement d_c = mu_- - mu_+ the pooled prototype sits at mu_+ + d_c/2, so a single-view query is charged a view offset in the raw quadratic form (u - m_c)^T P_c (u - m_c) whose magnitude scales with the squared feature norm and with the flip displacement. At 200ep both grow across hops (C074 telemetry: flip displacement 0.44-0.51 at 10ep -> 0.76 at 200ep P3; APG K_trace 1.1e5 -> 4.45e6), and 42-50% of newborn queries are captured by old prototypes at late stages. Scoring each query by the mean of the same deployed quadratic form over its two views (the exact discriminant of a two-view pooled query under the same stored Gaussian) leaves the true-class expectation unchanged, charges every competing class the cross-view term (Delta - d_c/2).d_y + 0.5 d_y^T P_c d_y, removes the class-dependent view noise and restores newborn accuracy on the LEBT-active tasks without touching training, state, transport or the official readout. Neither C074 TTFC nor C076 VMMP ever ran on this readout (both were wired only into bicyc.Appr.eval, bypassed from the LEBT onset on).
- created_utc: 2026-12-30T10:37:21Z  updated_utc: 2026-12-30T12:05:46Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `d28ebcdc2423` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `d28ebcdc2423` |

- gate_verdict: **GUARD_FAILED**  pass: False  score: 1.5869
- deltas: `{"P0": {"d_A_inc": 0.8871468253968366, "d_A_last": 2.6400000000000006, "d_F_last": 1.4699999999999989}, "P3": {"d_A_inc": 1.364168722058814, "d_A_last": 2.4700000000000006, "d_F_last": 0.6899999999999995}}`
- coverage: `{"P0": "10/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.8871468253968366, "P0.d_A_last": 2.6400000000000006, "P0.d_F_last": 1.4699999999999989, "P3.d_A_inc": 1.364168722058814, "P3.d_A_last": 2.4700000000000006, "P3.d_F_last": 0.6899999999999995}`

## Failure reason
10ep compliance guard failed: mechanism_evidence


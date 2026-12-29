# Candidate C111

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `open_direction: functional-nullspace innovation reinvestment on the APG-attenuat`  gate_policy: `v3_strict`
- parent: `C074` (C111)  parent_sha: `3e2b536147e6`
- branch: `ar/C111-10ep`  candidate_code_sha: `bc059cbae313fd94e8d3050dcd8fec51fb8146e5`
- hypothesis: H6-AR's only backbone-reaching acquisition objective on LEBT/APG-active tasks is a task-local linear-head CE whose feature gradient is attenuated by the APG protection operator P (activity covariance (I+beta K)^-1/2 plus the old-class projection I - 0.475 Q Q^T on top-16 stored class-mean directions). Part of the suppressed CE gradient is functionally redundant for the stored old-class Gaussian Mahalanobis decision margins yet discriminative for the current task. Reinvesting only that component, bounded by the suppressed gradient budget and filtered by the generalized spectrum of the current-task empirical CE Fisher against the local old-margin Jacobian Fisher of the stored Gaussians, recovers late-task immediate acquisition on top of the frozen C101 PVQ readout parent without touching KD, anti-collapse, heads, adapters, LEBT masks, Gaussian transport or the readout, thereby preserving PVQ's long-horizon relative retention.
- created_utc: 2026-12-29T06:39:12Z  updated_utc: 2026-12-29T07:57:50Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `bc059cbae313` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `bc059cbae313` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.2463
- deltas: `{"P0": {"d_A_inc": 0.8107499999999987, "d_A_last": 2.049999999999997, "d_F_last": 1.6400000000000006}, "P3": {"d_A_inc": 0.9768260211151087, "d_A_last": 1.6099999999999994, "d_F_last": 0.3899999999999988}}`
- coverage: `{"P0": "8/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.8107499999999987, "P0.d_A_last": 2.049999999999997, "P0.d_F_last": 1.6400000000000006, "P3.d_A_inc": 0.9768260211151087, "P3.d_A_last": 1.6099999999999994, "P3.d_F_last": 0.3899999999999988}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `bc059cbae313` | keep_or_complete | 1.2463 | ALGORITHM_GATE_FAILED | native Executor candidate |


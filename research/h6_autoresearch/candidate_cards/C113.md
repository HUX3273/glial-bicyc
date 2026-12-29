# Candidate C113

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `manual_research: exact C111 PVQ-FNIR (brain/C111-PVQ-FNIR @ bf657daa)`  gate_policy: `v3_strict`
- parent: `C074` (C113)  parent_sha: `3e2b536147e6`
- branch: `ar/C113-10ep`  candidate_code_sha: `ce8380ebdec8d7ef8db5270e2b04002fe54dceb0`
- hypothesis: Exact manual target C111 PVQ-FNIR (request MR-20261229T064436Z-849563, brain/C111-PVQ-FNIR @ bf657daaf204bb31f33a1c47e21bcf22c3d9dc6b): on H6-AR the only backbone-reaching acquisition objective on LEBT/APG-active tasks is a task-local linear-head CE whose feature gradient is attenuated by the APG protection operator P; part of the suppressed CE gradient is functionally redundant for the stored old-class Gaussian Mahalanobis decision margins yet discriminative for the current task. Bounded reinvestment of that component, filtered by the generalized spectrum of the current-task empirical CE Fisher against the local old-margin Jacobian Fisher of the stored Gaussians, should recover late-task immediate acquisition on top of the frozen C101 PVQ readout without touching KD, anti-collapse, heads, adapters, LEBT, Gaussian transport or the readout, preserving PVQ long-horizon relative retention.
- created_utc: 2026-12-29T08:00:36Z  updated_utc: 2026-12-29T09:54:23Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `ce8380ebdec8` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `ce8380ebdec8` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.2463
- deltas: `{"P0": {"d_A_inc": 0.8107499999999987, "d_A_last": 2.049999999999997, "d_F_last": 1.6400000000000006}, "P3": {"d_A_inc": 0.9768260211151087, "d_A_last": 1.6099999999999994, "d_F_last": 0.3899999999999988}}`
- coverage: `{"P0": "8/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.8107499999999987, "P0.d_A_last": 2.049999999999997, "P0.d_F_last": 1.6400000000000006, "P3.d_A_inc": 0.9768260211151087, "P3.d_A_last": 1.6099999999999994, "P3.d_F_last": 0.3899999999999988}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `ce8380ebdec8` | keep_or_complete | 1.2463 | ALGORITHM_GATE_FAILED | native Executor candidate |


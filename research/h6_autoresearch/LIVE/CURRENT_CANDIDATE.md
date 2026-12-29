# Candidate C105

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `Boundary-local A-map dynamics: boundary-refreshed LEBT A-router subspace (BRAS)`  gate_policy: `v3_strict`
- parent: `C074` (C105)  parent_sha: `3e2b536147e6`
- branch: `ar/C105-10ep`  candidate_code_sha: `0a13211ab4973e44c013f3f966dca1a5f9f67e8d`
- hypothesis: LEBTController.build() fixes the A-router footprint P_A = U_new diag(M_A) U_new^T — U_new the hypergraph-Laplacian eigenbasis of the current-task feature activity, M_A = floor_A + (1-floor_A) ca_new from the slow-Ca profile — in pre_train_process, i.e. from the OLD model's activity on the new task, while the boundary transport of the stored old-class Gaussians (boundary refit then QMC-GC push-forward through A_g = x + (Anet(x)-x) P_A) runs after the backbone has trained on that task. The transport is therefore spectrally masked in the frame the task started from, not the frame the model converged to; frame changes outside that pre-training activity subspace cannot be followed and the mismatch recurs at every boundary (9 in P0, 19 in P3). Rebuilding U_new, ca_new, ov_new, M_A, P_A and W_cyc_new from the POST-training model's current-task activity with the identical build() formulas and frozen constants immediately before the boundary refit and QMC transport aligns the transport's movable subspace with the post-training frame without touching the task's training trajectory or the next task's build.
- created_utc: 2026-12-28T22:41:26Z  updated_utc: 2026-12-29T00:18:21Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `0a13211ab497` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `0a13211ab497` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0642
- deltas: `{"P0": {"d_A_inc": 0.7672936507936576, "d_A_last": 1.7899999999999991, "d_F_last": 1.4799999999999986}, "P3": {"d_A_inc": 0.8481456741572835, "d_A_last": 1.1500000000000004, "d_F_last": 0.34999999999999964}}`
- coverage: `{"P0": "9/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.7672936507936576, "P0.d_A_last": 1.7899999999999991, "P0.d_F_last": 1.4799999999999986, "P3.d_A_inc": 0.8481456741572835, "P3.d_A_last": 1.1500000000000004, "P3.d_F_last": 0.34999999999999964}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 14/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `0a13211ab497` | keep_or_complete | 1.0642 | ALGORITHM_GATE_FAILED | native Executor candidate |


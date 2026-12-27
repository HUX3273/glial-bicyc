# Candidate C075

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous: boundary backbone state transition / tail weight averaging (C075 BTW`  gate_policy: `v3_strict`
- parent: `C074` (C075)  parent_sha: `3e2b536147e6`
- branch: `ar/C075-10ep`  candidate_code_sha: `ef8a149bf8db341507d0d44408f1c7b51c1e5357`
- hypothesis: H6-AR freezes the last SGD iterate of the backbone at each task boundary as the feature frame for newborn prototypes, boundary A-map transport and the next task's frozen teacher. That last iterate carries avoidable mini-batch/terminal noise, which composes across the 5 (P0) or 15 (P3) routed boundaries and contributes to the C074 30ep P0 forgetting (-0.23) and coverage shortfall (P0 7/10, P3 14/20). Replacing the frozen terminal state with the equal-weight average of the backbone's floating state (parameters and floating BN buffers) over the final low-LR tail of epochs, installed before prototype creation and boundary adaptation, is a budget-relative, task-agnostic state-transition change that lowers boundary feature-frame variance and accumulated forgetting without changing any loss, optimizer, routing, prototype or readout.
- created_utc: 2026-12-27T06:29:13Z  updated_utc: 2026-12-27T11:24:38Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `ef8a149bf8db` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `ef8a149bf8db` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.2111
- deltas: `{"P0": {"d_A_inc": 0.7467857142857213, "d_A_last": 1.8599999999999994, "d_F_last": 1.6899999999999995}, "P3": {"d_A_inc": 0.8897371880785201, "d_A_last": 1.5700000000000003, "d_F_last": 0.5099999999999998}}`
- coverage: `{"P0": "8/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.7467857142857213, "P0.d_A_last": 1.8599999999999994, "P0.d_F_last": 1.6899999999999995, "P3.d_A_inc": 0.8897371880785201, "P3.d_A_last": 1.5700000000000003, "P3.d_F_last": 0.5099999999999998}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `ef8a149bf8db` | keep_or_complete | 1.2111 | ALGORITHM_GATE_FAILED | native Executor candidate |


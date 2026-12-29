# Candidate C117

- status: `stage10_failed`  stage_status: `EXPERIMENT_INCOMPLETE`
- direction: `A / a_map_continuity: phase-split adapter optimizer-state continuity (task-phase`  gate_policy: `v4_dual_channel`
- parent: `C074` (C117)  parent_sha: `3e2b536147e6`
- branch: `harness/C117-88a34df1`  candidate_code_sha: `de910c71261112facf23df2005eb93f4ed865781`
- hypothesis: The H6-AR boundary A-map refit warm-starts the adapter from the exact weights saved at the end of the task phase and uses the same SGD law (lr 0.01, momentum 0.9, weight_decay 5e-4), but restarts with an empty optimizer state, discarding the adapter's task-phase momentum buffer. Carrying b_0 = b_T from the task-phase optimizer into the boundary-refit optimizer is the exact continuation of first-order optimizer state on identical parameters and removes the cold-start transient of the first refit steps; because the refit step budget is protocol-dependent (85 vs 40 steps at 10ep, 255 vs 120 at 30ep) and P3 has 19 vs 9 boundaries, removing this transient should stabilise boundary transport maps and lift long-horizon retention/coverage without changing any loss, schedule or hyperparameter.
- created_utc: 2026-12-29T12:52:25Z  updated_utc: 2026-12-29T14:32:06Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | RETRYING | 17 | `` |
| P3_s0 | P3 | 0 | RETRYING | 17 | `` |

## Failure reason
10ep verification retries exhausted (17 attempts): EXPERIMENT_INCOMPLETE


# Candidate C066

- status: `stage10_sync_pending`  stage_status: `SYNC_PENDING`
- direction: `autonomous (open direction F): normalization-frame state hypothesis`  gate_policy: `v3_strict`
- parent: `C015` (C066)  parent_sha: `7dfec3241f23`
- branch: `ar/C066-10ep`  candidate_code_sha: `0165607eed31c4cd35f2b40e906abdf78641bf65`
- hypothesis: The shared eval-mode feature frame of H6-AR is defined by the backbone's BatchNorm running statistics, whose default exponential estimator (momentum 0.1, effective memory 10 training batches) retains at most 0.9^90 = 7.6e-5 (P3) or 0.9^190 = 2.1e-9 (P0) of every previous task's statistics by the time a boundary is reached: the normalisation frame used by prototype creation (create_distributions), by the old_model/model feature pairs of the boundary adapter, by the LEBT new-space basis collection and by evaluation is effectively reset on every task. This recency-biased frame reset is an unmodelled, compounding component of the representation drift that the boundary transport A_g must absorb, and it feeds back into every stored old-class Gaussian. Replacing the exponential estimator with PyTorch's exact cumulative moving average (momentum=None, batch weight 1/k, persistent batch counter) makes the running statistics the batch-balanced mean over all batches seen so far: past tasks are never erased, the per-boundary frame increment shrinks as O(1/k), and accumulated old-prototype misalignment should decrease, improving high-hop old-task terminal accuracy, F_last and coverage on both protocols with no new parameter and no training-forward change.
- created_utc: None  updated_utc: 2026-12-26T16:39:57Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | COMPLETED | 1 | `0165607eed31` |
| P3_s0 | P3 | 0 | COMPLETED | 1 | `0165607eed31` |

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `0165607eed31` | keep_or_complete | -8.0591 | ALGORITHM_GATE_FAILED | native Executor candidate |


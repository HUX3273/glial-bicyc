# C005 30ep Mechanism Diagnostics — Interim Snapshot

Captured while C005 30ep validation was still running (all four cells STARTED
at 07:25:07Z on the exact trial commit `b5fbe4b52064`). No running process or
worktree was touched. Only telemetry that actually exists is reported; values
not logged by this run are marked **not recorded** (no inference/fabrication).

## 1. What the candidate implements

Direction A (`a_map_continuity`): `h6_a_optimizer_continuity.py` restores the
previous boundary's SGD `momentum_buffer` entries into the fresh H6-AR adapter
optimizer. Only the matching parameter buffers are copied; fresh optimizer
group options, LR/scheduler, clipping, batches, objective and epoch budget are
unchanged; structural mismatch fails closed.

Telemetry is emitted only after a nonzero buffer was restored **and** at least
one optimizer step occurred, into `diag/lebt_s<seed>.jsonl` with fields:

* `kind = h6_a_optimizer_momentum_reuse`
* `route` (`routed` / `unrouted`)
* `restored_buffers`
* `momentum_buffer_norm`
* `optimizer_steps_after_restore`
* `a_parameter_update_norm`
* `last_current_pair_loss`

Generic LEBT controller telemetry remains in `diag/lebt_controller_s<seed>.jsonl`.

## 2. 10ep evidence (completed, 4 cells)

From `autoresearch-lifecycle/verify/b5fbe4b52064/result.json` diag counts:

| protocol/seed | `lebt` (nonzero carry events) | `pgq` | `pgq_eval` | `apg` |
|---|---|---|---|---|
| P0 s0 | 8 | 19 | 55 | 320 |
| P0 s1 | 8 | 19 | 55 | 320 |
| P3 s0 | 18 | 39 | 210 | 640 |
| P3 s1 | 18 | 39 | 210 | 640 |

These counts are the guard-visible module/mechanism activation evidence: carry
records were non-zero on both protocols and both seeds, matching the different
boundary counts per protocol.

## 3. 30ep running telemetry (partial extraction at ~07:36Z)

| cell | carry records so far | restored_buffers | momentum_buffer_norm mean (range) | a_parameter_update_norm mean (range) | last_current_pair_loss mean | route |
|---|---|---|---|---|---|---|
| P0 s0 | 0 (first 30ep task still finishing) | - | - | - | - | - |
| P0 s1 | 0 (first 30ep task still finishing) | - | - | - | - | - |
| P3 s0 | 3 | 4 always | 1.0933 (1.0498–1.1378) | 2.3420 (2.2881–2.4274) | 0.1607 | unrouted (3) |
| P3 s1 | 3 | 4 always | 1.0957 (1.0674–1.1303) | 2.3549 (2.3051–2.4503) | 0.1675 | unrouted (3) |

Raw snapshot: `research/h6_autoresearch/C005_30ep_mechanism_telemetry_snapshot.json`.
`optimizer_steps_after_restore = 120` for every observed P3 boundary record.

## 4. Mapping to the five requested diagnostic questions

| # | question | current answer from existing data |
|---|---|---|
| 1 | momentum buffers truly continuous across boundaries? | **Yes where observed**: p3 s0/s1 each restored 4 buffers on 3 boundaries so far; 10ep carry events non-zero on P0 (8 each seed) and P3 (18 each seed). Full 30ep counts pending completion. |
| 2 | per-boundary momentum/update norm evolution | **Partially logged**: momentum buffer norm and A parameter update norm are in records; partial P3 values above. Full per-cell table pending completion. |
| 3 | cosine similarity of A-map update direction vs previous task | **Not recorded** by this run's instrumentation: code logs only scalar update norms, not direction vectors/dot products. Cannot be inferred; requires a follow-up diagnostic instrumentation (store per-boundary adapter parameter-delta vectors or online cos with previous boundary; training-time only). |
| 4 | cumulative old-class Gaussian mean/covariance displacement after transport | **Not recorded** in available telemetry: `pgq` logs z-state hashes, birth closure residuals, sample covariance errors; `lebt_controller` logs basis/energy summaries, not old-class mean/cov displacement across boundaries. No fabricated value; needs future instrumentation snapshotting old-class sufficient stats before/after transport (using existing sufficient statistics only, no image replay). |
| 5 | do changes improve both P0 and P3? | **Pending 30ep accuracy results**: 30ep validation is still running; final 2-seed per-protocol metrics not yet available. Partial telemetry exists only for P3 so far. |

## 5. Required follow-up instrumentation (after 30ep completes; separate work item)

To test the actual long-horizon composition hypothesis rather than merely
"momentum was carried", a future run should additionally log, per boundary and
per protocol:

1. `a_update_direction_cosine_prev`: cosine between the flattened adapter
   parameter update vector of this boundary and the previous boundary (and the
   current-task gradient direction), computed from tensors already in memory.
2. `old_support_mean_displacement` and `old_support_cov_frobenius_change`:
   displacement of stored old-class Gaussian sufficient statistics across the
   transport/moment-closure update, computed from existing sufficient stats.
3. `a_map_composition_residual`: residual of applying the composed boundary
   A-map sequence to a fixed old-support summary (diagnostic only).

These quantities are **not available** in the current C005 30ep run; they must
not be inferred after the fact. Until then, any accuracy gain in C005 can only
be attributed to "momentum carry was active", not yet to improved geometric
stability. This distinction will be stated in the final 30ep report.

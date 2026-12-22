# Long-Horizon Degradation Diagnostics (research-quality plan)

Status: planned quality layer added 2026-12-22 by the reliability repair.
It does not block C004 and does not replace H6 or add an external learner.

Core question: H6's local updates may each be reasonable, yet their repeated
composition causes cumulative error across tasks. Write the learner state as
`S_t` and each task's update (A-map, Gaussian transport, LEBT basis, APG
readout) as an operator `T_t`:

```
S_{t+1} = T_t(S_t, Δθ_t)
S_T     = T_{T-1} ∘ ... ∘ T_0(S_0)
```

The hypothesis family to test is that local errors accumulate and the
operators do not commute, so the composition order/segmentation matters.

## Candidate-level observable predictions (must be one per candidate)

Each new candidate card must state at least one concrete, falsifiable
long-horizon prediction with measurement definition, scope and expected sign:

1. **Support transport displacement**:
   `ΔD_old-support = mean_i || μ_old_i(after T) - μ_old_i(before T) ||_2`
   under the identity target for already-learned classes. Expected `< 0`
   relative to baseline at matched protocol/budget for a mechanism that reduces
   old-support drift.
2. **Transport composition error**:
   `ΔE_transport-composition = || T_{t-1}∘T_t(S) - S ||` for controlled
   synthetic sufficient statistics passed through the candidate's operator chain
   (training-time-only computation; never enters the loss). Expected `< 0`.
3. **A-map composition contraction**:
   spectral norm or update norm of the composed boundary-local A-map sequence
   vs the sum of individual step norms; expected contraction / reduced
   accumulated mismatch without reducing per-task fit residual beyond tolerance.
4. **LEBT basis drift**:
   subspace principal-angle / effective-rank change of the C003 basis across
   boundaries; expected reduced rotation/rank loss with no loss of new-class
   separability.
5. **APG exposure interaction**:
   routed-batch/refresh counts per protocol and old-class readout delta after
   each refresh; expected reduced old-class readout displacement at fixed
   refresh budget.
6. **Task-level tail distribution**:
   per-task terminal accuracy delta ordered by task age; a successful mechanism
   should reduce early-task collapse rather than improve only the newest tasks.
   Report full per-task terminal delta vector, not only the mean/coverage.

Measurements are split into:
* training-time telemetry (counters that may enter guard activation checks), and
* offline held-out diagnostics (never fed back into learner state or loss).
No old-image replay is allowed for any of these diagnostics.

## Required report columns for every candidate (10ep/30ep/200ep)

| field | meaning |
|---|---|
| `old_support_displacement` | mean/quantile per task-age bucket, before/after boundaries |
| `transport_closure_residual` | per-boundary closure residual and its cumulative sum |
| `a_map_update_norms` | per-boundary A parameter/update norms and effective steps |
| `lebt_basis_rank_rotation` | rank, eigenvalue tail, principal angles vs previous boundary |
| `apg_exposure` | routed batches, refreshes, old-class readout delta per refresh |
| `task_age_curve` | terminal accuracy delta by task index/age and spread |
| `falsifier_outcome` | did the candidate's stated prediction hold? |

Failed candidates keep these diagnostics so later candidates inherit knowledge
instead of repeating the same failure.

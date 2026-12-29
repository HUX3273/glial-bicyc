# C117 — AMOC: A-map optimizer-state continuity across the task/boundary split (implementation card)

- **cid**: C117
- **variant_key**: A (`variant_worktrees[0]`)
- **base**: `9d4ac14ece884f642771785a7a7ad73f0dbcfb71` (C074 `3e2b5361` + harness sync `33ac4806`)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

The H6-AR task-phase adapter optimizer and the boundary-refit optimizer are the
same SGD law (`lr 0.01`, `momentum 0.9`, `weight_decay 5e-4` for `t > 0`) on the
same parameter vector (`adapter_module` strict warm start), but the refit
re-creates the optimizer with an empty momentum state. Carrying the adapter's
task-phase momentum buffer `b_T` into the refit optimizer is exact first-order
state continuation on identical coordinates and removes the cold-start transient
of the first refit steps. The transient share is larger on P3 (40 vs 85 steps at
10ep, 120 vs 255 at 30ep; 19 vs 9 boundaries), so the mechanism is expected to
reduce boundary transport noise and improve long-horizon retention/coverage.

## Mathematical mechanism

```
PyTorch SGD:  b_1 = g_1;  b_k = mu b_{k-1} + g_k;  theta_k = theta_{k-1} - eta b_k
mu = 0.9, eta = 0.01, lambda = 5e-4, theta_0 = theta_T (adapter_module)

cold refit: b_1 = g_1
warm (AMOC): b_0 = b_T  ->  b_1 = mu b_T + g_1
frozen-gradient difference: delta theta_K = -eta * sum_{k=1..K} mu^k b_T
                                          -> -eta * mu/(1-mu) b_T = -0.09 b_T
```

The offset decays geometrically (`mu^k`: 0.35 @10 steps, 0.12 @20, 0.015 @40)
and is bounded; nothing else in the refit changes (epochs `nepochs // 2`, LR
schedule, losses, warm start, prototypes, readout).

## Code changes

- `src/approach/h6_c117_amoc.py` (new): `flag_enabled`, `capture_module_momentum`,
  `restore_module_momentum`, `snapshot_module_params`, `module_update_norm`,
  `telemetry_record`.
- `src/approach/bicyc_apg.py`: import; `__init__` initialises
  `_h6_c117_adapter_momentum = None`; `train_backbone` captures the adapter's
  optimizer momentum at the end of the task loop (flag-guarded, fail-closed).
- `src/approach/bicyc_lebt.py`: import; both `_adapt_unrouted_quadrature` and
  `_adapt_routed` restore the saved buffers into the fresh
  `get_adapter_optimizer` state, count refit steps, and emit one `h6_c117_amoc`
  record per boundary via `_apg_emit` (guarded).
- `src/approach/h6_invariant_ops.py`: appended-last field
  `use_amap_momentum_continuity: bool = False`.
- `src/approach/glia61/config.py`: `use_amap_momentum_continuity=True` on the
  `H6-AR` entry only.
- `tests/test_h6_c117_amoc.py` (new): Verification Contract V1–V6 (6 tests).

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The boundary A-map refit restarts SGD with an empty momentum buffer even though it warm-starts the exact task-trained adapter weights and uses the same SGD law; carrying the adapter's task-phase momentum buffer into the boundary refit is exact optimizer-state continuation and removes a protocol-amplified cold-start transient.", "falsifier": "c117_active==0 or c117_restored_buffers==0 or c117_momentum_norm==0 on all cells/boundaries (empty op); or 10ep canonical vector/coverage identical to C074 with active telemetry; or any 10ep signed delta <= 0 or coverage below 8/10 and 16/20.", "activation_counts": ["c117_active", "lebt", "apg"], "effect_counters": {"c117_restored_buffers": 1, "c117_param_count": 1}} -->

## Verification Contract

V1 flag only on H6-AR + env kill switch; V2 capture snapshots all four adapter
momentum buffers exactly with finite norm; V3 restore equals uninterrupted SGD
(one-step parameter parity around the split, cold-start control differs);
V4 missing/mismatched/non-finite buffers fail closed with state untouched;
V5 snapshot/update norm and telemetry fields numeric with `h6_c117` event;
V6 source wiring in bicyc_apg/bicyc_lebt/config/dataclass.

## Falsifier summary

- Inert/miswired: `c117_active == 0`, `c117_restored_buffers == 0`,
  `c117_param_count != 4`, or `c117_momentum_norm == 0` everywhere.
- No effect: 10ep vector/coverage identical to C074 with active telemetry.
- Harmful: any 10ep signed delta <= 0 or coverage P0 < 8/10 / P3 < 16/20.

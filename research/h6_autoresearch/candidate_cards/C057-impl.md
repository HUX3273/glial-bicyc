<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The boundary-local A-map refit's MultiStepLR milestones (30,60,90) are the 200ep boundary-horizon schedule frozen as absolute epochs, so at 10ep/30ep the refit never decays and applies 1.5x the whole backbone task's integrated LR (3x the 200ep relative dose) at constant lr 0.01 with fresh momentum after the backbone annealed to 1e-5; making the boundary schedule horizon-relative (0.3/0.6/0.9 of nepochs//2) removes the budget-dependent dose, restores an annealed boundary map at 10/30ep, leaves 200ep bit-identical and reduces long-horizon transport drift.", "falsifier": "If diag/apg_s0.jsonl lacks a c057_boundary_schedule record per boundary with milestones [1,3,4] at 10ep / [4,9,13] at 30ep / [30,60,90] at 200ep and dose_ratio_vs_parent about 0.242/0.303/1.0, the schedule is not dispatched; if 10ep seed0 fails any of the six signed deltas or coverage (P0<8/10, P3<16/20), or 30ep coverage/F_last do not improve over the parent, or boundary adapter update norm does not shrink, the hypothesis is falsified.", "activation_counts": ["apg", "lebt"], "effect_counters": {}} -->

# C057 — HRS: Horizon-Relative boundary A-map Schedule (implementation card)

- **Candidate ID:** C057 (variant A)  **Parent:** C015 / H6-AR lineage  **Base:** `ce092b7b40d464d1533fd7a17292101258183f4c`
- **Direction:** A (boundary-local A-map dynamics / optimizer-state continuity across task boundaries)
- **Status:** IMPLEMENTATION_READY (formal gates are Controller-owned)

## Hypothesis (short)

`bicyc.Appr.get_adapter_optimizer` uses `MultiStepLR(milestones=(30, 60, 90), gamma=0.1)`.
Those numbers are exactly `0.3/0.6/0.9 x 100 = 0.3/0.6/0.9 x (200 // 2)`: the 200ep boundary
horizon written as absolute epochs. The boundary refit runs `H = nepochs // 2` epochs, so at
10ep (H=5) and 30ep (H=15) the milestones are never reached: the refit keeps lr 0.01 with
fresh momentum 0.9 for 95/285 steps (P0) right after the backbone annealed to 1e-5. Its
integrated LR is 1.5x the whole backbone task's integrated LR at 10/30ep versus 0.5x at
200ep — a 3x budget-dependent boundary dose. HRS makes the boundary schedule horizon-relative
with the backbone's own fractional convention.

## Exact schedule

`H = max(1, nepochs // 2)`; `ms = dedup_ascending(max(1, min(H, int(f*H))) for f in (0.3,0.6,0.9))`.

| nepochs | H | parent ms | HRS ms | parent integrated LR | HRS integrated LR | ratio |
|---|---|---|---|---|---|---|
| 10 | 5 | (30,60,90) | (1,3,4) | 0.050 | 0.01211 | 0.2422 |
| 30 | 15 | (30,60,90) | (4,9,13) | 0.150 | 0.04542 | 0.3028 |
| 200 | 100 | (30,60,90) | (30,60,90) | 0.3331 | 0.3331 | 1.0000 |

Backbone integrated LR per task: `n * lr0 * 0.3331`, so the boundary/backbone ratio becomes
0.5 at every budget (matching the parent's 200ep value) instead of 1.5 at 10/30ep.

## Code map

- `src/approach/h6_c057_boundary_schedule.py` (new): pure `boundary_epochs`,
  `boundary_milestones`, `integrated_lr`, `schedule_summary`, `horizon_relative_enabled`,
  `param_vector`, `param_update_norm`.
- `src/approach/bicyc_lebt.py`: `Appr.get_adapter_optimizer` override (flag gated, parent
  verbatim otherwise); write-only `_c057_emit_boundary`; snapshot + step counter in
  `_adapt_unrouted_quadrature` and `_adapt_routed`; one `c057_boundary_schedule` record per
  boundary through the existing `_apg_emit` JSONL channel.
- `src/approach/h6_invariant_ops.py`: appended `use_horizon_relative_boundary_schedule=False`.
- `src/approach/glia61/config.py`: `H6-AR` enables it `True`; no other variant does.
- `tests/test_h6_c057_boundary_schedule.py`: 9 CPU contract tests.

## Invariants

- 200ep: milestones exactly `(30,60,90)` → optimizer/scheduler/trajectory bit-identical to parent.
- Legacy / every non-H6-AR variant: `_h6_cfg` None or flag False → parent
  `get_adapter_optimizer`, no snapshot, no telemetry, bit-identical.
- No loss, gradient, state write (QMC pushforward, means/covs/covs_raw), mask, readout, APG
  or backbone change. No task-index or protocol-literal branch; schedule depends only on
  `nepochs` (already used by the backbone scheduler) and `lr_adapter`.

## Verification (server CPU, independent copy)

9/9 new tests; AST rc=0; payload SHA256 0 mismatches; related regression modules pass
(`test_h6_ar_foundation` is a pre-existing base failure: it asserts H6-AR config equals
QMC-GC-C003, which the C015-lineage H6-AR entry no longer satisfies). No GPU/training run.

## Formal experiment plan (Controller-owned)

10ep seed0 v3_strict (P0+P3) -> 30ep seed0 -> 200ep seeds [0,1]. Audit
`diag/apg_s0.jsonl` for one `c057_boundary_schedule` record per boundary with the table's
milestones and `dose_ratio_vs_parent`, `boundary_steps > 0`, finite `adapter_update_norm`
and `proto_disp_mean`; compare boundary update norm and early-task terminal deltas /
F_last against the parent.

## Falsifiers

Schedule not dispatched (missing record or wrong milestones/ratio, or 200ep milestones
differ); 10ep seed0 fails any signed delta or coverage; boundary update norm / prototype
displacement does not shrink; 30ep coverage/F_last do not improve over parent (5/10 P0,
13/20 P3); 200ep deviates from parent or fails the acceptance gate.

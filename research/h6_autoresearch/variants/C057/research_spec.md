# C057 — HRS: Horizon-Relative boundary A-map Schedule

**Candidate ID:** C057 (variant A, `variant_candidates[0]`)
**Parent / base:** C015 lineage (`7dfec3241f23`) / H6-AR, worktree base `ce092b7b40d464d1533fd7a17292101258183f4c`
**Direction (non-binding clue followed):** A — boundary-local A-map dynamics / optimizer-state continuity across task boundaries
**Status:** IMPLEMENTATION_READY (all formal gates remain Controller-owned)

## 1. Problem and failure evidence

The boundary-local adapter `A_g` (old→new frame map) is refitted after every task at
`bicyc_lebt.Appr._adapt_routed` (LEBT-active tasks) and `_adapt_unrouted_quadrature`
(pre-onset tasks), and every stored old-class Gaussian is pushed through that map at the
same boundary (`QMC-GC` pushforward). The composite map `G_T = A_T o ... o A_1` therefore
carries all old prototypes across the whole chain; P3 applies ~2.1x more boundaries
(19 vs 9) and ~2.1x more class transports (950 vs 450) than P0 at the same total
optimizer work (R358: 30ep boundary A steps 255/boundary on P0 vs 120/boundary on P3,
total ~2295 vs ~2280).

Observed failure pattern on the C015 lineage (single seed 0, canonical metrics):

| stage | P0 A_last / A_inc / F_last | P0 cov | P3 A_last / A_inc / F_last | P3 cov |
|---|---|---|---|---|
| C015 10ep | +1.44 / +0.469 / +1.73 | 8/10 | +1.94 / +0.909 / +0.74 | 16/20 |
| C015 30ep | +0.02 / +0.268 / **-0.43** | **5/10** | +1.35 / +0.346 / +0.28 | **13/20** |
| C051 30ep | -0.15 / +0.229 / -0.35 | 5/10 | +1.53 / +0.363 / +0.67 | 13/20 |

At 30ep P3 the early tasks (t1..t5, born before LEBT onset and transported through
18-19 boundaries) lose terminal accuracy (-3.4, -4.0, -0.2, -2.0, -1.6 pp) while late
tasks gain; C015's within-class covariance trace grows P0 273.6→605.2 (2.2x) and P3
325.8→1984.6 (6.1x) with flat between-class scatter. Per-hop trace factor is
2.2^(1/9)≈1.092 (P0) and 6.1^(1/19)≈1.100 (P3): an almost identical ~9-10% expansion per
boundary. The boundary A-map is the only object that acts once per boundary on every
stored Gaussian, so its per-boundary dynamics are the natural suspect.

## 2. Source-level defect: the boundary refit is the only non-horizon-relative optimizer

`bicyc.Appr.get_optimizer` (used for the backbone + distiller + adapter during backbone
training) builds `MultiStepLR(milestones=(int(0.3*n), int(0.6*n), int(0.9*n)), gamma=0.1)`
— its decay schedule is expressed as fractions of the training horizon `n = nepochs`.

`bicyc.Appr.get_adapter_optimizer` (used for the boundary refit) builds
`SGD(lr=lr_adapter=0.01, wd=5e-4, momentum=0.9)` +
`MultiStepLR(milestones=(30, 60, 90), gamma=0.1)`, and the boundary refit runs
`H = nepochs // 2` epochs. The frozen milestones `(30, 60, 90)` are exactly
`0.3/0.6/0.9 x 100 = 0.3/0.6/0.9 x (200 // 2)`: they are the **200-episode horizon**
milestones written as absolute numbers.

Consequence, with `lr_0 = 0.01`, `gamma = 0.1`, `B_t = floor(N_task/256)` batch steps per
epoch (`B_P0 = 19`, `B_P3 = 9`):

| budget | H = nepochs//2 | boundary milestones | boundary integrated LR (sum of lr over its H epochs) | backbone integrated LR per task | ratio |
|---|---|---|---|---|---|
| 10ep | 5 | (30,60,90) never reached | 5 x 0.01 = 0.050 | 0.03331 | **1.50** |
| 30ep | 15 | (30,60,90) never reached | 15 x 0.01 = 0.150 | 0.09993 | **1.50** |
| 200ep | 100 | (30,60,90) | 30x0.01+30x0.001+30x0.0001+10x0.00001 = 0.3331 | 0.6662 | **0.50** |

So at the two gate stages (10ep, 30ep) the boundary refit is **3x hotter relative to the
backbone** than at the final 200ep acceptance stage, and it never anneals: the warm-start
adapter is the backbone-trained adapter whose own optimizer annealed from 0.01 to 1e-5
(milestones at 0.3/0.6/0.9 of nepochs), and the boundary refit then restarts SGD with
fresh momentum 0.9 at constant LR 0.01 (1000x the backbone's terminal LR at 30ep) for
285 steps on P0 at 30ep. The refit's integrated LR (1.5x the whole backbone task's
integrated LR) moves the map further than the entire joint training did, and the iterate
at which the map is finally applied is a high-LR, momentum-carrying iterate rather than
an annealed one. The map is then applied to every stored old-class Gaussian; the error is
re-composed at every later boundary.

This is a pure horizon-invariance defect of the boundary-local A-map optimizer schedule,
analogous to the fixed APG refresh cadence that C014 removed (`horizon` refresh mode,
R52: 9..340 rebuilds per task across budgets).

## 3. Core hypothesis

**H-C057.** The boundary-local A-map refit's effective update dose is budget-dependent:
because its LR schedule is the 200ep-horizon schedule frozen as absolute milestones, the
10ep/30ep boundary refit is 3x stronger relative to the backbone than the 200ep refit and
never anneals. The over-driven, unannealed boundary refit moves the adapter off the
jointly trained solution (which balanced MSE with cycle consistency and old-prototype
geometry) and ends at a high-LR iterate, so the transported old-class prototypes drift
more at every boundary; the drift compounds over boundaries (P3 19 vs P0 9) and produces
the long-horizon retention loss (C015 30ep P0 F_last -0.43 / cov 5/10; P3 cov 13/20,
early-task erosion). Making the boundary refit schedule horizon-relative — the same
fractional convention the backbone already uses — removes the 3x budget discontinuity,
makes 10ep/30ep faithful previews of the 200ep stage, and restores an annealed boundary
map without touching any loss, state, or readout.

## 4. Mechanism

`H6InvariantConfig.use_horizon_relative_boundary_schedule = True` (H6-AR only).
`bicyc_lebt.Appr.get_adapter_optimizer(parameters, milestones=(30,60,90))` is overridden:
when the flag is on, milestones are computed as

    H  = max(1, nepochs // 2)
    ms = dedup_ascending( max(1, min(H, int(f * H))) for f in (0.3, 0.6, 0.9) )

and the same `SGD(lr=lr_adapter, wd=5e-4, momentum=0.9)` +
`MultiStepLR(milestones=ms, gamma=0.1)` is built. Nothing else changes.

Exact schedule values:

- `nepochs=200`: H=100, ms=(30,60,90) → **identical to the parent** (bit-identical
  optimizer, scheduler, LR sequence and training trajectory at 200ep).
- `nepochs=30`: H=15, ms=(4,9,13) → LR sequence 4x0.01 + 5x0.001 + 4x0.0001 + 2x0.00001
  = 0.04542 (parent 0.15; ratio 0.3028).
- `nepochs=10`: H=5, ms=(1,3,4) → LR sequence 1x0.01 + 2x0.001 + 1x0.0001 + 1x0.00001
  = 0.01211 (parent 0.05; ratio 0.2422).

Invariance property: the ratio of boundary-refit integrated LR to the backbone's per-task
integrated LR becomes 0.5 at every budget (matching the parent's 200ep value), instead of
1.5 at 10/30ep and 0.5 at 200ep. The schedule is a function of the epoch fraction `e/H`
only, so it is identical across P0/P3 (both run H boundary epochs) and across budgets in
shape.

## 5. Mathematical derivation

Let `eta_bb(e) = lr_0 * gamma^{#{m in M_bb : m <= e}}` for the backbone schedule with
`M_bb = (int(0.3n), int(0.6n), int(0.9n))`; the per-task integrated LR is
`D_bb(n) = B_t * sum_{e=0}^{n-1} eta_bb(e) = B_t * n * lr_0 * (0.3 + 0.3*0.1 + 0.3*0.01 + 0.1*0.001)
= B_t * n * lr_0 * 0.3331`.

Parent boundary refit: `D_p(n) = B_t * H * lr_0 * 1` for `n in {10, 30}` because
`M_p = (30,60,90) > H-1`; and `D_p(200) = B_t * 100 * lr_0 * 0.3331`. Hence
`D_p(n)/D_bb(n) = H*1/(n*0.3331) = 0.5/0.3331 = 1.50` for n=10,30 and
`0.5*0.3331/0.3331 = 0.50` for n=200.

Horizon-relative refit: `M(n) = (int(0.3H), int(0.6H), int(0.9H))`, so
`D(n) = B_t * lr_0 * (0.3H + 0.3H*0.1 + 0.3H*0.01 + 0.1H*0.001) * (1 + O(1/H))`
→ `D(n)/D_bb(n) = 0.5 * 0.3331/0.3331 = 0.5` for every n. At n=200, `M(200) = (30,60,90)`
exactly, so the 200ep trajectory is unchanged.

Expected sign of effects: the boundary refit's effective step magnitude drops 3.3-4.1x at
30ep/10ep, and the final iterate is annealed (last epochs at 1e-4/1e-5 of lr_0), so the
applied map stays closer to the jointly trained adapter; per-boundary prototype drift and
per-hop covariance expansion shrink, so old-task terminal accuracy and F_last at 10ep/30ep
improve (or at least do not degrade) while newest-task acquisition is untouched (the
backbone training, which determines acquisition, is not modified).

## 6. Code map

- `src/approach/h6_c057_boundary_schedule.py` (new): `boundary_epochs`,
  `boundary_milestones`, `integrated_lr`, `schedule_summary`, `param_vector`,
  `param_update_norm`.
- `src/approach/bicyc_lebt.py`:
  - `Appr.get_adapter_optimizer` override (H6-AR flag gated, legacy → parent verbatim).
  - telemetry only: snapshot `theta_0` and count optimizer steps in
    `_adapt_unrouted_quadrature` and `_adapt_routed`, emit one `c057_boundary_schedule`
    record per boundary through the existing `_apg_emit` JSONL channel.
- `src/approach/h6_invariant_ops.py`: appended `use_horizon_relative_boundary_schedule: bool = False`.
- `src/approach/glia61/config.py`: `H6-AR` entry enables the flag; no other variant does.
- `tests/test_h6_c057_boundary_schedule.py`: CPU contract tests.

## 7. Invariants

- 200ep: `boundary_milestones(200) == (30, 60, 90)`, identical optimizer/scheduler.
- Legacy and every non-H6-AR variant: `_h6_cfg` is None or flag False → parent
  `get_adapter_optimizer` path, no snapshot/telemetry, bit-identical.
- Backbone optimizer, losses (`L_new2old`, `L_old2new`, cycles, pair/SCC, `loss_ac`,
  affine support anchor), APG, LEBT masks, QMC transport, readout state: untouched.
- No task-index, protocol-literal, or future-information branch; schedule depends only on
  `nepochs` (already used by the backbone scheduler) and `lr_adapter`.

## 8. Verification contract

1. Unit: `boundary_milestones(200) == (30,60,90)`; `integrated_lr` at 10ep/30ep equals
   analytic values 0.01211/0.04542 and parent 0.05/0.15; ratio 0.2422/0.3028/1.0.
2. Wiring: `get_adapter_optimizer` with H6-AR flag produces a MultiStepLR whose actual
   per-epoch LR sequence (recorded over H scheduler steps) integrates to the analytic
   value and differs from parent at 10/30ep; with `_h6_cfg=None` it reproduces parent
   `(30,60,90)` and constant 0.01.
3. Config: H6-AR enables the flag; `H6InvariantConfig()` default and other variants
   (C015, QMC-GC, REF_PROBE) are False.
4. Telemetry: `_c057_emit_boundary` writes a finite record with `dose_ratio_vs_parent`,
   `milestones`, `boundary_steps`, `adapter_update_norm`, `proto_disp_mean`.
5. Server CPU independent-copy: payload SHA256 0 mismatches, AST rc=0, new tests pass,
   related regression modules pass (excluding the pre-existing `test_h6_ar_foundation`
   config-equality failure present at the base commit).

## 9. Falsification conditions

- **Dispatch/invariance invalid**: at 10ep/30ep the boundary optimizer's LR sequence does
  not match `(0.3,0.6,0.9)*H` decay, or 200ep milestones differ from `(30,60,90)`, or the
  telemetry record is missing / non-finite.
- **10ep gate**: any of the six P0/P3 signed deltas <= 0, P0 coverage < 8/10, or P3
  coverage < 16/20.
- **Mechanism prediction fails**: boundary adapter update norm or transported-prototype
  displacement does not decrease at 10ep/30ep relative to the parent, or old-task
  terminal deltas / F_last do not improve at 10ep and 30ep (in particular 30ep P0
  F_last stays <= 0 or coverage stays <= 5/10, P3 coverage <= 13/20).
- **200ep**: any deviation from the parent's 200ep behavior (must be identical because
  the schedule is identical), or mean deltas not all > 0 / per-seed coverage < 80%.

## 10. Experimental plan (Controller-owned)

10ep seed0 (v3_strict, P0+P3) → 30ep seed0 → 200ep seeds [0,1]. Audit
`diag/apg_s0.jsonl` for one `c057_boundary_schedule` record per boundary with
`milestones == [1,3,4]` (10ep) / `[4,9,13]` (30ep) / `[30,60,90]` (200ep),
`dose_ratio_vs_parent ≈ 0.242 / 0.303 / 1.0`, `boundary_steps > 0`, finite
`adapter_update_norm` and `proto_disp_mean`. Track per-task terminal deltas of the
early tasks (P0 t0-t4, P3 t0-t7) and F_last, plus boundary adapter update norm vs the
parent. Stop at the first failed gate; never tune the schedule per protocol.

# C140 VGR — validation-gated boundary refit (held-out pair early stopping)

Task: `candidate_C139_01_0f682485` (generation 1, variant B, candidate `C140`).
Base: `worktree_base_sha = f9b4d9f0414c9feaf17ddbe0f98d496fe287f4ee`
(= C120 `98630fa47` + harness sync `24678f06be47`).
Task parent: **C120** (sha `98630fa470593443708fd9c676bf51085263d65a`).
Context: C137 / C138 (stage200_failed) of the previous round.

> `kind = "candidate"` task: `output_schema.postmortem_fields` is empty and
> `task.manual_research` is absent (`null`).

## 1. Problem and hypothesis

### 1.1 The budget-dependent component nobody has gated

The H6-AR boundary transport map `A_g` is a 64 -> 2048 -> 64 GELU MLP
(~130k parameters) refit at every task boundary on the current task's pairs
`(z_old(x), z_new(x))` by `nepochs // 2` epochs of clipped SGD
(lr 0.01, momentum 0.9, wd 5e-4). The *refit optimisation budget* therefore
grows linearly with the training budget while the number of boundary pairs
does not:

| budget | refit epochs | P3 steps (9 batches) | P0 steps (19 batches) |
| --- | --- | --- | --- |
| 10ep | 5 | 45 | 95 |
| 30ep | 15 | 135 | 285 |
| 200ep | 100 | 900 | 1900 |

Every 200ep failure of the lineage appears only at 200ep (10ep and 30ep pass
for C131/C135/C136/C137/C138; C122 had no hop trend at 30ep, P3 t17..t19
`+0.8/+5.8/+1.4`). Between the 30ep confirmation stage and the 200ep
acceptance stage the feature scale, the anchor dose and the boundary refit
budget all grow; the first two have been addressed by prior candidates
(C128 SRDH feature-scale dose, C131 MGO distiller gate, C135/C133/C137/C138
state and anchor-side edits) without removing the late-hop newborn deficit
(C137 200ep P3 s0 t14..t19 diagonal `-16.2/-15.8/-12.6/-22.4/-23.8/-20.2`).

### 1.2 Hypothesis C140

The boundary adapter is fitted on the **newborn support only** and then
applied to every stored old-class Gaussian (the "fit/apply support mismatch"
the architecture note names). At 10ep the refit is underfit (C116: one extra
epoch lifted all six 10ep deltas; the packed pair residual is ~0.03-0.04).
At 200ep the refit runs 100 epochs on 2500/4500 pairs with a 130k-parameter
map: it can start to interpolate the training pairs, and an interpolating
map's behaviour off the training support (where the old prototypes live) is
uncontrolled. That is one concrete, budget-only mechanism able to drag old
prototypes toward the newborn region and produce the measured newborn->old
capture that grows with hops (C074 200ep P3 s0: 13.4% at stage 1 -> 36.6%
at 10 -> 50.2% at 17).

**Hypothesis C140:** at long budgets the boundary refit overfits the
newborn training pairs; monitoring the deployed map's pair MSE on the task's
own held-out validation split (and comparing it with the training pair loss)
detects this generalisation gap, and stopping the refit at the best held-out
epoch (restoring that checkpoint) yields a smoother transport map, placed old
prototypes and higher late-task newborn accuracy. At short budgets the gap is
absent, the rule never fires, and the parent schedule is preserved exactly.

Falsifier: at 200ep the held-out pair MSE decreases monotonically to the end
of the refit (`vgr_stopped_early = 0`, `vgr_gap_max <= GAP_TOL`) — the
overfitting premise is then rejected; or the rule fires (`vgr_applied = 1`)
without any late-task coverage/diagonal improvement — then refit overfitting
is not the binding transport channel.

## 2. Mathematical derivation

Let `L_e` be the epoch-`e` mean training pair loss of the refit
(`loss_cur = MSE(A_g(z_old), z_new)` over the training batches, evaluated
before the epoch's optimizer steps, i.e. a conservative upper bound of the
post-epoch training loss), and let

```
V_e = (1/|D_val|) sum_{x in D_val} || A_g(z_old(x)) - z_new(x) ||^2 / S
```

be the held-out pair MSE on the task's own validation split `D_val`
(10% of the training images per class, deterministic evaluation transform,
same two-view-free pair definition as the refit objective). Define

```
gap_e = (V_e - L_e) / max(V_e, eps)
best  = min_{e' <= e} V_{e'}
```

The stopping rule stops after epoch `e` and restores the `argmin V` state iff

```
e + 1 < total_epochs          (there is still budget to save)
e + 1 >= MIN_EPOCHS (= 3)     (no stop on the initial transient)
bad   >= PATIENCE (= 2)       (V did not improve by > REL_TOL = 1e-3 for 2 epochs)
gap_e >  GAP_TOL  (= 0.05)    (a real generalisation gap is present: V > 1.05 L)
```

**Properties.**

1. *Exact parent preservation at short budgets.* `total_epochs = nepochs//2 =
   5` at 10ep; the rule requires `e + 1 < total_epochs`, so it can never fire
   on the 10ep budget; the 30ep budget (`total_epochs = 15`) can fire only
   after epoch index 2 and only on a measured gap.
2. *Self-gating dose.* The mechanism never changes the loss, the optimizer
   or the learning-rate schedule; it only truncates an epoch loop that is
   overfitting according to a held-out criterion and selects the
   `argmin V` checkpoint. With no gap and no non-improving held-out step,
   the deployed adapter is bit-identical to the parent.
3. *RNG-free measurement.* The held-out evaluation is done by indexing the
   validation dataset directly (deterministic evaluation transform, no
   `DataLoader` iterator, no worker process) so no random draw is consumed
   and the training trajectory of the following tasks is untouched.
4. *Budget- and protocol-generic.* `total_epochs` comes from the base
   `nepochs // 2`; no constant refers to P0/P3, no task index, no class
   count, no test split; the held-out split exists at every budget and for
   every protocol.
5. *Conservative gap estimate.* `L_e` is the epoch-average pre-update loss,
   so it over-estimates the post-update training MSE; `gap_e` therefore
   under-estimates the true generalisation gap, biasing the rule toward not
   firing.

## 3. Mechanism path and code mapping

| step | location | content |
| --- | --- | --- |
| gate | `h6_c140_vgr.RefitGate(adapter, map_fn, old_model, model, val_batches, device, total_epochs, task)` | snapshot/restore, patience, held-out bookkeeping |
| held-out batches | `h6_c140_vgr.make_static_batches(val_loader.dataset)` | strided direct indexing, deterministic, no RNG |
| per-epoch probe | `RefitGate.observe(epoch, train_mse)` | computes `V_e` via `pair_mse`, `gap_e`, updates `best`, decides stop and restores `best_state` |
| wiring | `bicyc_lebt.Appr._adapt_unrouted_quadrature` (t < 5) and `_adapt_routed` (t >= 5) | gate created after the optimizer (routed: after `A_g = ctl.wrap(adapter, "A")`), training pair loss accumulated per epoch (`_vgr_tr_sum/_vgr_tr_n`), `observe` called after `lr_scheduler.step()`, `break` on stop |
| telemetry | `h6_c140_vgr.telemetry_record(gate.stats(), t, phase)` via `_apg_emit` | one `h6_c140_vgr` record per boundary |
| flag | `H6InvariantConfig.use_val_gated_refit_early_stop`, enabled on `H6-AR` only; `GLIA_H6_VGR=0` kill switch | `flag_enabled(cfg)` |

Both refit loops are covered: the unscaffolded pre-onset transport path
(`_adapt_unrouted_quadrature`, where the deployed map is `adapter`) and the
LEBT-routed path (`_adapt_routed`, where it is `A_g = ctl.wrap(adapter,
"A")`). Flag off -> no gate, no extra pass, bit-identical parent loop.

## 4. Invariants

* No change to the refit loss, optimizer, learning rate, epochs cap when the
  rule does not fire, the state write (`means/covs/covs_raw`) or the readout.
* `best_state` is a deep copy of `adapter.state_dict()`; restoration uses
  `load_state_dict(strict=True)`; a restoration failure clears `stopped` so
  the run continues on the parent path.
* Fail-closed: any exception in gate creation or observation prints and
  leaves the parent loop running.
* No task index, no class count, no protocol literal, no test split; the
  validation split is the task's own held-out split already passed to
  `adapt_distributions`.

## 5. Verification contract

* `tests/test_h6_c140_vgr.py` (10 tests): flag/env; H6-AR enables the flag;
  deterministic RNG-free batch construction (torch RNG state unchanged);
  `pair_mse` numerical value; gate never stops when held-out improves;
  stops on a measured gap after `PATIENCE` epochs and restores the
  best-held-out state; cannot stop on the last epoch (10ep budget `total_epochs
  = 5` preserved exactly); never stops with zero gap; telemetry record;
  wiring presence (two gate constructions, two telemetry calls).
* Related regression (server CPU, independent directory): same 19-module set
  as variant A (C122/C131 ports, TTFC, invariant ops, pgq, scope_inert,
  VPL, C015, C009, affine support, capsules, readout parity/scope, stage-1
  wiring, official metrics, APG onset/refresh/subspace, lamb_inert).
* Formal stages 10ep seed0, 30ep seed0, 200ep seeds [0,1] under the live
  `task.gates`; Controller-owned.

## 6. Falsification conditions

1. Miswired/inert: `vgr_active == 0`, `vgr_epochs_run == 0` or
   `vgr_val_evals == 0` on any cell; or the flag-off path differs.
2. Premise false: at 200ep `vgr_stopped_early == 0` and `vgr_gap_max <= 0.05`
   on every boundary (the refit does not overfit the held-out pairs).
3. Active but ineffective: `vgr_stopped_early == 1` on late boundaries at
   200ep (`vgr_applied == 1`) without any improvement of the late-task
   terminal/diagonal deltas relative to C137/C131 200ep.
4. Harmful: any 10ep signed delta <= 0 or 10ep coverage shortfall; or
   `d_F_last <= 0` at 30ep/200ep with no coverage gain; or old-task terminal
   surplus collapses.
5. Invariant violation: loss/optimizer/LR/state-write/readout changed when
   the rule does not fire, or RNG consumption introduced.

## 7. Relation to prior attempts (novelty)

* C116 (HIBR) used a *training-loss plateau* stopping rule with a **fixed cap
  of 6 epochs** at every budget (`rel < 0.01`, patience 2, min 3); its
  `c116_refit_stopped_early = 0` at 10ep because the cap (6) exceeded the
  10ep budget (5), and it was never run at 30/200ep. C140 VGR keeps the
  parent schedule untouched and adds *only* a held-out generalisation-gap
  stop; it introduces no fixed cap (so the 30ep/200ep budgets are governed
  by the measured held-out loss, not by a constant), and it cannot fire at
  the 10ep budget by construction. The two are therefore materially
  different: C116 = cap + training-plateau, C140 = held-out overfitting gate
  with checkpoint selection.
* C120/C122 edited the *linear block* optimisation of the same refit
  (closed-form closures); C140 edits only the *stopping epoch* selected by a
  held-out criterion.
* C090 (refit SNR penalty), C059/C058 (cycle terms in the refit) added new
  objective terms; C140 adds none.
* No prior candidate touched the generalisation gap of the boundary refit or
  the val split as a stopping signal.

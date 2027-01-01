# C140 VGR — candidate implementation card (variant B)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The H6-AR boundary adapter refit budget grows linearly with nepochs (nepochs // 2 = 5/15/100 epochs at 10/30/200ep) while the pair data stay fixed; the refit is fitted on the newborn support only and then applied to every stored old-class Gaussian, so an overfitting (interpolating) refit at 200ep has uncontrolled off-support behaviour that can drag old prototypes into the newborn region (C074 200ep newborn->old capture 13.4% -> 50.2%). A held-out validation pair-MSE gate that stops the refit at its argmin held-out epoch when a generalisation gap (V > 1.05 L) persists for two consecutive epochs restores a smoother deployed map; the rule requires epoch + 1 < total_epochs so it cannot fire on the 10ep budget and the short-budget schedule is bit-identical to the parent.", "falsifier": "vgr_active == 0 or vgr_epochs_run == 0 or vgr_val_evals == 0 anywhere; or at 200ep vgr_stopped_early == 0 and vgr_gap_max <= 0.05 on every boundary (overfitting premise rejected); or vgr_stopped_early == 1 at 200ep without late-task diagonal/terminal improvement relative to C137/C131 200ep; or any 10ep signed delta <= 0 / coverage P0 < 8/10 / P3 < 16/20; or d_F_last <= 0 at 30ep/200ep without a coverage gain.", "activation_counts": ["lebt", "pgq", "apg", "vgr_active"], "effect_counters": {"vgr_total_epochs": 1.0, "vgr_epochs_run": 1.0, "vgr_val_evals": 1.0, "vgr_val_batches": 1.0, "vgr_best_val_mse": 1e-12, "vgr_gap_max": 0.0, "vgr_stopped_early": 0.0}} -->

## Hypothesis

The lineage's 200ep failures are newborn acquisition deficits that appear only
at 200ep (10ep and 30ep pass; C122's 30ep P3 diagonal has no hop trend) and
deepen with hops (C137 200ep P3 s0 t14..t19 diagonal
`-16.2/-15.8/-12.6/-22.4/-23.8/-20.2`), with newborn queries captured by
transported old prototypes (C074 200ep: `13.4%` at stage 1 -> `50.2%` at 17).

One component grows only with the budget: the boundary adapter refit runs
`nepochs // 2` epochs on the same 2500 (P3) / 4500 (P0) newborn pairs with a
~130k-parameter MLP (5 / 15 / 100 epochs at 10 / 30 / 200ep). At 10ep it is
underfit (C116: +1 epoch lifts all six deltas; residual pair MSE ~0.03). At
200ep it can interpolate the training pairs, and the fitted map is then
applied to every stored old-class Gaussian. **Hypothesis C140:** at long
budgets the boundary refit overfits the newborn support; a held-out pair-MSE
generalisation-gap gate stops it at the best held-out epoch, restoring a
smoother map and better-placed old prototypes, while at short budgets the
rule cannot fire and the parent schedule is preserved exactly.

## Mechanism

```
E       = nepochs // 2                       (5 / 15 / 100 at 10 / 30 / 200ep)
L_e     = epoch mean of the refit pair loss loss_cur = MSE(M(z_old), z_new)
V_e     = mean || M(z_old(x)) - z_new(x) ||^2 / S     over the task's val split
gap_e   = (V_e - L_e) / max(V_e, eps)
stop after epoch e (restore argmin_{e'<=e} V_{e'}) iff
    e + 1 < E  and  e + 1 >= 3  and  V non-improving for 2 epochs
    and  gap_e > 0.05
```

`M` is the deployed map (`adapter` on the pre-onset path, `A_g = ctl.wrap(
adapter, "A")` on the LEBT path). No new loss term, no optimizer or LR
change, no state-write change, no readout change. The held-out batches are
built by direct dataset indexing (deterministic evaluation transform, no
DataLoader iterator / worker seed), so the global RNG stream is untouched.
At `E = 5` (10ep) the stop condition cannot hold, so the 10ep adapter is
bit-identical to the parent.

## Code changes

* `src/approach/h6_c140_vgr.py` (new): `flag_enabled`,
  `make_static_batches`, `pair_mse`, `RefitGate` (`observe`, `stats`,
  snapshot/restore), `telemetry_record`.
* `src/approach/bicyc_lebt.py`: import; gate creation in both
  `_adapt_unrouted_quadrature` (map = `adapter`) and `_adapt_routed`
  (map = `A_g`); per-epoch accumulation of `loss_cur`; `observe` after
  `lr_scheduler.step()`; `break` on stop; one `h6_c140_vgr` telemetry
  record per boundary via `_apg_emit` (guarded).
* `src/approach/h6_invariant_ops.py`: appended flag
  `use_val_gated_refit_early_stop` (default False).
* `src/approach/glia61/config.py`: enables the flag on `H6-AR` only.
* Development-parent port (documented, verbatim from the C137 tree):
  `src/approach/h6_c122_avp.py` (C122 AVP), `src/approach/h6_c131_mgo.py`
  (C131 MGO), their wiring and tests. The base C120's single-shot VPL closure
  collapsed 30ep/200ep retention; C131 (C122 + MGO) is the strongest 200ep
  base (coverage P0 `[8,7]`, P3 `[13,11]`, all six deltas positive).
* `tests/test_h6_c140_vgr.py` (new, 10 tests).

## Verification

Local and independent server CPU runs (fresh /tmp directory per candidate,
payload SHA256 verified, AST parse, new tests + 19-module related regression
+ cleanup). Formal 10ep/30ep/200ep experiments are Controller-owned; no GPU
training is run here.

## Falsifiers

Inert counters; `vgr_gap_max <= 0.05` with `vgr_stopped_early == 0` at 200ep
(overfitting premise rejected); the rule fires at 200ep without late-task
improvement; any 10ep delta <= 0 or coverage shortfall; `vgr_stopped_early > 0`
at `vgr_total_epochs == 5` (would violate the exact-parent property);
`d_F_last <= 0` at 30ep/200ep with no coverage gain.

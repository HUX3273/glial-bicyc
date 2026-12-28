# C106 — 2VBR: Two-View Pooled Boundary-Refit Pairs (implementation card)

- **cid**: C106
- **variant_key**: B (`variant_worktrees[1]`, branch `ar/C106-10ep`)
- **base**: `e30d8bdc75926b524aefbd245f71f5954c25def4` (parent lineage C074 `3e2b536147e6`, C015 `7dfec324`)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

Every stored prototype is a **two-view pooled** statistic
(`bicyc.Appr.create_distributions` pools `f(x)` and `f(flip(x))` into the
class mean and covariance), and the transported old prototypes are pushed
through the boundary A-map.  The boundary A-map
(`bicyc_lebt.Appr._adapt_routed`, pre-onset copy `_adapt_unrouted_quadrature`)
and its paired ridge-affine teacher (`_h6_affine_support_teacher`) are
regressed on **single-view** pairs `(f_old(x), f_t(x))`.  So the regression's
functional is single-view while the objects it transports are two-view; the
view-specific component of each paired covariate is covariate noise
(errors-in-variables attenuation) and the fitted map is not the map between
the functionals the prototypes represent.

## Mathematical mechanism

```
parent:  (z_old, z_new) = ( f_old(x),            f_t(x) )
C106:    (z_old, z_new) = ( 0.5(f_old(x)+f_old(flip x)),
                            0.5(f_t(x)  +f_t(flip x)) )
```

`flip` is the exact `torch.flip(images, dims=(3,))` used by
`create_distributions`.  With view noise `z_± = m(x) ± η(x)`, `E[η|x]=0`:
`Φ(x)=0.5(z_+ + z_-)` has `E[Φ|x]=m(x)` and `Var(Φ|x)=½σ²` vs `σ²` for the
single view; the linear errors-in-variables attenuation `s²/(s²+σ²)` improves
to `s²/(s²+½σ²)` at unchanged population optimum.  For a flip-invariant
model `Φ = f` and the pair equals the parent's bit-for-bit.

Observables (numeric fields of the `h6_c106_2vbr` event per boundary):
`c106_pooled_batches`, `c106_pooled_samples`, `c106_refit_epochs`, and the
mean relative flip gaps `c106_view_gap_old`, `c106_view_gap_new`.

## Wiring

- `src/approach/h6_c106_2vbr.py` — `flag_enabled`, `two_view_pooled`,
  `refit_pair_features`, `RefitPairStats`.
- `src/approach/h6_invariant_ops.py` — `H6InvariantConfig`
  `use_boundary_refit_two_view_pairs: bool = False` (appended last).
- `src/approach/glia61/config.py` — `H6-AR` entry sets the flag True;
  `FROZEN_H6_EFF` unchanged.
- `src/approach/bicyc_lebt.py` — `_adapt_routed` and
  `_adapt_unrouted_quadrature` pair computation routed through
  `refit_pair_features`; `_h6_affine_support_teacher` pools its paired rows;
  record emitted via `_apg_emit`.  Env kill switch `GLIA_H6_C106=0`.
- `tests/test_h6_c106_2vbr.py` — 7 CPU contract tests.

## Invariants

I1 flag-off is parent bit-for-bit (no flip forward, no extra RNG, no record);
I2 loss, alpha/beta, affine-anchor weight, optimiser, scheduler, clip,
transport write and readout unchanged; I3 deterministic (`torch.flip`, no new
RNG); I4 both boundary paths and the affine teacher use the same pooled
functional; I5 telemetry finite numeric fields only.

## Falsifier / prediction

`c106_view_gap_new ~ 0` (inert), flag-off parity broken, or no coverage gain
vs parent C074 10ep (P0 8/10, P3 16/20; any negative signed delta fails).
Predicted: `c106_pooled_batches > 0`, `c106_view_gap_new > 0` at every
boundary; better boundary-map estimate in the short P3 refit; fragile cells
(P0 t5/t9, P3 t8/t13/t14/t19) and P3 coverage improve; smaller 30ep/200ep
acquisition-tail loss.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Stored prototypes are two-view pooled functionals (mean and covariance of f(x) and f(flip x)) while the boundary A-map and its paired ridge-affine teacher are regressed on single-view pairs (f_old(x), f_t(x)); the view-specific feature component acts as covariate noise and mis-specifies the regression functional. Pooling both sides of every boundary-refit pair over the two views aligns the regression functional with the pooled prototype functional and halves the view-noise variance.", "falsifier": "c106_view_gap_new ~ 0 on real batches (inert), or flag-off path not bit-identical to the parent, or the 10ep seed0 gate shows no coverage gain over parent C074 (P0 8/10, P3 16/20) with any negative signed delta.", "activation_counts": ["lebt"], "effect_counters": {"c106_pooled_batches": 1}} -->

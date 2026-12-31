# C135 LCT-A — candidate implementation card (variant A)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Repeated nonlinear QMC push-forward of the stored old-class Gaussians through the boundary adapter injects a curvature residual Cov(Y - T(X)) at every hop, an isotropising blur that flattens the stored correlation shape (C074 200ep P3: cov cond median 395 -> 80, old-class SNR 0.70 -> 0.19, newborn->old capture 13% -> 50%). Replacing the second-moment write by the affine-regression (linear) part Sigma_lin = Cov(Y,X) Sigma^{-1} Cov(X,Y), blended with the parent covariance by the task's own mastery ramp g(D) = min(1, (D/20)^2) (no dead zone, active at 10ep), removes the blur without touching means, variances, masks, loss or readout.", "falsifier": "lct_active == 0 or lct_boundaries_delta == 0 or lct_classes_delta == 0 anywhere; or lct_blend_last_delta < 0.001 on every cell; or lct_resid_frac_mean_delta ~ 0 with lct_blend_last_delta == 0 on every 200ep boundary; or active residual without stored-condition-number / SNR / newborn->old-capture improvement relative to C122/C131 200ep; or any 10ep signed delta <= 0 / coverage P0 < 8/10 / P3 < 16/20; or retention collapse (d_F_last <= 0) at 30ep/200ep without a coverage gain.", "activation_counts": ["lebt", "pgq"], "effect_counters": {"lct_active": 1.0, "lct_boundaries_delta": 1.0, "lct_classes_delta": 1.0, "lct_blend_last_delta": 0.001}} -->

## Hypothesis

Evolve round after the failed reference **C133** (LCT, sha
`b9e037fc78bf`, 10ep `GUARD_FAILED`, `gate_reasons ["mechanism_evidence"]`)
and sibling **C134** (ARPR, sha `43683b4154e3`, 10ep `GUARD_FAILED`). Both
candidates were rejected as **empty ops**: C133's mastery dead zone
`g = clamp((D - 10)/20, 0, 1)^2` is exactly zero on a 10-epoch task, so
`lct_boundaries_delta = 0`, `lct_classes_delta = 0`, `lct_blend_last_delta = 0`
and the six 10ep deltas are the C122 AVP parent's (P0 `+0.887/+2.640/+1.470`,
coverage `10/10`; P3 `+1.364/+2.470/+0.690`, coverage `16/20`); C134's release
was likewise disabled (`arpr_s_mean_delta = 1.0`, `arpr_release_frac = 0`).
**Neither scientific hypothesis was tested.**

C135 keeps the C133 hypothesis and estimator unchanged and removes the dead
zone:

* state-side pathology: each boundary pushes every stored old-class Gaussian
  through the nonlinear adapter and re-estimates `Sigma' = Cov(A_g(X))`; for a
  nonlinear map `Cov(Y) = Cov(Y,X) Sigma^{-1} Cov(X,Y) + Cov(Y - T(X))`, the
  PSD curvature residual is added at every hop and blurs the stored
  correlation shape;
* readout consequence: the L2-normalised Mahalanobis readout
  `P_c = inv(norm_cov(shrink_cov(cov_c, 3)))` ignores the scale and sees only
  the correlation shape, so a flattened old shape gives smaller quadratic
  distances on generic queries than the sharp newborn Gaussian (newborn->old
  capture 13% -> 50% at 200ep);
* mechanism: replace only the second-moment write by the affine-regression
  linear part blended by the task's own mastery time with **no dead zone**,
  so the 10ep screen actually exercises it (mildly) and 30ep/200ep reach the
  full linearized transport.

## Mechanism

```
J_hat      = Cov(Y, X) Sigma^{-1}                     (affine regression Jacobian)
Sigma_lin  = J_hat Sigma J_hat^T = Cov(Y,X) Sigma^{-1} Cov(X,Y)
g(D)       = min(1, (D / 20)^2)                       D = mastery-integrated CE epochs
Sigma_out  = (1 - g) Sigma_mc + g Sigma_lin           Sigma_mc = Cov(Y)  (parent)
```

`D = sum_b mu_b / B`, `mu_b = clamp(1 - CE_ema_b / CE_ref, 0, 1)`,
`CE_ref` = mean CE of the task's first epoch, `B = len(trn_loader)`. Unlike
C133 there is no dead zone: `g > 0` for any `D > 0`; at a 10-epoch boundary
`D ~ 5-8` gives `g ~ 0.06-0.16`, at 30ep `g ~ 0.9-1.0`, at 200ep `g = 1` from
about epoch 21. `Sigma_lin` is PSD, `0 <= Sigma_lin <= Sigma_mc` (Loewner),
equals `Sigma_mc` on affine maps, and keeps the source correlation condition
number closer under an isotropic blur. Means (`mean(Y)`), marginal variances,
`shrink_cov`, the `diag` strategy, `covs_raw`, the LEBT basis, the losses,
the masks, the adapter refit, the APG operator, the readout and the newborn
class path are unchanged.

## Code changes

- `src/approach/h6_c135_lct.py` (new): `flag_enabled`, `reset_task`,
  `observe_mastery`, `mastery_blend`, `linear_covariance`, `corr_cond`,
  `corr_shape_fro`, `transported_covariance`, `record_boundary`,
  `telemetry_record`.
- `src/approach/bicyc_lebt.py`: import; `pre_train_process` resets the mastery
  state with `B = len(trn_loader)`; `_adapt_unrouted_quadrature` and
  `_adapt_routed` replace `cov_raw_new` by the blended covariance when
  `g(D) > 0` (QMC-GC mode only) and record one boundary event;
  `create_distributions` emits the `h6_c135_lct` record per task.
- `src/approach/bicyc_apg.py`: `train_backbone` calls
  `observe_mastery(self, cls_loss)` after backward (flag-gated).
- `src/approach/h6_invariant_ops.py`: appended `use_alternating_varpro`,
  `varpro_alt_rounds`, `use_linearized_cov_transport` (all default off).
- `src/approach/glia61/config.py`: H6-AR entry turns all three on.
- Development parent ported verbatim (as in C129-C134): `h6_c122_avp.py`, two
  call sites, `tests/test_h6_c122_avp.py`.
- `tests/test_h6_c135_lct.py` (new, 17 tests).

## Telemetry

`h6_c135_lct` per task via `_apg_emit`: `lct_active` (1 iff a boundary was
written this task), `lct_boundaries_delta`, `lct_classes_delta`,
`lct_blend_last_delta`, `lct_resid_frac_mean_delta`, `lct_tr_ratio_mean_delta`,
`lct_cond_mc_mean_delta`, `lct_cond_lin_mean_delta`,
`lct_cond_old_mean_delta`, `lct_shape_fro_mean_delta`,
`lct_mastery_epochs_delta`.

## Verification (server CPU, fresh dir `/tmp/h6_c135task_c135_r1`)

- 8 payload files SHA256-verified, 0 mismatches; remote AST rc = 0.
- New tests 17/17 OK; 18-module regression 126/126 OK; remote dir removed.

## Expected behaviour / falsifier

- 10ep: `lct_active = 1`, `lct_boundaries_delta >= 1`, `lct_classes_delta >= 1`,
  `lct_blend_last_delta ~ 0.05-0.2`, mild perturbation of the AVP-parent
  metrics (P0 `+0.887/+2.640/+1.470`, coverage 10/10; P3 `+1.364/+2.470/+0.690`,
  coverage 16/20).
- 30ep: near-full blend on late tasks. 200ep: `g = 1`, stored covariance
  condition number stays closer to its pre-transport value, newborn->old
  capture falls, late-hop newborn diagonal improves while means stay positive.
- Falsified if inert (`lct_resid_frac_mean_delta ~ 0`), untestable, active
  without geometry/capture/diagonal improvement, or if any 10ep signed delta
  <= 0 / coverage fails / retention collapses.

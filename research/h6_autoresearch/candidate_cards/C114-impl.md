# C114 — PVT (Pooled-View Training) — Implementation Card

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The C101 PVQ readout and stored prototypes consume the pooled two-view statistic 0.5(f(x)+f(flip x)), while the training losses and frozen old teacher consume single-view features; training on the pooled two-view statistic and pooled frozen teacher removes view-chord gradient noise and aligns the anchor fixed point with the stored pooled prototypes, improving late-task immediate acquisition while preserving PVQ relative retention.", "falsifier": "pvt_active/chord/shift ~ 0 (inert), or active pooled training (pvt_active=1, pvt_view_chord_mean>0, pvt_old_pool_delta_mean>0) yet any 10ep P0/P3 signed delta <= 0 or coverage < 8/10 / 16/20 or F_last/coverage worse than the exact C101 PVQ parent or no late-task I_t improvement.", "activation_counts": ["apg", "pvt_active"], "effect_counters": {"pvt_view_chord_mean": 0.0001, "pvt_pool_shift_mean": 0.0001, "pvt_old_pool_delta_mean": 0.0001}} -->

- **Candidate ID**: C114 (variant index 1 / B), task `evolve_C113_01_0077f7ca`
- **Config**: `H6-AR-PVT` (exact identical alias of the enabled `H6-AR` production
  entry); flags `use_two_view_flip_consistent_readout=True`,
  `use_pooled_view_query_readout=True` (C101 PVQ frozen base),
  `use_pooled_view_consistent_training=True` (C114 PVT, single new flag)
- **New module**: `src/approach/h6_c114_pvt.py`
- **Telemetry events**: `h6_c114_pvt` (batch + task aggregate), `h6_c101_pvq`,
  `h6_c074_ttfc`
- **Tests**: `tests/test_h6_c114_pvt.py` (9 tests V1–V9), `tests/test_h6_c101_pvq.py`,
  `tests/test_h6_c074_ttfc.py`
- **Base**: `bcf041045a3cf692d1c5156a11b00e29fe0a0cf4` (= C074 `3e2b5361` + harness
  `320acf09`); frozen readout parent C101 PVQ `08d06ee8`

## Mechanism

The C101 PVQ readout scores `q_c(normalize(0.5(f(x)+f(flip x))))` and stored
prototypes have means `mu_c = mean_i 0.5(f(x_i)+f(flip x_i))` (pooled estimator).
Training before C114 used only the single view `f(x)`:

```
parent : features = f(x)                    (CE, AC, APG state, anchor)
         z_old    = old_model(x)            (frozen teacher)
PVT    : features = 0.5 (f(x) + f(flip x))  (before routing / detach)
         z_old    = 0.5 (old_model(x) + old_model(flip x))   (no_grad)
```

For any downstream loss `L(z_p)` with `z_p = 0.5(z_+ + z_-)`:
`dL/dz_+ = dL/dz_- = 0.5 dL/dz_p` (each view receives half of the pooled gradient).
The conditional view noise of `z_p` is `0.5(Sigma_v + Sigma_c)` instead of `Sigma_v`,
and the anchor fixed point `D_g(z_p) = z_old^p` lives in the same estimator coordinate
as the stored prototypes. Losses, weights, masks, APG operator, transport state,
optimizer, schedule and readout are unchanged. Fail-closed to the parent single-view
feature on any exception (reason code + counter).

## Independence from C113 (FNIR)

C113 acts after the loss: it gates the APG-attenuated CE feature gradient using the
stored old-class margin Jacobian Fisher and the current-batch CE Fisher. C114 acts
before the loss: it changes the feature statistic consumed by CE/AC/anchor/cycles and
the frozen old teacher to the pooled two-view statistic that PVQ already uses at
readout and prototype write. Different failure source (gradient attenuation vs
estimator-coordinate mismatch), different mathematics (generalized Fisher eigenfilter
vs two-view pooled estimator), different path (post-CE hook vs training feature
computation and teacher), different telemetry (`fnir_*` vs `pvt_*`) and falsifier.
C114 does not touch gradients, Fisher matrices, APG operator, anchor metric or
transport state.

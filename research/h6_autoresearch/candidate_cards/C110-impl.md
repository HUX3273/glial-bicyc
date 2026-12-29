# C110 — H6-AR-RGF (Readout-Geometry Fisher Objective) — Implementation Card

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "H6-AR's task-local routed linear-head CE spans at most local_C feature-gradient directions (10 on P0, 5 on P3) and the KD anchor only constrains pointwise old-model responses, so neither represents the full 64-D class-conditional angular geometry the Gaussian readout consumes; a label-aware scale-free class-conditional angular Fisher objective on the raw readout view supplies the missing new-task learning signal.", "falsifier": "Active RGF (rgf_active=1, rgf_loss>0, finite rgf_within/rgf_between) yet any 10ep P0/P3 signed delta <= 0 or coverage < 8/10 / 16/20, or rgf_within failing to decrease on real batches.", "activation_counts": ["apg", "rgf_active"], "effect_counters": {"rgf_loss_cummean": 0.0001, "rgf_within_cummean": 1e-06}} -->

- **Candidate ID**: C110 (variant index 1 / B)
- **Config**: `H6-AR-RGF` (exact alias of the enabled `H6-AR` production entry);
  flags `use_readout_geometry_fisher=True`, `rgf_weight=1.0` (frozen a priori)
- **New module**: `src/approach/h6_c110_rgf.py` (`readout_geometry_fisher`)
- **Telemetry event**: `h6_c110_rgf` (`rgf_active`, `rgf_loss`, `rgf_within`,
  `rgf_between`, `rgf_classes`, `rgf_samples`, `rgf_feat_norm`, cumulative means)
- **Tests**: `tests/test_h6_c110_rgf.py` (9 tests)
- **Parent base**: `1981cd9b` (C074 `3e2b5361` + harness sync)

## Mechanism

On the raw shared-feature view `z` (the view from which prototypes and the canonical
readout are built), with `u_i = z_i/||z_i||` and valid classes `C_val = {c: n_c >= 2}`:

```
m_c   = normalize(mean_{i: y_i=c} u_i)
L_W   = mean_i (1 - <u_i, m_{y_i}>)               within-class angular scatter
L_B   = mean_{c<c'} (1 - <m_c, m_{c'}>)           between-class mean scatter
L_RGF = L_W + L_B
```

`L_RGF` is bounded in [0,4], invariant to positive feature rescaling, full-rank and
label-aware; it is added to `total_loss` with frozen weight `1.0` in
`bicyc_apg.Appr.train_backbone` when `features_kd.requires_grad` and the flag is on.
It does not touch the CE/KD losses, KD anchor, readout, transport, APG operator or
optimizer; the CE head remains unchanged on the routed view.

## Independence from C109 (SCC)

C109 surgically replaces the CE+KD feature-gradient sum via a tensor hook when the two
gradients conflict (direction-conflict mechanism). C110 adds a new label-aware
class-conditional objective on the raw readout view (objective-fidelity mechanism, no
gradient surgery). Different causal explanation, mathematics, action path and falsifier.

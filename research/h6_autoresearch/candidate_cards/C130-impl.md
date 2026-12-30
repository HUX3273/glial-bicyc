# C130 SCTW — candidate implementation card (variant B)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The deployed readout (bicyc.Appr.eval via patch_eval_official: official L2-normalised Mahalanobis with C074 TTFC two-view averaging, P_c = inv(Sigma_c + 3 mean_diag(Sigma_c) I)) applies a raw-covariance precision to unit vectors, so each class carries an effective inverse temperature 1/(4 mean_diag(Sigma_c)) and a class with a larger stored covariance trace gets a broader basin in the argmin competition. The boundary transport write re-estimates the old-class covariances from a routed QMC pushforward whose trace change is not tied to the model's actual feature-scale change r = E||z_new||^2 / E||z_old||^2, so over hops the old cohort's precision scale drifts away from the newborn cohort's and old prototypes capture newborn queries when the old cohort is dilated (C074 200ep: newborn queries classified as old 13.4% -> 42-50%). One scalar gauge per boundary forces the transported cohort trace to follow r (dead zone 5%) and is an exact no-op when the transport is already scale-consistent.", "falsifier": "sctw_active == 0 or sctw_classes == 0 anywhere; or sctw_applied == 0 on every 200ep boundary; or gauge applied (|sctw_gain - 1| > 0.05) without newborn diagonal improvement relative to the C122/C128 base; or any 10ep signed delta <= 0 / coverage P0 < 8/10 / P3 < 16/20; or retention collapse at 30ep/200ep.", "activation_counts": ["lebt", "apg"], "effect_counters": {"sctw_active": 1.0, "sctw_classes": 1.0, "sctw_r": 1e-06}} -->

## Hypothesis

The deployed readout on every task is `bicyc.Appr.eval` (via
`patch_eval_official`): official L2-normalised Mahalanobis with C074 TTFC
two-view averaging and `P_c = inv(Sigma_c + 3 mean_diag(Sigma_c) I)`.  Because
`P_c` is built from the RAW covariance but applied to unit vectors, each class
has an effective inverse temperature `1/(4 mean_diag(Sigma_c))`: a class with
a larger stored covariance trace has a smaller precision and a broader basin.
At each boundary the stored old-class covariances are pushed through the
routed map `A_g = x + (A(x)-x) P_A` (QMC-GC) and re-estimated from the pushed
cloud; that pushforward's trace change is not tied to the model's actual
feature-scale change `r = E||z_new||^2 / E||z_old||^2`, so the per-hop ratio
`d_c = tr(Sigma_c^trans)/tr(Sigma_c^old)` compounds over hops and the old
cohort's precision scale drifts away from the newborn cohort's (measured
directly in the current scale).  Dilated old covariances -> too-small old
precision -> old prototypes capture newborn queries (C074 200ep: 13.4% ->
42-50%).

## Mechanism

One scalar gauge per boundary, referenced to the measured feature-scale ratio:

    r   = sum_b ||z_new,b||^2 / sum_b ||z_old,b||^2      (refit pairs, no_grad)
    d_c = tr(Sigma_c^trans) / tr(Sigma_c^old),  d = mean_c d_c
    x   = log(d / r)
    g   = 1                                              if |x| <= 0.05
        = clip(exp(-sign(x)(|x| - 0.05)), 0.5, 2.0)      otherwise
    Sigma_c <- g Sigma_c^trans ,  Sigma_c^raw <- g Sigma_c^raw,trans

Means, relative covariance shapes, relative traces across classes and the
newborn cohort are untouched; `g = 1` exactly when the transport is already
scale-consistent (bit-identical write).

## Code changes

- `src/approach/h6_c130_sctw.py` (new): `flag_enabled`, `reset_task`,
  `accumulate_pairs`, `accumulate_class`, `feature_scale_ratio`,
  `cohort_dilation`, `gauge_of`, `compute_gauge`, `telemetry_record`.
- `src/approach/bicyc_lebt.py`: import; reset in `pre_train_process`; pair
  accumulation at refit epoch 0 and class-trace accumulation in the routed
  state write; gauge application after the loop; `h6_c130_sctw` telemetry
  emission through `self._apg_emit`.
- `src/approach/h6_invariant_ops.py`: `use_transport_scale_consistency`
  (appended last, default False).
- `src/approach/glia61/config.py`: H6-AR enables the flag.
- `tests/test_h6_c130_sctw.py` (new): T1-T6 contract tests.
- C122 AVP ported verbatim as the documented development-parent base
  (`h6_c122_avp.py`, its two call sites, `use_alternating_varpro` /
  `varpro_alt_rounds`, H6-AR entry, `tests/test_h6_c122_avp.py`).

## Telemetry

`h6_c130_sctw` records at each boundary: `sctw_active`, `sctw_classes`,
`sctw_pairs`, `sctw_r`, `sctw_dilation`, `sctw_log_dev`, `sctw_gain`,
`sctw_applied` (max-aggregated per cell by `diag_counts`).

## Verification

CPU tests `tests/test_h6_c130_sctw.py` (6 tests): flag gating, gauge law
(dead zone exact 1, soft-threshold log law, clip, invalid inputs), accumulators
(r, d, invalid entries), `compute_gauge` no-op/shrink/inflate + shape
preservation, telemetry numeric fields, source wiring.

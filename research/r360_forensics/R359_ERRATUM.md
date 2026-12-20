# R359 Erratum — append-only

R360 Stage A confirmed that all registered R344/R351/R354/R359 runs invoke
`patch_eval_official()` before `main_incremental.main()`. For every `lebt_active` task the
runtime evaluator is `super(lebt_mod.Appr, self).eval`, i.e. `approach.bicyc.Appr.eval`, which
with `is_normalization=True` L2-normalizes query features and class means before applying the
saved `covs_inverted`. The class-level `_evaluate_raw_gate()` in `bicyc_lebt.py` is **not** the
runtime evaluator for those tasks.

Corrections to `research/r359_geometry/R359_GEOMETRY_REPORT.md` (original left immutable):

1. The R359 `new_old_competition.csv` used raw-feature Mahalanobis distances with `clamp_min(0)`.
   It is a **counterfactual raw-readout diagnostic**, not the canonical deployed readout.
2. The reported raw old-prediction rates (P0 49.3%/50.3%, P3 60.8%/62.5%) are **not** the
   canonical classifier's error or absorption rates. Under the official normalized evaluator
   the rates are P0 ON 51.11% / OFF 51.38%, P3 ON 67.85% / OFF 67.09% (all-boundary means).
3. R359 score gaps were labelled `pp`. They are **score units**, not percentage points.
4. Class absorption denominators are now explicit: per-old-class prediction counts use all
   current-task validation samples; per-new-class old-prediction rate uses only samples whose
   true label is that new class.
5. The mean-dominated R359 cross-counterfactual (raw: P0 −4.83, P3 −5.36) disappears under the
   official normalized evaluator (P0 +0.004, P3 +0.004); see
   `research/r360_forensics/outputs/r359_official_normalized_cross_counterfactual.csv`.

New versioned outputs and parity checks are in `research/r360_forensics/outputs/`. No R359 file
was deleted or overwritten.

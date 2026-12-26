<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Backbone anti-collapse loss_ac is a canonical-coordinate Cholesky variance hinge on unnormalized features that shuts off above beta=1, explodes below it, and ignores feature-scale drift; replacing it on LEBT-active tasks with a unit-sphere trace-normalized rotation-equivariant logdet(I+M) spectral isotropy penalty keeps a bounded always-on isotropic-spreading gradient, reduces covariance-trace/norm inflation, and lifts LEBT-era acquisition and terminal coverage across protocols and budgets.", "falsifier": "If any LEBT-active task lacks a c055_usia record with usia_enabled=1, batches>0, probes>0, grad_norm_mean>0, or active nonzero USIA gradient fails to reduce trace/norm inflation or improve LEBT-era diag/terminal coverage, or 10ep seed0 fails any of six signed deltas or coverage (P0<8/10, P3<16/20), or 30ep seed0 or 200ep seeds [0,1] fail any gate threshold, the hypothesis is falsified.", "activation_counts": ["pgq", "lebt", "apg"], "effect_counters": {}} -->

# C055 — USIA: Unit-Sphere Spectral Isotropy Anti-Collapse (implementation card)

- **Candidate ID:** C055 (variant A)  **Parent:** C015 / H6-AR  **Base:** `d10a9abf20be8a63d05796aac8dc50b07b78c916`
- **Status:** IMPLEMENTATION_READY (formal gates are Controller-owned)

## Hypothesis (short)

Backbone `loss_ac(features_cls, beta=1)` is a Cholesky hinge on unnormalized features in canonical
coordinate order. Above `L_kk >= 1` its gradient is identically zero (documented feature second
moment grows 3.4x T10 / 6x T20; local 4x-scaled cloud gives parent grad norm 0.0), below `beta` it
has `1/L_kk` backprop amplification and no safe-Cholesky fallback, and its absolute variance target
inflates radial/nuisance variance (within-class trace 2.2x P0 / 6.1x P3 at 30ep) while applying
stronger relative pressure to narrower P3 batches. USIA replaces it on LEBT-active tasks with
`-(gain/D) logdet(I + M)`, `M = D*S/tr(S)`, on RMS-normalized features: strictly convex in the
covariance eigenvalues with unique trace-constrained minimizer at isotropy, exactly rotation-
equivariant and scale-invariant in value, gradient eigenvalues in `[-gain/D, 0]`, finite for
zero/constant/rank-1 features, never shuts off above any threshold.

## Code map

- `src/approach/h6_c055_usia.py` (new): `usia_enabled`, `unit_sphere_spectral_ac`,
  `unit_sphere_spectral_stats`, `backbone_ac_term`.
- `src/approach/h6_invariant_ops.py`: appended `use_unit_sphere_spectral_ac=False`,
  `unit_sphere_ac_gain=3.0` at the end of `H6InvariantConfig`.
- `src/approach/glia61/config.py`: `"H6-AR"` sets `use_unit_sphere_spectral_ac=True` only.
- `src/approach/bicyc_apg.py` `train_backbone`: replaces the two-line `alpha*loss_ac` call with
  `backbone_ac_term`; when active emits `c055_usia` task summary into `apg_s0.jsonl` with
  `batches`, `loss_mean`, `rms_mean`, `trace_s_mean`, `eig_cv_mean`, `probes`, `grad_norm_mean`,
  `parent_grad_norm_mean` (once-per-epoch exact feature-gradient probes via `retain_graph=True`).
- `tests/test_h6_c055_usia.py`: 9 CPU contract tests.

## Invariants

Flag off / `lebt_active=False` returns the exact parent `loss_ac(...)[0]` tensor (bit-identical;
pre-LEBT rows t0-t4 unchanged). Anti-collapse gradient stays on the APG-routed `features_cls`
(`P^T` backward). `L_new2old`, cycles, `L_pair`, LEBT masks, QMC transport, adapter fit, `means`,
`covs`, `covs_inverted`, evaluator and RNG are untouched. No task-index/protocol-literal branch.

## Verification (server CPU, independent copy)

Fresh per-candidate temp dir; payload SHA256 verified; AST rc=0; `tests/test_h6_c055_usia.py`
plus 13-module targeted regression; remote temp dir removed. No GPU/formal training by Worker.

## Formal experiment plan (Controller-owned)

10ep seed0 v3_strict P0/P3 -> 30ep seed0 -> 200ep seeds [0,1]. Audit `diag/apg_s0.jsonl` for one
`c055_usia` record per LEBT-active task with `usia_enabled=1`, `batches>0`, `probes>0`,
`grad_norm_mean>0`, `rms_mean>0`, `0<trace_s_mean<=D` (D=64), and compare `grad_norm_mean` against
`parent_grad_norm_mean`.

## Falsifiers

Missing/inert telemetry (`grad_norm_mean==0` everywhere); active nonzero USIA gradient without
reduced trace/norm inflation or improved LEBT-era diag/coverage; 10ep seed0 fails any of the six
signed deltas or coverage (P0<8/10, P3<16/20); 30ep seed0 or 200ep seeds [0,1] fail any gate
threshold.

# C046 Candidate Card — Eval-Only Readout Precision-Trace Equalization (EPTE)

- **candidate_id**: C046 (variant index 1, worktree `evolve_C045_01_30d8f17f_v2_g1`)
- **status**: IMPLEMENTATION_READY
- **base**: `worktree_base_sha = 90a07eeb820b36f39a32eb37574e69d2cca822a1`
- **changed_files**:
  - `src/approach/h6_invariant_ops.py` (`equalize_precision_traces` operator + config field)
  - `src/approach/glia61/config.py` (H6-AR enables flag)
  - `src/approach/bicyc_lebt_apg.py` (`_c046_apply_readout_precision_trace_equalization` at end of `post_train_process`)
  - `tests/test_h6_c046_readout_trace_equalization.py` (verification contract)

## Scientific hypothesis

In the canonical unit-sphere Mahalanobis readout
`dist_c(u) = (u − m_c)ᵀ P_c (u − m_c)` (`u`, `m_c` L2-normalized,
`P_c = covs_inverted[c] = R_c^{-1}`), the orientation-averaged penalty at fixed
squared prototype distance `δ_c²` is `(δ_c²/D)·tr(P_c)`. Classes whose stored
correlation matrices become anisotropic under repeated independent nonlinear H6
transport (9 hops on P0, 19 on P3 per label space) acquire inflated `tr(P_c)`,
shrinking their effective acceptance basins while deflated-trace classes
over-absorb neighbors. This differential basin-volume bias produces the
interspersed terminal `argmin` flips behind the recurring thin-task coverage
failures (P0 t5/t9, P3 t8/t10/t13/t14/t19) across C015 and all five children.
Equalizing `tr(P_c)` to the seen-class mean via one positive per-class scalar on
`self.covs_inverted` at `post_train_process` — preserving each `P_c`'s
eigenvectors and relative eigenvalue spectrum, and leaving training, transport,
prototypes and covariances bit-identical — removes this eval-only score-scale
heterogeneity and should recover terminal per-task coverage on both protocols.

## Mathematical mechanism

- Orientation expectation: `E[v vᵀ] = I/D` ⇒
  `E[dist_c | δ_c] = (δ_c²/D)·tr(P_c)` exactly.
- `R_c` unit-diagonal correlation (`tr(R_c)=D`, eigenvalues in `(0,D)`):
  `tr(R_c^{-1}) ≥ D`, equality iff `R_c = I`; anisotropy inflates `tr(P_c)` via
  small eigenvalues of `R_c`.
- Rule: `P'_c = (τ*/τ_c)·P_c`, `τ_c = tr(P_c)`, `τ* = mean_c τ_c`.
  Then `tr(P'_c) = τ*` for all classes (`cv_after = 0`), eigenvectors unchanged,
  relative eigenvalue ratios unchanged, symmetry/PD preserved, exact identity
  when all traces already equal.
- Distances scale as `dist'_c = (τ*/τ_c) dist_c`, so only relative trace ratios
  move cross-class `argmin` boundaries.

## Intervention surface

- `h6_invariant_ops.py`: `equalize_precision_traces(precisions,
  target_trace=None)` (float64 internals, strict validation, stats) +
  `H6InvariantConfig.use_readout_precision_trace_equalization=False`.
- `glia61/config.py`: flag enabled **only** for `H6-AR`.
- `bicyc_lebt_apg.py`: end of `post_train_process` (after all parent hooks) calls
  `_c046_apply_readout_precision_trace_equalization(t)`, which operates
  `no_grad` on `self.covs_inverted` (`copy_`), increments `_c046_apply_events`
  and emits `c046_readout_precision_trace_equalization` via `_apg_emit`
  (`diag/apg_s<seed>.jsonl`). Fail-safe on invalid input (`active=0`, no
  mutation). `self.means`, `self.covs`, `self.covs_raw`, PGQ/QMC state, model,
  adapter/distiller and optimizer untouched; `covs_inverted` is rebuilt fresh
  from untouched `self.covs` in the next task's `train_loop`, so the transform is
  memoryless per stage and only `official_eval → bicyc.Appr.eval` consumes it.

## Testing evidence

- Local AST parse of all changed/new Python files: OK.
- Server CPU (fresh candidate-specific temp directory, base archive
  `90a07eeb…`, per-file SHA256 verification): new test module, AST, targeted
  regressions. Results recorded in
  `D:/Desktop/H6 generalization/_evidence_evolve_C045_01_30d8f17f/`.
- Verification contract: exact trace equalization; eigenvector/relative-spectrum
  preservation; symmetry/PD/input immutability; uniform-trace no-op; single
  class and explicit target; validation rejection; `post_train_process`
  mutating only `covs_inverted` and emitting one record; direct real
  `bicyc.Appr.eval` prediction change from equalized precisions; MRO proof
  that `super(bicyc_lebt.Appr, self).eval` resolves to `bicyc.Appr.eval`.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "In the canonical unit-sphere Mahalanobis readout, the orientation-averaged class penalty scales with tr(P_c)/D so heterogeneous precision traces induced by repeated per-class nonlinear transport create differential basin-volume bias; rescaling each eval-only precision matrix P_c in self.covs_inverted by a positive scalar to equalize tr(P_c) while preserving eigenstructure removes this bias without touching training, state or prototypes.", "falsifier": "Verified equalization (c046_readout_precision_trace_equalization records with trace_cv_after < 1e-4 and nonzero scale spread) yet 10ep coverage < 8/10 on P0 or < 16/20 on P3, any signed canonical delta <= 0, or weak-tail tasks unchanged relative to C015.", "activation_counts": ["apg", "lebt"], "effect_counters": {}} -->

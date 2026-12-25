# C045 Candidate Card — Bypass-Decoupled New-to-Old Spectral Distillation (BDS)

- **candidate_id**: C045 (variant index 0, worktree `evolve_C045_01_30d8f17f_g1`)
- **status**: IMPLEMENTATION_READY
- **base**: `worktree_base_sha = 90a07eeb820b36f39a32eb37574e69d2cca822a1`
- **changed_files**:
  - `src/approach/h6_invariant_ops.py` (config field + `bypass_detached_residual_map`)
  - `src/approach/glia61/config.py` (H6-AR enables flag)
  - `src/approach/bicyc_lebt.py` (`_c045_d_transport_map` integration + telemetry)
  - `tests/test_h6_c045_bypass_detached_distill.py` (verification contract)

## Scientific hypothesis

In the routed new-to-old LEBT distillation target
`L_new2old = MSE(D_g(z_new), z_old)`, the non-parametric identity-bypass term
`(I − P_D)` of the `LEBTSpectralTransport` Jacobian injects a direct Euclidean
pull of current-task backbone features `z_new` toward the frozen `old_model`
features `z_old` on the same current-task inputs, outside high-mask modes and
independently of the learned distiller map. This hardwired cross-frame regression
suppresses new-class feature deformation, producing the newest-task acquisition
deficits (P0 t9 / P3 t19 with forgetting = 0 but terminal deltas −2.0/−2.6) and
the thin-task coverage losses that made every C015 child fail the 10ep gate by
one covered task per protocol (P0 7/10, P3 15/20) despite six positive aggregate
deltas. Stop-gradient on the residual bypass of `D_g` removes exactly this
non-parametric feature-gradient component while keeping forward loss values,
distiller-parameter gradients and all other losses bit-identical.

## Mathematical mechanism

- `D_g(x) = x + (D(x) − x) P_D`; define `D_g^{bd}(x) = sg(x) + (D(x) − sg(x)) P_D`.
- Forward: `D_g^{bd}(x) = D_g(x)` exactly (stop-gradient shares the same float
  values), so `L^{bd}(x) = L(x)`.
- Distiller-parameter gradients: `∂D_g^{bd}/∂θ_D = (∂D/∂θ_D) P_D = ∂D_g/∂θ_D`.
- Backbone feature gradient: `∇_x L_parent − ∇_x L_bd = (2/(B·S)) e (I − P_D)^T`
  with `e = D_g(z_new) − z_old`; the learned-map term `(2/(B·S)) e J_D^T P_D`
  is preserved. `P_D` eigenvalues are floored at 0.15, so the removed term is
  structurally non-zero on the complement of the old spectral subspace; at
  `P_D = I` it is exactly zero.

## Intervention surface

- `src/approach/h6_invariant_ops.py`: `bypass_detached_residual_map` +
  `H6InvariantConfig.use_bypass_detached_d_transport=False` (default inert).
- `src/approach/glia61/config.py`: flag enabled **only** for `H6-AR`.
- `src/approach/bicyc_lebt.py`: `z_old_hat` in `_distill_routed` is produced by
  `_c045_d_transport_map`; per-batch exact removed-gradient telemetry;
  per-task `c045_bds_new2old_bypass_detach` record via `_apg_emit` in
  `post_train_process`.

No adapter fitting, optimizer, loss term, state object, QMC cloud, readout or
protected file is modified. No protocol/seed/task-index branching.

## Testing evidence

- Local AST parse of all changed/new Python files: OK.
- Server CPU (fresh candidate-specific temp directory, base archive
  `90a07eeb…`, per-file SHA256 verification): new test module, AST, targeted
  regressions. Results recorded in
  `D:/Desktop/H6 generalization/_evidence_evolve_C045_01_30d8f17f/`.
- Verification contract: forward bit-identity; distiller gradient invariance
  (≤1e-7); exact removed-gradient identity (≤1e-6); `P=I` zero-removal
  boundary; identity-net analytic Jacobian `P_D`; gating/telemetry/reset;
  real `_distill_routed` flag on/off integration (loss values identical,
  distiller grads identical, backbone grads differ).

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The non-parametric identity-bypass Jacobian term (I - P_D) of the LEBTSpectralTransport D_g map injects an unwanted cross-frame Euclidean pull of current-task backbone features toward frozen old_model features, suppressing new-class feature deformation and producing the newest-task acquisition deficits and thin-task coverage losses of the C015 lineage; stop-gradient on the bypass removes exactly this feature-gradient term while preserving forward loss values and distiller-parameter gradients.", "falsifier": "Verified nonzero removed bypass gradient (c045_bds_new2old_bypass_detach records with removed_bypass_grad_norm_mean > 0) yet 10ep coverage < 8/10 or < 16/20, any signed canonical delta <= 0, or newest-task terminal/introduction deltas unchanged relative to C015.", "activation_counts": ["apg", "pgq"], "effect_counters": {}} -->

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Building the LEBT old-space routing basis U_old from the unit-sphere class-centre scatter S_b^ang (L2-normalised stored class means) instead of the raw Euclidean scatter S_b removes per-class radial norm heterogeneity from the D-map protection/transport subspace, matching the canonical normalized-Mahalanobis readout geometry (is_normalization=True) and reducing cross-task interference (dgap) and lifting terminal coverage on P0 and P3.", "falsifier": "If every LEBT-active boundary records c062_normalized_center_basis=true, old_basis_geometry='normalized_center_scatter' and finite c062_mean_norm_cv / c062_norm_vs_raw_basis_overlap (with overlap < 1 - 1e-6), yet 10ep seed0 fails any of the six signed deltas or terminal coverage (P0 < 8/10, P3 < 16/20), or 30ep/200ep gates fail, the hypothesis is falsified. Missing c062_* telemetry means the mechanism did not execute and the test is invalid.", "activation_counts": ["lebt", "apg", "pgq"], "effect_counters": {}} -->

# C062 — Angular class-centre routing basis (ACB)

- **Candidate ID:** C062 (variant B, `variant_candidates[1]`, `variant_worktrees[1]`)
- **Base:** `d7dbe41fac218d1867ecbde38b1081034fa0ddba` (C015 `7dfec3241f23` + harness sync)
- **Direction:** D — discriminative LEBT routing-basis dynamics, refined to the mismatch
  between the raw Euclidean old-space basis and the canonical normalised readout geometry.
- **Changed files (9):** `src/approach/h6_invariant_ops.py`, `src/approach/glia61/config.py`,
  `src/approach/lebt_controller.py`, `tests/test_h6_c062_normalized_center_basis.py`,
  `research/h6_autoresearch/variants/C062/{research_spec.md,research_pseudocode.md,research_evidence.md,scientific_fields.json}`,
  `research/h6_autoresearch/candidate_cards/C062-impl.md`.

## Problem

C015 (H6-AR) passes 10ep but fails 30ep; its remaining coverage losses are cross-task
interference (`dgap` negative: 10ep P0 −0.91, P3 −2.04; 30ep P3 t1..t5 −1.0..−4.0 with
non-negative `dtaw`). The canonical readout is L2-normalised: `run_h6_reset.py:432`
passes `--normalize`, `bicyc.py:168` sets `is_normalization=True`, and `bicyc.py:699-700`
computes `diff = F.normalize(features) - F.normalize(self.means)`. Only class-mean
directions matter to the decision. Yet the LEBT old-space routing basis `U_old` is the
eigenbasis of the raw Euclidean class-mean scatter
`S_b = (1/n_old) sum_c (mu_c - mu_bar)(mu_c - mu_bar)^T`
(`lebt_controller.py:829` → `h6_invariant_ops.py` class-centre branch), which weights
each class by `||mu_c||^2`. Per-class norm heterogeneity (norms grow along the chain and
differ by cohort/hop count; P3 has 15 LEBT hops vs P0 5) rotates `U_old`, `e_old`,
`v_old = diag(U_old^T C_slow U_old)`, `ca_old`, `ov_old`, `M_D`, `P_D` and `W_cyc`
toward radial directions the readout ignores.

## Hypothesis

Build `U_old` in the readout's own geometry: normalise each stored class centre to the
unit sphere before centring and forming the scatter,
`S_b^ang = (1/n_old) sum_c (u_c - mean(u))(u_c - mean(u))^T` with `u_c = mu_c/||mu_c||`.
`U_old^ang = eig(S_b^ang)` is exactly invariant to per-class positive rescaling
`mu_c -> s_c mu_c`, so the D-map's protected/transported subspace tracks angular class
separation instead of radial norm drift, reducing `dgap` and lifting terminal coverage on
P0 and P3 with one shared configuration and no new scalar.

## Mathematics

Parent `S_b` → `U_old`, `e_old` (soft mask over top `k_eff = clip(round(PR), 2, 12)`),
`v_old = diag(U_old^T C_slow U_old)`, `ca_old = Consolidation(v_old/sum v_old)`,
`ov_old = sigmoid(log(e_cur_old/e_old)/width)`, `core = ca_old(1-ov_old)`,
`bridge = ca_old ov_old`, `M_D = floor_D + (1-floor_D) core + bridge_D bridge`,
`P_D = U_old diag(M_D) U_old^T`, `W_cyc = ca_old/mean(ca_old)`.

C062: `u_c = mu_c/max(||mu_c||_2, eps)`, `z_c = u_c - mean_c(u_c)`,
`S_b^ang = (1/n_old) sum_c z_c z_c^T`, `U_old := eig_desc(S_b^ang)`; all derived formulas
unchanged. Properties: (i) `S_b^ang({s_c mu_c}) = S_b^ang({mu_c})` for `s_c > 0`; (ii)
`U_old^ang` orthonormal, `M_D in [0.15, 1]`, `P_D` symmetric with spectrum in `[0.15, 1]`;
(iii) no new scalar and no protocol/task information.

## Implementation

* `src/approach/h6_invariant_ops.py`: `H6InvariantConfig.use_normalized_center_basis: bool = False`
  (appended last); class-centre `else` branch of `build_full_discriminative_basis`
  normalises `zf` rows with `F.normalize(p=2, dim=-1, eps=1e-8)` before centring when on.
* `src/approach/glia61/config.py`: `H6-AR` entry sets `use_normalized_center_basis=True`
  (frozen base hash unchanged); no other variant.
* `src/approach/lebt_controller.py` `LEBTController.build()`: `_basis_geometry` becomes
  `"normalized_center_scatter"`, computes `c062_mean_norm_cv` (CV of `||mu_c||`) and
  `c062_norm_vs_raw_basis_overlap` (mean over raw-basis columns of max |cos| with active
  `U_old`), records them plus `c062_normalized_center_basis` in `self.records` and copies
  into `glial_diag(t)` JSONL. Flag off -> bit-identical parent arithmetic.
* `tests/test_h6_c062_normalized_center_basis.py`: 6 CPU tests (config/H6-AR-only/frozen
  hash; unit-sphere scatter identity; per-class positive-rescale invariance vs raw
  non-invariance; parent parity off; `P_D` spectral bounds both paths; telemetry).

## Verification contract

Local CPU 6/6 OK. Server CPU: independent fresh directory with base `git archive` +
payload, per-file SHA256, AST, new tests + 13 related regression modules. Formal
10ep/30ep/200ep v3_strict experiments scheduled/adjudicated only by Controller (Worker
runs no GPU training).

## Falsification conditions

1. Any LEBT-active boundary lacks `c062_normalized_center_basis=true`,
   `old_basis_geometry == "normalized_center_scatter"`, or the two diagnostics (invalid
   test, not falsification).
2. 10ep seed0 v3_strict fails: any of six signed deltas <= 0, P0 coverage < 8/10, or
   P3 coverage < 16/20.
3. 30ep seed0 fails any signed delta or either coverage threshold; 200ep two-seed mean
   has any signed delta <= 0 or either seed coverage < 80%.
4. Diagnostic: angular basis active (`overlap < 1 - 1e-6`) but `dgap` not less negative
   and old-cohort terminal deltas not improved vs C015 profile.

## Predicted effects

* **P0:** `dgap` less negative on t5/t9; old-cohort terminal deltas improve over C015's
  `[3.4,0.0,3.2,1.0,2.7,-0.3,5.8,0.2,0.4,-2.0]`; six deltas > 0; coverage >= 8/10.
* **P3:** larger effect (15 hops vs 5): `dgap` improves on t8/t13/t14/t19; coverage
  >= 16/20; six deltas > 0.
* **Long horizon:** slower 30ep early-cohort erosion (C015 30ep P0 5/10, P3 13/20);
  keep A_last/A_inc/F_last > 0 at 30ep and 200ep seeds [0,1].

## Research notes

Independent of sibling C061 (which sets `U_new := U_old` for the A-map gate and leaves
`U_old` untouched): C062 changes only the old-space basis statistic (unit-sphere class
centres), affecting `U_old`, `e_old`, `v_old`, `ca_old`, `ov_old`, `M_D`, `P_D`, `W_cyc`
(D-side), while `U_new`, `P_A`, `M_A`, `ca_new`, `W_cyc_new` remain the parent's. The
prior old-basis/mask family (C007/C012 whitened Fisher, C017 inertia, C022 SNR mask,
C049 Rayleigh rescoring, C050 polarity, C010 overlap attenuation) did not normalise class
centres and did not claim per-class positive-scale invariance. Formal Gate results pending
Controller.

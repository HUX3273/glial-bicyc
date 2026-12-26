# C062 — Angular class-centre routing basis (ACB)

Candidate card (variant B, `variant_candidates[1]` = C062, worktree
`evolve_C061_01_6e01556d_v2_g1`, base `d7dbe41fac218d1867ecbde38b1081034fa0ddba` = C015
`7dfec3241f23` + harness sync).
Direction: D (discriminative LEBT routing-basis dynamics), refined to the geometry
mismatch between the LEBT old-space routing basis and the canonical normalized readout.

## 1. Problem and hypothesis

**Problem.** C015 (H6-AR) passes the 10ep v3_strict screen but fails 30ep, and the
canonical metric decomposition shows that its remaining coverage losses on both protocols
are driven by *cross-task interference*: within-task accuracy change `dtaw` is positive
whenever measured (10ep mean +2.35 P0 / +3.98 P3) while the cross-task gap change `dgap`
is negative (mean −0.91 P0 / −2.04 P3), cancelling the gains on P0 t5/t9 and P3
t8/t13/t14/t19 (30ep P3 early tasks t1..t5: `dgap` −1.0..−4.0 with non-negative `dtaw`).

**Source-verified mismatch.** The canonical H6-AR (and official BiCyC) readout is
scale-invariant in the class-mean radial component: `fsccl74/run_h6_reset.py:432` passes
`--normalize`, `bicyc.Appr.__init__` sets `is_normalization = True` (`src/approach/bicyc.py:168`),
and `bicyc.Appr.eval` computes
`diff = F.normalize(features) - F.normalize(self.means)` (`bicyc.py:699-700`) before the
per-class normalized-Mahalanobis score. Only *directions* of features and stored class
means matter to the decision.

In contrast, the LEBT old-space routing basis is built from the **raw Euclidean**
between-class scatter of the stored class means:

* `LEBTController.build()` passes `appr.means[:n_old]` (unnormalised) to
  `_hooks.discriminative_old_basis(_centres, covs=_covs)` (`src/approach/lebt_controller.py:829`);
* in `DiscriminativeSpectralRouter.build_full_discriminative_basis`, the
  `whitened_centers_fisher` mode with `grad_z=None` falls to the class-centre branch
  `scatter = zc^T zc / B` (`src/approach/h6_invariant_ops.py:745`);
* `U_old` = eigenbasis of `S_b = (1/n_old) sum_c (mu_c - mu_bar)(mu_c - mu_bar)^T`.

Because `S_b` weights each class centre by the square of its norm `||mu_c||²`, any
per-class norm heterogeneity (the feature norm grows along the task chain and differs by
cohort/hop count) rotates `U_old` and the derived `v_old = diag(U_old^T C_slow U_old)`,
`ca_old`, `ov_old` (via `e_old` from the S_b spectrum), `M_D`, `P_D = U_old diag(M_D) U_old^T`
and the old-side cycle weight `W_cyc = ca_energy/mean(ca_energy)` toward directions that are
*discriminative only through radial norm differences* — directions the normalised readout
cannot see — and away from the angular class-separation directions that actually decide
`tag`/`taw`.

**Hypothesis (C062, ACB).** The old-space routing basis must be built in the readout's own
geometry: normalise every stored class centre to the unit sphere before centring and
forming the between-class scatter,
`S_b^ang = (1/n_old) sum_c (mu_c/||mu_c|| - mbar_u)(mu_c/||mu_c|| - mbar_u)^T`,
with `U_old^ang = eig(S_b^ang)`, and leave every downstream formula unchanged
(`v_old`, `e_old`, `ca_old`, `ov_old`, `core/bridge`, `M_D`, `P_D`, `W_cyc`). Because
`S_b^ang` is exactly invariant to arbitrary per-class positive rescaling
`mu_c -> s_c mu_c (s_c > 0)`, the D-map's protection/transport subspace then tracks
angular class separation rather than radial norm drift, reducing the cross-task
interference `dgap` and lifting terminal coverage on P0 and P3 with one shared
configuration and no new scalar hyper-parameter.

## 2. Historical evidence and novelty boundary

* C015 (`7dfec3241f23`): 10ep P0 +1.44/+0.469/+1.73, 8/10; P3 +1.94/+0.909/+0.74, 16/20;
  30ep failed (P0 5/10, P3 13/20, `d_F_last` −0.43).
* Old-basis / mask family already falsified at 10ep: C007 (whitened Fisher, 30ep fail),
  C012 (whitened-Fisher dispatch fix, P0 4/10 P3 8/20), C017 (basis inertia, P0 7/10
  P3 15/20), C022 (SNR mask on returned columns, P0 9/10 P3 15/20), C049 (FMRP Rayleigh
  rescoring, P0 7/10 P3 13/20), C050 (D-map polarity swap, P0 5/10 P3 10/20), C010
  (attenuate `M_A` via `ov_new`, P0 7/10 P3 16/20).
* Those candidates either whitened the scatter by the within-class covariance `S_w`
  (C007/C012), re-scored the columns/mask (C017/C022/C049), or changed the D-map branch
  polarity (C050). None compared the *radial metric* of the class-mean scatter with the
  canonical normalised readout; none normalised the class centres. C062's object is the
  unit-sphere class-centre scatter, i.e. the angular geometry the `--normalize` readout
  actually consumes, and its defining property is exact per-class positive-scale
  invariance (the raw Euclidean `S_b` is not invariant).
* C054 (tangent-projected readout covariance), C048 (spherical prototype mean), C053
  (radial-equalised CE) touched the readout/CE geometry; C062 touches only the LEBT
  routing-basis construct `U_old` and its derived masks/weights, leaving the readout and
  losses unchanged.

## 3. Mathematics

Let the stored old-class means at boundary `t` be `mu_c in R^S`, `c = 1..n_old`, and
`C_slow` the trace-normalised EMA of the mean within-class covariance.

Parent:
```
z_c   = mu_c - mean_c(mu_c)
S_b   = (1/n_old) sum_c z_c z_c^T
U_old = eig_desc(S_b)                     (orthonormal S x S)
rel_j = lambda_j / lambda_1 (j <= k_eff), k_eff = clip(round(PR(lambda)), 2, 12)
e_old = soft_mask(rel) / sum,  (finite support <= k_eff)
v_old = diag(U_old^T C_slow U_old);  ca_old = Consolidation(v_old / sum v_old)
ov_old = sigmoid((log e_cur_old - log e_old) / ov_width), e_cur_old = var(Zc U_old)/sum
core = ca_old (1 - ov_old), bridge = ca_old ov_old
M_D = floor_D + (1 - floor_D) core + bridge_D bridge;  P_D = U_old diag(M_D) U_old^T
```
C062 replaces only `U_old` (and hence everything derived from it):
```
u_c   = mu_c / max(||mu_c||_2, eps)
z_c^a = u_c - mean_c(u_c)
S_b^ang = (1/n_old) sum_c z_c^a (z_c^a)^T
U_old^ang = eig_desc(S_b^ang)
```
and recomputes `e_old`, `v_old`, `ca_old`, `ov_old`, `M_D`, `P_D`, `W_cyc` with the same
formulas on `U_old^ang`.

Properties (unit-tested):
1. **Per-class positive-scale invariance.** For any `s_c > 0`,
   `S_b^ang({s_c mu_c}) = S_b^ang({mu_c})`, so `U_old^ang` is unchanged; the parent raw
   `S_b` changes.
2. **Readout-matched geometry.** The readout's discriminative score depends on
   `F.normalize(features)` and `F.normalize(means)` only; the top eigen-directions of
   `S_b^ang` are the directions of maximal angular spread of the stored class centres.
3. **Spectral bounds preserved.** `U_old^ang` is orthonormal; `M_D in [0.15, 1]` and
   `P_D` is symmetric with spectrum in `[0.15, 1]`; the formulas for `v_old`, `ca_old`,
   `ov_old`, `M_D`, `P_D`, `W_cyc` are unchanged.
4. **No new hyper-parameter, no protocol/task information.** Only the stored class means
   already used by the parent.

Diagnostics recorded per boundary in `lebt_s0.jsonl`:
`c062_normalized_center_basis` (flag), `c062_mean_norm_cv` (coefficient of variation of
`||mu_c||`, measuring the radial heterogeneity that motivates the change),
`c062_norm_vs_raw_basis_overlap` (mean over raw-basis columns of max |cosine| with the
active `U_old`; <1 shows the two bases differ), plus `old_basis_geometry` =
`"normalized_center_scatter"` and the parent's `M_D_mean`, `P_D_trace`, `old_basis_rank`,
`old_basis_entropy`, `e_old_top5`.

## 4. Mechanism path and code mapping

* `src/approach/h6_invariant_ops.py`: `H6InvariantConfig.use_normalized_center_basis: bool = False`
  (appended last); in `DiscriminativeSpectralRouter.build_full_discriminative_basis`, the
  class-centre `else` branch normalises `zf` rows with `F.normalize(p=2, dim=-1, eps=1e-8)`
  before centring when the flag is on.
* `src/approach/glia61/config.py`: enabled only on the `H6-AR` entry
  (`use_normalized_center_basis=True`); `FROZEN_H6_EFF` untouched (hash
  `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`).
* `src/approach/lebt_controller.py` `LEBTController.build()`: record
  `_basis_geometry = "normalized_center_scatter"` when the flag is on, compute the
  `c062_*` diagnostics right after `U_old` is built, and write them into `self.records`
  + `glial_diag(t)` JSONL.
* No change to `bicyc_lebt.py`, `bicyc_lebt_apg.py`, `bicyc.py`, `pgq_state.py`,
  `fsccl74/run_h6_reset.py`, the readout, the losses, APG or protected files.
* `tests/test_h6_c062_normalized_center_basis.py`: 6 tests (config/H6-AR-only/frozen hash;
  unit-sphere scatter identity; per-class positive-rescale invariance vs non-invariance of
  the raw basis; parent parity when off; `P_D` spectral bounds both paths; telemetry).

## 5. Invariants

1. Flag off -> parent arithmetic bit-identical (`U_old` = raw Euclidean S_b eigenbasis,
   no telemetry difference).
2. `U_old^ang` orthonormal, `P_D` symmetric with eigenvalues in [0.15, 1].
3. Exact invariance of `U_old^ang` under any per-class positive rescaling of the stored
   class means; no invariance claim for the parent raw basis.
4. `C_slow`, `C_slow` updates, `M_A`, `P_A`, `U_new`, `W_cyc_new`, the losses, APG and
   readout untouched (C062 is D-side only).
5. No task index, task position, protocol label, future information, replay, or new
   hyper-parameter enters the mechanism.

## 6. Verification contract

* Local CPU unit tests: 6 tests in `test_h6_c062_normalized_center_basis.py`
  (config, geometry identity, scale invariance, parent parity, spectral bounds, telemetry).
* AST parse of all changed Python files.
* Server CPU test in a fresh, precisely named temporary directory holding `git archive`
  of the base commit plus the candidate payload, per-file SHA256 verification before
  testing, new tests + related regression modules (13-module set), directory removal
  afterwards.
* Formal 10ep seed0 (P0, P3) v3_strict screen by Controller; inspect `lebt_s0.jsonl`
  `c062_*` and `M_D_mean`/`P_D_trace` before reading metrics.

## 7. Falsification conditions

1. Mechanism did not execute: any LEBT-active boundary (`t >= 5`) lacks
   `c062_normalized_center_basis=true` or `old_basis_geometry == "normalized_center_scatter"`,
   or `c062_mean_norm_cv` / `c062_norm_vs_raw_basis_overlap` missing. Missing telemetry
   invalidates the test rather than falsifying the hypothesis.
2. 10ep seed0 v3_strict fails: any of the six P0/P3 signed deltas <= 0, P0 terminal
   coverage < 8/10, or P3 terminal coverage < 16/20.
3. 30ep seed0 fails any signed delta or either coverage threshold; or 200ep two-seed mean
   has any signed delta <= 0 or either seed terminal coverage < 80%.
4. Diagnostic falsifier: the angular basis is active (`c062_*` present and
   `c062_norm_vs_raw_basis_overlap < 1 - 1e-6`) yet `dgap` does not become less negative
   or old-cohort terminal deltas do not improve relative to the C015 profile.

## 8. Experiment plan (Controller-scheduled; Worker runs no GPU training)

* v3_strict 10ep seed0 screening (P0 + P3); 30ep seed0 confirmation; 200ep seeds [0, 1]
  acceptance if the earlier stages pass.
* Read first: `lebt_s0.jsonl` `c062_*` fields, `old_basis_geometry`, `old_basis_rank`,
  `M_D_mean`, `P_D_trace`, `lebt_old_sig_trace`, `lebt_old_between_trace`; then canonical
  per-task terminal deltas, coverage and six signed deltas, and where available the
  taw/tag decomposition (`dtaw` vs `dgap`).
* Stop rule: 10ep failure stops the ladder (no 30ep request).

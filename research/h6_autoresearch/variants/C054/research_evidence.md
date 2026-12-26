# C054 — TPRC research evidence

## Source-level facts (base commit `260a091d6aa1f1492e16eefa0aeb4b1cc9184f03`)

- `src/approach/bicyc.py` `Appr.eval` (lines ~681-714): official Bayes readout
  with `is_normalization=True`:
  `diff = F.normalize(features, p=2, dim=-1) - F.normalize(self.means, p=2, dim=-1)`;
  `res = diff @ self.covs_inverted @ diff`; `argmin(dist, dim=1)`.
- `src/approach/bicyc.py` `Appr.train_loop` (lines ~339-367): after
  `create_distributions`,
  `covs = self.covs.clone(); for i: covs[i] = self._symmetrize(self.shrink_cov(covs[i], 3));`
  `if self.is_normalization: covs = self.norm_cov(covs); self.covs_inverted = torch.linalg.inv(covs)`.
- `src/approach/bicyc.py` `shrink_cov` (lines ~719-726): `cov + alpha1 *
  mean(diag(cov)) I + alpha2 * offdiag_mean (1-I) + 1e-8 I`; `norm_cov`
  (lines ~729-733): `cov_ij / (sqrt(diag_i) sqrt(diag_j) + 1e-12)`.
  Both are positively homogeneous (scalar multiples of the covariance cancel),
  so the `1/||mu||^2` factor of the normalisation Jacobian is irrelevant.
- `src/approach/bicyc_lebt.py` `_adapt_routed` / `_adapt_unrouted_quadrature`:
  QMC clouds are generated from `old_means` and `old_covs = self.covs.clone()`
  and pushed through `A_g`; `covs_raw[c]` stores the raw mapped covariance,
  `covs[c] = shrink_cov(covs_raw[c], 0)`. `self.covs` is therefore read by
  transport and by `apg_support_confidence` / `amap_separability_loss`; TPRC
  never modifies `self.covs`, only `self.covs_inverted`.
- `src/approach/lebt_controller.py` `build()`: `Sig = appr.covs_raw[:n_old].mean(0)`
  feeds `C_slow`, `U_old`, `P_A/P_D`, `W_cyc`; unchanged by TPRC.
- `fsccl74/run_h6_reset.py` `patch_eval_official`: LEBT-active eval is the
  official `bicyc.Appr.eval`, so `covs_inverted` is the only readout state a
  candidate can change without touching the evaluator.

## Historical experimental facts (read-only evidence)

- C015 30ep (ALGORITHM_GATE_FAILED, P0 5/10, P3 13/20): mean raw within-class
  covariance trace P0 273.6 (t5) -> 605.2 (t9), P3 325.8 -> 1984.6, while
  between-class scatter stayed ~143.7-160.3 (P0); old-class SNR tr(S_b)/tr(S_w)
  fell 0.525 -> 0.265 (P0) and 0.481 -> 0.196 (P3). The deployed readout is
  invariant to a *scalar* multiple of a class covariance, but the radial
  component is not a scalar multiple and changes the correlation matrix.
  (knowledge archive C015; `autoresearch-lifecycle/evidence/C015/30ep/`)
- C016 (covariance gauge closure; trace held at birth value): 10ep P0 7/10
  (+1.24/+0.22/+0.81), P3 12/20 (+0.93/+0.34/+1.28) — changing the stored
  covariance gauge (readout + QMC cloud) failed.
- C043 (cross-class pooled correlation shrinkage rho=0.5 on `covs[:n_old]`):
  10ep P0 4/10, P3 14/20, P0 deltas negative.
- C046 (eval-only precision trace equalisation): 10ep P0 6/10, P3 16/20 (all
  six deltas positive) — a per-class scalar rescaling of `covs_inverted`
  moves P3 coverage but costs P0.
- C036 (self-distance gauge on a separate readout field) and C035 were inert
  because the patched official eval never reads those fields; any readout
  change must land in `self.covs_inverted` (or `means`/`covs`) to be active.
- C048 (spherical Frechet prototype write) collapsed P3 (6/20, d_F_last -10.1):
  readout-state geometry changes can be very harmful; TPRC is deliberately a
  pure coordinate projection of the same covariance (tangent form preserved
  exactly, radial row/column removed) and leaves the transport state untouched.

## Why this mechanism and not the falsified families

- Not a transport closure (C011/C016/C026/C028/C032/C033/C039/C042/C043/C044/
  C048): transport inputs (`covs`, `covs_raw`, `means`) are unchanged.
- Not a mask/profile edit (C049/C050): LEBT/APG state is unchanged.
- Not an anchor edit (C045/C047/C051): training losses are unchanged.
- Not a scalar precision calibration (C046): the matrix itself is rebuilt from
  the tangent-projected covariance.
- Novelty: no prior candidate changed the coordinate semantics of the readout
  covariance (raw-feature covariance vs covariance of the normalised feature
  geometry).

## Files changed by C054

1. `src/approach/h6_c054_tprc.py` (new)
2. `src/approach/bicyc_lebt_apg.py`
3. `src/approach/h6_invariant_ops.py`
4. `src/approach/glia61/config.py`
5. `tests/test_h6_c054_tprc.py` (new)

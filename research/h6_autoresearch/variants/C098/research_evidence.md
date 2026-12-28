# C098 — GSG research evidence (source facts, history, numbers)

Task `evolve_C097_01_943b0715` carries **no** `manual_research` / `user_requirements` block; the round is
an automatic evolve of failed reference C095 with sibling C096.

## 1. Source facts (base `66990c50`, worktree `evolve_C097_01_943b0715_v2_g1`)

| fact | location |
|---|---|
| The APG exposure gate: `_sep_loss = amap_separability_loss(old_mu, _after_mu, old_cov)`, `_gain = _hooks.amap_apg_separability_gain(_sep_loss)`, stored as `_h6_apg_exposure_gain`; emitted as `h6_apg_separability` with `apg_old_proj_eff = apg_old_proj * gain` | `bicyc_lebt_apg.py:665-716` (`adapt_distributions`) |
| Gate formula `amap_separability_loss(old_means, new_means, old_covs)`: `sb = mean||mu-mubar||^2`, `sbn = mean||mu'-mubar'||^2`, `sw = mean tr(Sigma)`, `r = sb/(sb+sw)`, `r' = sbn/(sbn+sw)`, `sep_loss = clip(1 - r'/r, 0, 1)` — note `sw` is the **pre-transport** trace while `sbn` is the **post-transport** scatter | `h6_invariant_ops.py:246-261` |
| Gain `1/(1 + scale*sep_loss)` with `scale = amap_separability_scale = 1.0` | `h6_invariant_ops.py:1147-1152`; `glia61/config.py:362` |
| The gate scales `apg_old_proj` inside the composite APG operator: `P = 0.25*((1-b) I + b P_APG) + 0.75*(I - proj*Q_eff Q_eff^T)`, `proj = apg_old_proj * exposure_gain` (`apg_old_proj=0.5`, `apg_old_mix=0.75`, `apg_blend=0.10`) | `bicyc_lebt_apg.py:603-630` (`_current_operator`), `:619-621` |
| Transported covariances are available at the gate call site: `self.covs[:old_n]` after `_adapt_routed` wrote `cov_raw_new = cov(A_g(X))` | `bicyc_lebt.py:1490-1552`; `bicyc_lebt_apg.py:686` (`after_cov = self.covs[:old_n]`) |
| `FROZEN_H6_EFF` (`lambda_bi=2.95`, `LEBT_START_TASK=5`, `APG_START_TASK=6`, `S=64`) and `config_hash = 2d93f81d…b287` | `glia61/config.py:21-45`; test V7 |

## 2. Evidence that the gate is disabled at late tasks (mixed gauge)

- C095 10ep diag_counts (P0 / P3): `exposure_gain = 1.0`, `apg_old_proj_eff = 0.5`, `sep_loss = 0.0602`
  (P0) / `0.0916` (P3, mean over records) — the applied gain at the last boundary is exactly 1.0.
- Same lineage geometry (Brain design record for C095 10ep P3, `knowledge_archive/C094.md`):
  **t5 C=25 SNR 0.66625, within energy 160.79, P_D trace 30.53; t19 C=95 SNR 0.42234, within energy
  1078.25, P_D trace 11.13** → SNR falls 37% while the within-class trace grows 6.7× (≈1.145×/hop).
- Why the gate cannot see it: `r_after = sbn/(sbn + sw)` uses the *pre-transport* `sw`; a dilation
  `Sigma' = alpha^2 Sigma`, `mu' = alpha mu` multiplies `sbn` by `alpha^2` and leaves `sw` unchanged, so
  `r_after` grows by ~`alpha^2` and `sep_loss = clip(1 - r_after/r_before, 0, 1)` clips to 0. The gate's
  units are inconsistent (new-frame between-class scatter over old-frame within-class scatter).
- C085 GBLS design record explicitly left this site untouched: "Scalar averages of the trace (e.g.
  `amap_separability_loss`'s sw = mean_c tr(Sigma_c)) are deliberately left untouched: normalising each
  class before averaging a scalar leaves the mean of the normalised traces equal to the mean trace (a
  no-op)". That argument covers `sw` itself but not the **ratio**, whose numerator is transported.

## 3. Failed-reference evidence (C095 / C096 / C094 / C074), from `autoresearch-evidence`

- C095 `e8212189` 10ep: P0 +1.780/+0.742/+1.730 cov 8/10; P3 +1.690/+0.951/+0.700 cov 15/20; gate reason
  `coverage P3 seed0 15/20 < 16/20 (80%)`; evidence commit `b34be2c5`.
- C096 `33bb31f1` 10ep: P0 +1.860/+0.756/+1.750 cov 8/10; P3 +1.580/+0.941/+0.590 cov 15/20; evidence commit
  `3c668cbf`; `c096_mraa_feature_grad_norm_mean` 0.000248 (P0) / 0.000460 (P3) → the uncompensated MRAA
  gradient norm grows with C (dilution premise refuted).
- C095/C096 uncovered tasks: P0 `[5, 9]`; P3 `[5, 8, 13, 14, 19]`; margins −0.7/−2.0 and −0.2/−1.2/−2.2/−1.4/−3.8 pp.
- C074 parent: 10ep P0 +1.99/+0.767/+1.74 cov 8/10; P3 +1.78/+0.924/+0.68 cov 16/20 (uncovered `[8,13,14,19]`);
  30ep P0 +1.198/+1.360/−0.230 cov 7/10, P3 +1.192/+2.410/+0.520 cov 14/20; 200ep P0 A_last −0.16 cov 6/10,
  P3 A_last +0.20, F_last +5.19, cov 9–10/20 with P3 t16–t19 immediate −12…−23.
- C085 GBLS 10ep STAGE_PASSED: P0 +1.780/+0.736/+1.680 cov 8/10; P3 +1.510/+0.896/+0.440 cov 16/20.

## 4. Related mechanism families checked (7-field dedup)

- **The gate itself** (C009, old direction F): introduced `exposure_gain = 1/(1+sep_loss)`; never edited since.
- **Gauge fixes of cross-class covariance averages**: C082/C085 (GBLS) fixed `C_slow` and
  `apg_support_confidence` `w_j`; explicitly left the scalar ratio. C016 (scalar covariance gauge) was a
  state write. C062 normalised class means for `U_old`. None touched the separability ratio.
- **APG operator edits**: C087 (AR-APG, P0 7/10 P3 13/20), C088 (AQW, P0 8/10 P3 15/20), C089 (RGC-APG,
  P0 7/10 P3 15/20), C093 (DABC, P0 1/10 P3 6/20), C086 (drift refresh, P0 8/10 P3 15/20), C019 (APG off,
  P0 4/10 P3 4/20), C024 (P0 7/10 P3 14/20), C034 (P0 7/10 P3 13/20) — they modify the operator or its
  gradient routing, not the exposure gate's scalar.
- **D-router / overlap edits**: C091 (FSOR, P0 9/10 P3 14/20), C049 (FMRP, P0 7/10 P3 13/20), C050 (P0 5/10
  P3 10/20), C010 (P0 7/10 P3 16/20) — different masks, not the APG gate.
- **Readout / state fixes that passed 10ep**: C074 (TTFC), C076 (VMMP, 30ep P3 18/20), C082/C085 (GBLS) —
  show that small principled state/readout corrections can flip coverage.

## 5. Engineering verification (this round)

- Local: AST parse of all modified/added files; `python -m unittest test_h6_c098_gsg` → 7/7 OK; related
  regression subset (`test_h6_c074_ttfc`, `test_h6_invariant_ops`, `test_h6_c015_support_pold_calibration`,
  `test_h6_c009_separability_apg_exposure`, `test_scope_inert`) → 53/53 OK; import of
  `approach.bicyc_lebt_apg` OK; `candidate_h6_config("H6-AR").use_gauge_consistent_separability == True`.
- Server CPU (fresh exact-named dir, base `git archive` + payload SHA256 verified, see
  `_evidence_evolve_C097_01_943b0715/server_test_C098_*.json`): recorded in the bundle `research_notes`.
- Forbidden-pattern scan of all added lines: 0 hits.

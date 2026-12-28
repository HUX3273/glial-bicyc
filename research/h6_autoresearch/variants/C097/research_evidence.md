# C097 — SGNA research evidence (source facts, history, numbers)

Task `evolve_C097_01_943b0715` carries **no** `manual_research` / `user_requirements` block (`binding` not
present); the round is an automatic evolve of failed reference C095 with sibling C096.

## 1. Source facts (base `66990c50`, worktree `evolve_C097_01_943b0715_g1`)

| fact | location |
|---|---|
| The only KD term whose gradient reaches the backbone is `L_new2old = MSE(D_g(z_new), z_old)`; `L_old2new`, `L_cycle_new`, `L_cycle_old`, `L_pair` detach `z_new`/`z_old_hat` and train only adapter/distiller | `src/approach/bicyc_lebt.py:1024-1224` (`_distill_routed`) |
| KD weights: `lam_bi = lambda_bi * task_scale * bh.scale * frac_gain` (frozen `lambda_bi=2.95`), `lambda_cycle=2.0`, `lambda_pair=0.05` | `bicyc_lebt.py:1207-1224`; `fsccl74/run_h6_reset.py:420-424` |
| `D_g(z) = z + (D(z) - z) @ P_D`, `A_g(z) = z + (A(z) - z) @ P_A` | `lebt_controller.py:433-447` (`LEBTSpectralTransport`) |
| `P_D = U_old diag(M_D) U_old^T`, `M_D = floor_D + (1-floor_D) core + bridge_D bridge` (floor 0.15, bridge 0.55) | `lebt_controller.py:1004-1031` |
| Old-class Gaussians are transported at every boundary by pushing a QMC cloud through `A_g` and re-estimating moments (`cov_raw_new = cov(A_g(X))`) | `bicyc_lebt.py:1490-1552`; `pgq_state.py:388-427` |
| Readout is scale-gauge invariant: `u = normalize(features)`, `m_c = normalize(means)`, `P_c = inv(norm_cov(shrink_cov(cov_c, 3)))` | `bicyc.py:682-745` (eval), `bicyc.py:747-761` (`shrink_cov`, `norm_cov`) |
| `FROZEN_H6_EFF` (`lambda_bi=2.95`, `LEBT_START_TASK=5`, `APG_START_TASK=6`, `S=64`) and `config_hash = 2d93f81d…b287` | `glia61/config.py:21-45`; verified unchanged by test V6 |
| Dormant student-normalised KD switch `GLIA_LOSSNORM=c13` divides the whole KD block by `features.detach().pow(2).mean()` (student batch power) | `bicyc_lebt.py:562-614` |

## 2. Evidence that the feature-scale gauge grows along the chain

- C069 archive (cited by C085/C082 design record): the stored covariance trace is re-scaled by the local
  Jacobian of `A_g` at every LEBT hop, measured **~1.09–1.10× per hop**.
- Brain design record for C095 10ep P3 (in `knowledge_archive/C094.md` / `C095.md`): old-memory geometry at
  task boundaries: **t5 C=25 SNR 0.66625, within energy 160.79, P_D trace 30.53; t19 C=95 SNR 0.42234,
  within energy 1078.25, P_D trace 11.13** → mean within-class trace ×6.7 over 14 hops (≈1.145×/hop).
- C019 archive (C015 30ep): raw within-class trace 273.6→605.2 on P0 (×2.2) and 325.8→1984.6 on P3 (×6.1).
- C085 GBLS design record: "the stored covariance trace is therefore re-scaled by the local Jacobian of
  `A_g` at every hop (measured ~1.09–1.10× per LEBT hop)" and "a class born at task s has been transported
  t−s times ... g_c ~ (1.1)^(t−s) (up to ~4× at t=15 on P3)".

## 3. Evidence that the anchor dominates the backbone feature gradient

- C089 10ep P3 APG feature-level probes (in `RESEARCH_KNOWLEDGE.md`): `grad_cls_norm_before ~0.01` vs
  `grad_distill_norm_before ~0.08–0.12` on LEBT-active tasks → the KD anchor is ~10× the CE feature
  gradient. With `L_new2old` scaling as `s_t^2`, the ratio grows with the feature power.

## 4. Failed-reference evidence (C095 / C096 / C094 / C074), from `autoresearch-evidence`

- C095 `e8212189` 10ep: P0 +1.780/+0.742/+1.730 cov 8/10; P3 +1.690/+0.951/+0.700 cov 15/20; gate reason
  `coverage P3 seed0 15/20 < 16/20 (80%)`. Evidence commit `b34be2c5`, bundle
  `research/h6_autoresearch/candidates/C095/10ep/`.
- C096 `33bb31f1` 10ep: P0 +1.860/+0.756/+1.750 cov 8/10; P3 +1.580/+0.941/+0.590 cov 15/20 (identical
  canonical matrices to C094 `f8a563fa`). Evidence commit `3c668cbf`.
- C095 diag_counts (P0 / P3): `c095_mraa_cardinality_scale_mean` 1.3416 / 1.9494; `c095_mraa_feature_grad_norm_mean`
  0.000271 / 0.000784; `c095_mraa_effective_loss_mean` 0.009637 / 0.070971; `c095_mraa_batches` 170 / 80;
  `c095_mraa_reference_classes` 50 / 25; `exposure_gain` 1.0; `pold_weight_mean` 0.4585 / 0.6055.
- C096 diag_counts (P0 / P3): `c096_mraa_feature_grad_norm_mean` 0.000248 / 0.000460 (the *uncompensated*
  norm grows with C instead of decaying as 1/√C); `c096_mraa_counterfactual_scale_mean` 1.3416 / 1.9494.
- Per-task terminal deltas (recomputed from the canonical matrices, candidate − B0-H6WEIGHT, pp):
  C095 P0 uncovered `[5, 9]` (−0.7, −2.0); C095 P3 uncovered `[5, 8, 13, 14, 19]` (−0.2, −1.2, −2.2, −1.4, −3.8).
  C074 P3 uncovered `[8, 13, 14, 19]` (16/20); C085 P3 uncovered `[8, 13, 14, 19]` (16/20, ties at t11/t15).
- C074 30ep: P0 +1.198/+1.360/−0.230 cov 7/10; P3 +1.192/+2.410/+0.520 cov 14/20. C074 200ep: P0 A_last
  −0.16 cov 6/10; P3 A_last +0.20, F_last +5.19, cov 9–10/20; P3 t16–t19 immediate −12…−23 (late-task
  acquisition collapse), early tasks +7…+19.

## 5. Related mechanism families checked (7-field dedup)

- **Anchor scaling by class count**: C095 (`sqrt(C/C0)` on the MRAA angular anchor), C096 control — different
  variable (class count), different term (angular anchor), refuted dilution premise (§4).
- **Anchor metric reweighting**: C081 (P_D metric, P0 6/10, P3 14/20), C018 (readout predictive-Fisher metric,
  P0 7/10, P3 16/20) — mode-wise metric, not a feature-scale gauge.
- **Anchor bypass edits**: C045 (detach bypass gradient: P0 9/10, P3 14/20, F_last −1.0), C050 (polarity:
  P0 5/10, P3 10/20), C083 (release on current-task subspace: P0 8/10, P3 13/20, F_last −0.08) — structural,
  not dose normalisation.
- **Feature-scale normalisation elsewhere**: C030 (adapter loss / pair MSE), C039/C033 (C_slow pushforward),
  C055 (scale-free `loss_ac`), C059 (Gram shape penalty normalised by its own norm), C090 (SNR penalty with a
  `mean(z_new^2)` scalar). None normalises the backbone anchor by the frozen teacher's feature power.
- **Readout / state gauge fixes that passed 10ep**: C074 (TTFC), C076 (VMMP, 30ep P3 18/20), C082/C085 (GBLS:
  P0 8/10, P3 16/20) — they show that small, principled state/readout corrections can flip coverage, but none
  touches the training anchor's dose.

## 6. Engineering verification (this round)

- Local: AST parse of all modified/added files; `python -m unittest test_h6_c097_sgna` → 7/7 OK; related
  regression subset (`test_h6_c074_ttfc`, `test_h6_invariant_ops`, `test_h6_c015_support_pold_calibration`,
  `test_h6_c009_separability_apg_exposure`, `test_scope_inert`) → 53/53 OK; import of
  `approach.bicyc_lebt_apg` OK; `candidate_h6_config("H6-AR").use_scale_gauge_normalized_anchor == True`.
- Server CPU (fresh exact-named dir, base `git archive` + payload SHA256 verified, see
  `_evidence_evolve_C097_01_943b0715/server_test_C097_*.json`): recorded in the bundle `research_notes`.
- Forbidden-pattern scan of all added lines (`task_id`, `task_position`, `old_image(s)`, `exemplar_memory`,
  protocol literals, `num_tasks == 10|20`): 0 hits.

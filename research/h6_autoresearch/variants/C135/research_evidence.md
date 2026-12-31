# C135 LCT-A — evidence, source map and startup read manifest

## 1. Startup Read Manifest

| # | Path / ref | Version / blob role | Category | Read |
|---|---|---|---|---|
| 1 | claim JSON `_claim_C135.json` → `task` (postmortem, gates, output_schema, variant_worktree_contract, memory_freshness, in_progress_research_intents) | task `evolve_C135_01_aa946dc4`, gen 1, base `5bfe64f68421e8ba3c315359fc67912d7df783db` | constraint | full |
| 2 | `autoresearch-lifecycle/memory_snapshots/ms_efbb420db5095f5a/RESEARCH_CONSTITUTION.md` | snapshot `ms_efbb420db5095f5a` | constraint | full |
| 3 | `.../ms_efbb420db5095f5a/H6_CURRENT_ARCHITECTURE.md` | snapshot (source navigation only) | source map | full |
| 4 | `.../ms_efbb420db5095f5a/RESEARCH_KNOWLEDGE.md` (incl. `CURRENT_RESEARCH_FRONTIER`) | frontier sha `5350aaa2...` (fresh, `stale=false`) | historical hypothesis | full |
| 5 | `.../ms_efbb420db5095f5a/knowledge_archive/C133.md` | candidate C133 design record | historical | full |
| 6 | `.../ms_efbb420db5095f5a/knowledge_archive/C131.md` | C131 200ep postmortem + C133 section | historical evidence | full (1 long line truncated by reader, key numbers read from the structured sections) |
| 7 | `.../ms_cbf8e8423498c8af/directions/E_APG.md` | direction brief E (binding false) | historical clue | full |
| 8 | `autoresearch-lifecycle/verify/b9e037fc78bf/result.json` | C133 10ep stage result | raw evidence | full (key fields) |
| 9 | `autoresearch-lifecycle/verify/43683b4154e3/prepromotion_guard.json` | C134 10ep guard result | raw evidence | full |
| 10 | evidence commit `b1aa526c15f9b4039bf73ee540ad5b88825590a1` (`research/h6_autoresearch/candidates/C133/10ep/mechanism_diagnostics/diag_counts.json`, `per_seed/P0/seed0/run_manifest.json`) | C133 10ep diag counters | raw evidence | full |
| 11 | evidence commit `889987393` (`.../C129/10ep/mechanism_diagnostics/diag_counts.json`) | C129 10ep mastery counter (3.07 / 2.59) | raw evidence | full |
| 12 | `git show b9e037fc78bf --stat` + `h6_c133_lct.py` + diff of `bicyc_lebt.py`/`bicyc_apg.py`/`glia61/config.py`/`h6_invariant_ops.py` + `C133-impl.md` | C133 implementation | source | full (module) / key hunks |
| 13 | `git show 43683b4154e3:src/approach/h6_c134_arpr.py` + `C134-impl.md` + integration diff | C134 implementation | source | key sections |
| 14 | `git show ar/C122-10ep:src/approach/h6_c122_avp.py` + integration diff | C122 AVP development parent | source | module header/API + diff |
| 15 | worktree `src/approach/bicyc.py` (`__init__`, `train_loop`, `create_distributions`, `adapt_distributions`, `eval`, `shrink_cov`, `norm_cov`, `get_adapter_optimizer`) | base `5bfe64f68` | source | relevant sections |
| 16 | worktree `src/approach/bicyc_lebt.py` (`pre_train_process`, `_adapt_unrouted_quadrature`, `_adapt_routed`, `_distill_routed`, `create_distributions`, `_transport_*`) | base `5bfe64f68` | source | relevant sections |
| 17 | worktree `src/approach/bicyc_apg.py` (`_route_features`, `train_backbone`), `bicyc_lebt_apg.py` (`__init__`, `pre_train_process`, `_current_operator`, `post_train_process`) | base `5bfe64f68` | source | relevant sections |
| 18 | worktree `src/approach/lebt_controller.py` (`LEBTSpectralTransport`, `build` tail, `wrap`, `glial_step`), `pgq_state.py` (`validate_quadrature_config`, `QuadratureState.map_class/cloud_from_gaussian`), `h6_invariant_ops.py` (`amap_apg_separability_gain`), `glia61/config.py` (`FROZEN_H6_EFF`, H6-AR entry) | base `5bfe64f68` | source | relevant sections |
| 19 | worktree `tools/autoresearch/h6_rules.py` (`evaluate_mechanism_evidence`), `remote_runner.py` (`diag_counts`, `_TELEMETRY_STRUCTURAL_KEYS`) | base `5bfe64f68` | constraint (guard contract) | full functions |
| 20 | worktree `fsccl74/run_h6_reset.py` (argv, `--normalize`, `--batch-size 256`), `src/main_incremental.py`, `src/datasets/data_loader.py` (`get_loaders`) | base `5bfe64f68` | source | relevant sections |

Missing / not read: `mechanism_fingerprints.json` was not loaded in bulk (194 KB; the recent candidates C129-C134 fingerprints were read via the frontier and `knowledge_archive`, and the closest mechanism records C131/C133/C134 were read directly); `candidate_history.json` / `CANDIDATE_HISTORY.md` were not read in full (the relevant recent entries are duplicated in the frontier and archives). `task.memory_freshness.stale = false` and `live_frontier_sha256 == pinned_frontier_sha256 (5350aaa2...)`, so the snapshot is fresh as of claim time. `task.manual_research = null` (no user manual-research requirements this round).

## 2. Failure evidence of the reference candidate C133

* Gate record (`verify/b9e037fc78bf/result.json` stage + task `postmortem.stage_summary`):
  `gate_verdict = GUARD_FAILED`, `gate_reasons = ["mechanism_evidence"]`,
  `gate_pass = false`, `evidence_scope = single_seed_screening`.
  Deltas: P0 `d_A_inc +0.8871`, `d_A_last +2.6400`, `d_F_last +1.4700`,
  coverage `10/10`; P3 `d_A_inc +1.3642`, `d_A_last +2.4700`,
  `d_F_last +0.6900`, coverage `16/20`. Score 1.587.
  Guard checks that passed: `artifact_ok`, `stage_variant_seeds`,
  `protocols`, `manifest_matches_commit`, `identity_pins`,
  `identity_pins_controller_match`, `scope_paths` (13 changed, 0 outside),
  `algorithm_change_present` (src changes incl. `h6_c122_avp.py`,
  `h6_c133_lct.py`), `forbidden_scan`. The only failing check:
  `mechanism_evidence` — `P0 s0 activation counter lct=0 ...; P0 s0 effect
  counter lct_boundaries_delta=0 < 1 (mechanism is an empty op)`.
* Raw counters (C133 10ep, diag_counts):
  P0 s0: `lct_active 1.0`, `lct_boundaries_delta 0.0`, `lct_classes_delta 0.0`,
  `lct_blend_last_delta 0.0`, `lct_resid_frac_mean_delta 0.0`,
  `lct_mastery_epochs_delta 15.74`, `lebt 10`, `pgq 19`, `apg 377`,
  `avp_active 1.0`, `avp_applied 1.0`, `avp_pair_mse_before 0.2709`,
  `avp_pair_mse_final 0.2632`, `avp_w_norm_final 14.78`.
  P3 s0: `lct_boundaries_delta 0.0`, `lct_classes_delta 0.0`,
  `lct_mastery_epochs_delta 19.35`, `lebt 20`, `pgq 39`, `apg 757`,
  `avp_active 1.0`.
  Interpretation: C133's declared activation counter `lct` is not a real
  diag_counts key, and the effect counters are 0 because the mastery dead zone
  `D <= 10` kept `g == 0` on every boundary; the measured deltas are the C122
  AVP parent's.
* Sibling C134 (`verify/43683b4154e3/prepromotion_guard.json`):
  `GUARD_FAILED`, `mechanism_evidence` — `P0 s0 effect counter
  arpr_r_ema_delta=0.977 < 1 (mechanism is an empty op)`; available counters
  include `arpr_active, arpr_batches_delta, arpr_gate_g_delta,
  arpr_mastery_epochs_delta, arpr_proj_trace_delta_mean_delta,
  arpr_r_ema_delta, arpr_r_n_delta, arpr_release_frac_delta,
  arpr_s_last_delta, arpr_s_mean_delta, arpr_s_min_delta`. The force ratio at
  10ep P0 is ~0.98, i.e. the anchor already dominates the CE gradient at
  10ep, but `arpr_s_mean_delta == 1.0` and `arpr_release_frac_delta == 0.0`
  because of the same dead zone.

## 3. Source facts used by the hypothesis

* `src/approach/bicyc_lebt.py::_adapt_routed` (lines ~1520-1620 in the base):
  for every old class `c`, `samples_new, _ = _pgq.map_class(c, old_means[c],
  old_covs[c], A_g, device)`; `mu_new = samples_new.mean(0)`;
  `cov_raw_new = torch.cov(samples_new.t())`; `cov_new = shrink_cov(cov_raw_new,
  shrink)`; `self.means[c] = mu_new; self.covs[c] = cov_new;
  self.covs_raw[c] = cov_raw_new`.
* `_adapt_unrouted_quadrature` (tasks before LEBT onset): identical moment
  write with the raw `adapter` instead of `A_g`.
* `src/approach/pgq_state.py::QuadratureState.map_class` (QMC-GC mode):
  `X, meta = cloud_from_gaussian(mu, cov)` regenerates a moment-matched cloud
  from the stored Gaussian with the fixed QMC design (N = 10000, S = 64),
  then `Y = A_g(X)`.
* `src/approach/bicyc.py::eval` + `train_loop`: the readout is
  `dist = diff^T covs_inverted diff` with `covs_inverted =
  inv(norm_cov(shrink_cov(cov_c, 3)))`; both `shrink_cov(., 3)` (adds
  `3 * mean(diag) * I`) and `norm_cov` (divides by `sqrt(d_i d_j)`) are
  scale-equivariant, so a scalar multiple of `cov_c` leaves the score
  unchanged: only the correlation shape enters.
* `src/approach/bicyc.py::create_distributions`: newborn classes are built
  from the current model's two-view (x, flip x) train features, so their
  covariance is sharp (memorised train features) while stored old-class
  covariances have been transported at every hop.
* `src/approach/glia61/config.py::FROZEN_H6_EFF`: `GLIA_LEBT_START_TASK=5`,
  `GLIA_APG_START_TASK=6`, `GLIA_APG_BLEND=0.10`, `GLIA_APG_OLD_PROJ=0.5`,
  `GLIA_APG_OLD_MIX=0.75`, `GLIA_APG_OLD_K=16`, `GLIA_LAMBDA_BI=2.95`.
* `tools/autoresearch/remote_runner.py::diag_counts`: numeric fields of
  `h6_*` telemetry records are aggregated by **maximum** per cell;
  `evaluate_mechanism_evidence` requires every declared activation key > 0
  and every declared effect counter >= its threshold in every cell.

## 4. Historical evidence (cited)

* C074 200ep P3 seed0 raw telemetry (`autoresearch-evidence 5ad619ecc`,
  cited through C131/C133 archives): `lebt_old_sig_trace` 123.1 (t5) -> 686.3
  (t19), between-class trace 85.9 -> 131.5, SNR 0.698 -> 0.192; stored
  covariance condition-number median 395 -> 80; newborn->old capture 13.4%
  (stage 1) -> 36.6% (10) -> 50.2% (17); stage-19 per-class margins
  -62.9/-15.1/+80.9/+3.3/+21.4; KD/CE feature-gradient ratio 0.38 (t6) ->
  1.14 (t19); `grad_cls_after/before` 0.81-0.89; clip_scale 0.524 -> 0.090.
* Lineage 200ep references: C074 +0.897/-0.160/+0.825 cov [6,6]/[9,10];
  C122 +1.020/+0.235/+1.175 cov [6,6]/[8,11]; C128 +1.081/+0.285/+0.830
  cov [6,5]/[10,11]; C129 +1.240/+1.160/+0.420 cov [8,7]/[10,10]; C130
  +0.902/-0.225/+0.640 cov [5,5]/[11,13]; C131 +1.377/+1.890/+1.810 (P0) and
  +0.796/+0.980/+6.045 (P3) cov [8,7]/[13,11]; C120 (VPL only)
  -1.920/-11.465/-16.315 (P0) and -9.216/-11.300/-15.645 (P3).
* C131 200ep per-task diagonal deltas: P3 s0 t14..t19 =
  -16.2/-16.0/-12.6/-22.0/-23.2/-20.6 pp; P3 s1 =
  -13.0/-14.0/-17.6/-21.8/-24.4/-14.2; P0 s1 t7..t9 = -3.0/-0.9/-2.6.
* C122 AVP 10ep (through C133's measured cells, since LCT was inactive):
  P0 +0.887/+2.640/+1.470 cov 10/10; P3 +1.364/+2.470/+0.690 cov 16/20.

## 5. Evidence produced by this round

* Server CPU tests (`_evidence_evolve_C135_01_aa946dc4/server_test_C135_r1.json`):
  remote dir `/tmp/h6_c135task_c135_r1`, base `git archive 5bfe64f6` + 8
  payload files (SHA256 0 mismatches), remote AST rc = 0, new tests 17/17
  OK, 18-module regression 126/126 OK, remote dir removed (rc 0).
* Known limitation (honest statement): the curvature-residual fraction of the
  real adapter at 200ep is still unmeasured; C135 measures it at every
  boundary via `lct_resid_frac_mean_delta`, `lct_tr_ratio_mean_delta`,
  `lct_cond_{mc,lin,old}_mean_delta`, `lct_shape_fro_mean_delta`.

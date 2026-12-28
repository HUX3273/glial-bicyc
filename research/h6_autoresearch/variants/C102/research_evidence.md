# C102 WCA — research evidence, source map and startup read manifest

## 1. Startup Read Manifest (files actually read this session)

| # | path / ref | what was read | category | completeness |
|---|---|---|---|---|
| 1 | `autoresearch-lifecycle/memory_snapshots/ms_625f96b2b07706d4/RESEARCH_CONSTITUTION.md` | whole file | constraint | full |
| 2 | `autoresearch-lifecycle/memory_snapshots/ms_625f96b2b07706d4/H6_CURRENT_ARCHITECTURE.md` | whole file | source navigation | full |
| 3 | `autoresearch-lifecycle/memory/RESEARCH_KNOWLEDGE.md` (live, frontier sha `f0faeb61…`) | whole file | historical hypothesis index | full |
| 4 | `memory_snapshots/ms_625f96b2b07706d4/mechanism_fingerprints.json` | scripted queries over entries C001–C102 (core hypotheses, mechanisms, verification) | history query | partial (selected records) |
| 5 | `memory_snapshots/ms_625f96b2b07706d4/candidate_history.json` | all 10 records | history | full |
| 6 | `knowledge_archive/` | C046, C063, C073, C085–C092, C094, C099 selected sections | history | partial |
| 7 | `glial-bicyc/autoresearch-lifecycle/state.json` (read-only) | candidate statuses / hypotheses C001–C102 | queue/history | partial |
| 8 | worktree `4ec168c2` `src/approach/bicyc_lebt.py` | full (1756 lines) | source (target of edit) | full |
| 9 | `src/approach/bicyc_lebt_apg.py` | full (703 lines) | source (telemetry wiring) | full |
| 10 | `src/approach/bicyc.py` | full (782 lines) | source (readout/train_loop) | full |
| 11 | `src/approach/bicyc_apg.py` | full (1102 lines) | source (train_backbone) | full |
| 12 | `src/approach/h6_invariant_ops.py` | full (1169 lines) | source (config dataclass) | full |
| 13 | `src/approach/h6_c074_ttfc.py` | full | source (parent mechanism) | full |
| 14 | `src/approach/glia61/config.py` | full | config contract | full |
| 15 | `fsccl74/run_h6_reset.py` | full | runner / eval patch | full |
| 16 | `src/approach/lebt_controller.py` | lines 420–1198, 2440–2597 + outline | source (LEBT build/wrap) | partial |
| 17 | `src/approach/pgq_state.py` | lines 1–480 | source (transport) | partial |
| 18 | `src/approach/apg_geometry.py` | lines 1–386 | source (APG) | partial |
| 19 | `src/approach/h6_affine_support.py` | full | source | full |
| 20 | `src/official_metrics.py` | lines 1–70 | evaluator | full for metric definitions |
| 21 | `tools/autoresearch/h6_verify.py` | grep/selected lines (B0 ref, coverage) | evaluator/gate | partial |
| 22 | `tools/autoresearch/stage_config.json` (read-only) | keys + `server` block | live config | partial |
| 23 | `tests/test_h6_c074_ttfc.py` | near full | tests | near full |
| 24 | `tests/test_h6_ar_foundation.py` | grep of assertions | tests | partial |
| 25 | git read-only `git show dba21753` | C100 commit, `src/approach/h6_c100_mskd.py`, wiring diff | failed-reference code | full for shown |
| 26 | git read-only evidence `816064d0` (C100), `3c5770b7` (C099), `7fe1d03e` (C074 10ep), `2624a7a9` (C074 30ep), `ea46f2e8` (C076 10ep), `f5bb8265` (C085 30ep), `bbfe0462` (C082 30ep) | result.json / metrics.json / report.md / diag_counts / acc_tag matrices | raw evidence | partial |
| 27 | git read-only `git show 6cbba1d9` | C076 diff stat + `h6_c076_vmmp.py` | view-geometry prior | partial |
| 28 | `research/analysis/C074_200ep_taskwise_acquisition_posttraining_analysis.md` (`dbb76175`) | lines 1–150 | long-horizon evidence | partial |
| 29 | `_run_server_cpu_test_c099.py` | full | prior server harness | full |
| 30 | `_claim_evolve_C101.json` | full | task/claim metadata | full |

Missing / not read / notes:
- `task.manual_research` and `task.user_requirements` are `null`; no binding
  manual requirement this round.
- Snapshot `ms_625f96b2b07706d4` was read; the claim records live memory
  frontier hash equal to the pinned snapshot (`stale=false`).
- `mechanism_fingerprints.json` was queried by script rather than fully
  dumped; `history_ref` snapshot ms_6c72d53784be2d2b was not opened.
- Default-off modules (`r346_capsule.py`, `r358_diag.py`, `r359_state.py`,
  `h6_margin.py`, `h6_support_probes.py`, `h6_adapter_metric.py`,
  `glial_mask.py`, `dose_schedule.py`) were not read in full; prior audits
  confirm they are inert on H6-AR.
- No Worker GPU training; formal experiments Controller-owned.

## 2. Source map (base `4ec168c2`)

- `src/approach/bicyc_lebt.py:1024-1224` `_distill_routed`.  Exact edit
  site `:1139`: `elif _w is None: L_new2old = F.mse_loss(z_old_hat, z_old)`.
  Context: `z_old = self.old_model(images)` under `no_grad` (line ~1042);
  `D_g = ctl.wrap(distiller, "D")` (1050); `A_g = ctl.wrap(adapter, "A")`
  (1051); `z_old_hat = D_g(z_new)`; `lam_bi = float(self.lambda_bi)` (2.95)
  scaled only by dormant budget switches; `kd = lam_bi*(L_new2old +
  L_old2new) + lambda_cycle*(...) + lambda_pair*L_pair`.
- `src/approach/bicyc.py:360-366` `train_loop`: canonical precision pipeline
  `covs[i] = _symmetrize(shrink_cov(covs[i], 3))`, `norm_cov(covs)`,
  `covs_inverted = inv(covs)` — source of the reused constants 3 and 1e-8.
- `src/approach/bicyc_apg.py:815-1102` `train_backbone`: flat SGD over
  model+criterion+distiller+adapter, global clip 1.0; `bicyc_lebt_apg.Appr`
  inherits it and overrides `post_train_process` (line 420) for telemetry.
- `src/approach/bicyc_lebt_apg.py:173-180` H6 config construction;
  `post_train_process` TTFC telemetry block ends at line ~457.
- `src/approach/glia61/config.py:354-362` H6-AR config entry.
- `src/approach/h6_invariant_ops.py:157` `H6InvariantConfig` tail.

## 3. Historical evidence (numbers re-read from evidence branch)

- C074 10ep (`7fe1d03e`): P0 +1.990/+0.767/+1.740 cov 8/10; P3
  +1.780/+0.924/+0.680 cov 16/20.
- C074 30ep (`2624a7a9`): P0 +1.36/+1.198/-0.23 cov 7/10; P3
  +2.41/+1.192/+0.52 cov 14/20.
- C074 200ep (`7f08d218`, analysis `dbb76175`): P0 A_last -0.16 cov 6/10;
  P3 F_last +5.19 (worse), cov 9–10/20, T11–T19 immediate deficit ≈ -16 pp;
  P3 late tasks collapse while early tasks gain.
- C100 MSKD 10ep (`816064d0`) `diag_counts`: P0 `c100_parent_mse_mean`
  2.104, `c100_feature_power_mean` 16.38, `c100_w2_ratio_mean` 0.712,
  `c100_pairing_excess_mean` 0.850; P3 38.36 / 121.34 / 0.773 / 9.976.
  Canonical result P0 +1.02/+0.541/+0.98 cov 6/10; P3 -1.45/-0.66/-2.25
  cov 8/20 (`ALGORITHM_GATE_FAILED`): batch-moment anchor change collapses
  P3 → per-instance pairing is load-bearing.
- C099 Pareto feature merge 10ep (`3c5770b7`): P0 +1.54/+0.196/+1.95 cov
  6/10; P3 +1.91/+0.912/+0.34 cov 15/20 (all deltas positive).
- C097 SGNA 10ep telemetry: feature power growth_max 2.155 P0 / 4.134 P3,
  factor_mean 0.976/0.980 → scalar gauge nearly inert; coverage 7/10,
  15/20.
- C093 DABC 10ep: P0 -1.974/-2.320/+0.380 cov 1/10; P3 -3.196/-2.430/+1.290
  cov 6/20 (`a951d351`) — gradient-budget reallocation falsified.
- C094/C096 MRAA 10ep: P0 +0.756/+1.86/+1.75 cov 8/10; P3
  +0.941/+1.58/+0.59 cov 15/20 (`a0d50337`, `3c668cbf`).
- C082/C085 GBLS 10ep PASS P0 +1.78/+0.736/+1.68 cov 8/10, P3
  +1.51/+0.896/+0.44 cov 16/20; 30ep P0 d_F -0.33 cov 7/10, P3
  +2.29/+1.20/+0.44 cov 14/20 (`f5bb8265`, `bbfe0462`).

## 4. Novelty check (mechanism-level, not name-level)

- C100 MSKD: replaces the paired MSE anchor by the permutation-invariant
  Bures–Wasserstein moment distance (changes the statistical functional;
  removes pairing).  WCA keeps the paired residual exactly and changes only
  its inner product to the current teacher batch precision; dose trace
  normalised to mean eigenvalue 1; exact MSE reduction for isotropic
  teacher.
- C097 SGNA: scalar feature-power gauge `min(1, ref^2/s^2)`; near-inert
  (factor 0.98); WCA is matrix-valued, per-batch, anisotropic, with the
  same degree-2 scale homogeneity as the parent MSE.
- C081 SPMA: anchor measured in the stored LEBT `P_D` mask metric.  WCA's
  metric is the empirical precision of the *current* teacher batch built
  with the canonical readout covariance transform (shrink 3 + correlation
  normalisation), recalculated per batch.
- C018-era readout-metric transport: global predictive-Fisher metric from
  stored old-class readout statistics.  Different object (current feature
  distribution resolution vs stored-class readout sensitivity).
- C092 CMG / C094 MRAA / C091 FSOR / C093 DABC / C065 / C099: additive
  readout-geometry terms, mask/reference edits, clipping, or gradient
  merging; WCA adds no term and edits no mask, transport, readout or
  optimizer.
- C102 vs sibling C101 (PVQ, eval-time query pooling): different failure
  object (anchor metric geometry vs query estimator convention), different
  code path (training loss vs eval readout), different observables and
  falsifiers; independent activation mechanisms.

## 5. Server CPU verification (round r1, task evolve_C101_01_d9837949)

- Independent fresh remote dir /tmp/h6_c101_task_c102_r1; base = git archive
  4ec168c2c4ebd968e782191fa9a85cae0dc082bf; overlay = 11 payload files
  (C102 code/tests/research); per-file SHA256: 0 mismatches; remote AST rc=0.
- New tests test_h6_c102_wca: 10/10 OK (rc=0).
- 15-module related regression: 108 tests, 107 pass + 1 pre-existing failure
  test_h6_ar_foundation.test_variant_registered_and_equal_to_clean_foundation
  (H6-AR config vs QMC-GC-C003 equality; reproduced on pristine base in prior
  audits); rc=1.
- Remote dir removed (rm -rf ... rc=0); result JSON saved at
  D:/Desktop/H6 generalization/_evidence_C101/server_test_C102_r1.json.
- Formal 10ep/30ep/200ep Gate outcomes are Controller-owned and not yet known.

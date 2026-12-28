# C101 PVQ — research evidence, source map and startup read manifest

## 1. Startup Read Manifest (files actually read this session)

| # | path / ref | what was read | category | completeness |
|---|---|---|---|---|
| 1 | `autoresearch-lifecycle/memory_snapshots/ms_625f96b2b07706d4/RESEARCH_CONSTITUTION.md` | whole file (39 lines) | constraint | full |
| 2 | `autoresearch-lifecycle/memory_snapshots/ms_625f96b2b07706d4/H6_CURRENT_ARCHITECTURE.md` | whole file (48 lines) | source navigation | full |
| 3 | `autoresearch-lifecycle/memory/RESEARCH_KNOWLEDGE.md` (live, frontier sha256 `f0faeb61…`) | whole file including `CURRENT_RESEARCH_FRONTIER` | historical hypothesis index | full |
| 4 | `autoresearch-lifecycle/memory_snapshots/ms_625f96b2b07706d4/mechanism_fingerprints.json` | queried entries C001–C102 for recent mechanism fingerprints (C074,C076,C081–C100 etc.) | history query | partial (selected records) |
| 5 | `autoresearch-lifecycle/memory_snapshots/ms_625f96b2b07706d4/candidate_history.json` | printed all 10 records (C093–C102) | history | full for snapshot |
| 6 | `memory_snapshots/ms_625f96b2b07706d4/knowledge_archive/` | C046, C063, C073 (headers/full), C085–C092, C094, C099 selected sections | history | partial |
| 7 | `glial-bicyc/autoresearch-lifecycle/state.json` (read-only) | candidate statuses/hypotheses C001–C102 | queue/history | partial (fields used) |
| 8 | `worktree 4ec168c2` `src/approach/bicyc_lebt.py` | full (1756 lines) | source | full |
| 9 | `src/approach/bicyc_lebt_apg.py` | full (703 lines) | source | full |
| 10 | `src/approach/bicyc.py` | full (782 lines) | source | full |
| 11 | `src/approach/bicyc_apg.py` | full (1102 lines) | source | full |
| 12 | `src/approach/h6_invariant_ops.py` | full (1169 lines) | source | full |
| 13 | `src/approach/h6_c074_ttfc.py` | full (157 lines) | source (parent mechanism) | full |
| 14 | `src/approach/glia61/config.py` | full (379 lines) | config contract | full |
| 15 | `fsccl74/run_h6_reset.py` | full (649 lines) | runner / eval patch | full |
| 16 | `src/approach/lebt_controller.py` | lines 420–1198, 2440–2597 + method outline | source (LEBT build/wrap) | partial |
| 17 | `src/approach/pgq_state.py` | lines 1–480 (design/QMC functions/QuadratureState) | source (transport) | partial |
| 18 | `src/approach/apg_geometry.py` | lines 1–386 (APG operator / routing) | source (APG) | partial |
| 19 | `src/approach/h6_affine_support.py` | full (65 lines) | source | full |
| 20 | `src/official_metrics.py` | lines 1–70 (metric definition) | evaluator | full for metrics |
| 21 | `tools/autoresearch/h6_verify.py` (base) | grep/selected lines on B0 reference & coverage rule | evaluator/gate | partial |
| 22 | `tools/autoresearch/stage_config.json` (read-only) | keys + `server` block | live config | partial (read-only) |
| 23 | `tests/test_h6_c074_ttfc.py` (base) | lines 1–260+ | tests | near full |
| 24 | `tests/test_h6_ar_foundation.py` | grep of assertions | tests | partial |
| 25 | git read-only `git show dba21753` | C100 commit, `src/approach/h6_c100_mskd.py`, wiring diff | failed-reference evidence/code | full for shown files |
| 26 | git read-only evidence `816064d0` (C100 10ep), `3c5770b7` (C099 10ep), `7fe1d03e` (C074 10ep), `2624a7a9` (C074 30ep), `ea46f2e8` (C076 10ep), `f5bb8265` (C085 30ep), `bbfe0462` (C082 30ep) | result.json / metrics.json / report.md / diag_counts / acc_tag matrices | raw evidence | partial (metrics & key fields) |
| 27 | git read-only `git show 6cbba1d9` | C076 commit diff stat and `h6_c076_vmmp.py` | view-geometry family prior | partial |
| 28 | `research/analysis/C074_200ep_taskwise_acquisition_posttraining_analysis.md` (commit `dbb76175`) | lines 1–150 | long-horizon evidence | partial |
| 29 | `_run_server_cpu_test_c099.py` | full | prior test harness | full |
| 30 | `_claim_evolve_C101.json` | full | task/claim metadata | full |

Missing / not read / notes:
- `task.manual_research` / `task.user_requirements` are `null` in the claimed task
  JSON — this round has no binding manual research requirement.
- `task.memory_snapshot_dir` (ms_625f96b2b07706d4) was read directly; the
  `history_ref` snapshot ms_6c72d53784be2d2b was not opened (only referenced by
  path in task.candidate); the live memory frontier sha matches the pinned one
  (`stale=false` in the claim, `live_frontier_sha256 == pinned_frontier_sha256`).
- Full `mechanism_fingerprints.json` was not dumped into context; specific
  entries were queried by script (C074–C102 and keyword searches).
- `src/approach/r346_capsule.py`, `r358_diag.py`, `r359_state.py`,
  `h6_margin.py`, `h6_support_probes.py`, `h6_adapter_metric.py`,
  `glial_mask.py`, `dose_schedule.py` were not read in full (all default-off /
  telemetry-only on H6-AR; their active effect is documented by prior audits in
  `knowledge_archive`).
- `tools/autoresearch/*.py` except targeted greps were not read.
- No GPU training was performed by the Worker; all formal experiments are
  Controller-owned.

## 2. Source map (base `4ec168c2`)

- `src/approach/bicyc.py:550-595` — `create_distributions`: for each class,
  `class_features` is filled with both `f(images)` and
  `f(torch.flip(images, dims=(3,)))` (pooled two-view sample, 1000 features
  per CIFAR-100 class); `mu = class_features.mean(0)`,
  `cov_raw = torch.cov(class_features.T)`.  `train_loop` stores
  `covs_inverted = inv(norm_cov(sym(shrink_cov(covs, 3))))` when
  `is_normalization`.
- `src/approach/bicyc.py:682-742` — `eval`: bayes branch; C074 TTFC branch
  (`h6_c074_ttfc.flag_enabled(_ttfc_cfg)`) scores
  `0.5*(d_c(u_+)+d_c(u_-))`; else parent single-view `d_c(u_+)`.
- `fsccl74/run_h6_reset.py:81-101` — `patch_eval_official`: LEBT-active stages
  evaluate through `bicyc.Appr.eval` (the canonical `acc_tag` path).
- `src/approach/h6_c074_ttfc.py` — TTFC `two_view_dist`,
  `flip_displacement_stats`, `decision_change_stats`.
- `src/approach/glia61/config.py:354-362` — H6-AR config entry (now adds
  `use_pooled_view_query_readout=True`).
- `src/approach/h6_invariant_ops.py:157` — `H6InvariantConfig` tail (new
  appended-last field).
- `src/approach/bicyc_lebt_apg.py:420-457` — `post_train_process` TTFC
  telemetry block; C101 emits its own `h6_c101_pvq` record next to it via
  `_apg_emit`.

## 3. Historical evidence (numbers re-read from evidence branch)

- C074 TTFC 10ep (`7fe1d03e`): P0 A_last 19.52 vs B0 17.53, A_inc 30.86 vs
  30.09, F_last 8.50 vs 10.24 → deltas +1.990/+0.767/+1.740, coverage 8/10,
  terminal deltas `[4.2, 0.9, 3.4, 1.6, 3.7, -0.4, 6.5, 0.5, 1.2, -1.7]`.
  P3 A_last 9.20 vs 7.42, A_inc 21.87 vs 20.95, F_last 12.10 vs 12.78 →
  +1.780/+0.924/+0.680, coverage 16/20, terminal deltas `[1.0, 2.0, 1.0, 1.6,
  5.2, 0.6, 7.2, 2.0, -0.8, 3.8, 1.0, 0.0, 8.6, -2.6, -1.0, 0.6, 3.2, 1.0,
  4.2, -3.0]`.
- C074 30ep (`2624a7a9`): P0 +1.36/+1.198/-0.23 cov 7/10; P3
  +2.41/+1.192/+0.52 cov 14/20.
- C074 200ep (`7f08d218`/analysis `dbb76175`): P0 A_last -0.16, cov 6/10; P3
  F_last +5.19 (worse), cov 9–10/20, late-task immediate deficit ≈ -16 pp.
- C076 VMMP 10ep (`ea46f2e8`): P0 +1.94/+0.767/+1.77 cov 8/10; P3
  +1.77/+0.974/+0.59 cov 16/20; 30ep P3 cov 18/20, P0 cov 7/10 d_F -0.35.
- C099 Pareto feature merge 10ep (`3c5770b7`): P0 +1.54/+0.196/+1.95 cov
  6/10; P3 +1.91/+0.912/+0.34 cov 15/20 (all six deltas positive, coverage
  shortfall).
- C100 MSKD 10ep (`816064d0`): P0 +1.02/+0.541/+0.98 cov 6/10; P3
  -1.45/-0.661/-2.25 cov 8/20; telemetry `c100_parent_mse_mean` 2.104 (P0) /
  38.36 (P3), `c100_feature_power_mean` 16.38 / 121.34, `c100_w2_ratio_mean`
  0.712 / 0.773 (in `per_seed/*/metrics.json` `diag_counts`).
- Readout-edit precedent on the C015 parent: C046 precision-trace
  equalisation P0 cov 6/10, P3 cov 16/20; C054 tangent projection P0 8/10, P3
  15/20; C072 centroid P0 7/10, P3 15/20 with negative d_F_last.
- C074 test convention: H6-AR config is used by `tests/test_h6_c074_ttfc.py`
  as the TTFC-on carrier; with C101 PVQ enabled on H6-AR the two TTFC
  eval-integration tests now explicitly disable PVQ via `dataclasses.replace`
  so they still isolate C074.

## 4. Novelty check (mechanism-level, not name-level)

- `C074 TTFC`: query score averaged over two separately normalised views.
  Same prototypes/metric; keeps the class-dependent flip-chord term and
  normalise-then-average order.  Distinct mathematical object.
- `C076 VMMP`: two view-conditioned Gaussian components stored and transported
  per class; state representation change.  C101 keeps the parent pooled state.
- `C060 VMWB`: changes the *birth estimator* (unflipped mean + within-view
  covariance); prototype-side only.
- `C071/C072/C046/C054/C043`: additive log-volume prior / centroid centring /
  precision-trace rescaling / tangent covariance projection / pooled
  correlation shrinkage — all edit the metric matrix `P_c` or add a class
  prior.  C101 leaves `P_c`, `m_c`, covariances and state untouched.
- No candidate in C001–C100 pools the raw two-view query features before L2
  normalisation and scores the pooled feature once (C074's spec explicitly
  notes it is not a fused-vector distance).
- C101 vs sibling C102 (WCA, training-side whitened anchor): different
  failure object (query estimator convention vs anchor metric geometry),
  different code path (eval readout vs `_distill_routed` loss), different
  observables and falsifiers; independent activation mechanisms.

## 5. Server CPU verification (round r1, task evolve_C101_01_d9837949)

- Independent fresh remote dir /tmp/h6_c101_task_c101_r1; base = git archive
  4ec168c2c4ebd968e782191fa9a85cae0dc082bf; overlay = 12 payload files
  (C101 code/tests/research); per-file SHA256: 0 mismatches; remote AST rc=0.
- New tests test_h6_c101_pvq: 11/11 OK (rc=0).
- 15-module related regression: 108 tests, 107 pass + 1 pre-existing failure
  test_h6_ar_foundation.test_variant_registered_and_equal_to_clean_foundation
  (H6-AR config vs QMC-GC-C003 equality; reproduced on pristine base in prior
  audits); rc=1.
- Remote dir removed (rm -rf ... rc=0); result JSON saved at
  D:/Desktop/H6 generalization/_evidence_C101/server_test_C101_r1.json.
- Formal 10ep/30ep/200ep Gate outcomes are Controller-owned and not yet known.

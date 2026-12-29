# C114 PVT — Research Evidence and Startup Read Manifest

## A. Startup Read Manifest (files actually read this session)

Task `evolve_C113_01_0077f7ca` (kind `evolve`, dual-variant bundle, algorithm_count=2,
variant_candidates `[C113, C114]`, generation 1, claimed 2026-12-29T08:21:38Z),
`worktree_base_sha = bcf041045a3cf692d1c5156a11b00e29fe0a0cf4`,
snapshot `ms_e9b80dd64f7900d3`, `memory_freshness.stale=false`,
`frontier_sha256=bbfb62e5cd1711aa03d1b16a0438620736a19a864105bd08e4cea5b91b973618`.
Variant B worktree: `autoresearch-lifecycle/worktrees/evolve_C113_01_0077f7ca_v2_g1`.

| Item | Location / ref | Category | Read |
|---|---|---|---|
| Task record: gates, postmortem C111, sibling summary C112, output_schema, variant_contract, manual_research, memory_freshness | `session_agent.py list` + `claim` JSON | constraint / raw evidence | full (JSON parsed) |
| `RESEARCH_CONSTITUTION.md` | snapshot `ms_e9b80dd64f7900d3` | constraint | full (39 lines) |
| `H6_CURRENT_ARCHITECTURE.md` | same snapshot | source navigation | full (48 lines) |
| `RESEARCH_KNOWLEDGE.md` incl. `CURRENT_RESEARCH_FRONTIER` block | same snapshot | historical hypotheses (index) | full (119 lines) |
| `candidate_history.json` | same snapshot | historical index | full parsed (C105–C114) |
| `mechanism_fingerprints.json` | same snapshot | mechanism dedup | queried C043/C044/C046/C050–C053/C055–C067/C071–C076/C092–C114 + keyword scans ("two-view", "flip", "pooled", "consistenc", "cosine", "ema", "normalize", "projection" etc.); not full dump |
| `knowledge_archive/` | same snapshot | historical postmortems | C101 (10ep/30ep/200ep facts), C111, C073, C063, C067, C076, C092, C104, C109, C110, C112 targeted; headers of C089–C106 |
| C101 PVQ evidence: `C101_PVQ_200EP_BRAIN_REPORT.md`, 10ep/30ep `result.json`, `200ep_full/matrices/taskwise_report.md`, `200ep/mechanism_diagnostics/diag_counts.json` | branch `evidence/C101-PVQ-200ep` | raw Gate/metric + taskwise evidence | report full, taskwise full, diag targeted |
| C111 10ep evidence `result.json`, `report.md`, `diag_counts.json` | `git show b9b55b3d…` | sibling/raw evidence | full for result/diag relevant fields |
| C112 10ep evidence `result.json`, `diag_counts.json` | `git show b6942fe7…` | sibling failure evidence | targeted |
| C074 10ep/30ep `result.json` | `origin/autoresearch-evidence` | parent evidence | targeted (deltas, coverage, terminal deltas) |
| C101 commit `08d06ee8`, C111 commit `bc059cba` | local git diffs of `bicyc.py`, `bicyc_lebt_apg.py`, `glia61/config.py`, `h6_invariant_ops.py`, `pgq_state.py`, `run_h6_reset.py`, `h6_c101_pvq.py`, tests | historical source | full diffs; PVQ files copied verbatim |
| Base tree identity | `git diff --stat 09f9b235 bcf04104` (empty) | constraint | verified |
| H6 source in worktree B at base `bcf04104` | `bicyc.py` (distill_bidirectional, eval, create_distributions), `bicyc_apg.py` (train_backbone, `_route_features`, `_current_operator`), `bicyc_lebt.py` (distill_bidirectional, `_distill_routed`, `create_distributions`), `bicyc_lebt_apg.py` (post_train_process), `apg_geometry.py` (APG), `glia61/config.py`, `ar_policy.py` + overrides, `h6_invariant_ops.py`, `pgq_state.py`, `criterions/ce.py`, `fsccl74/run_h6_reset.py`, `lebt_controller.py` (`LEBTSpectralTransport`, `wrap`) | source facts | targeted sections |
| Manual research request `MR-20261229T064436Z-849563` | `task.manual_research` in claim JSON (binding=true, verification_anchors) | user requirement | full |
| Server manual `D:\Desktop\H6 generalization\服务器使用手册.txt` | local file | environment | full (27 lines) |
| `directions/*.md`, `CANDIDATE_HISTORY.md` full, raw B0 matrices, validation JSONs, most `knowledge_archive/C001–C088` | snapshot / lifecycle | historical | **not read** (outside dedup scope) |

Missing/stale notes: no listed snapshot file missing; `memory_freshness.stale=false`;
frontier hash matched live memory at claim (`checked_utc 2026-12-29T08:21:48Z`).

## B. Source facts verified (base `bcf04104`)

1. `bicyc_apg.Appr.train_backbone` computes `features = self.model(images)` from the
   single training view (loader applies RandomCrop/Flip/TrivialAugmentWide), detaches
   only for `epoch < int(nepochs*0.01)`, routes with `_route_features(features, t,
   P_np)`, computes CE (`criterion(features_cls, targets)`), `distill_bidirectional(...,
   features_kd, ..., images)` and `alpha * loss_ac(features_cls, beta)`. There is no
   second view forward and no pooled statistic anywhere in the training path.
2. `bicyc.Appr.create_distributions` pools the *stored prototypes*: class features
   are the concatenation of `f(x)` and `f(flip(x))`; hence each stored mean is
   `mu_c = mean_i 0.5 (f(x_i)+f(flip x_i)) = mean of the pooled two-view statistic`.
3. `bicyc.Appr.eval` with C101 PVQ (port from `08d06ee8`) scores
   `q_c(normalize(0.5(z_+ + z_-)))`; C101 telemetry at 200ep measures the convention
   gap: `pvq_pool_shift_mean_delta 0.048/0.086`, `pvq_flip_dist_mean_delta
   0.566/0.760` (P0/P3); C111 10ep measured `pvq_pool_shift_mean_delta 0.044/0.086`,
   `pvq_flip_dist_mean_delta 0.504/0.760`, `pvq_changed_frac_delta 0.053/0.056`.
4. `bicyc_lebt.Appr._distill_routed` and `bicyc.Appr.distill_bidirectional` compute
   the frozen old teacher as `z_old = self.old_model(images)` on the unflipped view
   only; `L_new2old = MSE(D_g(z_new), z_old)` is the only KD term reaching the
   backbone; `L_old2new` uses detached target `z_new`, cycles use detached targets.
5. `H6-AR` config (after C101 port) has `use_two_view_flip_consistent_readout=True`,
   `use_pooled_view_query_readout=True`; C114 adds the single flag
   `use_pooled_view_consistent_training=True` (and alias `H6-AR-PVT`).
6. No historical candidate applies two-view pooling to training features / frozen old
   teacher: C074/C101 are eval readout; C106 pools *boundary refit* pairs; C076
   maintains two view-conditioned Gaussians at readout; C060 changes newborn
   prototype moments; C110 is an additive angular loss on single-view features.

## C. Motivation evidence (raw numbers)

- C101 PVQ 200ep task decomposition vs B0-H6WEIGHT: P0 mean `I = -1.00pp`,
  `R = +1.22pp`; P3 `I = -7.34pp`, `R = +7.55pp`; P3 late diagonals -8 to -20pp
  (e.g. t13 -12.8, t14 -12.8, t17 -15.2, t19 -13.8/-15.4). 10ep PASS; 30ep FAIL
  (P0 d_F_last -0.92 cov 6/10; P3 d_F_last -0.01 cov 16/20).
- C111 FNIR (sibling manual target) 10ep: all six deltas positive (P0
  +2.050/+0.811/+1.640 cov 8/10; P3 +1.610/+0.977/+0.390 cov 15/20), uncovered P3
  cells t5/t8/t13/t14/t19; FNIR telemetry shows the correction is only 0.24%/0.56% of
  raw CE gradient norm (old Fisher rank 64 full).
- C074 TTFC 10ep PASS / 30ep FAIL / 200ep FAIL; thin cells recur at P3
  t8/t13/t14/t19, P0 t5/t9.

## D. Mechanism-level deduplication (7-field fingerprint, C114)

1. failure_source: training-path statistic mismatch with the deployed PVQ readout and
   stored prototypes; CE/AC/anchor optimise single-view `f(x)` and the old teacher is
   single-view while the readout and memory consume `0.5(f(x)+f(flip x))`.
2. core_hypothesis: optimising the pooled two-view statistic and using the pooled
   frozen teacher removes view-chord gradient noise and aligns the anchor fixed point
   with the stored pooled prototypes, improving late-task immediate acquisition while
   preserving retention.
3. intervened_mechanism: `bicyc_apg.Appr.train_backbone` feature computation (one
   extra paired view forward -> pooled tensor before routing/CE/AC/KD); pooled frozen
   old teacher in `bicyc.Appr.distill_bidirectional` and
   `bicyc_lebt.Appr._distill_routed`; everything else unchanged.
4. key_math_change: `z_new = f(x) -> 0.5(f(x)+f(flip x))`; `z_old = f_old(x) ->
   0.5(f_old(x)+f_old(flip x))`; gradients split 0.5/0.5 to both views; equal views
   reduce to parent exactly.
5. expected_path: lower view-noise variance in CE/anchor gradients and prototype-
   consistent anchor target -> cleaner pooled new-class features -> higher late-task
   diagonal `I_t` (P3 t14/t19, P0 t9) without eroding PVQ relative retention `R_t`.
6. falsifying_prediction: `pvt_active`/chord/shift ~ 0 (inert), or active telemetry
   with any 10ep signed delta <= 0, P0 coverage < 8/10, P3 coverage < 16/20, or F_last
   /coverage worse than the exact C101 PVQ parent.
7. verification_result: Worker Stage 0 CPU only; formal Controller runs pending.

Nearest neighbours and differences: C101/C074 modify only the eval readout (PVT is
training-side; readout frozen); C106 pools views only for the boundary adapter refit
pairs (PVT pools the training CE/anchor features and frozen teacher; boundary refit
untouched); C076/C060 edit prototype state/readout geometry (PVT touches no state or
readout); C110 adds an additive full-rank feature loss on single-view features (PVT
adds no loss term and no weight); C111 (variant A) gates the post-CE gradient by old
Fisher vs batch Fisher (PVT does not touch gradients, Fisher matrices or the APG
operator). Different causal explanation, mathematical object, action path and
falsifier from both C113 and all historical candidates.

## E. Revision notes

- No mathematical revision after implementation; unit test V8 showed the counter
  accumulator must not double-count batches when old-teacher stats (without
  `pvt_batch`) arrive; `accumulate` separates batch counting from call counting.
- H6-AR carries the PVQ flag and the PVT flag (the Controller runs
  `--h6-variant H6-AR`); `H6-AR-PVT` is an exact identical alias for independent
  identity (same registration precedent as C101/C111/C109).
- Bundle `changed_files` convention: the task-level manual anchors belonging to
  variant A (`src/approach/h6_functional_innovation.py`,
  `tests/test_h6_functional_innovation.py`) are listed in C114's bundle
  `changed_files` only because `session_agent`'s per-variant manual-anchor preflight
  checks the task-level anchors against variant B alone (same convention as the
  C109/C110 round). They are NOT part of this worktree's diff; C114's worktree diff
  is the remaining changed files.

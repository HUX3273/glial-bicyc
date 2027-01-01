# C139 EBPC — research evidence

Task `candidate_C139_01_0f682485` (variant A / C139), base
`f9b4d9f0414c9feaf17ddbe0f98d496fe287f4ee`, claim generation 1,
claim token kept only in the official CLI (not reproduced here).

## Startup Read Manifest

Order: task contract -> constitution/architecture -> parent/base source ->
two tentative questions/hypotheses from source + raw task observations ->
frontier/history/de-duplication -> original evidence (matrices, reports,
telemetry counters).

| # | path / ref | kind | read | use |
| --- | --- | --- | --- | --- |
| 1 | `autoresearch-lifecycle/agents/tasks/candidate_C139_01_0f682485.json` via `session_agent.py list` + `_claim_C139.json` | task contract | full (relevant fields) | constraints, gates, output_schema, variant mapping, failure_context |
| 2 | snapshot `ms_3d4b08a1018fa102/RESEARCH_CONSTITUTION.md` | constraint | complete | immutable constraints |
| 3 | snapshot `.../H6_CURRENT_ARCHITECTURE.md` | navigation | complete | module map, pitfalls |
| 4 | base source `fsccl74/run_h6_reset.py` | source | complete | runner args, protocols, frozen base hash, eval patch |
| 5 | base source `src/approach/bicyc_lebt.py` | source | complete | LEBT hooks, transport loops, `_distill_routed`, eval, create_distributions |
| 6 | base source `src/approach/bicyc_lebt_apg.py` | source | complete | APG/LEBT fusion, operators, separability gate |
| 7 | base source `src/approach/bicyc.py` | source | complete | official Appr, `create_distributions`, `adapt_distributions`, `eval`, `loss_ac` |
| 8 | base source `src/approach/h6_c074_ttfc.py`, `h6_c120_vpl.py` | source | complete | base readout convention (TTFC), base closure flag (VPL) |
| 9 | base source `src/approach/pgq_state.py` | source | complete | QMC-GC cloud generation, moment write |
| 10 | base source `src/approach/glia61/config.py` | source | lines 1-120, 330-380 | FROZEN_H6_EFF keys, H6-AR flags |
| 11 | base source `src/approach/h6_invariant_ops.py` | source | lines 1-180 + grep | `H6InvariantConfig`, hook surface |
| 12 | base source `src/approach/lebt_controller.py` | source | lines 779-1198 + def list | `build()`, masks M_A/M_D, P_A/P_D, bases |
| 13 | base source `src/approach/bicyc_apg.py` | source | lines 180-508, 815-1102 + def list | train_backbone, `_route_features`, clip, APG hooks |
| 14 | base source `src/approach/apg_geometry.py` | source | `APG` 157-277, `route_gradient` 412-452 | gradient preconditioner semantics |
| 15 | base source `src/approach/criterions/ce.py` | source | complete | CE head (task-local linear) |
| 16 | base source `src/datasets/data_loader.py`, `src/approach/mvgb.py`, `src/datasets/memory_dataset.py` | source | get_loaders 113-163, get_transforms 358-400, dataset items | val split (10%), deterministic val transform, item format |
| 17 | base source `src/main_incremental.py` | source | lines 190-320 | task loop, eval call pattern, val_loader identity |
| 18 | `tools/autoresearch/h6_guard.py` | harness (read-only) | complete | forbidden patterns, scope, mechanism evidence check |
| 19 | `tools/autoresearch/h6_rules.py` | harness (read-only) | `evaluate_mechanism_evidence` + gate/coverage grep | declared counter semantics, coverage formula |
| 20 | `tools/autoresearch/remote_runner.py` | harness (read-only) | `diag_counts` 290-420 | how telemetry counters aggregate |
| 21 | `tools/autoresearch/lifecycle.py` | harness (read-only) | changed_files + scope checks (1880-1960, 2760-2830) | bundle/landing contract |
| 22 | `tools/autoresearch/reference/b0_200ep.json` | original evidence | P0/P3 seeds 0,1 matrices | matched B0 reference |
| 23 | `autoresearch-lifecycle/evidence/C137/200ep/{result.json,report.md}` | original evidence | complete | per-task terminal/diagonal deltas, coverage, diag_counts |
| 24 | `evidence/C131/200ep/result.json`, `evidence/C135/200ep/result.json`, `evidence/C136/200ep/result.json` | original evidence | matrices + diag_counts | lineage 200ep per-task profiles |
| 25 | `evidence/C093/10ep/report.md` | original evidence | gate lines | why clip rebalancing is not pursued |
| 26 | snapshot `.../RESEARCH_KNOWLEDGE.md` | historical hypothesis | complete | frontier, do-not-repeat, open questions |
| 27 | snapshot `.../mechanism_fingerprints.json` | historical hypothesis | all 140 ids + `key_math_change`/`intervened_mechanism` (C001-C138) | mechanism-level de-duplication |
| 28 | snapshot `.../CANDIDATE_HISTORY.md`, `candidate_history.json` | historical hypothesis | rows C001-C140 statuses, recent 10 entries | lineage outcomes |
| 29 | snapshot `.../knowledge_archive/C137.md`, `C138.md`, `C136.md` | historical hypothesis | complete | prior 200ep postmortem, failure profile, open channels |
| 30 | `knowledge_archive/{C120,C122,C124,C126,C128,C131,C101,C092,C093,C103,C104,C110,C055,C035,C071,C081}.md` | historical hypothesis | partial (design/outcome sections) | de-duplication, failed-family boundaries |
| 31 | git `diff f9b4d9f04..f738b7b8a973` (`bicyc_lebt.py`, `glia61/config.py`, `h6_invariant_ops.py`) and `git show --stat` of C074/C120/C122/C131/C137 | source identity | complete | development-parent port (C122 AVP + C131 MGO) |
| 32 | `task.manual_research` / `task.user_requirements` | constraint | absent (`null`) | no manual requirements this round |

Missing / not read in full (and why):

* `mechanism_fingerprints.json` verification_result fields were scanned only
  through `key_math_change` / `intervened_mechanism`; full postmortem text
  for every candidate was not loaded (index-only by design).
* Raw run telemetry JSONL files (e.g. `lebt_s0.jsonl`) are on the evidence
  branch and were not fetched this round; the 200ep facts quoted below come
  from the archived postmortems / `diag_counts` in `result.json` and from the
  C074 200ep numbers recorded in the C131/C136/C137 archives.
* `stage_config.json` was not re-read this round; the effective gates were
  taken from `task.gates` (authoritative, live) which matches the summary
  (10ep seed0; 30ep seed0; 200ep seeds [0,1]; coverage 8/10 P0, 16/20 P3).
* No 200ep run logs of B0 were opened; only its archived matrices
  (`reference/b0_200ep.json`).

## Source facts used (base `f9b4d9f04`)

* Readout: `bicyc.Appr.eval` (reached through the runner's
  `patch_eval_official` for LEBT-active stages): features and means are
  L2-normalised (`--normalize`), `covs_inverted = inv(norm_cov(shrink_cov(covs,
  3)))` rebuilt at the end of `train_loop`. Under
  `shrink_cov(cov, 3) = cov + 3 mean(diag cov) I` and `norm_cov`,
  `P_c = 4 (R_c + 3 I)^{-1}` with `tr(R_c) = 64`, so the deployed precision is
  an almost isotropic perturbation of the cosine metric.
* `bicyc.Appr.create_distributions` builds each newborn prototype as the
  two-view pooled mean (`f(x)`, `f(flip x)`) of the current model on the
  task's *training* images with the validation transform; `torch.cov` over
  the same 2N samples is the stored covariance.
* `create_distributions(t, trn_loader, val_loader, num_classes_in_t)` has
  access to the task's held-out validation loader (`val_loader`, 10% of the
  training images per class, `shuffle=False`, deterministic transform)
  while `trn_loader.dataset.labels` carries the global labels.
* On LEBT-active tasks the only backbone-reaching KD term is
  `L_new2old = MSE(D_g(z_new), z_old)`; `L_old2new` and both cycle terms have
  detached targets; APG routes only the CE + `loss_ac` feature gradient.
* `test` split is never passed to `create_distributions` or `adapt_distributions`.

## Quantitative evidence (archived, provenance in brackets)

* C137 200ep seeds [0,1] `ALGORITHM_GATE_FAILED`: P0 `+1.378/+1.955/+1.945`
  coverage `[8,6]/10`; P3 `+0.744/+0.805/+6.055` coverage `[13,11]/20`;
  reasons `coverage P0 seed1 6/10`, `coverage P3 seed0 13/20`, `seed1 11/20`
  [task failure_context; evidence `C137/200ep/report.md`].
* C137 200ep P3 s0 per-task terminal deltas `+17.0/+9.6/+8.4/+13.4/+14.8/
  +5.0/+8.2/+3.2/+2.0/+3.6/-2.6/+0.2/+2.8/-5.2/+0.6/-1.2/-8.2/-15.6/-6.6/-20.2`
  and diagonal deltas `+0.6/+0.8/-4.4/+0.8/+2.2/-1.4/-2.0/-2.2/-9.2/-5.6/
  -3.8/-9.8/-8.8/-10.8/-16.2/-15.8/-12.6/-22.4/-23.8/-20.2`
  [recomputed from `evidence/C137/200ep/result.json` vs `reference/b0_200ep.json`].
* C137 200ep P0 s1 terminal deltas `+6.1/+4.3/+5.6/+5.0/+3.9/+3.6/-0.5/
  -2.8/-0.7/-2.5` (coverage 6/10; the near-misses are `-0.5/-0.7/-2.5/-2.8`)
  [same recomputation].
* C131 200ep P3 s0/s1 coverage 13/11; C135 8/11; C136 9/10; C138 P0
  `-1.638/-8.395/-14.18`, P3 `-5.864/-13.945/...` [evidence result.json +
  failure_context].
* C137 200ep P3 s0 `diag_counts`: `cnct_kappa_new_mean_before 3.48`,
  `cnct_kappa_ref 4.56` (newborn deployed correlation is *less* anisotropic
  than the aged cohort at 200ep), `mgo_open_frac 0.911`,
  `avp_pair_rel_improve 0.020`, `avp_w_norm_final == before == 6.93`,
  `ttfc_changed_frac 0.187`, `support_conf_mean 0.712`,
  `pold_weight_mean 0.790` [evidence `C137/200ep/result.json` diag_counts].
* C074 200ep P3 s0 archived telemetry (quoted in C131/C136/C137 archives):
  newborn->old capture 13.4% (stage 1) -> 36.6% (10) -> 50.2% (17); old->new
  leak 4-10%; train accuracy saturates ~87% by epoch ~20; mean per-class
  covariance trace 123 -> 686; SNR 0.698 -> 0.192; feature effective rank
  6-14; TTFC flip displacement 0.43 -> 0.76.
* C126 synthetic calibration of the frozen readout: newborn accuracy
  0.515 / 0.343 / 0.167 for covariance condition 1 / 50 / 400 [C126 archive].
* C132 VSP 10ep: P0 `+0.480/-1.055/+1.310` coverage 8/10; P3
  `+2.320/+1.233/+0.460` coverage 16/20 [C131 200ep postmortem].
* C092 telemetry at 10ep: mean own-class readout distance ~0.935/0.832,
  mean nearest-old distance ~0.607/0.487 (the newborn and old clouds are
  strongly overlapping in the cosine geometry) [C092 postmortem].

## Implementation evidence (this round)

* `src/approach/h6_c139_ebpc.py`: `flag_enabled`, `collect_val_two_view_means`,
  `apply_ebpc`, `telemetry_record`.
* Wiring in `src/approach/bicyc_lebt.py` (`create_distributions`, after
  `super()`, before the PGQ/QMC-GC birth block), flag in
  `src/approach/h6_invariant_ops.py`, enabled on `H6-AR` only in
  `src/approach/glia61/config.py`.
* Development-parent port (documented, identical in both variants):
  `src/approach/h6_c122_avp.py`, `src/approach/h6_c131_mgo.py`,
  `tests/test_h6_c122_avp.py`, `tests/test_h6_c131_mgo.py` and their wiring,
  taken verbatim from commit `f738b7b8a973` (C137 tree = base + C122 + C131
  + C137). Rationale: the base C120 enables the single-shot VPL closure which
  collapsed 30ep/200ep retention (C120 30ep P0 `d_F_last -4.39` coverage
  3/10; 200ep `-1.920/-11.465/-16.315`), C122 AVP is its verified fix, and
  C131 (C122 + MGO) is the strongest 200ep base of the lineage (all six
  deltas positive, coverage `P0 [8,7]`, `P3 [13,11]`), the same base used by
  C137/C138.
* Unit tests `tests/test_h6_c139_ebpc.py`: 10 tests, local and independent
  server CPU runs pass.
* Telemetry counters emitted: `ebpc_active`, `ebpc_classes`,
  `ebpc_old_classes`, `ebpc_val_samples`, `ebpc_val_classes`,
  `ebpc_gap_sq_sum`, `ebpc_gap_sq_max`, `ebpc_noise_sum`, `ebpc_noise_max`,
  `ebpc_tau_sq`, `ebpc_w_sum`, `ebpc_w_mean`, `ebpc_w_max`,
  `ebpc_angle_move_max`, `ebpc_angle_move_mean`, `ebpc_cos_gain_sum`,
  `ebpc_applied`, `ebpc_updated_classes`, `ebpc_fallback_classes`.

# C089 — RGC-APG version-bound research evidence

## 0. Startup Read Manifest (actual reads only)

| # | Path / ref | Blob / version | Category | Complete? | Use |
|---|---|---|---|---|---|
| 1 | `session_agent.py list` output for `evolve_C089_01_14c29a5c` | task JSON generation 2 -> claimed generation 3; `manual_research.request_id=MR-20261228T064421Z-c19005`, `created_utc=2026-12-28T06:44:21Z` | constraints / task contract | yes | gates, output_schema, variant mapping, manual research |
| 2 | `autoresearch-lifecycle/memory_snapshots/ms_84237648e90acebc/RESEARCH_CONSTITUTION.md` | snapshot `ms_84237648e90acebc` | constraints | yes (39 lines) | immutable rules, seeds, gates |
| 3 | `.../ms_84237648e90acebc/H6_CURRENT_ARCHITECTURE.md` | same snapshot | source navigation | yes (48 lines) | module map, pitfalls |
| 4 | `.../ms_84237648e90acebc/RESEARCH_KNOWLEDGE.md` | `frontier_sha256=32f57d2f...a835`; claim check `stale=false`, live matches pinned | historical hypotheses | yes (112 lines; frontier block compacted in snapshot) | C074/C076/C082/C083/C084/C085/C086/C087/C088 context |
| 5 | `.../ms_84237648e90acebc/knowledge_archive/C074.md` | C074 design + 30ep + 200ep postmortems | historical evidence | yes | parent results, thin cells, 200ep collapse |
| 6 | `.../ms_84237648e90acebc/knowledge_archive/C087.md` | C087 design record | historical hypotheses | yes | AR-APG hypothesis/do-not-repeat |
| 7 | `.../ms_84237648e90acebc/knowledge_archive/C088.md` | C088 design record | historical hypotheses | yes | AQW sibling |
| 8 | `.../ms_84237648e90acebc/knowledge_archive/C046.md` | C046 design record | historical hypotheses | partial (lines 1-26) | readout precision-trace precedent |
| 9 | `.../ms_84237648e90acebc/mechanism_fingerprints.json` | 90 entries | historical hypotheses | partial (C020-C088 summary via script) | mechanism-level dedup |
| 10 | `.../ms_84237648e90acebc/CANDIDATE_HISTORY.md` | snapshot | historical index | partial (grep only; not full read) | keyword search only |
| 11 | `glial-bicyc/autoresearch-lifecycle/verify/17520ad75308/result.json` and `report.md` | C087 sha `17520ad75308...` | raw gate evidence | yes | C087 six deltas, per-task terminal deltas, coverage |
| 12 | `glial-bicyc/autoresearch-lifecycle/verify/3e2b536147e6/result.json` | C074 sha `3e2b5361...` | raw gate evidence | yes | C074 10ep per-task terminal deltas |
| 13 | worktree `src/approach/bicyc_lebt_apg.py` | base `a0337b1e` | source | yes (703 lines) | parent operator, hooks, config wiring |
| 14 | worktree `src/approach/bicyc_apg.py` | base `a0337b1e` | source | partial (93-629, 815-1102) | routing, APG form, train loop order |
| 15 | worktree `src/approach/bicyc_lebt.py` | base `a0337b1e` | source | partial (560-959, 1024-1643, 1644-1756) | LEBT losses, adapter refit, readout |
| 16 | worktree `src/approach/bicyc.py` | base `a0337b1e` | source | partial (1-80, 300-658, 660-781) | loss_ac, CE, readout, prototype creation |
| 17 | worktree `src/approach/glia61/config.py` | base `a0337b1e` | source | yes (379 lines) | FROZEN_H6_EFF, H6-AR entry, candidate ids |
| 18 | worktree `src/approach/h6_c074_ttfc.py` | base `a0337b1e` | source | yes (157 lines) | TTFC readout |
| 19 | worktree `src/approach/h6_invariant_ops.py` | base `a0337b1e` | source | partial (1-175, 547-760, 1040-1090, 1101-1169) | config flags, basis construction, support confidence |
| 20 | worktree `src/approach/lebt_controller.py` | base `a0337b1e` | source | partial (779-1010 + grep) | basis build, masks, P_A/P_D |
| 21 | worktree `src/approach/apg_geometry.py` | base `a0337b1e` | source | yes (477 lines) | APG operator `(I+beta K)^-1/2 + free_gain F` |
| 22 | worktree `src/approach/h6_affine_support.py` | base `a0337b1e` | source | yes (65 lines) | affine support anchor |
| 23 | worktree `fsccl74/run_h6_reset.py` | base `a0337b1e` | source | partial (1-150, 150-240, 380-460) | runner flags, H6-AR variant, eval patch |
| 24 | worktree `tools/autoresearch/identity_pins.json` | base `a0337b1e` | constraints | yes | protected files list |
| 25 | `_controller_wt/tools/autoresearch/remote_runner.py` | `524f0a70...` | harness contract | partial (300-360) | diag_counts aggregation rules |
| 26 | `_controller_wt/tools/autoresearch/lifecycle.py` | `a92f7bb...` | harness contract | partial (1730-1810) | H6_MECHANISM_EVIDENCE normalization |
| 27 | `_controller_wt/tools/autoresearch/h6_rules.py` | `da08d739...` | harness contract | partial (coverage/gate lines) | gate rule details |
| 28 | `_controller_wt/tools/autoresearch/h6_guard.py` | harness | constraints | partial (20-70) | forbidden patterns |
| 29 | GitHub `candidate/RGC-APG-version-bound` fetched into `_rgc_remote.git` | HEAD `7ba9d087eb69404c4f41c34c71529f1f07980935`; impl `2d73eb69a60adb005b8932769eff60fc3790065a`; parent `3e2b5361` | user-provided implementation | yes for `research/analysis/RGC_APG_IMPLEMENTATION_AUDIT.md`, `src/approach/h6_rgc_apg.py`, `tests/test_h6_rgc_apg.py`, diff of 4 src files | ported onto base; audit doc not copied (outside mutable scope) |
| 30 | `_rgc_audit.md`, `_rgc_h6_rgc_apg.py`, `_rgc_test.py`, `_rgc_src.diff` (local extracts) | from ref `refs/heads/rgc` | source/audit | yes | ported and reviewed |

**Missing / not fully read / caveats.**
- `.../directions/F_OPEN_DIRECTION.md` and `task.long_horizon_brief_path` were not read (open-direction task; no fixed direction needed).
- `candidate_history.json` was not parsed directly; `CANDIDATE_HISTORY.md` was only keyword-grepped, not fully read.
- `RESEARCH_KNOWLEDGE.md` frontier block in the snapshot is compacted; `mechanism_fingerprints.json` is the fuller index. `task.memory_freshness.stale=false` and live frontier/knowledge hashes matched the pinned snapshot at claim (`live_frontier_sha256 == pinned_frontier_sha256 == 32f57d2f...a835`), so the snapshot was current at claim time, but this is still a curated memory view and not a complete search of all evidence.
- `_rgc_remote.git` was fetched read-only; no Worker push to GitHub occurred.
- `research/analysis/RGC_APG_IMPLEMENTATION_AUDIT.md` from the user branch was not copied into the worktree because `research/analysis/` is outside the allowed mutable scope (`src/approach/`, `tests/`, `research/h6_autoresearch/`, `fsccl74/run_h6_reset.py`); its technical content is captured in this file and `research_spec.md`.

---

## 1. Manual research requirements (`MR-20261228T064421Z-c19005`) — point-by-point response

1. **Window version vs APG parent version must not be conflated; no permanent
   cache of the window-install parent.** `RGCTracker` installs only immutable
   `(H,D,M,gamma)` + `version`; every batch calls `bind_parent` with the live
   `P_t` from `_current_parent_operator`; the install-time parent is only used
   for the initial SPD/symmetry check in `build_snapshot` and is recomputed per
   batch in `_current_operator`. Response recorded in `research_spec.md` §7.1.
2. **Window update only produces immutable `(H,D,M,gamma)` and
   `tracker_version`.** `RGCSnapshot` is a frozen dataclass; arrays
   `writeable=False`; telemetry `MappingProxyType`; version increments only on
   successful full-window install. §7.2.
3. **Per-batch live parent `P_t` and `H^{1/2} P_t H^{1/2}`.** Implemented in
   `bicyc_lebt_apg._current_parent_operator` + `_current_operator` +
   `h6_rgc_apg.bind_parent`; test `test_current_operator_rebinds_live_parent_each_batch`
   verifies different live parents give different composed matrices with the
   same window version. §7.3.
4. **Forward route, backward probe and telemetry bind one batch snapshot.**
   `_route_gradient` verifies version and exact tensor, sets `rgc_*` probe
   fields; `_RGCGradient` saves exact `operator` and `D` in
   `ctx.saved_tensors`; backward only reads saved tensors. Tests
   `test_backward_uses_exact_captured_composed_operator`,
   `test_production_route_override_binds_tensor_and_snapshot`,
   `test_probe_and_gradient_are_not_rebound_by_later_tracker_update`. §7.4.
5. **Current-batch stats only after `optimizer.step()` and APG update.**
   `bicyc_apg.train_backbone` calls `_rgc_after_optimizer_step` after
   `optimizer.step()` and `self._apg.form(h_np, q)`; callback calls
   `tracker.observe_after_step`. §7.5.
6. **GitHub branch/commit identity and 7-file scope.** Fetched
   `candidate/RGC-APG-version-bound` at `7ba9d087...`; implementation commit
   `2d73eb69...`; parent `3e2b5361`; branch diff = 7 files
   (`research/analysis/RGC_APG_IMPLEMENTATION_AUDIT.md`, `bicyc_apg.py`,
   `bicyc_lebt_apg.py`, `glia61/config.py`, `h6_rgc_apg.py`, `pgq_state.py`,
   `tests/test_h6_rgc_apg.py`). Ported source/test files onto worktree base
   `a0337b1e` (source-identical to `3e2b5361`; only `tools/` differs). No
   merge, no B0 change, no push. §7.6.
7. **Version binding enforced structurally; tracker version vs batch
   snapshot ID.** Implemented in `_route_gradient` (raises on version or
   tensor mismatch), `bind_parent` (new batch id, same version), and tests
   `test_production_route_fails_closed_on_version_mismatch`,
   `test_production_route_fails_closed_on_operator_mismatch`,
   `test_parent_is_rebound_per_batch_but_window_version_is_fixed`. §7.7.
8. **Modified file list from manual.** All five manual files are changed
   (`h6_rgc_apg.py`, `bicyc_lebt_apg.py`, `bicyc_apg.py`, `glia61/config.py`,
   `pgq_state.py`); plus `h6_invariant_ops.py` flag, H6-AR-only guard parity in
   `bicyc_lebt.py`/`lebt_controller.py`/`run_h6_reset.py`, and tests. §7.8.
9. **Telemetry events and counters.** `h6_rgc_window_install`,
   `h6_rgc_task_reset`, `h6_rgc_task_binding_summary`, `h6_rgc_window_rejected`,
   `h6_rgc_fail_closed`, per-batch `rgc_*` fields; `rgc_version_mismatches`
   expected 0 and `rgc_version_match` expected 1 on routed batches. §7.9.
10. **Tests authored but unexecuted on GitHub; CPU tests first; 10ep seed0
    P0/P3 only; no 30ep/200ep authorization.** CPU tests were executed in this
    round on the server (see §3 below); formal GPU 10ep remains Controller's
    job; no 30ep/200ep requested. §7.10.
11. **Candidate at engineering-validation stage.** Delivered as
    `IMPLEMENTATION_READY`; no GPU or gate claim. §7.11.

**Conflict noted and resolved.** The manual says intended launch
`GLIA_H6_VARIANT=RGC-APG`, while `stage_config.json` `candidate_variant` is
`H6-AR` and Controller passes `--h6-variant H6-AR`. The user's branch only
activated RGC when variant was exactly `RGC-APG` and added a separate config
entry; under the official H6-AR run the mechanism would have been inert. We
resolved this by enabling `use_rgc_apg_version_bound=True` on the `H6-AR`
entry and keeping `RGC-APG` as an identical alias (registered in
`pgq_state.VARIANT_TO_MODE` and `candidate_h6_config_ids`). The user's
branch-parent identity is preserved: base `a0337b1e` has identical
`src/approach` to `3e2b5361`.

---

## 2. Source facts and prior evidence used

- Parent C074 10ep (`3e2b5361`, verify `3e2b536147e6/result.json`):
  P0 deltas `+1.99/+0.767/+1.74`, coverage 8/10, terminal deltas
  `[4.2, 0.9, 3.4, 1.6, 3.7, -0.4, 6.5, 0.5, 1.2, -1.7]` (misses t5, t9);
  P3 deltas `+1.78/+0.924/+0.68`, coverage 16/20, terminal deltas
  `[1.0, 2.0, 1.0, 1.6, 5.2, 0.6, 7.2, 2.0, -0.8, 3.8, 1.0, 0.0, 8.6, -2.6,
  -1.0, 0.6, 3.2, 1.0, 4.2, -3.0]` (misses t8, t13, t14, t19; t11 tie).
- C087 10ep (`17520ad75308/result.json`): P0 `+1.790/+0.734/+1.650` cov 7/10
  (terminal t5 -0.8, t7 -0.1, t9 -1.8); P3 `+1.710/+0.949/+0.530` cov 13/20
  (terminal t5 -0.8, t8 -2.4, t10 -0.2, t11 -0.2, t13 -2.2, t14 -2.0, t19 -2.8).
  All six deltas positive; failure was coverage only.
- C088 sibling 10ep: P3 coverage 15/20, all six deltas positive; failure
  coverage only.
- Source lines (base `a0337b1e`): `bicyc_apg._route_features` 385-435;
  `train_backbone` `P_np` read 914, `optimizer.step()` 988, APG `form` 1029-1032;
  `bicyc_lebt_apg._current_operator` 603-630; `h6_invariant_ops` basis
  `whitened_centers_fisher` active path falls to class-centre scatter when
  `grad_z=None` (build_full_discriminative_basis 699-760, discriminative_old_basis
  1101-1110); `bicyc_lebt._h6_affine_support_teacher` 670-707 (H6-AR guard);
  `glia61/config.py` H6-AR entry 354-362.
- C076 200ep diagnostic (from C087/C088 archives): CE retention after APG
  84.8-85.1% vs KD 100%; CE/KD feature-gradient ratio after APG 1.507/1.463
  (T7-T10) -> 0.873/0.856 (T11-T20); operator trace ~59/64, min eig ~0.60.

---

## 3. Engineering verification (server CPU)

**Local static check.** AST parse of all changed/added files in variant A:
`src/approach/h6_rgc_apg.py`, `bicyc_apg.py`, `bicyc_lebt_apg.py`,
`h6_invariant_ops.py`, `glia61/config.py`, `pgq_state.py`, `bicyc_lebt.py`,
`lebt_controller.py`, `fsccl74/run_h6_reset.py`, `tests/test_h6_rgc_apg.py`
all passed. Local CPU unittest `test_h6_rgc_apg` 14/14 OK; key regression
modules locally 75/75 + 29/30 (1 pre-existing `test_h6_ar_foundation` failure:
H6-AR config `whitened_centers_fisher` vs QMC-GC-C003 `efm_grad`, same on
pristine base).

**Server CPU verification result (round r1, 2026-12-28).** Fresh remote
directory `/tmp/h6_c089_task_c089_r1` (exact-named for C089/round r1; base
`a0337b1e` from `git archive`, 15 payload files, per-file SHA256 mismatches
= 0, remote AST rc=0). New tests `tests/test_h6_rgc_apg.py`: 14/14 OK, rc=0
(algebra, cadence, task reset, live-parent rebind, exact autograd, production
override, version/operator fail-closed, H6-AR flag/alias/PGQ registration).
Related regression (15 modules: `test_h6_c015_support_pold_calibration`,
`test_h6_invariant_ops`, `test_r341_pgq`, `test_scope_inert`,
`test_h6_affine_support`, `test_h6_c009_separability_apg_exposure`,
`test_h6_c074_ttfc`, `test_r346_capsules`, `test_r342_1_readout_parity`,
`test_r352_readout_scope`, `test_official_metrics`, `test_apg_onset`,
`test_apg_refresh_cadence`, `test_r343_stage1_wiring`,
`test_h6_ar_foundation`): 108 tests, 107 pass, 1 failure
`test_h6_ar_foundation.test_variant_registered_and_equal_to_clean_foundation`
reproduces on the pristine base (H6-AR config `whitened_centers_fisher` vs
QMC-GC-C003 `efm_grad`; same pre-existing cause, not caused by C089). Remote
directory removed rc=0. Evidence record:
`_evidence_evolve_C089_01_14c29a5c/server_test_C089_r1.json` and
`server_C089_r1.log`. No GPU training was started by Worker.

---

## 4. Candidate card body / mechanism evidence

`<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "H6-AR's APG plastic-channel parent operator P_t is built from persistent old-class geometry and cannot separate reliable current-task discriminative directions from noisy or weakly supported ones; a split-half Fisher principal-angle reliability gate D with complementary within-class metric H on R=I-D, composed per batch as C_t=H^{1/2}P_tH^{1/2}, restores conditioned plastic updates on the residual while leaving the parent untouched on reliable directions.", "falsifier": "Inert if rgc_version=0 or rgc_bound_batches=0 on a cell; otherwise any of the six P0/P3 10ep seed0 signed deltas <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3), or any rgc_version_mismatches > 0 / routed tensor mismatch, or systematic thin-cell regression vs parent.", "activation_counts": ["apg"], "effect_counters": {"rgc_bound_batches": 1, "rgc_version": 1}} -->`

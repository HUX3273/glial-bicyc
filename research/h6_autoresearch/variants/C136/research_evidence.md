# C136 ARPR-A — evidence, source map and startup read manifest

## 1. Startup Read Manifest

| # | Path / ref | Version / blob role | Category | Read |
|---|---|---|---|---|
| 1 | claim JSON `_claim_C135.json` → `task` (postmortem, gates, output_schema, sibling_failure_summary, memory_freshness) | task `evolve_C135_01_aa946dc4`, gen 1, base `5bfe64f68421e8ba3c315359fc67912d7df783db` | constraint | full |
| 2 | `autoresearch-lifecycle/memory_snapshots/ms_efbb420db5095f5a/RESEARCH_CONSTITUTION.md` | snapshot | constraint | full |
| 3 | `.../ms_efbb420db5095f5a/H6_CURRENT_ARCHITECTURE.md` | snapshot | source map | full |
| 4 | `.../ms_efbb420db5095f5a/RESEARCH_KNOWLEDGE.md` (incl. `CURRENT_RESEARCH_FRONTIER`) | frontier sha `5350aaa2...` (`stale=false`) | historical hypothesis | full |
| 5 | `.../knowledge_archive/C134.md`-equivalent records via task `sibling_failure_summary` and `verify/43683b4154e3/prepromotion_guard.json` | C134 guard record | raw evidence | full |
| 6 | `.../knowledge_archive/C131.md` | C131 200ep postmortem (KD/CE force ratio, late-hop deficits) | historical evidence | full (structured sections) |
| 7 | `.../ms_cbf8e8423498c8af/directions/E_APG.md` | direction brief E (binding false) | historical clue | full |
| 8 | `autoresearch-lifecycle/verify/43683b4154e3/prepromotion_guard.json` | C134 10ep guard | raw evidence | full |
| 9 | evidence commit `b1aa526c15f9b4039bf73ee540ad5b88825590a1` (`.../C133/10ep/mechanism_diagnostics/diag_counts.json`) | C133 10ep counters (apg 377/757, lebt 10/20, pgq 19/39, avp_active 1) | raw evidence | full |
| 10 | `git show 43683b4154e3:src/approach/h6_c134_arpr.py` + `C134-impl.md` + integration diff (`bicyc_apg.py`, `bicyc_lebt_apg.py`) | C134 implementation | source | key sections |
| 11 | `git show ar/C122-10ep:src/approach/h6_c122_avp.py` + integration diff | C122 AVP development parent | source | module header/API + diff |
| 12 | worktree `src/approach/bicyc.py` (`train_loop`, `create_distributions`, `eval`) | base `5bfe64f68` | source | relevant sections |
| 13 | worktree `src/approach/bicyc_lebt.py` (`_adapt_routed`, `_adapt_unrouted_quadrature`, `create_distributions`), `bicyc_apg.py` (`train_backbone`, `_route_features`), `bicyc_lebt_apg.py` (`__init__`, `pre_train_process`, `_current_operator`, `post_train_process`) | base `5bfe64f68` | source | relevant sections |
| 14 | worktree `src/approach/lebt_controller.py` (`LEBTSpectralTransport`, `build` tail, `wrap`), `h6_invariant_ops.py` (`amap_apg_separability_gain`), `glia61/config.py` (`FROZEN_H6_EFF`, H6-AR entry) | base `5bfe64f68` | source | relevant sections |
| 15 | worktree `tools/autoresearch/h6_rules.py` (`evaluate_mechanism_evidence`), `remote_runner.py` (`diag_counts`) | base `5bfe64f68` | constraint (guard contract) | full functions |
| 16 | worktree `fsccl74/run_h6_reset.py` (argv: `--batch-size 256`, `--normalize`), `src/main_incremental.py`, `src/datasets/data_loader.py` (`get_loaders`) | base `5bfe64f68` | source | relevant sections |

Missing / not read: `mechanism_fingerprints.json` not loaded in bulk; recent
entries read via the frontier and the C131/C133/C134 archives. Snapshot fresh
(`stale=false`, pinned == live frontier sha). `task.manual_research = null`.

## 2. Failure evidence of the sibling candidate C134

* `verify/43683b4154e3/prepromotion_guard.json`: `gate_verdict =
  GUARD_FAILED`; failing check `mechanism_evidence`, detail `P0 s0 effect
  counter arpr_r_ema_delta=0.977 < 1 (mechanism is an empty op)`; available
  counters `arpr_active, arpr_batches_delta, arpr_gate_g_delta,
  arpr_mastery_epochs_delta, arpr_proj_trace_delta_mean_delta,
  arpr_r_ema_delta, arpr_r_n_delta, arpr_release_frac_delta,
  arpr_s_last_delta, arpr_s_mean_delta, arpr_s_min_delta`.
* Meaning: the release never fired (dead zone `D <= 10`), so
  `arpr_s_mean_delta == 1.0`, `arpr_release_frac_delta == 0.0`,
  `arpr_proj_trace_delta_mean_delta == 0.0`; the declared threshold
  `arpr_r_ema_delta >= 1.0` was itself mis-calibrated because the measured
  10ep force ratio is ~0.98. The candidate's metrics are the C122 AVP parent's.
* Sibling/reference C133 (`verify/b9e037fc78bf`, `postmortem.stage_summary`):
  `GUARD_FAILED`, `mechanism_evidence`, `lct` activation counter 0 and
  `lct_boundaries_delta = 0` — the same dead-zone root cause on the state side.

## 3. Source facts used by the hypothesis

* `src/approach/bicyc_lebt_apg.py::_current_operator` (base lines 603-630):
  `P = super()._current_operator()` (APG blend `P = (1-blend) I + blend P_APG`
  with `blend = apg_blend * apg_frac_gain`), then, when `apg_old_proj > 0`
  and `_apg_old_q` exists:
  `_proj = apg_old_proj * exposure_gain` (when `use_amap_separability_apg`),
  `P_old = I - _proj * q_eff q_eff^T` (with the C015 relative-confidence
  weights `_h6_apg_pold_weights`), `P = (1 - apg_old_mix) P + apg_old_mix
  P_old`. With FROZEN_H6_EFF (`GLIA_APG_BLEND=0.10`, `GLIA_APG_OLD_PROJ=0.5`,
  `GLIA_APG_OLD_MIX=0.75`) and `exposure_gain = 1`:
  `P_eff = 0.975 I + 0.025 P_APG - 0.375 Q_eff Q_eff^T`.
* `src/approach/bicyc_apg.py::_route_features`: in `plastic` mode
  `features_cls = route_gradient(features, P, probe_cls)` and
  `features_kd = features.view_as(features)` with a hook recording
  `probe_kd["before"] = probe_kd["after"] = ||grad||`; `probe_cls["before"]`
  is the pre-routing CE+AC feature-gradient norm. Only the CE + `loss_ac`
  path is routed; the only backbone-reaching KD term `L_new2old` is unrouted.
* `src/approach/bicyc_apg.py::train_backbone`: `P_np = self._current_operator()`
  every batch before the forward; `gate = _apg_gate_open(t)` (`t >= 6` for
  fixed onset), so the release only affects gradients from the APG onset on.
* `src/approach/glia61/config.py::FROZEN_H6_EFF`: `GLIA_LEBT_START_TASK=5`,
  `GLIA_APG_START_TASK=6`, `GLIA_LAMBDA_BI=2.95`.
* `tools/autoresearch/remote_runner.py::diag_counts`: numeric fields of `h6_*`
  records are max-aggregated per cell; `evaluate_mechanism_evidence` requires
  every activation counter > 0 and every effect counter >= its threshold.

## 4. Historical evidence (cited)

* C074 200ep P3 seed0 (`autoresearch-evidence 5ad619ecc`, via C131/C133
  archives): KD/CE feature-gradient ratio 0.38 (t6) -> 1.14 (t19);
  `grad_cls_after/before` 0.81-0.89 (mean 0.84); backbone preclip grad
  1.95 -> 8.67; distiller 1.15 -> 3.93; adapter 1.18 -> 6.12; clip_scale
  0.524 -> 0.090.
* C131 200ep (MGO opened P_D, active 91% of batches) still failed coverage:
  P0 [8,7]/10, P3 [13,11]/20, late-hop newborn diagonal P3 s0 t14..t19 =
  -16.2/-16.0/-12.6/-22.0/-23.2/-20.6 pp.
* C122 AVP 10ep (through C133's measured cells, LCT inactive): P0
  +0.887/+2.640/+1.470 cov 10/10; P3 +1.364/+2.470/+0.690 cov 16/20.
* C134 measured `arpr_r_ema_delta = 0.977` at 10ep P0 (from its guard record):
  the anchor already dominates the acquisition gradient at the 10ep screen.

## 5. Evidence produced by this round

* Server CPU tests (`_evidence_evolve_C135_01_aa946dc4/server_test_C136_r1.json`):
  remote dir `/tmp/h6_c135task_c136_r1`, base `git archive 5bfe64f6` + 9
  payload files (SHA256 0 mismatches), remote AST rc = 0, new tests 9/9 OK,
  18-module regression 126/126 OK, remote dir removed (rc 0).
* Known limitation (honest statement): whether the release restores the
  late-hop newborn diagonal at 200ep is untested (C134 never fired); C136
  measures it through `arpr_s_mean_delta`, `arpr_release_frac_delta`,
  `arpr_proj_trace_delta_mean_delta` and the per-task diagonal profile.

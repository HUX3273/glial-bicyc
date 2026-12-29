# C119 RHA — research evidence

## 1. Startup Read Manifest (this round, worktree A)

| # | Path / ref | Version / hash | Category | Read |
|---|---|---|---|---|
| 1 | `autoresearch-lifecycle/tasks/evolve_C119_01_8448970e.json` (via `session_agent list`/`claim`) | task created 2026-12-29T16:18:39Z | constraint | full |
| 2 | `memory_snapshots/ms_8d6f108f5efe74d2/RESEARCH_CONSTITUTION.md` | sha256 `715c7a9b…` | constraint | full |
| 3 | `memory_snapshots/ms_8d6f108f5efe74d2/H6_CURRENT_ARCHITECTURE.md` | sha256 `297c93af…` | constraint/source nav | full |
| 4 | `memory_snapshots/ms_8d6f108f5efe74d2/RESEARCH_KNOWLEDGE.md` | sha256 `0fa8e821…` | historical hypothesis | full |
| 5 | `memory_snapshots/ms_8d6f108f5efe74d2/candidate_history.json` | last 10 entries (C111-C120) | historical evidence | partial (C111-C120) |
| 6 | `memory_snapshots/ms_8d6f108f5efe74d2/mechanism_fingerprints.json` | 120 entries; keyword + C060-C118 one-line scan, selected fields | historical hypothesis | partial |
| 7 | `memory_snapshots/ms_8d6f108f5efe74d2/knowledge_archive/C117.md`, `C118.md` | design records | historical hypothesis | full |
| 8 | `memory_snapshots/ms_8d6f108f5efe74d2/directions/INDEX.md`, `C_TRANSPORT.md` | direction briefs (binding: false) | historical hint | full |
| 9 | `memory_snapshots/ms_8d6f108f5efe74d2/manifest.json` | snapshot ms_8d6f108f5efe74d2 | metadata | full |
| 10 | `autoresearch-lifecycle/state.json` (read-only) | candidate status table | raw evidence | statuses C001-C120 |
| 11 | `autoresearch-lifecycle/verify/3e2b536147e6/result.json` | C074 10ep canonical artifact | raw evidence | full |
| 12 | `autoresearch-lifecycle/verify/ce8380ebdec8/result.json` | C113 10ep canonical artifact | raw evidence | full |
| 13 | `autoresearch-lifecycle/verify/a2bf6297db95/result.json` | C116 10ep canonical artifact | raw evidence | full |
| 14 | `autoresearch-lifecycle/reports/verify_10ep_C117.log`, `verify_10ep_C118.log` | 2026-12-29 | raw evidence | full |
| 15 | `autoresearch-lifecycle/experiments/EXP-C117-10ep-17-*.handle.json`, `EXP-C118-10ep-12-*.handle.json` | attempt 17 / 12 | raw evidence | full |
| 16 | `research/h6_autoresearch/variants/C074/research_spec.md` (base worktree) | C074 | historical design | full |
| 17 | `src/approach/bicyc_lebt.py` | base `419a499d` | source | relevant sections: `_distill_routed` 1024-1224, `_adapt_routed` 1226-1630, `adapt_distributions` 639-668, `create_distributions` 890-1024 |
| 18 | `src/approach/bicyc_apg.py` | base `419a499d` | source | init 93-240, `_route_features` 385-436, `train_backbone` 815-1102 |
| 19 | `src/approach/bicyc_lebt_apg.py` | base `419a499d` | source | full |
| 20 | `src/approach/bicyc.py` | base `419a499d` | source | `__init__` 75-255, `_build_mlp`, `distill_bidirectional`, `create_distributions`, `eval`, `shrink_cov` |
| 21 | `src/approach/lebt_controller.py` | base `419a499d` | source | `build` 779-1100, `wrap` 2506-2520, `_consolidation`, `_overlap`, `LEBTSpectralTransport` |
| 22 | `src/approach/h6_invariant_ops.py` | base `419a499d` | source | `H6InvariantConfig`, `apg_support_confidence`, `amap_separability_loss`, `build_full_discriminative_basis`, `whitened_centers_fisher_basis` |
| 23 | `src/approach/glia61/config.py` | base `419a499d` | source | full |
| 24 | `src/approach/apg_geometry.py` | base `419a499d` | source | `EventCapture`, `APG`, `route_gradient` |
| 25 | `src/approach/pgq_state.py` | base `419a499d` | source | full |
| 26 | `src/approach/h6_c074_ttfc.py` | base `419a499d` | source | full |
| 27 | `src/approach/criterions/ce.py`, `src/official_metrics.py` | base `419a499d` | source | full |
| 28 | `tools/autoresearch/{h6_rules.py,stage_validate.py,remote_runner.py}` | base `419a499d` | harness contract | `evaluate_mechanism_evidence`, coverage, `diag_counts` |
| 29 | `tools/autoresearch/reference/b0_10ep.json` | frozen B0 | raw evidence | matrices used for per-task decomposition |
| 30 | `research/ITERATION_LOG.md` on `executor/h6-autoresearch` | read-only `git show` | historical evidence | selected rounds C039-C116 |

Not read this round: `CANDIDATE_HISTORY.md` full text, `directions/A_A_MAP.md`,
`B_ANCHOR.md`, `D_LEBT.md`, `E_APG.md`, `F_OPEN_DIRECTION.md`,
`LONG_HORIZON_BRIEF.md`, `knowledge_archive/*` other than C117/C118, raw
`autoresearch-evidence` branches.  Memory freshness: task
`memory_freshness.stale=false`, `frontier_sha256=57f514ce…`, snapshot
`ms_8d6f108f5efe74d2`; live memory `RESEARCH_KNOWLEDGE.md` has the same size
(15264 B) as the snapshot, so the snapshot is treated as current.

## 2. Source facts (base `419a499d`)

- `bicyc_lebt._distill_routed` lines 1024-1224: default anchor branch line
  1139 `L_new2old = F.mse_loss(z_old_hat, z_old)`; `z_old_hat = D_g(z_new)`
  with `D_g = ctl.wrap(distiller, "D")`; `L_old2new = F.mse_loss(z_new_hat,
  z_new.detach())`; `r_new = A_g(z_old_hat.detach()) - z_new.detach()`;
  `r_old = D_g(z_new_hat.detach()) - z_old.detach()`; `L_pair` uses detached
  views; hence only `L_new2old` sends gradient into `z_new`.
- `bicyc_apg._route_features` lines 385-436: `features_cls =
  route_gradient(features, P)` (GradientPrecondition: identity forward,
  `grad_output @ P.T` backward), `features_kd = features.view_as(features)`
  (identity backward) -> the KD anchor gradient is unattenuated by APG.
- `bicyc_lebt_apg._current_operator` lines 603-630: `P = (1-b) I + b P_APG`,
  then `P = (1-mix) P + mix P_old` with `mix = apg_old_mix = 0.75`, `P_old =
  I - proj * Q_eff Q_eff^T`, `proj = apg_old_proj * exposure_gain = 0.5 *
  g` -> up to ~37.5% attenuation of the CE feature gradient on the top-16
  old-class between-class directions.
- `bicyc_lebt_apg._install_apg_support_prior` + `glia61/config.py` H6-AR
  flags: `use_amap_separability_apg=True`, `use_apg_support_refresh=True`,
  `use_two_view_flip_consistent_readout=True`; `GLIA_LAMBDA_BI=2.95`,
  `GLIA_LEBT_START_TASK=5`, `GLIA_APG_START_TASK=6`, `GLIA_APG_OLD_PROJ=0.5`,
  `GLIA_APG_OLD_MIX=0.75`.
- `bicyc_lebt._adapt_routed` lines 1226-1630: boundary refit warm-starts the
  adapter from `adapter_module`, runs `nepochs // 2` epochs of SGD
  (`get_adapter_optimizer`: lr 0.01, wd 5e-4, momentum 0.9), loss = pair MSE
  + affine support anchor + `alpha * loss_ac`, then transports every stored
  Gaussian by QMC-GC (`_pgq.map_class`) and writes `means`, `covs`,
  `covs_raw`.

## 3. Historical evidence used

- C074 10ep canonical (verify/3e2b536147e6): P0 8/10 `+0.7666/+1.9900/+1.7400`;
  P3 16/20 `+0.9240/+1.7800/+0.6800`; per-task terminal deltas P0
  `[4.2,0.9,3.4,1.6,3.7,-0.4,6.5,0.5,1.2,-1.7]`, P3
  `[1.0,2.0,1.0,1.6,5.2,0.6,7.2,2.0,-0.8,3.8,1.0,0.0,8.6,-2.6,-1.0,0.6,3.2,1.0,4.2,-3.0]`;
  diagonal decomposition (computed from the artifact matrix and
  `tools/autoresearch/reference/b0_10ep.json`): P0 diag deltas
  `[-0.1,+1.0,-1.2,0.0,-0.1,-0.7,+2.1,+0.7,-2.8,-1.7]`; P3
  `[-1.2,-1.2,+1.2,+2.0,0.0,+0.6,+2.0,+1.0,+2.6,+2.4,-2.0,+3.2,+6.0,+2.8,-3.8,+2.0,+7.4,+1.8,-0.8,-3.0]`.
- C074 30ep: P0 `+1.198/+1.360/-0.230` cov 7/10; P3 `+1.192/+2.410/+0.520` cov
  14/20; 200ep P0 cov 6/10, P3 9-10/20 (knowledge snapshot / C115 archive).
- C076 200ep diagnostic rerun (`aea505e8`, ITERATION_LOG 2026-12-28 07:20):
  immediate (diagonal) accuracy collapse on LEBT-active tasks deepening with t
  and budget (P3 s0 t5 -3.2 -> t11 -15.2 -> t18 -22.4; P0 s0 t5 -1.2 -> t7
  -5.7), B0 flat.
- C116 raw 10ep STAGE_PASSED (verify/a2bf6297db95): P0
  `+0.9995/+2.0400/+1.8600` cov 8/10; P3 `+1.0157/+1.8700/+0.7700` cov 16/20;
  `c116_refit_epochs_run=6`, `c116_refit_stopped_early=0` -> optimization dose
  helps all six deltas.
- C117 (de910c712611): 17 attempts, log shows only attempts 1 and 17, both
  `[h6_verify] ERROR: working tree is not clean; refusing to measure
  uncommitted source`; no verify artifact -> infrastructure identity fault;
  AMOC untested.
- C118 (1ce95caf2ad8): attempts 4-5 ran on head `6d4909b98b80` (C118 code +
  harness sync, empty algorithm diff to `1ce95caf`): P0 `+0.4544/+1.290/+1.490`
  cov 7/10; P3 `+0.0364/+0.280/-2.870` cov 12/20, `gate_verdict
  ALGORITHM_GATE_FAILED`; Controller record `EXPERIMENT_INCOMPLETE` due to
  identity hash mismatch -> raw artifact indicates CSWR damaged P3 retention.
- Related failures (state.json): C081 SPMA 10ep 6/10, 14/20; C082/C085 GBLS
  10ep STAGE_PASSED 8/10, 16/20, 30ep failed P0 d_F_last -0.33; C051 10ep
  passed, 30ep P0 LEBT-period diag negative; C064 KDR 6/10, 15/20; C065 FGC
  6/10, 13/20; C109 SCC 8/10, 14/20; C111/C113 FNIR 8/10, 15/20; C112 TLGC
  7/10, 13/20; C114 PVT 8/10, 12/20.

## 4. Verification evidence (this round)

- Local: AST parse of all changed Python files rc=0; `tests/test_h6_c119_rha.py`
  10/10 OK; 16-module related regression 112/112 OK (CUDA_VISIBLE_DEVICES="").
- Server CPU (fresh exact-named dirs, base `419a499d` git archive + payload
  overlay, per-file SHA256 verified, remote AST, new tests, 16-module
  regression, remote dir removed): see
  `_evidence_C119/server_test_C119_r*.json` (workspace root).

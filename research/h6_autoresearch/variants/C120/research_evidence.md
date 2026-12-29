# C120 VPL — research evidence

## 1. Startup Read Manifest (this round, worktree B)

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
| 17 | `src/approach/bicyc_lebt.py` | base `419a499d` | source | `_distill_routed` 1024-1224, `_adapt_unrouted_quadrature` 712-856, `_adapt_routed` 1226-1630, `adapt_distributions` 639-668 |
| 18 | `src/approach/bicyc.py` | base `419a499d` | source | `__init__` 75-255, `_build_mlp`, `get_optimizer`/`get_adapter_optimizer`, `distill_bidirectional`, `create_distributions`, `eval`, `shrink_cov` |
| 19 | `src/approach/bicyc_apg.py` | base `419a499d` | source | init, `_route_features`, `train_backbone` 815-1102 |
| 20 | `src/approach/bicyc_lebt_apg.py` | base `419a499d` | source | full |
| 21 | `src/approach/lebt_controller.py` | base `419a499d` | source | `build`, `wrap`, `_consolidation`, `_overlap`, `LEBTSpectralTransport` |
| 22 | `src/approach/h6_invariant_ops.py` | base `419a499d` | source | `H6InvariantConfig`, `apg_support_confidence`, `amap_separability_loss`, basis builders |
| 23 | `src/approach/glia61/config.py` | base `419a499d` | source | full |
| 24 | `src/approach/pgq_state.py` | base `419a499d` | source | full |
| 25 | `src/approach/h6_c074_ttfc.py`, `src/approach/criterions/ce.py`, `src/official_metrics.py` | base `419a499d` | source | full |
| 26 | `tools/autoresearch/{h6_rules.py,stage_validate.py,remote_runner.py}` | base `419a499d` | harness contract | `evaluate_mechanism_evidence`, coverage, `diag_counts` |
| 27 | `tools/autoresearch/reference/b0_10ep.json` | frozen B0 | raw evidence | matrices for per-task decomposition |
| 28 | `research/ITERATION_LOG.md` on `executor/h6-autoresearch` | read-only `git show` | historical evidence | selected rounds C039-C116 |

Not read this round: `CANDIDATE_HISTORY.md` full text, the other direction
briefs (`A_A_MAP.md`, `B_ANCHOR.md`, `D_LEBT.md`, `E_APG.md`,
`F_OPEN_DIRECTION.md`, `LONG_HORIZON_BRIEF.md`), other `knowledge_archive/*`
entries, raw `autoresearch-evidence` branches.  Memory freshness: task
`memory_freshness.stale=false`, `frontier_sha256=57f514ce…`, snapshot
`ms_8d6f108f5efe74d2`; live memory `RESEARCH_KNOWLEDGE.md` has the same size
(15264 B) as the snapshot, so the snapshot is treated as current.

## 2. Source facts (base `419a499d`)

- `bicyc.py:_build_mlp` lines 262-267:
  `nn.Sequential(nn.Linear(S, multiplier*S), nn.GELU(), nn.Linear(multiplier*S, S))`
  with `multiplier = 32`, `S = 64` -> hidden width 2048; the last layer is a
  `nn.Linear(2048, 64)`.
- `bicyc_lebt._adapt_unrouted_quadrature` lines 712-856 (used for t < 5 with
  QMC-GC) and `_adapt_routed` lines 1226-1630 (t >= 5): both warm-start
  `adapter` from `adapter_module`, build
  `optimizer, lr_scheduler = self.get_adapter_optimizer(adapter.parameters())`
  (SGD lr 0.01, momentum 0.9, wd 5e-4, MultiStepLR milestones (30,60,90)),
  loop `for epoch in range(self.nepochs // 2)` with batch 256, shuffle=True,
  drop_last=True, `loss = F.mse_loss(A_g(z_old), z_new)` (+ affine support
  anchor in H6-AR, + `alpha * loss_ac`), clip grad norm 1.0, then
  `adapter.eval()` and the QMC state write.
- At 10ep: `nepochs // 2 = 5`; batches per epoch 19 (P0, 5000 images) / 9
  (P3, 2500 images) -> 95 / 45 refit steps per boundary; 9 / 19 boundaries.
  LR milestones (30,60,90) never fire at 10/30ep.
- `bicyc_apg._route_features` / `bicyc_lebt_apg._current_operator`: APG
  operator `P = 0.25 P_eff + 0.75 (I - 0.5 g_eff Q_eff Q_eff^T)` attenuates
  the CE feature gradient on the top-16 old-class directions by up to ~37.5%.
- C116 raw 10ep STAGE_PASSED (`verify/a2bf6297db95`): `c116_refit_epochs_run=6`,
  `c116_refit_epochs_cap=6`, `c116_refit_stopped_early=0` on both protocols;
  +1 refit epoch lifted all six deltas.

## 3. Historical evidence used

- C074 10ep canonical (verify/3e2b536147e6): P0 8/10 `+0.7666/+1.9900/+1.7400`;
  P3 16/20 `+0.9240/+1.7800/+0.6800`; 30ep P0 `+1.198/+1.360/-0.230` cov 7/10,
  P3 `+1.192/+2.410/+0.520` cov 14/20; 200ep P0 cov 6/10, P3 9-10/20.
- C116 10ep: P0 `+0.9995/+2.0400/+1.8600` cov 8/10; P3
  `+1.0157/+1.8700/+0.7700` cov 16/20.
- C117 (de910c712611): 17 attempts, only attempts 1 and 17 logged, both
  `[h6_verify] ERROR: working tree is not clean; refusing to measure
  uncommitted source`; no verify artifact -> infrastructure identity fault;
  AMOC untested.
- C118 (1ce95caf2ad8): attempts 4-5 ran on head `6d4909b98b80` (C118 code +
  harness sync, empty algorithm diff to `1ce95caf`): P0 `+0.4544/+1.290/+1.490`
  cov 7/10; P3 `+0.0364/+0.280/-2.870` cov 12/20; Controller record
  `EXPERIMENT_INCOMPLETE` due to identity hash mismatch -> raw artifact
  indicates CSWR damaged P3 retention.
- Refit-side candidates (state.json): C116 passed 10ep; C057 catastrophic
  (fractional refit LR milestones); C044 failed (P3 d_F_last -2.92); C042
  7/10, 15/20; C090 14/20; C118 raw P3 F_last -2.87.
- C082/C085 GBLS passed 10ep (8/10, 16/20) and failed 30ep P0 d_F_last -0.33;
  C081 SPMA 6/10, 14/20.

## 4. Verification evidence (this round)

- Local: AST parse of all changed Python files rc=0; `tests/test_h6_c120_vpl.py`
  7/7 OK; 16-module related regression 112/112 OK (CUDA_VISIBLE_DEVICES="").
- Server CPU (fresh exact-named dirs, base `419a499d` git archive + payload
  overlay, per-file SHA256 verified, remote AST, new tests, 16-module
  regression, remote dir removed): see
  `_evidence_C120/server_test_C120_r*.json` (workspace root).

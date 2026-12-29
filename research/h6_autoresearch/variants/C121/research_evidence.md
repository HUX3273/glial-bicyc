# C121 STVP — research evidence

## 1. Startup Read Manifest (this round, worktree A)

| # | Path / ref | Version / hash | Category | Read |
|---|---|---|---|---|
| 1 | task `evolve_C121_01_778e68a8` (via `session_agent list`/`claim`) | created 2026-12-29T18:40:45Z | constraint | full |
| 2 | `memory_snapshots/ms_18ade59e47679728/RESEARCH_CONSTITUTION.md` | sha256 `715c7a9b…` | constraint | full |
| 3 | `memory_snapshots/ms_18ade59e47679728/H6_CURRENT_ARCHITECTURE.md` | sha256 `297c93af…` | constraint / source nav | full |
| 4 | `memory_snapshots/ms_18ade59e47679728/RESEARCH_KNOWLEDGE.md` | sha256 `30a67f96…` | historical hypothesis | full |
| 5 | `memory_snapshots/ms_18ade59e47679728/CANDIDATE_HISTORY.md` | C001-C122 index | historical index | full |
| 6 | `memory_snapshots/ms_18ade59e47679728/directions/D_LEBT.md` | direction brief (binding: false) | historical hint | full |
| 7 | `memory_snapshots/ms_18ade59e47679728/knowledge_archive/C120.md`, `C119.md`, `C118.md` | design records | historical hypothesis | full |
| 8 | `memory_snapshots/ms_18ade59e47679728/knowledge_archive/C117.md` | 10ep postmortem + design | historical evidence | partial (postmortem + design) |
| 9 | `memory_snapshots/ms_18ade59e47679728/knowledge_archive/C113.md`, `C114.md` | 10ep postmortem | historical evidence | partial |
| 10 | `memory_snapshots/ms_18ade59e47679728/mechanism_fingerprints.json` | 122 entries | historical hypothesis | partial (keyword scan: basis/rank/rotat/fisher/whiten/subspace/eigen/scale/lossnorm) |
| 11 | `autoresearch-lifecycle/evidence/C120/10ep/result.json` | C120 10ep canonical | raw evidence | full (vector, coverage, VPL telemetry) |
| 12 | `autoresearch-lifecycle/evidence/C120/30ep/result.json` | C120 30ep canonical | raw evidence | full (vector, per-task deltas, VPL telemetry) |
| 13 | `autoresearch-lifecycle/evidence/C119/10ep/result.json` | C119 10ep canonical | raw evidence | full (vector, coverage, RHA telemetry) |
| 14 | `autoresearch-lifecycle/evidence/C074/{10ep,30ep,200ep}/result.json` + `per_seed/{P0,P3}/seed0/acc_tag_matrix.json` + `b0_acc_tag_matrix.json` | C074 canonical | raw evidence | full (vectors, coverage, diagonals, terminal deltas) |
| 15 | `research/h6_autoresearch/variants/C120/*` + `candidate_cards/C120-impl.md` + `tests/test_h6_c120_vpl.py` | base `98630fa4` | historical design / source | full |
| 16 | `src/approach/bicyc_lebt.py` | base `98630fa4` | source | full |
| 17 | `src/approach/lebt_controller.py` | base `98630fa4` | source | `build()` 779-1184, basis/consolidation/overlap helpers 51-203 |
| 18 | `src/approach/bicyc.py` | base `98630fa4` | source | `loss_ac`, `_build_mlp`, `distill_bidirectional`, `train_backbone`, `create_distributions`, `adapt_distributions`, `get_adapter_optimizer`, `eval`, `shrink_cov` |
| 19 | `src/approach/bicyc_lebt_apg.py` | base `98630fa4` | source | full |
| 20 | `src/approach/bicyc_apg.py` | base `98630fa4` | source | init, `_current_operator`, `_route_features` |
| 21 | `src/approach/h6_invariant_ops.py` | base `98630fa4` | source | `H6InvariantConfig`, basis builders 560-785 |
| 22 | `src/approach/glia61/config.py` | base `98630fa4` | source | `FROZEN_H6_EFF`, `H6-AR` entry, candidate table |
| 23 | `src/approach/h6_c120_vpl.py`, `h6_c074_ttfc.py`, `h6_affine_support.py` | base `98630fa4` | source | full |
| 24 | `src/approach/pgq_state.py`, `criterions/ce.py`, `src/official_metrics.py` | base `98630fa4` | source | partial (QMC design/map_class) / full |
| 25 | `fsccl74/run_h6_reset.py` | base `98630fa4` | source | args + command construction 100-450 |
| 26 | `tools/autoresearch/{session_agent.py, h6_rules.py, remote_runner.py, native_agent.py}` | base `98630fa4` | harness contract | preflight/validation, `evaluate_mechanism_evidence`, `diag_counts`, `validate_candidate_output` |

Not read this round: other direction briefs (`A_A_MAP.md`, `B_ANCHOR.md`,
`C_TRANSPORT.md`, `E_APG.md`, `F_OPEN_DIRECTION.md`, `LONG_HORIZON_BRIEF.md`),
most `knowledge_archive/*` entries, raw `autoresearch-evidence` branches,
`tools/autoresearch/stage_config.json` (live gates read from `task.gates`).
Memory freshness: `task.memory_freshness.stale=false`,
`frontier_sha256=b3453878…`, snapshot `ms_18ade59e47679728`; the live
`RESEARCH_KNOWLEDGE.md` hash matches the snapshot hash, so the snapshot is
current.  `CURRENT_RESEARCH_FRONTIER` is compacted; the latest completed
results visible are C119/C120 (C121/C122 were `agent_waiting`).

## 2. Failure forensics of this round's references (raw evidence)

- **C120 (VPL, sha `98630fa4`, parent C074 `3e2b5361`)**: 10ep seed0
  `STAGE_PASSED` only through Channel B (P0 9/10 `+0.607/+2.260/+1.880`;
  P3 13/20 `+1.822/+2.420/-0.120`; formal reasons P3 `d_F_last -0.12`,
  P3 coverage 13/20).  30ep seed0 `ALGORITHM_GATE_FAILED`: P0 3/10
  `+0.339/-0.820/-4.390`, P3 15/20 `+0.883/+1.960/-1.680`.
  Per-task terminal deltas 30ep: P0
  `[-0.8,-6.3,-2.0,-7.4,-0.9,-2.4,-1.1,+4.9,+4.9,+2.9]`, P3
  `[+0.4,-4.4,-3.0,+0.8,-2.6,-2.8,+2.4,-1.6,+1.8,+1.6,+1.0,+0.2,+1.0,+7.4,+8.4,+1.6,+8.8,+3.8,+10.6,+3.8]`
  — early/mid tasks (old-class retention) collapse, late tasks gain.
  Telemetry 30ep: `vpl_active=1, vpl_applied=1, vpl_fallback=0` on both
  protocols; P0 `vpl_pair` MSE 0.658 -> 0.034 (`vpl_rel_improve 0.963`),
  `vpl_w_norm` 6.52 -> 19.52; P3 MSE 1.482 -> 0.033 (`0.986`),
  `vpl_w_norm` 6.55 -> 27.92.  10ep telemetry: P0 0.732 -> 0.048,
  w_norm 6.11 -> 18.63; P3 3.481 -> 0.127, w_norm 5.35 -> 29.78.
- **C119 (RHA, sibling)**: 10ep seed0 `ALGORITHM_GATE_FAILED` only on
  coverage (P0 7/10, P3 15/20); six signed deltas all positive
  (`+0.716/+1.710/+1.600`, `+0.943/+1.660/+0.550`).  RHA active
  (`rha_tail_frac_mean` 0.006 P0 / 0.120 P3, `rha_weight_mean` 0.90);
  slightly below C074 on both coverage cells, so capping the anchor tail did
  not move the bottleneck.
- **C074 (parent of C120)**: 10ep formal pass (P0 8/10 `+0.767/+1.990/+1.740`;
  P3 16/20 `+0.924/+1.780/+0.680`); 30ep fail (P0 7/10 `+1.198/+1.360/-0.230`;
  P3 14/20 `+1.192/+2.410/+0.520`); 200ep fail (P0 5/10 `+0.897/-0.160/+0.825`;
  P3 10/20 `+0.277/+0.200/+5.190`).  At 200ep P3 seed0 the diagonal deltas are
  positive for t0-t4 and strongly negative for LEBT-active t>=5
  (t11 -15.2, t18 -22.4), i.e. the long-horizon failure is an acquisition
  collapse on LEBT-active tasks, while terminal deltas on early tasks are
  strongly positive (t0 +19.0, t3 +13.4).
- **C116 (HIBR, raw 10ep `a2bf6297db95`)**: +1 refit epoch lifted all six
  deltas (P0 `+1.000/+2.040/+1.860` cov 8/10; P3 `+1.016/+1.870/+0.770`
  cov 16/20), `c116_refit_stopped_early=0`; refit is optimization-limited.

## 3. Source facts (base `98630fa4`)

- `bicyc_lebt._adapt_unrouted_quadrature` (pre-onset) and `_adapt_routed`
  (LEBT-active) both build `adapter = self._build_mlp()`
  (`Sequential(Linear(64, 2048), GELU, Linear(2048, 64))`), warm-start from
  `adapter_module`, run `for epoch in range(self.nepochs // 2)` of SGD
  (lr 0.01, momentum 0.9, wd 5e-4, clip 1.0, milestones (30,60,90)),
  `loss = F.mse_loss(A_g(z_old), z_new)` + `_support_weight *
  support_anchor_loss(A_g, old_means, w_aff, b_aff)` + `alpha * loss_ac(...)`.
  At 10/30/200ep: 5/15/100 refit epochs; P0 19 batches/epoch, P3 9.
- `_adapt_routed` wraps the adapter: `A_g = ctl.wrap(adapter, "A")`,
  `A_g(x) = x + (adapter(x) - x) @ ctl.P_A` (`LEBTSpectralTransport.forward`,
  `lebt_controller.py:433-446`).  `P_A = U_new diag(M_A) U_new^T` with
  `M_A = floor_A + (1 - floor_A) ca_new`, `floor_A = 0.15`, `ca_new in [0,1]`
  (`lebt_controller.build` 1007, 1030) -> `P_A` symmetric PD with eigenvalues
  in `[0.15, 1]`.
- `_adapt_unrouted_quadrature` uses the unwrapped adapter (`P = I`).
- `h6_affine_support.support_observation_weight(C, N) = C/N`
  (`h6_affine_support.py:75-83`); the teacher is a ridge-affine map fit on the
  current-task pairs; `support_anchor_loss(A_g, old_means, w, b)` is an MSE
  over the `C` stored class centres (`h6_affine_support.py:59-70`).
- C120's closure (`h6_c120_vpl.varpro_close_last_layer`) solves
  `(HH + lam I) W = HY` with `HY = sum_i ha_i y_i^T` (un-routed target `y`),
  `lam = 1e-3 tr(HH)/d`, and guards the un-routed pair MSE; it ignores `P_A`
  and the support-anchor term of the refit objective.
- The stored old-class support used by the state write is `old_means,
  old_covs` (clones taken before the refit, `bicyc_lebt.py` 1258-1261); the
  QMC state write maps each class Gaussian through `A_g`
  (`_pgq.map_class(c, old_means[c], old_covs[c], A_g, device)`).

## 4. Novelty check (7-field mechanism fingerprint)

- C120 (VPL): un-routed exact ridge LS on the pair term, unconstrained.
  C121 differs in *objective* (routed target `U* = x + (y-x)P^{-1}` plus the
  quadratic routed support-anchor term) and in *constraint* (deployment-support
  function-space trust region with proximal spectral filter).  Its falsifier
  is distinct: `stvp_nu == 0` everywhere (constraint never binds) with no
  metric change; or bounded support displacement but retention still below
  C074.
- C116/C057/C117/C044: SGD step budget / schedule / momentum state / iterate
  averaging of the same refit loop — no closure, no support measurement.
- C058/C070/C090/C059/C118/C042: refit loss terms (cycle closure, SNR penalty,
  Gram shape, density-ratio weights, loss_ac) — no linear-block solve, no
  trust region.
- C069/C084/C038/C028/C031/C032/C033/C039/C112: state write / transport
  estimator changes — different path (post-refit state write vs the refit map
  itself).
- No fingerprint entry combines a variable-projection linear closure with a
  function-space trust region measured on the stored old-class support.

## 5. Verification evidence (this round)

- Local (worktree A, CPU): AST parse rc=0; `tests/test_h6_c121_stvp.py` 8/8
  OK; `tests/test_h6_c120_vpl.py` + `tests/test_h6_c074_ttfc.py` 17/17 OK;
  forbidden-pattern scan of added diff lines: 0 hits.
- Server CPU round r1 (fresh `/tmp/h6_c121task_c121_r1`, base `98630fa4`
  git archive + 10-file payload overlay, per-file SHA256: 0 mismatches,
  remote AST rc=0): `tests/test_h6_c121_stvp.py` 8/8 OK (rc=0); 17-module
  related regression 119/119 OK (rc=0); remote dir removed.  Evidence:
  `_evidence_evolve_C121_01_778e68a8/server_test_C121_r1.json`.

# C131 MGO — research evidence

## Startup Read Manifest

| # | Path / ref | Role | Read |
|---|---|---|---|
| 1 | `_task_C131.json` (task `evolve_C131_01_2ea3bf73`, task fields, `gates`, `output_schema`, `postmortem`) | constraints / raw failure evidence | complete |
| 2 | `_claim_C131.json` (claim result: token, generation 1, variant worktrees, `worktree_base_sha=a12bb192865d8444a3309e27f97a9ee0692dfd3b`) | constraints | complete |
| 3 | snapshot `ms_d285ff4e40d0a747/RESEARCH_CONSTITUTION.md` | constraints | complete (42 lines) |
| 4 | snapshot `ms_d285ff4e40d0a747/H6_CURRENT_ARCHITECTURE.md` | source navigation | complete (48 lines) |
| 5 | snapshot `ms_d285ff4e40d0a747/RESEARCH_KNOWLEDGE.md` (frontier block + curated core) | historical hypotheses / verified findings | complete (frontier + core read) |
| 6 | snapshot `ms_d285ff4e40d0a747/mechanism_fingerprints.json` | historical hypotheses | keyword search over all 132 entries + targeted read of C036/C041/C043/C045/C046/C050/C053/C054/C055/C060/C061/C064/C071/C076/C083/C092/C094/C101/C103/C122/C124/C125-C130 |
| 7 | snapshot `ms_d285ff4e40d0a747/CANDIDATE_HISTORY.md` | historical outcomes table | recent candidate table + provenance header |
| 8 | `autoresearch-lifecycle/validation/C129/{30ep,200ep}/result.json`, `200ep/report.md` | raw failure evidence | complete |
| 9 | `autoresearch-lifecycle/validation/{C074,C101,C113,C120,C121,C122,C128,C130}/200ep/result.json` | raw comparison evidence | vectors + per-seed coverage/deltas |
| 10 | git `46b90dcb0:research/h6_autoresearch/candidates/C129/200ep/per_seed/{P0,P3}/seed{0,1}/{acc_tag_matrix,b0_acc_tag_matrix}.json`, `…/mechanism_diagnostics/diag_counts.json` | raw failure evidence | complete matrices + C129 telemetry keys |
| 11 | `git show f994be89b:…C129-impl.md`, `92599602e:…C130-impl.md`, `4befe30fe:…C122-impl.md`, `443217c7f:…C128-impl.md`, `73431cbeb:…C125-impl.md`, `c93c494cc:…C126-impl.md`, `d28ebcdc2:…C127-impl.md` | historical hypotheses | cards read |
| 12 | `git show f994be89b:src/approach/h6_c129_mgbr.py` | source / historical mechanism | complete (265 lines) |
| 13 | base worktree `src/approach/bicyc_lebt.py` | source | complete (1783 lines + C122 patch) |
| 14 | base worktree `src/approach/bicyc_lebt_apg.py` | source | complete (703 lines) |
| 15 | base worktree `src/approach/bicyc.py` (init, `distill_bidirectional`, `train_loop`, `create_distributions`, `adapt_distributions`, `eval`, covariance utilities) | source | targeted sections read |
| 16 | base worktree `src/approach/bicyc_apg.py` (`pre_train_process`, `_current_operator`, `_route_features`, `train_backbone`) | source | targeted sections read |
| 17 | base worktree `src/approach/lebt_controller.py` (`build`, masks, `_collect`, `_hypergraph_basis`, `_consolidation`, `_overlap`, `wrap`, `LEBTSpectralTransport`) | source | targeted sections read |
| 18 | base worktree `src/approach/h6_invariant_ops.py` (config dataclass, `whitened_centers_fisher_basis`, `build_full_discriminative_basis`, flags table) | source | targeted sections read |
| 19 | base worktree `src/approach/glia61/config.py` | source / identity | complete |
| 20 | base worktree `src/approach/h6_c074_ttfc.py`, `h6_c120_vpl.py` (header), `h6_c122_avp.py` (header + port) | source | targeted |
| 21 | base worktree `src/approach/criterions/ce.py`, `src/approach/pgq_state.py` (header, `validate_quadrature_config`), `fsccl74/run_h6_reset.py` (`patch_eval_official`, env, argv), `src/main_incremental.py` (args, train/eval loop), `src/datasets/memory_dataset.py`, `src/datasets/data_loader.py` (splits, offsets) | source | targeted |
| 22 | `_evidence_evolve_C129_01_a9a7d379/server_test_C129_r1.json`, `_run_server_cpu_test_c129.py` | engineering harness | read (template for the server CPU check) |

Missing / not read (explicit):

* `validation/C129/10ep` and `validation/C130/10ep` result files do not exist
  under `autoresearch-lifecycle/validation/` (only `30ep` and `200ep` are
  present); the 10ep pass is known only from the candidate history table.
* `knowledge_archive/C129.md`, `knowledge_archive/C130.md` and
  `directions/C_TRANSPORT.md`, `directions/LONG_HORIZON_BRIEF.md` were not
  read; the direction clue is `binding: false` and all mechanism evidence used
  here comes from raw validation/evidence data and source.
* `task.manual_research` is absent → no binding manual requirements.

## Source facts used (base `a12bb192`, = C120 + harness; content-identical to
`1777e158` in `src/` and `tests/`)

1. `fsccl74/run_h6_reset.py:patch_eval_official()` replaces
   `bicyc_lebt.Appr.eval`; on LEBT-active tasks the deployed canonical
   evaluation is `bicyc.Appr.eval` (official L2-normalised Mahalanobis with
   C074 TTFC two-view averaging, `P_c = inv(norm_cov(shrink_cov(Sigma_c, 3)))`).
   `bicyc_lebt.Appr._evaluate_raw_gate` is dead code in the official runner.
2. LEBT onset: `GLIA_LEBT_START_TASK = 5` (`t >= 5`), APG onset
   `GLIA_APG_START_TASK = 6`; `lambda_bi = 2.95`, `lambda_cycle = 2.0`,
   `lambda_pair = 0.05` (`pair_preserve` on), `alpha = 1.0`, `beta = 1.0`,
   `--normalize`, `--rotation`.
3. `LEBTController.build` (`lebt_controller.py:779-1184`): `M_A = 0.15 + 0.85
   ca_new` (in `U_new`), `M_D = 0.15 + 0.85 core + 0.55 bridge` (in `U_old`,
   `core = ca_old (1-ov_old)`, `bridge = ca_old ov_old`), `P_A = U_new diag(M_A)
   U_new^T`, `P_D = U_old diag(M_D) U_old^T`; `U_old` from the whitened-centres
   Fisher basis (C007/C074), `U_new` from the hypergraph-Laplacian basis;
   `wrap(net, "D")` returns `LEBTSpectralTransport(net, P_D)` with forward
   `x + (net(x) - x) P_D`.
4. `bicyc_lebt._distill_routed` (`bicyc_lebt.py:1085-1290`): the **only**
   backbone-reaching KD term is `L_new2old = F.mse_loss(D_g(z_new), z_old)`
   (`z_old = old_model(images)`, detached); `L_old2new = MSE(A_g(z_old),
   z_new.detach())` and both cycles back-propagate only into the adapter /
   distiller; `L_pair` (0.05) reaches the backbone only through `D_g(z_new)`.
5. `bicyc_lebt_apg.Appr.pre_train_process` / `_current_operator`: APG operator
   `P = 0.25 (0.9 I + 0.1 P_APG) + 0.75 (I - 0.5 exposure Q_eff Q_eff^T)`
   (`GLIA_APG_BLEND=0.10`, `OLD_PROJ=0.5`, `OLD_MIX=0.75`, `OLD_K=16`).
6. `bicyc.Appr.create_distributions` pools the unflipped and flipped view
   features of the **training split** to form the newborn mean / cov
   (`trn_loader.dataset.images`, transform = `val_loader.dataset.transform`).
7. `bicyc.Appr.train_loop`: after `train_backbone` (SGD momentum 0.9, wd 5e-4,
   lr 0.01 for t>0, MultiStepLR 0.3/0.6/0.9 of `nepochs`, clip 1.0),
   `adapt_distributions` (refit `nepochs // 2` epochs + C122 AVP closure) and
   `create_distributions`; `covs_inverted = inv(norm_cov(shrink_cov(covs, 3)))`.
8. `datasets/memory_dataset.py` + `data_loader.py`: `validation = 0.1` splits
   each class's CIFAR-100 training images into 450 train / 50 val, and the
   global label offset is applied per task (used in C132).

## C129 200ep evidence (failed reference, raw)

* `validation/C129/200ep/result.json`: `ALGORITHM_GATE_FAILED`, deltas
  `P0 +1.2404/+1.1600/+0.4200`, `P3 +0.6360/+0.2500/+2.4000`; coverage
  `P0 [8, 7]/10`, `P3 [10, 10]/20`; reasons: coverage P0 seed1 7/10,
  P3 seed0/seed1 10/20.
* Per-seed diagonal (`acc_tag[i][i] - b0[i][i]`) and final
  (`acc_tag[K-1][i] - b0[K-1][i]`) deltas:
  * P0 s0 diag `[0.1, 2.5, 0.6, 1.2, 1.8, 1.6, 0.4, -2.5, -0.9, 0.3]`,
    final `[4.4, 1.5, 1.8, -2.2, 0.3, 3.3, 2.8, -2.1, 2.4, 0.3]`
  * P0 s1 diag `[0.0, 2.2, 2.5, 2.5, 1.2, 1.6, 2.1, -2.2, -2.5, 0.5]`,
    final `[-1.1, -2.5, 2.0, 1.1, 5.3, 6.8, 2.9, -6.2, 1.9, 0.5]`
  * P3 s0 diag `[0.6, 0.8, -4.4, 0.8, 2.2, 0.6, -1.8, 2.6, -2.6, -5.0, -1.4,
    -2.8, -6.8, -5.6, -8.0, -12.2, -6.6, -10.0, -15.8, -11.4]`,
    final `[12.8, 2.6, 7.4, 10.8, 4.0, -5.2, 2.2, -1.8, 1.0, -0.2, -2.2, 0.6,
    4.2, -5.0, 3.8, -2.4, -1.8, -7.0, -0.4, -11.4]`
  * P3 s1 diag `[-0.2, 1.0, 3.0, -0.8, -1.0, -2.0, -4.4, -3.4, -2.0, -10.0,
    -5.0, -10.0, -11.6, -10.2, -7.8, -12.2, -14.6, -12.4, -23.0, -9.2]`,
    final `[8.8, 3.6, 5.2, 10.6, 4.8, -7.6, 9.0, -1.8, -1.6, 0.8, -8.2, -4.2,
    1.6, -3.0, 1.8, 5.8, -3.8, -11.2, -3.4, -9.2]`
* C129 200ep telemetry (max-aggregated per cell in
  `mechanism_diagnostics/diag_counts.json`): `mgbr_active=1`,
  `mgbr_batches=3400` (P0) / `1600` (P3) = 17/8 batches x 200 epochs,
  `mgbr_mastery_epochs=174.6`, `mgbr_release_frac_delta=0.93`,
  `mgbr_bypass_dim=31.7-32.9`, `avp_active=1`, `avp_pair_mse_final~0.229`,
  `ttfc_active=1`, `sep_loss~0.049`, `exposure_gain=1.0`.
* C129 30ep (`validation/C129/30ep/result.json`): `STAGE_PASSED` via Channel B
  (P3 `d_F_last -0.27`, P3 coverage 12/20; P0 coverage 8/10).
* Sibling C130 (`validation/C130/200ep/result.json`): `ALGORITHM_GATE_FAILED`,
  deltas `P0 +0.902/-0.225/+0.640`, `P3 -0.485/-0.265/+3.700`, coverage
  `P0 [5,5]`, `P3 [11,13]`; 30ep `STAGE_PASSED` via Channel B.
* Lineage comparison at 200ep (`validation/*/200ep/result.json`):
  C074 `P0 +0.90/-0.16/+0.83, P3 +0.28/+0.20/+5.19`, coverage `P0 [6,6], P3
  [9,10]`; C120 (VPL only) `P0 -1.92/-11.46/-16.31, P3 -9.22/-11.30/-15.65`;
  C121 `P0 +0.92/-0.74/+0.34, P3 -0.10/-1.07/+2.98`; C122 `P0 +1.02/+0.24/+1.17,
  P3 +0.03/-0.43/+3.92`, coverage `P0 [6,6], P3 [8,11]`; C128
  `P0 +1.08/+0.29/+0.83, P3 +0.49/+0.79/+4.17`, coverage `P0 [6,5], P3 [10,11]`.

## Why C129's release did not restore coverage (mechanistic inference)

1. C129's release is active: `mgbr_release_frac_delta=0.93` on the releasing
   task at 200ep, and `mgbr_dose_min_delta` max over tasks = 1.0 shows at
   least one task never released (mastery ramp not reached there), so the
   release is neither absent nor uniformly saturated.  Late-task diagonal
   deficits nonetheless remain (`-10..-23 pp` at P3 t15-t19).
2. Under C129's straight-through gate the forward map is still
   `D_g(x) = x + (D(x)-x)P_D` with `P_D` floor 0.15; the anchor loss value is
   unchanged, so the distiller `D` must fit `(z_old - 0.85 z_new)` through a
   0.15-weighted branch (`D ~ 6.7x` residual), and its Jacobian keeps the
   backbone gradient `0.15 J_D^T (D_g(z_new)-z_old)` O(1).
3. Therefore MGO raises the gate itself (`P_D^(m) = (1-m)P_D + mI`) after
   mastery, so at `m = 1` the map is the official free-MLP distiller and the
   backbone gradient is `J_D^T (D(z_new) - z_old) -> 0` as `D` fits.

## Closest historical mechanisms (mechanism-level dedup)

| Candidate | Causal object | Difference to C131 MGO |
|---|---|---|
| C129 MGBR | bypass Jacobian `(I-P_D)` via straight-through `m`; forward map unchanged | MGO opens the gate `P_D` and changes the forward map; different failure explanation (0.15-gated residual absorption) and different telemetry |
| C045 | detach bypass at all times | all-time, no mastery dead zone, gate unchanged |
| C083 | open gate on the current task's online `Q` subspace at all times | all-time, rank-`C-1` subspace only, failed 10ep |
| C050 PSST | swap branch weights `x P_D + D(x)(I-P_D)` at all times | different map, all-time |
| C128 SRDH / C119 RHA / C064 | reweight / reshape the anchor loss value or schedule | MGO leaves the loss value and weights untouched |
| C094 MRAA / C100 / C102 / C103 | alternative anchor targets / metrics | MGO keeps the coordinate anchor and changes only the gate of the map |

## Engineering verification (to be completed on the server CPU run)

See `server_test_C131_r1.json` in `_evidence_evolve_C131_01_*` for the payload
SHA256 manifest, AST, new-test and regression results.

# C132 VSP — research evidence

## Startup Read Manifest

| # | Path / ref | Role | Read |
|---|---|---|---|
| 1 | `_task_C131.json` (task `evolve_C131_01_2ea3bf73`: gates, output schema, postmortem) | constraints / raw failure evidence | complete |
| 2 | `_claim_C131.json` (token, gen 1, `variant_candidates=['C131','C132']`, variant worktrees, base `a12bb192865d8…`) | constraints | complete |
| 3 | snapshot `ms_d285ff4e40d0a747/RESEARCH_CONSTITUTION.md` | constraints | complete |
| 4 | snapshot `ms_d285ff4e40d0a747/H6_CURRENT_ARCHITECTURE.md` | source navigation | complete |
| 5 | snapshot `ms_d285ff4e40d0a747/RESEARCH_KNOWLEDGE.md` | historical hypotheses / verified findings | complete (frontier + curated core) |
| 6 | snapshot `ms_d285ff4e40d0a747/mechanism_fingerprints.json` | historical hypotheses | keyword search over all 132 entries (`validation`, `held-out`, `memoriz`, `val split`, `val_loader`, `overfit`, `repuls`, `novelty`, `logdet`, `ANOVA`, …) + targeted reads (C036/C041/C043/C045/C046/C053/C055/C060/C061/C064/C071/C076/C083/C092/C094/C101/C103/C116/C122/C124/C125-C130) |
| 7 | snapshot `ms_d285ff4e40d0a747/CANDIDATE_HISTORY.md` | historical outcomes | recent candidate table |
| 8 | `validation/C129/{30ep,200ep}/result.json`, `200ep/report.md`; `validation/C130/200ep/result.json` | raw failure evidence | complete |
| 9 | `validation/{C074,C101,C113,C120,C121,C122,C128,C130}/200ep/result.json` | comparison evidence | vectors + per-seed coverage/deltas |
| 10 | git `46b90dcb0:…/C129/200ep/per_seed/*/acc_tag_matrix.json` + `b0_acc_tag_matrix.json`, `…/diag_counts.json` | raw failure evidence | complete |
| 11 | candidate cards C129/C130/C122/C128/C125/C126/C127 | historical hypotheses | read |
| 12 | `git show f994be89b:src/approach/h6_c129_mgbr.py` | source / historical mechanism | complete |
| 13 | base worktree `src/approach/bicyc_lebt.py` | source | complete |
| 14 | base worktree `src/approach/bicyc_lebt_apg.py` | source | complete |
| 15 | base worktree `src/approach/bicyc.py` (`create_distributions`, `train_loop`, `eval`, covariance utilities) | source | targeted |
| 16 | base worktree `src/approach/bicyc_apg.py` (`pre_train_process`, `train_backbone`) | source | targeted |
| 17 | base worktree `src/approach/lebt_controller.py` (masks, `wrap`, basis helpers) | source | targeted |
| 18 | base worktree `src/approach/h6_invariant_ops.py` (config, basis builders), `src/approach/glia61/config.py` | source | targeted / complete |
| 19 | base worktree `src/approach/h6_c074_ttfc.py`, `src/approach/pgq_state.py` (header, `QuadratureState`, `on_birth`) | source | targeted |
| 20 | base worktree `src/datasets/memory_dataset.py` (split construction, labels), `src/datasets/data_loader.py` (`get_datasets` label offsets, `get_loaders`), `src/datasets/memory_dataset.py` val split (`validation=0.1`, 50 val / 450 train per class) | source / data protocol | complete for the split logic |
| 21 | `fsccl74/run_h6_reset.py` (`patch_eval_official`, argv), `src/main_incremental.py` (train/eval loop: `trn_loader[t]`, `val_loader[t]`, `tst_loader[u]`) | source | targeted |
| 22 | `_run_server_cpu_test_c129.py`, `_evidence_evolve_C129_01_…/server_test_C129_r1.json` | engineering harness | read |

Missing / not read (explicit):

* `validation/C129/10ep`, `validation/C130/10ep` result files are absent from
  `autoresearch-lifecycle/validation/`.
* `knowledge_archive/C129.md`, `C130.md`, `directions/*` not read (direction
  clue is `binding: false`).
* `task.manual_research` absent.

## Source facts used (base `a12bb192`, content-identical to `1777e158` in `src/`, `tests/`)

1. `data_loader.get_datasets`: `memory_dataset.get_data(..., validation=0.1)`
   removes 10% of each class's training images into the `val` split
   (`int(round(len(cls_idx) * 0.1))` = 50 of 500 per class) and leaves 450 in
   `trn`; afterwards labels of all three splits are shifted to global indices
   per task (`offset += taskcla[task][1]`).  `val_dset` uses `tst_transform`
   (deterministic); `main_incremental` passes `val_loader[t]` to `appr.train`
   and to `create_distributions(t, trn_loader, val_loader, num_classes_in_t)`.
2. `bicyc.Appr.create_distributions`: for each new class c (global label
   `c + task_offset[t]`) it collects the **training-split** images, computes
   `f(x)` and `f(flip x)` on `self.model.eval()`, pools both views (2n rows),
   sets `mu = mean`, `cov_raw = cov`, `cov = shrink_cov(cov_raw, self.shrink)`
   (`diag` if strategy `diag`), and appends to `self.means / covs / covs_raw`.
3. `bicyc_lebt.Appr.create_distributions` calls the parent, then (for PGQ /
   QMC-GC) initialises the quadrature cloud with `_pgq.on_birth(c,
   self.means[c], self.covs[c], t)` from the stored Gaussian.
4. `bicyc.Appr.train_loop`: `covs_inverted = inv(norm_cov(shrink_cov(covs,
   3)))`; `bicyc.Appr.eval` (the deployed readout via `patch_eval_official`)
   scores L2-normalised features/means with `covs_inverted`, TTFC two-view
   average when the H6-AR flag is on.
5. Training: 200 epochs/task, SGD lr 0.01 (t>0) with MultiStepLR at
   0.3/0.6/0.9 of `nepochs`, wd 5e-4, clip 1.0, batch 256, `drop_last=True`
   (17 batches/epoch P0, 8 P3); training images receive random augmentation
   (`trn_transform`) while the val split is never optimised on.
6. `lebt_controller.build`: `M_D = 0.15 + 0.85 core + 0.55 bridge` in `U_old`,
   `D_g(x) = x + (D(x)-x) P_D`, `M_A = 0.15 + 0.85 ca_new` in `U_new`.

## C129 / C130 200ep evidence (raw)

* C129: `ALGORITHM_GATE_FAILED`; deltas `P0 +1.240/+1.160/+0.420`,
  `P3 +0.636/+0.250/+2.400`; coverage `P0 [8,7]/10`, `P3 [10,10]/20`.
  Telemetry: `mgbr_active=1`, `mgbr_release_frac_delta=0.93`,
  `mgbr_mastery_epochs=174.6`, `mgbr_bypass_dim=31.7-32.9`, `avp_active=1`,
  `ttfc_active=1`.
* C129 per-task diagonal deltas P3 s0 `t5..t19`:
  `+0.6/-1.8/+2.6/-2.6/-5.0/-1.4/-2.8/-6.8/-5.6/-8.0/-12.2/-6.6/-10.0/-15.8/-11.4`;
  P3 s1: `-2.0/-4.4/-3.4/-2.0/-10.0/-5.0/-10.0/-11.6/-10.2/-7.8/-12.2/-14.6/-12.4/-23.0/-9.2`;
  P0 s0 `t5..t9`: `+1.6/+0.4/-2.5/-0.9/+0.3`; P0 s1: `+1.6/+2.1/-2.2/-2.5/+0.5`.
* One-boundary recovery examples (C129 200ep P3 s0): t16 diag 57.6 → final
  62.6; t18 diag 46.0 → final 55.6 (B0 t18 diag 61.8 → final 56.0); t19 diag
  = final 50.2 vs B0 61.6.
* Sibling C130 (SCTW): `P0 +0.902/-0.225/+0.640`, `P3 -0.485/-0.265/+3.700`,
  coverage `P0 [5,5]`, `P3 [11,13]`.
* Lineage at 200ep: C074 `P0 +0.90/-0.16/+0.83`, `P3 +0.28/+0.20/+5.19`, cov
  `[6,6]`/`[9,10]`; C122 `+1.02/+0.24/+1.17`, `+0.03/-0.43/+3.92`, cov
  `[6,6]`/`[8,11]`; C128 `+1.08/+0.29/+0.83`, `+0.49/+0.79/+4.17`, cov
  `[6,5]`/`[10,11]`.

## Mechanism-level dedup (closest historical candidates)

| Candidate | Object | Difference to C132 VSP |
|---|---|---|
| C060 VMWB | newborn statistics: unflipped mean `mu0` + within-view cov | still the **training split**; changes view convention; failed 10ep |
| C076 VMMP | two view-conditioned Gaussians | training split, two components |
| C101 PVQ / C113 PVQ-FNIR | query side (pooled query / FNIR) | training-split prototypes untouched |
| C071 LVC / C126 NPCT / C046 / C036 / C124 | readout metric or score corrections | same training-split prototypes |
| C019/C021/C112/C125/C130 | transport/state gauges of the old cohort | C132 touches no old row and no transport |
| C128 SRDH / C119 RHA / C097 | anchor loss value / dose | training-side, C132 is a prototype-estimation change |
| C131 MGO (this round) | anchor gate opening (training-side plasticity) | C132 has no training-path change; causal story is prototype displacement by training-split memorisation |

Keyword search over all 132 fingerprints found no prior use of a held-out
validation split, memorisation displacement, or validation-based prototype
estimation (`validation`/`held-out` hits are C003/C022/C025/C044, unrelated).

## Why the premise is budget-monotone

The displacement `mu_train - mu_unseen` is the feature-space train/test gap
induced by the task-local CE head, which is zero at initialisation and grows
with the number of optimiser steps on the same 450 images per class; the
noise floor of the val estimate (`vsp_noise_cos_mean`, ~50 images per class,
two views) is budget-independent.  So the measured statistic
`(1 - vsp_gap_cos_mean) / (1 - vsp_noise_cos_mean)` is the direct,
budget-controlled test of the premise at 10/30/200ep.

## Engineering verification (to be completed on the server CPU run)

See `server_test_C132_r1.json` in `_evidence_evolve_C131_01_*` for the payload
SHA256 manifest, AST, new-test and regression results.

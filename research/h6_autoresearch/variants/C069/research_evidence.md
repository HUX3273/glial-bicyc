# C069 TRD — evidence ledger

## A. Source facts (read from the base tree 14e1fdc2, parent C015 lineage)

| Fact | Location |
| --- | --- |
| Boundary adapter refit: warm start, optimizer `SGD(lr_adapter=0.01, wd=5e-4, momentum=0.9)`, milestones (30,60,90) absolute | `src/approach/bicyc_lebt.py::_adapt_routed`; `src/approach/bicyc.py:673-676` |
| Refit loss = `F.mse_loss(A_g(z_old), z_new)` + `alpha*loss_ac(A_g(z_old))` + `support_weight * support_anchor_loss(A_g, old_means, w, b)` | `bicyc_lebt.py` refit loop (around lines 1323-1365) |
| Affine teacher: ridge fit on ALL current-task `(old_model(images), model(images))` pairs; `weight = n_centres / n_pairs` (~0.01-0.04) | `bicyc_lebt.py::_h6_affine_support_teacher`; `src/approach/h6_affine_support.py::fit_ridge_affine`, `support_observation_weight` |
| State write: `mu_new = samples_new.mean(0)`; `cov_raw_new = torch.cov(samples_new.t())`; `cov_new = shrink_cov(cov_raw_new, self.shrink=0.0)`; `covs_raw[c] = cov_raw_new` | `bicyc_lebt.py::_adapt_routed` write loop (lines ~1497-1560) |
| QMC-GC cloud: `X = mu + Z L^T`, N=10000 whitened scrambled-Sobol design Z shared across classes/hops; moment estimator unbiased (Z centered + whitened) | `src/approach/pgq_state.py::QuadratureState.cloud_from_gaussian`, `make_quadrature_design` |
| Canonical readout: `patch_eval_official` routes `lebt_active` eval to `bicyc.Appr.eval`; `diff = F.normalize(features) - F.normalize(self.means)`; `covs_inverted = inv(norm_cov(shrink_cov(covs, 3)))` | `fsccl74/run_h6_reset.py:81-101`; `bicyc.py:359-365, 699-705`; `bicyc.py:719-733` (`shrink_cov`: `cov + 3*diag_mean*I + 1e-8 I`; `norm_cov`: correlation) |
| `loss_ac(features, beta)` = `-mean(clamp(cholesky(cov(features)).diag, max=beta))`: translation-invariant (covariance-based), does not bias the map's output mean | `bicyc.py:31-40` |
| Reference mode (`chosen_direction`): the task's direction clue names "Boundary-local A-map dynamics / optimizer-state continuity"; C069 was chosen autonomously on the state-write object (`followed_assigned_clue = false`). | `task.direction_name` (binding: False per prompt 0.3) |

## B. Historical evidence (immutable, from the memory snapshot ms_0c7a70bd1466df3d)

- **C015 parent 10ep seed0 (7dfec3241f23)**: P0 d_A_last +1.44, d_A_inc +0.469,
  d_F_last +1.73, cov 8/10 terminal deltas `[3.4, 0.0, 3.2, 1.0, 2.7, -0.3, 5.8, 0.2, 0.4, -2.0]`;
  P3 +1.94/+0.909/+0.74, cov 16/20 `[2.6, 2.4, 1.4, 2.0, 5.2, 0.2, 6.6, 1.6, -0.8, 3.6, 1.2, 0.4, 8.8, -2.0, -2.4, 1.4, 3.0, 1.2, 5.0, -2.6]`.
  C015 30ep seed0 FAILED: P0 +0.02/+0.268/-0.43 cov 5/10; P3 +1.35/+0.346/+0.28 cov 13/20.
- **dtaw/dgap decomposition** (C058/C059 archives): 10ep P0 mean dtaw +2.35
  (all tasks positive) vs mean dgap -0.91; 10ep P3 mean dtaw +3.98 vs dgap
  -2.04; P3 t8 dtaw +13.6 / dgap -14.4; t19 +11.0 / -13.6; 30ep P3 early tasks
  t1..t5 dtaw `[-0.2, 0.0, 2.2, -0.6, -0.6]` but dgap `[-3.2, -4.0, -2.4, -1.4, -1.0]`.
- **Per-hop within-class covariance trace growth** (C057 archive source fact):
  P0 273.6→605.2 over 9 boundaries (2.2x), P3 325.8→1984.6 over 19 boundaries
  (6.1x), per-hop factor 1.092 / 1.100, between-class scatter flat.
- **C058 crash (OSCC, b7739d2f85a8)**: raw-coordinate cycle-closure penalty on
  Gaussian probes inflated prototype/covariance scales: `lebt_old_sig_trace`
  330,923.8 vs C015 761.9; `torch.linalg.cholesky` non-PD at t7 →
  CANDIDATE_RUNTIME_ERROR. (Context only; C069 does not use that penalty.)
- **C067 FATD (9c3ca4a67505)**: teacher train-mode frame re-parameterisation:
  P0 +1.45/+0.439/+1.22 cov 7/10; P3 +0.93/+0.439/-0.37 cov 10/20 → removing the
  teacher frame-offset degraded P3; ALGORITHM_GATE_FAILED (P3.d_F_last -0.37;
  coverage P0 7/10, P3 10/20).
- **C068 IWO (c87b30de3ce2)**: identity-structured companion warm start:
  P0.d_F_last -6.28, P3.d_F_last -14.22; coverage P0 7/10, P3 9/20 →
  ALGORITHM_GATE_FAILED.
- **Same thin cells under every C016–C068 mechanism**: P0 t1 (0.0 tie)/t5/t7/t8/t9
  (-2.0), P3 t5/t8/t11/t13/t14/t19 (-2.6).

## C. Do-not-repeat boundary (why TRD is not a resurrection)

The exhausted families (per `RESEARCH_KNOWLEDGE.md` "Do-not-repeat" + C057/C059/C060/C064/C066
archives): LEBT basis/mask edits; APG projector-basis/exposure edits;
transport moment closures / covariance representation edits (C011, C016, C026,
C028, C032, C033, C038, C039, C042, C043, C044, C048); readout
precision/covariance edits (C036, C043, C046, C054); boundary-adapter
optimizer/momentum carry (C005, C020, C025, C037, C044); affine anchor
re-parameterizations C001–C004 and anchor dose/geometry (C029, C030, C045,
C047, C051); Gram shape penalty (C059); newborn moment estimator (C060);
backbone parameter anchor (C063); KD epoch ramp (C064); gradient-conflict
projection (C065); BN estimator (C066); teacher frame (C067); companion init
(C068).

C069 TRD intervenes on none of those objects: it is an **additive first-order
bias correction of the state write** (post-hoc, no objective/weight/optimizer
change, no covariance or basis change, no new hyperparameter). No prior
candidate measured the boundary map's centroid discrepancy against its affine
drift teacher or corrected the mean write for it.

## D. Evidence paths

- Snapshot: `autoresearch-lifecycle/memory_snapshots/ms_0c7a70bd1466df3d/`
  (`RESEARCH_KNOWLEDGE.md`, `CANDIDATE_HISTORY.md`, `knowledge_archive/C057.md`,
  `C059.md`, `C060.md`, `C064.md`, `C066.md`, `C067.md`, `C068.md`,
  `mechanism_fingerprints.json`).
- Task postmortem (C067) and sibling summary (C068): `task.postmortem`,
  `task.postmortem.sibling_failure_summary` of `evolve_C069_01_d53981eb`.
- Formal evidence bundles: branch `autoresearch-evidence`, root
  `research/h6_autoresearch/candidates/C0xx/10ep/` (C067 commit
  `fd981be1798cea1668b0de4f364a0255c55459ff`).

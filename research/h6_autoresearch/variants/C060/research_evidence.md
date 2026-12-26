# C060 VMWB — Source and Evidence References

All evidence read-only verified in task `evolve_C059_01_0ad8ebff` (generation 1, memory snapshot
`ms_3c5db4b701a5ee6c`, frontier sha256 `3b76c898c60d4e4da280a32cb9a2e749a250e7798d842d93b5cff8f6c6005f41`,
`memory_freshness.stale == false`, all four `memory_hashes` sha256-verified). No formal training was run
by Worker; server forensics were strictly read-only; protected and pinned files were never modified.

## 1. Source-level evidence for the birth-moment mismatch

| File / lines | Verified content | Consequence |
| --- | --- | --- |
| `src/approach/bicyc.py:549-594` (`create_distributions`) | `transforms = val_loader.dataset.transform` (l.551); per class selects `train_indices = torch.tensor(labels) == c + self.task_offset[t]`; builds `ds` with `transforms`; loader `batch_size=128, shuffle=False`; `class_features` of `2*len(ds)` rows filled with `feats` then `feats_flip` (`torch.flip(images, dims=(3,))`); `mu = mean(0)`, `cov_raw = torch.cov(T)`; `cov = shrink_cov(cov_raw, self.shrink)`; appends to `means/covs/covs_raw` | Pools unflipped view 0 and flipped view 1 with equal row count into one Gaussian |
| `src/approach/bicyc.py:358-365` (`train_loop`) | After `create_distributions`: `covs[i] = symmetrize(shrink_cov(self.covs[i], 3))`, `norm_cov` if `is_normalization` (`--normalize` True), `covs_inverted = inv(covs)` | Phantom variance `α_n d d^T` and view-shifted mean enter `covs_inverted` directly (VMWB never touches these lines, only upstream `self.covs` birth values) |
| `src/approach/bicyc.py:681-714` (`OfficialAppr.eval`) | `features = self.model(images)` once on loader images (no flip), `diff = normalize(features) - normalize(self.means)`, Mahalanobis via `covs_inverted`, `argmin` | Readout feature distribution is single-view unflipped |
| `src/main_incremental.py:200-209, 285, 303` | `appr.train(t, trn_loader[t], val_loader[t], ...)` -> `train_loop` -> `create_distributions(..., val_loader, ...)`; `test_loss, acc_taw[t,u], acc_tag[t,u] = appr.eval(u, tst_loader[u])` | Confirms `val_loader.dataset.transform` is the preprocessing used to collect birth features, and `acc_tag` comes from `tst_loader` (`eval` 3rd output) |
| `src/datasets/data_loader.py:351-352, 125-132` | `val_dset` and `tst_dset` both use `tst_transform` (`get_transforms(...)` returns `trn_transform, tst_transform`); `trn_transform_list` contains `RandomHorizontalFlip`, `tst_transform_list` deterministic resize/crop/normalize | View 0 in `create_distributions` is deterministic test-preprocessing `f(x)`, view 1 is synthetic horizontal mirror `f(flip(x))` not used by eval |
| `src/approach/mvgb.py:45-72` | `ClassMemoryDataset.__getitem__` applies `self.transforms(Image.fromarray(images[i]))`; `ClassDirectoryDataset` likewise | Our VMWB helper uses the exact same dataset classes, transforms and indexing as parent -> sample set and preprocessing identical |
| `fsccl74/run_h6_reset.py:81-101` (`patch_eval_official`) | On `lebt_active` calls `super(lebt_mod.Appr, self).eval` (resolves to `OfficialAppr.eval`) | Both pre-LEBT and LEBT `acc_tag` use official normalized Mahalanobis readout; VMWB affects both regimes via newborn state |
| `src/approach/bicyc_lebt.py:890-896, 902-917` | `bicyc_lebt.Appr.create_distributions` calls `super().create_distributions` then `_pgq.on_birth(c, self.means[c], self.covs[c], int(t))` for the `n_new` last appended classes and `record_task("birth")` | Replacing the middle call while appending exact-shape `means/covs/covs_raw` leaves QMC birth and post-hooks running verbatim on VMWB state |
| `src/approach/pgq_state.py:360-386` (`on_birth`) | Reads `mu, cov`, generates cloud `X = mu + Z L^T` via `safe_cholesky_pgq(cov)`, records `birth_task[c]`, `last_meta`, cloud hash | QMC birth hashes automatically reflect VMWB newborn `(mu, cov)` |

## 2. Quantitative evidence for the shared cross-task interference bottleneck

Local Evidence JSONs (`autoresearch-lifecycle/evidence/<cid>/<stage>/per_seed/<proto>/seed0/`) and server
immutable run dirs (`acc_tag-*.txt`, `acc_taw-*.txt`) + B0 run dirs:

- B0 official runs (seed 0):
  - 10ep P0 `runs/SCREEN10_20261213/B0-H6WEIGHT-P0_s0_73c9717621cf_H6W10P0` (`A_last` 17.53, `A_inc` 30.094, `F_last` 10.24).
  - 10ep P3 `runs/SCREEN10_20261213/B0-H6WEIGHT-P3_s0_73c9717621cf_H6W10P3` (`A_last` 7.42, `A_inc` 20.947, `F_last` 12.78).
  - 30ep P0 `runs/BASELINE30_MATCHED_20261215/B0-H6WEIGHT-P0_s0_73c9717621cf_B0H6W30P0` (`A_last` 34.10).
  - 30ep P3 `runs/BASELINE30_MATCHED_P3_20261215/B0-H6WEIGHT-P3_s0_73c9717621cf_B0H6W30P3` (`b0_30ep.json` seed0 `A_last=20.14`, `A_inc=34.955`, `F_last=11.20`; last row `[50.0,19.6,10.6,18.2,16.0,25.8,14.4,10.4,26.4,36.0,19.0,8.2,23.8,13.0,22.0,21.2,24.0,8.8,15.8,19.6]`).
  - 30ep P0 `b0_30ep.json` seed0 `A_last=34.10, A_inc=46.748, F_last=9.13`; 10ep P0 `b0_10ep.json` seed0 `A_last=17.53, A_inc=30.094, F_last=10.24`.
- C015 vs B0 `acc_taw` and `tag - taw` gap decomposition (formulas from `official_metrics.py`):
  - 10ep P0: `mean dtaw = +2.35` (all tasks positive: `[1.1,1.2,3.4,2.1,4.6,1.6,3.8,2.0,2.8,0.9]`), `mean dgap = -0.91`
    (`[2.3,-1.2,-0.2,-1.1,-1.9,-1.9,2.0,-1.8,-2.4,-2.9]`).
  - 10ep P3: `dtaw = [-1.0,2.2,0.8,6.2,2.6,7.8,0.6,4.6,13.6,3.6,4.2,8.8,1.4,0.4,3.0,3.0,3.0,2.0,1.8,11.0]` (mean +3.98),
    `dgap = [3.6,0.2,0.6,-4.2,2.6,-7.6,6.0,-3.0,-14.4,0.0,-3.0,-8.4,7.4,-2.4,-5.4,-1.6,0.0,-0.8,3.2,-13.6]` (mean -2.04).
  - 30ep P0: `dtaw = [0.9,-0.8,0.8,-1.5,1.7,0.9,2.0,-1.3,0.1,-1.4]` (mean +0.14), `dgap = [0.8,0.0,0.6,-0.2,-1.1,-2.1,-4.2,4.0,0.1,0.9]` (mean -0.12).
  - 30ep P3: `dtaw` first 6 tasks `[-0.8,-0.2,0.0,2.2,-0.6,-0.6]`, `dgap` first 6 `[1.8,-3.2,-4.0,-2.4,-1.4,-1.0]`.
- Sibling postmortem inputs (`task.postmortem`, C057/C058):
  - C057 (`123d95c8bcf1`): 10ep `P0 +0.13/-0.5522/-1.23` cov 5/10, `P3 -1.29/-2.7465/-11.02` cov 8/20. Its P3 `taw` on
    task 0 terminal stayed `55.2%` (C015 `64.4%`, B0 `65.4%`? C015 `taw` task0 64.4; we use exact `acc_taw` values read:
    C015 task0 taw 64.4, C057 task0 taw 55.2 — absolute within-task separability only modestly reduced relative to
    the 20.4% -> 0.0% collapse of `tag`!). Between-scatter `btr` 185.8 at t5 (vs C015 321.0) and 110.6 at t19 (vs 873.8).
  - C058 (`b7739d2f85a8`): `CANDIDATE_RUNTIME_ERROR` Cholesky non-PD at `safe_cholesky_pgq` line 152 via `_adapt_routed`
    `map_class`; pre-onset cycle penalty already distorted moments by t5 (`btr` P3 2410.7 vs 321.0). Teaches that
    unconstrained raw-feature penalties on transport cause scale explosions; VMWB avoids all transport losses.

## 3. Mechanism-level dedup (why C060 is not a repeat of prior families)

Checked `mechanism_fingerprints.json` (all 60 entries), `CANDIDATE_HISTORY.md` AST diffs (all 58 commits), and
knowledge archives:

1. **Post-hoc readout covariance / precision / prototype rewrites (do-not-repeat: C036, C043, C046, C048, C054)**:
   - C036 computed a self-distance gauge but wrote to unused attribute `covs_inverted_readout` -> **inert** at 10ep
     (identical metrics to C015 `+1.44/+0.469/+1.73`, `+1.94/+0.909/+0.74`). C060 does not touch `covs_inverted` or
     post-hoc `self.covs` after boundary; it changes **newborn estimation from training features**.
   - C043 pooled correlation shapes after transport; C046 scaled precision traces after `post_train_process`;
     C054 projected covariance by `I - u u^T` before `shrink_cov`/`norm_cov` on all classes after boundary;
     C048 replaced transported mean direction by spherical Fréchet mean of QMC pushforward cloud.
   - C060 acts ONLY at the moment a new class's empirical feature matrix is summarized from images, before
     transport has ever touched it, and does not modify any formula for `P_c` scaling, tangent projection,
     correlation pooling or spherical prototype mean.
2. **C032 (`bfb30903`) `covs_raw` pre-onset sync**: C032 wrote `self.covs_raw[c] = cov_raw_new` for OLD transported
   classes in `_adapt_unrouted_quadrature`; C060 never modifies `covs_raw` transport sync and leaves
   `_adapt_unrouted_quadrature` untouched.
3. **C035 (`5dbac51b`) reactivation Ca readout**: modified `class_ca_states` (used by `_evaluate_raw_gate`, which is
   bypassed by `patch_eval_official` on LEBT stages — explaining why C035 10ep metrics equaled C015). C060 changes
   `self.means` and `self.covs` which ARE read by canonical `OfficialAppr.eval`.
4. **AST touch map across C001–C058**: `bicyc.py::create_distributions` had **0** touching candidates;
   `bicyc_lebt.py::create_distributions` touched only by C035/C036 (for `_pgq.on_birth`/telemetry, calling
   `super().create_distributions` unchanged). None changed flip pooling or newborn moment estimation.
5. **Readout `logdet` / angular metrics / loss variants**: not touched by C060 (no `eval` edit, no loss edit).

## 4. Exploratory CPU numerical sanity (synthetic only — not formal Gate evidence)

Synthetic multi-cohort 64-D Gaussian chain on server CPU (`OMP_NUM_THREADS=1`, 12 random seeds):
- `tasks=20`, `5 classes/task` (P3-like) and `tasks=10`, `10 classes/task` (P0-like); per-class unflipped features
  `N(mu0, Sigma0)` with `SNR` scale (`s_mu=1.05, sig=1.15` plus `Sigma` scale), flipped features shifted by random
  per-class direction `d_c` of norm uniformly in `~[0.3, 2.7]` and correlated noise (`0.8 base + 0.6 extra`).
- Same ideal frame-drift pushforward transport `T_h` and QMC moment update applied to both arms (isolating birth
  moments); readout uses exact canonical formula `normalize(f)-normalize(mu)` with `P_c = inv(norm_cov(shrink_cov(cov,3)))`;
  independent test draws from unflipped distribution.
- Comparison over 12 seeds (mean differences vs `pooled`):

| estimator | variant | P3-like mean dA_last | P3 dAl>0 seeds | P3 dA_inc | P3 dF(+) | P3 dGap | P0-like mean dA_last | P0 dAl>0 seeds | P0 dA_inc | P0 dF(+) | P0 dGap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `mu0_covwithin` (**C060**) | `mu0` + `0.5(Cov0+Cov1)` | **+0.17** | **11/12** | +0.07 | +0.17 | +0.16 | **+0.11** | **10/12** | +0.04 | +0.11 | +0.11 |
| `mupool_covwithin` | `mu_pool` + `0.5(Cov0+Cov1)` | +0.07 | 10/12 | +0.03 | +0.07 | +0.07 | -0.02 | 5/12 | -0.01 | -0.02 | -0.02 |
| `mu0_cov0` | `mu0` + `Cov(F0)` only | +0.15 | 11/12 | +0.06 | +0.15 | +0.16 | +0.12 | 11/12 | +0.04 | +0.11 | +0.11 |

- `pooled` baselines in toy: P3-like `A_last=59.38, A_inc=85.68, F_last=40.61, cross_gap=-40.53`; P0-like
  `A_last=88.88, A_inc=96.76, F_last=11.11, cross_gap=-11.11`.
- Interpretation: (1) removing between-view rank-1 variance + aligning prototype mean to unflipped view gives
  consistent positive mean shifts in both task granularities and positive cross-task gap change; (2) keeping
  pooled mean (`mupool_covwithin`) loses most of the gain, validating the unflipped mean choice; (3) `cov_within`
  chosen over single-view-only `Cov(F0)` for lower estimator variance (averaging two unbiased within-view
  dispersions). Toy uses ideal transport and Gaussian samples — not a guarantee on real CIFAR or Gate outcomes;
  real outcome decided solely by Controller's formal experiments.

## 5. Worker CPU verification records (measured results)

- Independent per-candidate fresh server dirs `/tmp/h6_c059_task_c060_<tag>`, base `git archive` of
  `2e38e36b2b41ec43a246f3e96da3530edc20f2a2`, candidate-only payload overlay, SHA256 per-file verification,
  local and remote AST parse, `PYTHONDONTWRITEBYTECODE=1`, CPU only (`CUDA_VISIBLE_DEVICES=''`), remote dir
  removed after each run. Exact pass counts and manifest sizes are filled into `C060-impl.md` and bundle
  `verification_plan` from actual JSON results in `_evidence_evolve_C059_01_0ad8ebff/`.

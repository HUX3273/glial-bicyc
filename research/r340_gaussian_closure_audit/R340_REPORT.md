# R340 — Repeated Gaussian Closure and Transport Non-associativity Audit (Executor Report)

**Track:** offline, read-only mechanism audit (`track=OFFLINE_AUDIT`; no training, no optimizer, no backward, no old-image replay, no candidate, no 10ep/30ep/200ep run).

**Taskbook identity.** Brain branch `brain/r338-h6-mathematical-reconstruction` @ `f3d9469024e4cdfe49c5e5008740ee04054f5188`; PR #30 head `6aca91573f58fbef40d0d7cd1c3374b9ce9e1eba` (base executor HEAD `e2cb8be628b6aff47cf8944d5472a8768446ae50`); taskbook blob SHA256 `b1b42fbbbecdbc10d308513598a599ef6d2ab82cb6bd46dbe0043777056cf910`. Executor did not merge PR #30 and did not modify any Brain branch.

**Inputs.** Only the 18 R330 runs (P0/P3 x B0-H6WEIGHT/C016/C017 x seeds 0/1/2), 270 task-boundary bundles (14 files each), and the existing R330/R331A evidence files; plus a read-only inventory of the six C022 stage-30 run directories. Source trees used for reconstruction: `repo_r330_v3` @ `e2e5ef5008a6bd4b7a3d4e08d1c0b2557b1b148e` (C016/C017 and instrumented B0) and official B0 @ `73c9717621cfdb9d47d2a07b74809b1c2156a046`; hashes in `manifest/source_version_manifest.json`.

**Execution commit.** Deliverables committed on `executor/h6-autoresearch` on top of base `e2cb8be`; the commit SHA is recorded in the appended `research/ITERATION_LOG.md` entry.

## 1. Input verification and integrity

- R330 evidence manifest SHA256 `16937a29f19e104da0d4c886c326ed6676e2dafd45a1ff82844204b2d2314b58`; all probe, script, verification-file, local bundle-manifest and R331A manifest-level checks passed: `evidence_all_ok=True`.
- Bundles: **270/270 complete**, **3780/3780 files** matched manifest SHA256 and byte size; state chain `stats_pre(k) == stats_post(k-1)` max diff **0.0e+00** (all 252 k>=1 bundles); row counts and wrapper semantics all ok (`all_rows_ok=True`, `all_wrapper_ok=True`).
- Missing artifacts: only the 18 `task00/transport_adapter_state.pt` absent markers (by protocol: task 0 has no adaptation/transport); see `manifest/missing_artifacts.csv`. No corrupt or missing bundle file.
- Run identities and canonical matrices: all 18 runs match manifest commit/source-manifest/run-config hash (H6) or official commit `73c9717` (B0); raw `acc_tag` SHA256 matches every summary; canonical recomputation matches summary A_last/A_inc/F_last exactly (`identity_all_ok=True`).
- Provenance note: `fv_c017_30.txt` listed in the R330 manifest was absent from the committed `research/r330_evidence/verification/` directory (R331 handoff omission); its SHA256 matches the executor `work_gate0/fv_c017_30.txt` copy exactly (`b6fdc5f8...`) and was verified from that copy.
- C022 read-only inventory: **6 stage-30 run directories** (P0/P3 x 3 seeds) contain only JSON/log/diag artifacts; **no** tals bundle, task-local transport adapter, P_A/router, or pre/post Gaussian state snapshot exists. `any_complete_snapshot=False`. Therefore R340 cannot attribute C022's particular per-task margins to the closure mechanism; it tests the general H6/BiCyc mechanism on B0/C016/C017 only. No C022 replay was started.

## 2. Exact source reconstruction, map parity and QMC calibration

Reconstructed contract (verified against saved artifacts and archived R330 probes):

- `A_g(z) = z + (MLP(z) - z) @ P_A` for routed H6 bundles (tasks >=5, `routed=true`, `P_A` from `router.pt`); `A_g(z) = MLP(z)` for B0 and H6 tasks <5 (`routed=false`, unwrapped official adapter). MLP = Linear(64,2048)-GELU-Linear(2048,64).
- State update: old class Gaussian `(mu, cov)` -> N=10000 samples via `_safe_mvn` -> `A_g` -> mean and unbiased `torch.cov` -> `shrink_cov(cov, 0.0)` (= `cov + 1e-8 I`), `adaptation_strategy=full` (no diag), no H6 covariance hook for C016/C017. `covs_raw` is stored separately and is **not** the sampling covariance (verified: new-class `covs - covs_raw = 1e-8 I` max diff 0.0; old-class `covs_raw` is not refreshed on the unwrapped official path).
- Readout: normalized features/means (all runs `normalize=true`), stored `covs_inverted = inv(norm_cov(symmetrize(shrink_cov(covs, 3.0))))`; recomputation matches saved `covs_inverted` with max diff <=1e-6 across all 18 runs.
- **Map parity vs archived R330 probe JSON**: 120/120 exact within 1e-7 (max |diff support error| = 8.94e-08; mean/cov diagnostics max diff 0.0). 132 unwrapped bundles (B0 + H6 tasks<5) had no archived transport block (B0 early-return / pre-onset skip); their wrapper is verified by one-hop state parity below.

**Particle design.** 2048 particles, d=64, scrambled Sobol-normal (seed 20261218), moment-matched to exact zero mean and unbiased sample covariance I (Z SHA256 `1f1f13c3d8b6bcb4...`; mean |max| 1.9e-09, cov Frobenius dev 1.4e-07). Independent reference design Z_ref (seed+1, SHA256 `88aee25e6fc1f70a...`) is used only for the design-null shape distribution and the moment-matched Gaussian reference cloud. 128 fixed unit-norm random projection directions (seed 20261219). Whitening makes the Gaussian projection idempotent on the design bank, so the identity-map moment floor is ~1e-7 instead of drifting.

**One-hop QMC parity** (153 stratified run/class/hop pairs spanning early/middle/late births and both protocols; 8 repeats of N=10000 MC draws per pair):

| QMC n | mean e_mu | p95 e_mu | mean e_cov | p95 e_cov | mean z_mu | mean z_cov | frac z<=3 (mu/cov) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 512 | 0.00991 | 0.01303 | 0.06341 | 0.09444 | 1.066 | 1.741 | 1.00 / 1.00 |
| 1024 | 0.00981 | 0.01318 | 0.04578 | 0.06311 | 1.055 | 1.269 | 1.00 / 1.00 |
| 2048 | 0.00977 | 0.01319 | 0.03939 | 0.05141 | 1.051 | 1.098 | 1.00 / 1.00 |

MC variability scale (N=10000): e_mu 0.00934, e_cov 0.03598; saved post-transport state vs MC-repeat mean z = 1.116 (mu) / 1.136 (cov). QMC 2048 parity error is ~1.05x / ~1.10x the N=10000 MC variability; all z<=3; covariance parity improves monotonically 512->2048; pre-chain diff 0.0; birth cov processing diff 0.0; zero Cholesky jitter/fallback. Full detail: `calibration/QMC_CALIBRATION_REPORT.md`.

**Design null and identity floor.** Birth-Gaussian design-null (independent reference design, 1800 classes): SW1_norm p50 0.02437, p95 0.02549, p99 0.02582; skew_dim_absmean mean 0.02838 (p99 0.03679); kurt_dim_absmean mean 0.07254 (p99 0.09005). Identity-map two-path floor across hops: d_mu <=2.3e-7, cov_fro <=1.5e-6, bures_norm <=4.2e-6 (float32 rounding), SW1_norm stays at the design baseline ~0.0244. Floor thresholds for hop>=2: d_mu 2.24e-07, cov_fro 1.52e-06, bures_norm 4.22e-06.

## 3. Results — 18 run cells

All 18 runs completed: 12,600 old-class/class-boundary rows (4,050 P0 + 8,550 P3), 57,060 readout class rows, 1,008 boundary-summary rows. Per-run files: `results/closure_moments_shape__<label>.csv`, `results/readout_class_metrics__<label>.csv`, `results/readout_boundary_summary__<label>.csv`, `results/confusion__<label>.npz`, `results/moments_full__<label>.npz` (full 64-d means and 64x64 covariances, archived server-side; SHA256 in `manifest/moments_full_manifest.json`), and `results/run_summary__<label>.json`.

### 3.1 Level A — single-pushforward non-Gaussianity (continuous cloud after A_g vs moment-matched Gaussian)

| protocol | arm | hop-1 SW1 median | hop-1 frac > null p99 | hop-1 skew | hop-1 kurt | max-hop SW1 median | max-hop frac > null p99 |
|---|---|---:|---:|---:|---:|---:|---:|
| P0 | B0-H6WEIGHT | 0.0259 | 0.544 (+-0.142) | 0.0500 | 0.0858 | 0.0404 | 1.000 |
| P0 | C016 | 0.0259 | 0.567 (+-0.126) | 0.0541 | 0.0815 | 0.0303 | 1.000 |
| P0 | C017 | 0.0260 | 0.544 (+-0.128) | 0.0534 | 0.0815 | 0.0307 | 1.000 |
| P3 | B0-H6WEIGHT | 0.0255 | 0.425 (+-0.156) | 0.0557 | 0.0867 | 0.0489 | 1.000 |
| P3 | C016 | 0.0250 | 0.256 (+-0.060) | 0.0476 | 0.0799 | 0.0387 | 1.000 |
| P3 | C017 | 0.0249 | 0.218 (+-0.026) | 0.0459 | 0.0797 | 0.0376 | 1.000 |

**Level A verdict: SUPPORTED.** In every protocol x arm cell, 21.8%–56.7% of hop-1 old classes exceed the birth-Gaussian design-null p99 (null expected rate 1%; 22x–57x enrichment), and hop-1 mean skewness exceeds the null p99 in all six cells. (A heuristic 25% threshold is met in 5/6 cells; C017/P3 is 21.8%.) Non-Gaussianity is clearly present already after a single A pushforward, and increases with hops.

### 3.2 Level B — cumulative closure-induced moment divergence (continuous vs projected path)

| protocol | arm | hop>=2 frac cov>floor | frac bures>floor | frac d_mu>floor | hop>=2 median cov_fro | median bures_norm | median d_mu |
|---|---|---:|---:|---:|---:|---:|---:|
| P0 | B0-H6WEIGHT | 1.000 | 1.000 | 1.000 | 0.0459 | 0.0332 | 0.0048 |
| P0 | C016 | 1.000 | 1.000 | 1.000 | 0.0501 | 0.0373 | 0.0030 |
| P0 | C017 | 1.000 | 1.000 | 1.000 | 0.0448 | 0.0345 | 0.0029 |
| P3 | B0-H6WEIGHT | 1.000 | 1.000 | 1.000 | 0.0738 | 0.0548 | 0.0093 |
| P3 | C016 | 1.000 | 1.000 | 1.000 | 0.0442 | 0.0390 | 0.0031 |
| P3 | C017 | 1.000 | 1.000 | 1.000 | 0.0387 | 0.0401 | 0.0030 |

At hop 1 the two paths share the same particles and have identical moments by construction (d_mu = 0, cov_fro = 0 in float32); divergence starts at hop 2 and grows with transport depth. Per-run Spearman rho(metric, hops) is 0.93–0.98 for cov_fro and 0.91–0.98 for bures_norm across all 18 runs. At the final boundary, 100% of hop>=2 classes exceed the identity floor (the 8/9 and 18/19 fractions in `level_b_final_by_cell.csv` are only because hop-1 classes are structurally 0). Median final-boundary cov_fro: B0 0.053 (P0) / 0.105 (P3); C016 0.055 / 0.054; C017 0.045 / 0.048 (floor ~1.5e-7).

**Level B verdict: SUPPORTED.** Repeated Gaussian closure produces a large, monotone-in-hops moment divergence beyond the calibrated design/MC floor. Notably, the unwrapped B0 adapter accumulates more covariance divergence than the routed H6 arms, especially on P3 (median max-hop cov_fro B0 0.23–0.27 vs C016 0.13–0.16 vs C017 0.11–0.13).

### 3.3 Level C — exact Gaussian-readout impact (synthetic feature-space diagnostics)

At the final boundary, old-class particle banks used as diagnostic queries under the **actual stored readout** (normalize -> saved `covs_inverted`) and under the **counterfactual continuous-statistics readout** (class means/covs computed from continuous-path particles, same official covariance processing/normalization). These are synthetic feature-space outcomes, **not** official validation accuracy and not substitutes for A_last/A_inc/F_last.

| protocol | arm | hit cont | hit proj | hit diff (cont-proj) | margin cont | margin proj | margin diff | frac old classes margin(cont)<margin(proj) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| P0 | B0-H6WEIGHT | 0.4573 | 0.5024 | -0.0451 | -0.0048 | 0.0038 | -0.0086 | 1.000 |
| P0 | C016 | 0.4397 | 0.4619 | -0.0222 | -0.0265 | -0.0150 | -0.0115 | 0.993 |
| P0 | C017 | 0.4195 | 0.4413 | -0.0218 | -0.0407 | -0.0282 | -0.0126 | 0.996 |
| P3 | B0-H6WEIGHT | 0.2483 | 0.3069 | -0.0586 | -0.0830 | -0.0499 | -0.0331 | 1.000 |
| P3 | C016 | 0.2658 | 0.3052 | -0.0393 | -0.1060 | -0.0778 | -0.0282 | 1.000 |
| P3 | C017 | 0.2079 | 0.2374 | -0.0294 | -0.1674 | -0.1377 | -0.0297 | 1.000 |

| protocol | arm | mean margin(cont)-margin(proj), hop 1 | hop 2 | max hop | cf-readout margin shift (cont, max hop) |
|---|---|---:|---:|---:|---:|
| P0 | B0-H6WEIGHT | -0.0021 | -0.0043 | -0.0147 | 0.0017 |
| P0 | C016 | -0.0022 | -0.0043 | -0.0221 | 0.0021 |
| P0 | C017 | -0.0023 | -0.0045 | -0.0232 | 0.0024 |
| P3 | B0-H6WEIGHT | -0.0057 | -0.0097 | -0.0436 | 0.0034 |
| P3 | C016 | -0.0043 | -0.0074 | -0.0386 | 0.0040 |
| P3 | C017 | -0.0045 | -0.0078 | -0.0405 | 0.0005 |

Under the actual stored readout, the continuous (un-projected) cloud is read systematically worse than the Gaussianized projected cloud: margin(cont)-margin(proj) is negative in 99–100% of old classes at the final boundary and grows roughly linearly with hops (e.g., P0 C016 -0.002 at hop 1 -> -0.022 at hop 9; P3 C017 -0.004 -> -0.041). Using continuous-particle statistics for the readout (`counterfactual_cont`) changes the continuous-query margin only slightly (+0.0008 to +0.0047), far smaller than the cont-vs-proj gap, so the divergence is a query-cloud geometry effect rather than a readout-parameter mismatch. Class-wise confusion top pairs are in `analysis/confusion_final_top_confusions.csv`; full aggregated final-boundary confusion matrices in `analysis/confusion_final_aggregated.npz`.

**Level C (readout divergence) verdict: SUPPORTED.** The exact Gaussian readout prefers the Gaussianized (projected) class cloud over the true continuous pushforward cloud, and the gap accumulates with transport depth.

### 3.4 Link to observed task-level forgetting (Level 3)

**Remaining-hops vs terminal accuracy (R330 arms).** In these 18 runs, terminal accuracy has only a weak relation to remaining hops: Spearman per run ranges -0.34 to +0.12 (Pearson -0.22 to +0.27), unlike the C022 R337 pattern (r=-0.951/-0.882). R330 therefore does not exhibit the C022 hop-accuracy gradient; C022's exact state snapshots are absent, so R340 cannot test that pattern directly.

**Closure discrepancy vs terminal accuracy (final boundary, old tasks).** Task-level Spearman rho(task-mean cov_fro, terminal accuracy):

| protocol | arm | cov_fro rho (mean over seeds) | seeds negative | bures rho | seeds negative | d_mu rho | seeds negative | partial rho ctrl hops |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| P0 | B0-H6WEIGHT | -0.067 (+-0.029) | 3/3 | -0.067 | 3/3 | -0.067 | 3/3 | -0.189 |
| P0 | C016 | -0.094 (+-0.019) | 3/3 | -0.033 | 2/3 | -0.094 | 3/3 | -0.197 |
| P0 | C017 | -0.078 (+-0.042) | 3/3 | -0.017 | 1/3 | -0.078 | 3/3 | -0.180 |
| P3 | B0-H6WEIGHT | 0.017 (+-0.170) | 1/3 | -0.012 | 2/3 | 0.003 | 1/3 | 0.079 |
| P3 | C016 | -0.229 (+-0.115) | 3/3 | -0.239 | 3/3 | -0.191 | 3/3 | -0.500 |
| P3 | C017 | -0.323 (+-0.097) | 3/3 | -0.354 | 3/3 | -0.288 | 3/3 | -0.281 |

Class-level (all old classes, 300-bootstrap CI in `closure_vs_terminal_accuracy_class_level.csv`) is consistent in sign but smaller in P0: C016 P0 cov_fro -0.085 (3/3 seeds negative), C017 P0 -0.068 (3/3), P3 C016 -0.237 (3/3), P3 C017 -0.336 (3/3), B0 P0 -0.083, B0 P3 -0.010. Margin change `margin(cont)-margin(proj)` correlates positively with terminal accuracy across old classes in P0/P3 (class-level rho +0.10 to +0.43), i.e., classes whose margin is more damaged by the continuous cloud have lower terminal accuracy — consistent with the readout divergence being performance-relevant, but this is still a within-run association, not a causal test.

**Paired C016-B0 / C017-B0 (terminal accuracy and closure diagnostics, per task/seed).** Canonical metrics: P0 C016 -0.297 A_last (0/3 pos) / P3 +0.743 (3/3); C017 P0 -1.567 / P3 -2.080 (0/3); F_last worsens for C017 (+1.797 P0 / +2.710 P3). Paired task-level closure deltas:

| protocol | comparison | mean delta terminal acc (pp) | delta cov_fro | delta bures | delta d_mu | corr(delta acc, delta cov_fro) per seed |
|---|---|---:|---:|---:|---:|---|
| P0 | C016-B0 | -0.297 | -0.0084 | -0.0004 | -0.0050 | [0.2, -0.15, -0.1] |
| P0 | C017-B0 | -1.567 | -0.0153 | -0.0049 | -0.0051 | [0.07, 0.15, -0.12] |
| P3 | C016-B0 | 0.743 | -0.0496 | -0.0252 | -0.0128 | [0.4, 0.52, 0.46] |
| P3 | C017-B0 | -2.080 | -0.0576 | -0.0209 | -0.0132 | [0.67, 0.7, 0.75] |

In P3 both candidates reduce closure divergence relative to B0, but the across-task correlation between delta-accuracy and delta-cov_fro is **positive** (+0.40..+0.52 for C016, +0.67..+0.75 for C017): tasks where the candidate reduced closure divergence more did **not** gain more terminal accuracy (if anything the opposite). This is opposite to the naive causal expectation and prevents claiming a robust performance link.

**Incremental information beyond the existing R330 A-support / Gaussian-mean / Gaussian-covariance diagnostics** (cluster-robust OLS by run):

| dataset | outcome | n rows / clusters | R2 base (R330+controls) | R2 +closure | delta R2 | Wald F (closure block) | cluster p |
|---|---|---:|---:|---:|---:|---:|---:|
| H6 task-boundary k>=5 (C016,C017) | accuracy at boundary k | 1290 / 12 | 0.202 | 0.472 | +0.270 | 116.47 | 6.32e-09 |
| H6 boundary-level k>=5 | mean old-task accuracy | 120 / 12 | 0.964 | 0.968 | +0.004 | 5.04 | 1.49e-02 |
| all arms boundary-level k>=5 (B0 R330 recomputed) | mean old-task accuracy | 180 / 18 | 0.960 | 0.967 | +0.007 | 6.76 | 1.90e-03 |
| H6 task-level final boundary | terminal accuracy | 168 / 12 | 0.319 | 0.484 | +0.166 | 112.19 | 7.72e-09 |
| all arms final boundary (B0 R330 recomputed) | terminal accuracy | 252 / 18 | 0.330 | 0.419 | +0.089 | 8.40 | 6.27e-04 |

The closure block adds substantial and statistically significant explained variance beyond the R330 diagnostics (terminal-accuracy delta R2 +0.166, p=7.7e-9 in H6; +0.089, p=6.3e-4 including B0). However, conditional coefficients have **mixed signs** (terminal regression: bures_norm -490 +-278, cov_fro -126 +-189, d_mu +3696 +-1326, sw1_norm +1821 +-709; R330 diagnostics also have large conditional coefficients because of collinearity), so this is predictive information from a collinear block, not a clean directional mechanism. Raw pooled Spearman with terminal accuracy is negative for all closure metrics (-0.18 to -0.27) and also for R330 support/mean diagnostics (-0.39/-0.41).

**Secondary D∘A cycle audit.** On the projected input support, `||D_g(A_g(z))-z||^2/||z||^2` is available for every hop; it decreases with hops and is strongly negatively correlated with closure divergence (rho(cycle, cov_fro) -0.51..-0.96 per cell). Adding it to the final-boundary task-level regression after closure metrics gives delta R2 +0.024 (cluster Wald p=0.0038), with negative partial rho(cycle, terminal acc | closure) in all six cells (-0.30..-0.65). It therefore carries additional statistical information, but with opposite sign to closure and strong collinearity; it remains a secondary diagnostic, not a primary hypothesis and not an optimization target.

## 4. Decision-tree verdict

- Level 1 (non-closure): **supported** — hop-1 SW1 exceeds null p99 in 21.8%–56.7% of old classes in all cells (null 1%), skewness > null p99 in all cells.
- Level 2 (accumulation): **supported** — 100% of hop>=2 rows exceed the identity-map floor for d_mu, cov_fro and bures_norm; divergence grows with hops in all 18 runs (rho 0.91–0.98).
- Level C (readout divergence): **supported** — continuous clouds are read worse than Gaussianized clouds by the exact Gaussian readout in 99–100% of old classes; gap grows with hops; counterfactual continuous-statistics readout changes little.
- Level 3 (robust performance relevance): **not supported**. Components: raw H6 task-level cov_fro direction negative in all four protocol x arm cells (3/3 seeds) and magnitude >=0.3 in P3 C017; terminal-accuracy incremental R2 significant; **but** (i) P0 magnitude is weak (~-0.08..-0.09), (ii) B0 P3 shows no negative task-level association despite the largest closure divergence, (iii) conditional regression coefficients have mixed signs (d_mu/sw1 positive), and (iv) paired P3 delta correlations are positive (closure reduction not associated with accuracy gain).

**Final R340 verdict: `readout_divergence_without_robust_terminal_link`.** The repeated-Gaussian-closure defect is real and large at the distribution/moment level and it degrades the exact Gaussian readout of old-class clouds; however, a robust link from this defect to actual old-task terminal accuracy is **not** established (weak in P0, opposite-direction paired effect in P3, no B0 P3 association, mixed-sign conditional regression). Per the taskbook decision tree this is **suggestive, not validated**; no new loss or correction is proposed by the Executor under R340. In addition, C022 state snapshots are absent, so R340 tests the general H6/BiCyc mechanism on B0/C016/C017 and cannot attribute C022's per-task margins to it.

## 5. Limitations

- **Frozen-map open-loop scope.** Both paths replay the saved A_g,k / P_A,k sequence; the continuous path does not recompute later LEBT masks, backbones or adapters from counterfactual moments. This isolates the direct repeated-projection effect under the observed map sequence, not a retrained closed-loop counterfactual.
- **Gaussian surrogate, not raw images.** The particle banks are deterministic pushforwards of the stored Gaussian surrogate, not the true raw-data old-class distribution; no old images were used for analysis or replay.
- **Finite QMC design.** 2048 particles; one-hop parity is ~1.05x (mean) and ~1.10x (covariance) of the original N=10000 MC variability, all z<=3. Hop-1 continuous and projected paths share the same particles, so their hop-1 moment difference is exactly 0 by construction; the causal divergence is from hop 2 onward. Identity-map floor is ~1e-6 or below for moments.
- **Readout diagnostics are synthetic feature-space outcomes**, not official validation accuracy and not a substitute for A_last/A_inc/F_last; they use class-balanced particle banks, not test images.
- **Statistical dependence.** Classes within a stream/task are dependent and task order is a confounder; per-run correlations, seed-level means and class-wise bootstrap intervals are reported, not pooled independent-sample p-values. The cluster-robust regression has only 12/18 clusters and collinear closure features; its delta R2 is predictive, not causal.
- **R330 diagnostics for B0** were recomputed with the exact R330 probe definition (the archived B0 probes omitted the transport block by code path); H6 tasks>=5 use the archived probe values verified to 1e-7 against recomputation.
- **C022**: no task-boundary state snapshots exist; no C022 replay was run.

## 6. Next steps (for Brain; no new candidate or loss proposed under R340)

1. **Brain mechanism-level decision.** Decide whether the readout-divergence evidence (Levels A/B/C) justifies a narrower follow-up. If yes, the natural next diagnostic is a closed-loop / retrained counterfactual (or a Gaussian-state correction test) that checks whether the readout-geometry damage actually changes terminal accuracy, with a pre-registered falsifier; this requires Brain authorization beyond R340's offline scope.
2. **Do not attribute C022's hop pattern from R330.** C022 snapshots are absent and the R330 arms do not show C022's hop-accuracy gradient. If C022-specific attribution matters, a future authorized instrumented replay would be required (not started here).
3. **Protocol sync remains pending** (80% per-task coverage gate exists on the Brain branch, not on the Executor branch); R340 did not touch protocols, registries, source algorithms or Brain branches.

## 7. Deliverable index

- `manifest/input_verification.json`, `bundle_verification.json`, `verified_input_sha256.csv`, `missing_artifacts.csv`, `c022_inventory.json`, `source_version_manifest.json`, `output_sha256_manifest.json`, `moments_full_manifest.json`
- `parity/map_parity.csv`, `parity/map_parity_summary.json`
- `calibration/qmc_design.json`, `qmc_design.npz`, `qmc_calibration.csv`, `qmc_calibration_summary.json`, `design_null_birth.csv`, `design_null_summary.json`, `design_floor_identity.csv`, `design_floor_summary.json`, `QMC_CALIBRATION_REPORT.md`
- `results/closure_moments_shape.csv`, `readout_class_metrics.csv`, `readout_boundary_summary.csv`, `sweep_all_summary.json`, per-run CSVs/JSON/npz (`confusion__*.npz`, `moments_full__*.npz` server-only)
- `analysis/class_level_analysis.csv`, `task_level_analysis.csv`, `canonical_*.csv`, `closure_vs_*.csv`, `level_*.csv`, `paired_cand_vs_b0*.csv`, `cycle_vs_closure_accuracy.csv`, `confusion_final_*.{npz,csv}`, `boundary_level_analysis.csv`, `verdict_inputs.json`
- `figures/fig1..fig7*.png`; `report_numbers.json`

All analysis scripts and 16 unit tests are in `research/r340_gaussian_closure_audit/scripts/` (16/16 tests OK on the server; offline, no training).

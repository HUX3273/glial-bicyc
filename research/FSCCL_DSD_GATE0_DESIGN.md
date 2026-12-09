# FSCCL-DSD Gate 0 — Decision-Space Drift Observability

**Protocol status:** pre-registered before extraction.  
**Date:** 2026-12-09  
**Scope:** offline historical-checkpoint analysis only. No training, optimizer step, adapter reconstruction, controller, Gate 1, or H6/PDFEM modification.

## Research question

On current-task inputs, does the drift of H6's **old-class relative Gaussian decisions** after backbone updates predict the independently measured signed old-task margin damage at 200 epoch, and does it add information beyond task index, old index, start old margin, update norm, and raw feature drift?

This is an observability audit, not a new loss or mechanism test.

## Data and checkpoints

- Stage A-2 200ep checkpoints: `/data/hxz/official_repro/BiCyc_official30_v1/runs_autoresearch/stageA2_ckpt200/s{0,1,2}`.
- 200ep is the only primary analysis: seeds `0,1,2`, new tasks `1..9`.
- Target readout: each seed's `offline_readout.json` (`margin_global`, `delta_definition = M_i(theta_jk) - M_i(theta_j0)`).
- Current-task train split only: for new task `j`, use the original Stage A-2 train split of task `j` obtained by `get_loaders(..., validation=0.1)` after the original seed. No old-task train, validation, or test images are forwarded.
- 30ep diagnostic: `stageA2_ckpt30/s0`, epochs `0,10,20,30`, `offline_readout_v2.json`; reported separately and never pooled with 200ep.

## H6 readout definition

The old-class Gaussian readout is exactly H6's Mahalanobis readout:

\[
d_c(z)=(z-\mu_c)^T\Sigma_c^{-1}(z-\mu_c),\qquad
s_c(z)=-d_c(z),\qquad
\hat y=\arg\min_c d_c(z)=\arg\max_c s_c(z).
\]

When `is_normalization=True`, both the current feature `z` and `\mu_c` are L2-normalized before the distance, exactly as `bicyc.py::eval()`. `covs_inverted` is used verbatim from the checkpoint; no covariance re-estimation, shrinkage change, or adapter reconstruction.

The old task margin target `M_{i,j,e}` is read from the existing `offline_readout.json`. It is not recomputed from old-task images. The H-TSI identity audit already reproduced the three seed readouts within `1e-6`; this audit reuses that readout identity and does not forward old-task images.

## DSD definition

For new task `j`, task-start checkpoint `j,0` supplies old classes `C_{<j}`, `means`, and `covs_inverted`. For old classes `c,d`:

\[
m_{cd}(z)=s_c(z)-s_d(z).
\]

For input `x` from the current task train split, and paired old/current models:

\[
\Delta m_{cd}^{(e)}(x)
=m_{cd}(f_{\theta_{j,e}}(x))-m_{cd}(f_{\theta_{j,0}}(x)).
\]

The old-task pair set is:

\[
\mathcal P_i^{(j)}
=\{(c,d):c<d,\ c,d\in C_{<j},\ c\in C_i\ \lor\ d\in C_i\}.
\]

With four fixed augmentation views `v=0..3`, the primary DSD is the ratio of aggregated energies:

\[
B_{i,j}=\sum_{(c,d)\in\mathcal P_i^{(j)}}\mathbb E_{x,v}\left[m_{cd}(f_{\theta_{j,0}}(x_v))^2\right],
\]

\[
N_{i,j}^{(e)}=\sum_{(c,d)\in\mathcal P_i^{(j)}}\mathbb E_{x,v}\left[\left(m_{cd}(f_{\theta_{j,e}}(x_v))
-m_{cd}(f_{\theta_{j,0}}(x_v))\right)^2\right],
\]

\[
\boxed{DSD_{i,j}^{(e)}=\frac{N_{i,j}^{(e)}}{B_{i,j}+\epsilon}},\qquad \epsilon=10^{-12}.
\]

The expectation is the empirical mean over all current-task train images and the four views. Views use the original H6 train transform, with fixed seeds:

\[
\text{view\_seed}=930000+10000\cdot\text{seed}+100\cdot j+v.
\]

The old and current model are always applied to the exact same transformed image batch. The primary DSD is computed from the ratio of the **view-aggregated** numerator and denominator, not from a post-hoc selection among per-view ratios.

The target is:

\[
Y_{i,j}=-(M_{i,j,200}-M_{i,j,0})=M_{i,j,0}-M_{i,j,200}.
\]

Thus `Y>0` means old-function damage, `Y<0` means improvement.

## Controls

Primary controls at epoch 10:

- `new_task_index = j`;
- `old_task_index = i`;
- `old_margin_start = M_{i,j,0}` from readout;
- `update_norm_10`: L2 norm of all floating model-state differences from task-start to epoch 10;
- `raw_feature_drift_10`: mean over current-task train images and four views of
  \(\|f_{\theta_{j,10}}(x)-f_{\theta_{j,0}}(x)\|_2^2/S\), on the unnormalized model feature vector, where \(S=64\).

A normalized-feature drift variant is reported as a sensitivity diagnostic only. It is not substituted for the primary raw drift control.

## Statistical models

Evaluation target: `Y` (positive damage).

Models:

1. `task_index_only`: `new_task_index`.
2. `old_index`: `new_task_index`, `old_task_index`.
3. `controls`: `new_task_index`, `old_task_index`, `old_margin_start`, `update_norm_10`, `raw_feature_drift_10`.
4. `dsd`: controls plus `dsd_10`.
5. `dsd_no_raw`: indices, start margin, update norm, `dsd_10` (secondary diagnostic; not the gate model).

The gate comparison is `dsd` versus `controls`, i.e. the incremental value of DSD after raw feature drift is already controlled.

## Gate criteria (all must pass)

### A. Direction

For each of the three seeds, Pearson and Spearman correlations between `DSD_10` and `Y` must be positive.

Report per-new-task aggregate correlations and per-old-task distributions. The primary direction test is per-seed overall correlation; epoch 20/50 are secondary and cannot replace epoch 10.

### B. Incremental held-out prediction

- LONTO: leave one new task out; fit on the other 8, predict held-out; `ΔRMSE = RMSE(controls+DSD) - RMSE(controls) < 0`.
- LOSO: leave one seed out; `ΔRMSE < 0`.
- The `dsd_10` coefficient in the full controls+DSD model must be positive.
- DSD must beat the raw-feature-drift control; `controls` already contains raw drift, so the LONTO/LOSO comparison enforces this.

`ΔR²` is reported but is not the sole criterion.

### C. Stability and uncertainty

- The positive relation is not driven by a single new task: for every leave-one-new-task-out pooled correlation (drop task `h`, retain all other tasks/seeds), Pearson and Spearman must remain positive.
- For each seed, at least `6/9` LONTO folds must have `ΔRMSE < 0`.
- Cluster bootstrap (3000 resamples, cluster = new task, retaining all old tasks/seeds within a sampled task) must give a 95% CI for the `dsd_10` coefficient that does not cross zero, with lower bound `> 0`.
- The LONTO paired `ΔRMSE` cluster-bootstrap 95% CI must be entirely below zero (upper bound `< 0`).

### D. Budget separation

The 30ep s0 diagnostic is computed and reported separately; it must not be pooled or used to rescue 200ep. 200ep remains the only basis for A/B/C.

## Verdict rule

`PASS` only if A, B, C, and D all hold. Any failure is `NO-GO`.

No post-hoc rescue is permitted: no scanning of normalization, no old-task subset selection, no threshold tuning, no changing the primary epoch, no pooling budgets, no adding seeds, no controller.

## Deliverables

`DESIGN.md`, `RUNTIME_IDENTITY.json`, `SHA256SUMS`, `code/dsd_gate0.py`, `code/aggregate_dsd.py`, `code/verify_identity.py`, required CSV/JSON results, and logs.

## Stop conditions

Stop if checkpoint identity fails, current-task split cannot be reproduced, the H6 Gaussian readout definition cannot be matched, the readout target is missing, any old-task image would be forwarded, DSD denominators are severely degenerate, or adapter reconstruction/H6 modification would be required.

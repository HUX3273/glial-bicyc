# FSCCL H-TSI Report — H6 Transport-Support Identifiability Audit

**Date:** 2026-12-09  
**Protocol:** `research/FSCCL_TRANSPORT_SUPPORT_IDENTIFIABILITY_TASKBOOK.md` (PR #22)  
**Mode:** offline checkpoint replay / information audit. No training, no optimizer step, no adapter reconstruction, no controller.

## Verdict

**H-TSI: NO-GO.**

The support geometry is well-defined, the 200ep checkpoint identity is intact, and the Stage A-2 signed-margin readout is reproduced. But the pre-registered support-separation quantity does **not** align with real old-task signed-margin damage in any of the required directions:

1. All three 200ep seeds show a **positive** association between support distance and signed old-margin damage, opposite to the hypothesized negative direction: Pearson `0.277 / 0.325 / 0.357`, Spearman `0.401 / 0.489 / 0.475`.
2. The support term adds no held-out incremental predictive power over task-index, old-index, start margin, and update norm. Leave-one-new-task-out RMSE is worse by `+0.001727`, and ΔR² is `-192.257`; leave-one-seed-out is only marginally better (`ΔRMSE = -0.000597`, `ΔR² = +0.023633`) and cannot satisfy the both-folds requirement.
3. The relation is not stable across tasks: only `5/9` LONTO folds improve, `3/3` LOSO folds improve, `6/21` per-new-task correlations are negative, and `2/9` per-old-task correlations are negative.
4. The clustered bootstrap coefficient CI includes zero: `[-0.007469, +0.078699]`. The paired LONTO ΔRMSE CI also includes zero: `[-0.001363, +0.000901]`.

Per the pre-registered gate, this closes H-TSI. It does not authorize a support loss, a transport regularizer, an adapter controller, or any new mechanism. H6 remains frozen as the performance base; PDFEM remains FAIL and unmerged; Gate 1 remains unauthorized.

## What was measured

- Stage A-2 200ep checkpoints, seeds `0/1/2`, new tasks `1..9`.
- For each `(seed, new_task, old_task)` cell: `f_old` is the task-start model; the current-task train split is passed through `f_old` only.
- Current-task adapter-input cloud is class-balanced over the 10 current classes, yielding `m_j` and `C_j`.
- Old-class Gaussian `G_c = N(mu_c, Sigma_c)` is read from the task-start checkpoint `means` and `covs`.
- Fixed regularization: `lambda_j = 1e-3 * tr(C_j) / 64`, no tuning.
- Support statistic:
  \[
  d_{c,j}=\frac{1}{64}\left[(\mu_c-m_j)^T(C_j^*)^{-1}(\mu_c-m_j)+\operatorname{tr}((C_j^*)^{-1}\Sigma_c)\right]
  \]
- Outcome: Stage A-2 signed old-margin damage `M_i(theta_j200) - M_i(theta_j0)`; negative means worse old-task separation.
- 135 cells: 3 seeds × 9 new tasks × 5 old tasks per new task.
- Controls: new-task index, old-task index, start old margin, parameter update norm.
- Held-out evaluations: leave-one-new-task-out (LONTO) and leave-one-seed-out (LOSO).
- Uncertainty: 3000 clustered bootstrap resamples over new tasks.
- Primary support cloud: one deterministic pass of the official train transform (`RandomCrop(32,padding=4)`, `RandomHorizontalFlip`, `TrivialAugmentWide`, `ToTensor`, official Normalize), with a recorded per-seed/task augmentation seed. A clean eval-transform sensitivity pass over the same train split is reported separately.

## Identity and reproduction

- 200ep checkpoint inventory: **189/189** rows match the FSCCL-72 reference manifest on both SHA256 and bytes.
- Used 200ep checkpoints: **54** task-start/task-end pairs; all present and matched.
- Gaussian inventory: complete for all used task-start checkpoints; `means`, `covs`, `covs_inverted`, `task_offset`, and `classes_in_tasks` are consistent.
- Readout reproduction: 3/3 seeds matched within `1e-6` on start margin and delta. The largest observed absolute difference was `7.26e-8` (start) and `6.92e-8` (delta).
- Actual H6 adapter weights: **not present** in any Stage A-2 task-start or task-end checkpoint. `adapter_inventory.csv` confirms zero adapter keys across all 54 used checkpoints. No adapter was retrained or reconstructed. Therefore this audit reports support-separation geometry, **not actual adapter mapping error**.
- Taskbook path note: the declared root `/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/adaptive50/runs_autoresearch/stageA2_ckpt200` does not exist; the actual sibling root `/data/hxz/official_repro/BiCyc_official30_v1/runs_autoresearch/stageA2_ckpt200` was used and is recorded in `identity_manifest.json`.

## Primary 200ep results

### Support distribution by seed

| seed | n cells | mean | median | p90 | max |
|---|---:|---:|---:|---:|---:|
| 0 | 45 | 1.4458 | 1.3281 | 1.9619 | 2.6052 |
| 1 | 45 | 1.4129 | 1.3155 | 1.9537 | 2.3761 |
| 2 | 45 | 1.4234 | 1.3126 | 2.0147 | 2.5510 |

The support statistic is finite throughout. Per-old-class values range from about `1.05` to `4.01`; the earliest new task (`j=1`, old task 0) contains the largest single-class value. These are not extreme outliers on the scale of the 64-dimensional Gaussian statistic, but they do not by themselves establish an extrapolation failure, and no post-hoc null calibration was added to the gate.

### Direction by seed

| seed | Pearson | Spearman | mean damage |
|---|---:|---:|---:|
| 0 | +0.2770 | +0.4012 | -0.05046 |
| 1 | +0.3251 | +0.4887 | -0.05056 |
| 2 | +0.3570 | +0.4750 | -0.04746 |

The sign is consistently **positive** in all three seeds. This is the opposite of the pre-registered causal direction: larger support separation is not followed by more negative old-margin damage. The association is plausibly dominated by task identity and baseline margin rather than by support extrapolation. The earliest cells mix high support with a high start margin, while later old tasks have lower support but different damage levels.

### Held-out prediction

| model | LONTO mean Pearson | LONTO mean RMSE | LONTO mean R² | LOSO mean Pearson | LOSO mean RMSE | LOSO mean R² |
|---|---:|---:|---:|---:|---:|---:|
| controls only (task/old index + start margin + update norm) | 0.3155 | 0.02451 | -7.117 | 0.7293 | 0.02494 | 0.5215 |
| + support mean | 0.4554 | 0.02624 | -199.37 | 0.7450 | 0.02435 | 0.5451 |
| Δ (support − controls) | — | **+0.001727** | **−192.257** | — | **−0.000597** | **+0.023633** |

LONTO is the decisive failure: adding support makes held-out RMSE worse and ΔR² sharply more negative. LOSO shows only a small improvement and cannot compensate. The full-support coefficient after controls is `+0.029445` (positive), with cluster bootstrap CI `[-0.007469, +0.078699]`; it is not distinguishable from zero. The start-margin coefficient is `-0.182024` and the update-norm coefficient is `-0.028944`, confirming that the controls already carry the dominant information.

### Gate criteria

| criterion | result | evidence |
|---|---|---|
| C1 direction consistent across three seeds | **FAIL** | all three Pearson/Spearman are positive, not negative |
| C2 incremental held-out power in LONTO and LOSO | **FAIL** | LONTO RMSE worse and ΔR² −192.257; LOSO only marginal |
| C3 not driven by one task/seed | **FAIL** | 5/9 LONTO folds improve; 6/21 new-task and 2/9 old-task correlations negative |
| C4 200ep primary, 30ep separate | PASS | protocol separation only; not evidence of support |
| C5 clustered uncertainty supports negative relation and RMSE gain | **FAIL** | coefficient CI `[-0.007469,+0.078699]`; ΔRMSE CI `[-0.001363,+0.000901]` |

## 30ep diagnostic (separate, never pooled)

Only seed 0 has the 30ep Stage A-2 checkpoints and readout used here (`n = 45` cells). It does not replicate the 200ep result and is reported only as a budget-specific diagnostic:

- mean support: `1.2747`; mean damage: `-0.02252`;
- Pearson `-0.2572`, Spearman `-0.00856`;
- clean-transform sensitivity: Pearson `-0.2578`, Spearman `-0.04058`.

The 30ep sign is weakly negative while the 200ep sign is positive. This is another reason not to fit a pooled predictor or tune a threshold after seeing the result. The pre-registered rule forbids using 30ep to rescue 200ep.

## Clean-transform sensitivity

The clean eval-transform pass over the same current-task train split gives support means `1.4905 / 1.4437 / 1.4811`, and support-damage Pearson `0.2612 / 0.2968 / 0.3661` for seeds 0/1/2. The conclusion is unchanged: primary and clean sensitivity both show a positive, non-predictive association. The clean pass is a sensitivity check, not an alternative primary result.

## Interpretation and boundary

- The audit does **not** show that H6's old Gaussians are far outside the adapter-input support in a way that produces measurable old-task damage. It also does not show the reverse; the support statistic is a proxy with no calibrated error metric.
- The failure is not “the support statistic is negative but significant in the wrong direction.” It is stronger: the pre-registered direction is absent, the incremental held-out signal is absent, and the cluster interval includes zero.
- Because the real `adapter_module` weights were never persisted, no statement about actual adapter map error is valid. Any future claim about adapter error requires a checkpoint contract that stores the adapter state or an explicitly authorized reconstruction with the original RNG/data-order contract. Neither was done here.
- This audit does not retry ECAF-R's Gaussian support loss or ECAF-R2's W2 transport objective. It tested identifiability first; that test failed. A support loss or transport regularizer would repeat a failed route and is prohibited by the taskbook.
- H6 remains unchanged. PDFEM remains FAIL; its threshold, Gate 1, and PR #21 status are unchanged.

## Artifacts

- `identity_manifest.json` — root resolution, source/data/checkpoint identity, adapter inventory, readout reproduction, stop-condition status.
- `support_geometry.csv` — 1350 old-class rows (primary augmented pass).
- `support_geometry_oldtask.csv` — 135 old-task aggregate rows.
- `support_newtask.csv` — 27 new-task aggregate rows.
- `support_geometry_clean_sensitivity.csv` and `support_geometry_clean_oldtask_sensitivity.csv` — clean eval-transform sensitivity.
- `support_geometry_30ep.csv`, `support_geometry_oldtask_30ep.csv`, `support_geometry_clean_sensitivity_30ep.csv` — separate 30ep diagnostic.
- `damage_alignment.csv` — 135 200ep cells with support, start margin, update norm, and signed damage at all readout epochs.
- `damage_alignment_30ep.csv` — 45 separate 30ep cells.
- `summary.json` / `summary_auto.md` — machine-readable statistics and auto summary.
- `tables/model_folds.csv`, `tables/model_summary.csv`, `tables/heldout_delta.csv`, `tables/model_coefficients.csv`, `tables/bootstrap.csv`, `tables/direction_by_seed.csv`, `tables/direction_by_newtask.csv`, `tables/direction_by_oldtask.csv`, `tables/direction_by_interval.csv`, `tables/heldout_predictions_lonto.csv`, `tables/heldout_predictions_loso.csv` — held-out and uncertainty tables.
- `tables/checkpoint_identity.csv`, `tables/gaussian_inventory.csv`, `tables/adapter_inventory.csv`, `tables/readout_identity.csv`, `tables/readout_reproduction.csv`, `tables/split_identity.csv` — identity audit.
- `logs/build_stdout.txt`, `logs/build_stderr.txt`, `logs/build_exit.txt`, `logs/stats_stdout.txt`, `logs/stats_stderr.txt`, `logs/stats_exit.txt` — execution evidence.
- `code/htsi_analysis.py`, `code/htsi_stats.py` — analysis and statistics scripts.
- `SHA256SUMS` — checksums for the delivered artifact set.

**Final decision:** NO-GO for H-TSI. Return the result to Brain; do not open FSCCL-74, a controller, or a new mechanism family from this audit.

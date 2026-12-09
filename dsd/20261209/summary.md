# FSCCL-DSD Gate 0 Report — Decision-Space Drift Observability

**Date:** 2026-12-09  
**Protocol:** `DESIGN.md` (pre-registered before extraction)  
**Mode:** offline historical-checkpoint analysis. No training, optimizer step, adapter reconstruction, controller, Gate 1, or H6/PDFEM modification.

## Verdict

**FSCCL-DSD Gate 0: NO-GO.**

The pre-registered DSD quantity is real and finite, and it shows a consistent positive association with independently measured old-task signed-margin damage. But the association does **not** provide incremental held-out predictive power beyond the controls, and the required stability/uncertainty criteria fail.

| gate | result | decisive evidence |
|---|---|---|
| A. Direction | **PASS** | all three 200ep seeds have positive Pearson and Spearman: `0.643/0.690`, `0.528/0.454`, `0.534/0.443` |
| B. Incremental held-out prediction | **FAIL** | LONTO `ΔRMSE = +0.001157` (DSD worse); LOSO `ΔRMSE = -0.000160` (negligible); full DSD coefficient is positive but not sufficient alone |
| C. Stability and uncertainty | **FAIL** | `4/9` LONTO folds improve in each seed; DSD coefficient cluster-bootstrap CI `[-0.098352, +0.298911]` includes zero; LONTO ΔRMSE CI `[-0.000250, +0.002988]` includes zero |
| D. Budget separation | PASS (protocol only) | 30ep s0 computed and reported separately; it does not rescue 200ep |

The strong in-sample direction is not a new information channel. `DSD_10` correlates with the raw feature-drift control at `r = 0.909`; its apparent relation is largely the same signal as feature drift, and adding it to controls worsens leave-one-new-task-out prediction. The correct decision is to close DSD, not to turn it into a controller or a new mechanism family.

## What was measured

For each Stage A-2 200ep checkpoint pair:

- `f_{θ_{j,0}}`: task-start model, which supplies old-class `means` and `covs_inverted`;
- `f_{θ_{j,e}}`: current model at epoch `e`;
- `x`: only the current task's train split, four fixed augmentation views;
- old-class score `s_c(z) = -d_c(z)` with H6's exact Mahalanobis distance;
- relative decision margin `m_cd(z) = s_c(z) - s_d(z)`;
- DSD is the ratio of view-aggregated energies:

\[
DSD_{i,j}^{(e)}=\frac{\sum_{(c,d)\in P_i^{(j)}}\mathbb E_{x,v}\left[(m_{cd}(f_{\theta_{j,e}}(x_v))-m_{cd}(f_{\theta_{j,0}}(x_v)))^2\right]}
{\sum_{(c,d)\in P_i^{(j)}}\mathbb E_{x,v}\left[m_{cd}(f_{\theta_{j,0}}(x_v))^2\right]+10^{-12}}.
\]

The target is the independent Stage A-2 readout:

\[
Y_{i,j}=M_{i,j,0}-M_{i,j,200},
\]

so `Y > 0` means old-function damage. `M` is inherited from `offline_readout.json`; no old-task image was forwarded or used to recompute the target.

Primary analysis: epochs `10`, seeds `0/1/2`, new tasks `1..9`, `135` cells. Secondary epochs `20/50` are reported but were not used to replace epoch 10. Views use seeds `930000 + 10000*seed + 100*j + v`, `v=0..3`; old/current models always receive the exact same view.

## Data and identity

- 200ep checkpoints: **135/135** rows match the prior FSCCL-72 reference manifest on SHA256 and bytes.
- Current-task split: `30` split rows (3 seeds × 10 tasks) match the H-TSI split audit; current-task train is `4500` images, `450` per class.
- Data identity: CIFAR-100 train SHA256 `735e79b04f092ca3d2e6d07f368c0a7d70d48c48d28865950cc24454cf45129b`; test SHA256 `4b67687d9933c4db8f0831104447f15b93774f4f464bd0516f0f0f2ac83b7864`.
- Readout identity: all three seed readout files match the H-TSI identity; reproduction is inherited, not repeated by forwarding old-task images.
- 30ep: seed 0, epochs `0/10/20/30`, `36` checkpoint rows recorded. There is no external manifest for the 30ep epoch-30 files; their SHA256 and bytes are recorded in `results/CHECKPOINT_AUDIT.csv`, and they are not mixed into 200ep.
- Real H6 adapter weights: **not present** in Stage A-2 checkpoints. DSD does not require the adapter; no adapter was trained or reconstructed.
- The extraction used only `loaders[seed][0][new_task].dataset`; no old-task image forward was executed. The official split construction is recorded in the identity audit.

## Primary results

### DSD distribution and in-sample direction

Primary `DSD_10` spans `0.0500` to `0.3378` (median `0.2380`, mean `0.2090`). The denominator is nowhere degenerate: minimum `1.2038e5`, median `1.2157e6`.

| seed | n | Pearson(DSD10, Y) | Spearman | mean DSD | mean damage |
|---|---:|---:|---:|---:|---:|
| 0 | 45 | +0.6428 | +0.6903 | 0.2142 | 0.05046 |
| 1 | 45 | +0.5284 | +0.4544 | 0.2071 | 0.05056 |
| 2 | 45 | +0.5341 | +0.4433 | 0.2058 | 0.04746 |

All six required directions are positive, so Gate A passes. This is a genuine in-sample association, not the opposite direction seen in H-TSI.

Secondary epochs are reported only for diagnosis: Pearson at epoch 20 is `0.742/0.623/0.561`; at epoch 50 it is `0.768/0.652/0.602` for seeds 0/1/2. The primary epoch remains 10; the later values are not used to rescue or replace it.

### Held-out prediction

| model | LONTO Pearson | LONTO RMSE | LONTO R² | LOSO Pearson | LOSO RMSE | LOSO R² |
|---|---:|---:|---:|---:|---:|---:|
| controls only | 0.5123 | 0.032481 | 0.1964 | 0.7113 | 0.025469 | 0.5059 |
| controls + DSD | 0.4677 | 0.033638 | 0.1381 | 0.7156 | 0.025309 | 0.5121 |
| Δ (DSD − controls) | — | **+0.001157** | **−0.058273** | — | **−0.000160** | **+0.006191** |

LONTO is decisive: adding DSD makes held-out RMSE worse, not better. LOSO improves by only `0.000160`, far too small to compensate. The full controls+DSD model gives DSD coefficient `+0.109746`; the raw-drift coefficient flips to `-0.039975`, consistent with collinearity rather than an independent DSD channel.

`DSD_10` vs raw feature drift has `Pearson = 0.909` across all 135 cells. `DSD_10` vs update norm is only `0.121`. The DSD signal is therefore mostly a re-expression of raw feature drift, which already is in the controls.

### Stability and uncertainty

- LONTO folds improving: seed 0 `4/9`, seed 1 `4/9`, seed 2 `4/9`; each seed fails the required `≥6/9`.
- Drop-one-new-task pooled correlations remain positive (Pearson range `0.496–0.679`, Spearman `0.436–0.618`), but this alone cannot satisfy the gate.
- DSD coefficient cluster bootstrap (3000 resamples, cluster = new task): `CI [-0.098352, +0.298911]`; crosses zero.
- LONTO paired ΔRMSE bootstrap: `CI [-0.000250, +0.002988]`; includes zero, not entirely below zero.
- Per-new-task correlations are not uniformly positive: `9/21` Pearson and `10/21` Spearman are negative; some cells have very small `n` and are descriptive only.
- Per-old-task correlations range from `-0.403` (old task 6) to `+0.834` (old task 3), so the relation is not stable across old tasks.

## 30ep diagnostic (separate, not pooled)

Only seed 0 has the 30ep Stage A-2 checkpoints/readout used here (`45` cells):

- mean DSD `0.1870`, mean damage `0.02252`;
- Pearson `0.8150`, Spearman `0.5971`;
- this is a budget-specific diagnostic only; no 200ep conclusion is changed, and no 30ep result is used to rescue 200ep.

## Interpretation and boundary

- DSD is a well-defined, H6-native observable: it uses the actual old Gaussian readout, actual checkpoint pairs, and current-task inputs. It is not a gradient proxy or a re-estimated adapter.
- The audit does **not** show that old decision structure is irrelevant to damage. It shows the opposite in-sample: higher DSD is associated with more damage.
- The audit **does** show that this association is not an incremental held-out predictor once task/old index, start margin, update norm, and raw feature drift are controlled. The near-perfect DSD/raw-drift correlation explains why.
- Therefore DSD cannot be promoted to a controller or a new mechanism family. H6 remains the frozen performance base; PDFEM remains FAIL and unmerged; Gate 1 remains unauthorized.
- No evidence here authorizes a DSD loss, a decision-preserving regularizer, or a modification of `bicyc.py`. If a future mechanism is considered, it needs a different information source or a stronger causal design, not another transformation of the same feature-drift signal.

## Artifacts

- `DESIGN.md` — pre-registered DSD protocol.
- `RUNTIME_IDENTITY.json`, `identity_manifest.json` — identity status, 200ep checkpoint audit, split/readout identity, DSD provenance.
- `FINAL_AUDIT.json`, `logs/final_audit.log` — file-level audit: `PROCEED`, `405` 200ep DSD rows, `135` 30ep rows, no degenerate denominators.
- `results/DSD_ALL.csv` — 405 rows (135 cells × epochs 10/20/50).
- `results/DSD_ALL_30EP.csv` — 135 separate 30ep rows.
- `results/DSD_INTERVAL_SUMMARY.csv`, `DSD_INTERVAL_SUMMARY_30EP.csv` — interval drift diagnostics.
- `results/DSD_TASK_SUMMARY.csv`, `DSD_TASK_SUMMARY_30EP.csv` — task-level aggregates.
- `results/OLD_MARGIN_TARGETS.csv`, `OLD_MARGIN_TARGETS_30EP.csv` — target definitions.
- `results/CONTROL_FEATURES.csv`, `CONTROL_FEATURES_30EP.csv` — controls.
- `results/LONTO_METRICS.csv`, `LOSO_METRICS.csv`, `MODEL_FOLDS.csv`, `MODEL_COEFFICIENTS.csv`, `CLUSTER_BOOTSTRAP.csv` — held-out and uncertainty statistics.
- `results/DIRECTION_BY_SEED.csv`, `DIRECTION_BY_SEED_EPOCH20_50.csv`, `DIRECTION_BY_NEWTASK.csv`, `DIRECTION_BY_OLDTASK.csv`, `DIRECTION_DROP_NEWTASK.csv`, `DIRECTION_30EP_S0.csv` — direction diagnostics.
- `results/GATE_SUMMARY.json`, `GATE_SUMMARY.csv` — machine-readable gate and verdict.
- `figures/fig_dsd_vs_damage.png`, `fig_lonto_delta.png` — descriptive figures.
- `code/dsd_gate0.py`, `aggregate_dsd.py`, `verify_identity.py`, `final_audit.py`, `finalize_identity.py`, `make_figures.py` — analysis code.
- `logs/identity.log`, `logs/extraction.log`, `logs/aggregation.log`, `logs/final_audit.log` — execution evidence.
- `SHA256SUMS` — checksums for the delivered artifact set.

**Final decision:** NO-GO for FSCCL-DSD Gate 0. Return to Brain; do not open FSCCL-74, a DSD controller, or a new mechanism family from this audit.

# R1-FULL — Official BiCyC full-budget reproduction and T05 matched full-budget evaluation

**Status:** completed 2026-12-01; 5/5 OFFICIAL and 5/5 T05 valid, 55/55 points each. See `RESULTS.md` and `BRAIN_RECEIPT.md`.
**Branch:** full-budget-repro-v1  
**Official source:** HXuSz11/BiCyc_ICLR2026, commit 73c9717621cfdb9d47d2a07b74809b1c2156a046.

## Purpose and order

Run two experiments sequentially, using the same CIFAR-100 files, upstream data pipeline, class order, task split, runtime, evaluation code, and five paired seeds:

1. **OFFICIAL:** upstream BiCyC configuration and unchanged official BiCyC implementation.
2. **T05:** current best LEBT+APG/T05 configuration, with the same full training budget and data protocol.

The launcher completes and validates all five OFFICIAL runs before it is allowed to start T05. A failed run, incorrect saved argument, missing diagnostic, or incomplete accuracy matrix stops the pipeline.

### One explicit correction to the upstream launch shell

The upstream shell loops over SEED=0..4 for experiment names but does not pass --seed "$SEED". main_incremental.py therefore defaults every repetition to seed 0. This package explicitly passes --seed 0,1,2,3,4 to implement the intended five-seed evaluation and to pair each T05 run with its official counterpart. This is documented rather than silently running five copies of seed 0.

Historical crop+flip 30-epoch results and earlier lambda_bi=1 runs are not pooled with this experiment.

## Shared frozen protocol

| Item | Value |
|---|---|
| Dataset | CIFAR-100 / cifar100_icarl |
| Incremental split | 10 tasks × 10 classes |
| Class order | upstream dataset_config.py |
| Network | upstream BiCyC ResNet18, 64-D representation |
| Backbone budget | 200 epochs per task |
| Adapter budget | upstream nepochs // 2 = 100 epochs after each task t>0 |
| Batch size | 256 |
| Optimizer | upstream SGD, momentum 0.9 |
| Learning rates | backbone 0.01; adapter 0.01; base lr 0.1 |
| Weight decay / clipping | 5e-4 / 1.0 |
| Rotation / normalization | enabled / enabled |
| Augmentation | exact upstream CIFAR transform including TrivialAugmentWide |
| Validation | upstream 10% training validation split; test set is never validation |
| Evaluation | upstream test loader; raw acc_tag task-by-task matrix |
| Seeds | 0, 1, 2, 3, 4; paired by seed |
| Exemplars | none |
| Model selection | no best-checkpoint selection; final task-end metrics |

The upstream main_incremental.py sets validation=0.1 unless --use-test-as-val is passed. The upstream shell does not pass that flag. Each 5,000-image task therefore has 4,500 training images after the per-class validation split. With batch size 256 and drop_last=True, this is 17 batches per epoch.

The APG source comment saying 5,000 images / 19 batches applies to the zero-validation path and is stale for the upstream launch shell. T05 APG initialization derives its horizon from the actual loader and must report 17 batches/epoch and 3,400 nominal updates/task at 200 epochs. The runner rejects any other value. Task-0 rotation expansion remains handled by the existing code.

## OFFICIAL method configuration

Approach: bicyc.

- lamb=5; lambda_bi=5 (both explicitly set in the upstream shell).
- lambda_cycle=2.
- pair_preserve=true; lambda_pair=0.05.
- alpha=1; beta=1.
- All shared protocol values above.

The official core files are not patched. The runner verifies the upstream implementation against the frozen code hashes before launching.

## T05 method configuration

Approach: bicyc_lebt_apg. This preserves the current best T05 method rather than introducing the pending R1-S7 changes.

- lamb=1.0; base lambda_bi=2.95; lambda_cycle=2.
- Task multipliers: 0.339 for tasks 0–4; 1.0339 for tasks 5–9.
- Task 0 returns before distillation, so its effective distillation weight is zero. Tasks 1–4 use effective lambda_bi≈1.00005; tasks 5–9 use lambda_bi≈3.05.
- pair_preserve=true; lambda_pair=0.05; alpha=1; anti-collapse beta=1.
- LEBT starts at task 5; APG routing starts at task 5.
- APG beta=1.0; free_gain=0.5; top_k=43; one-task horizon; refresh=10.
- APG blend=0.25; old projection=0.75; old mix=0.75; old K=16.
- GLIA_GLIAL=off. This is the current T05 performance configuration, not an autonomous astrocyte-feedback mechanism.

T05 differs from official BiCyC in the lambda schedule and added LEBT/APG operators. This is a same-data, same-budget, same-seed method comparison, not a single-variable ablation and not proof that APG alone causes a gain.

## Data integrity

CIFAR100_ROOT must contain cifar-100-python/train and cifar-100-python/test. The launcher checks the canonical MD5 values:

- train: 16019d7e3df5f24257cddd939b257f8d
- test: f0ef6b0ae62326f3e7ffdfab6717acfc

No data file is rewritten, regenerated, reordered, or augmented in place. Both phases use the same root and exact same files. A hash mismatch aborts before training.

## Code integrity

The runner pins the entire committed src/ tree at Git tree SHA 1cd31939d51b4733f4c7b15c71537ae6e3eabd86, freezing every imported training, dataset, model, and logger module. It also verifies these upstream core files using frozen MD5 and Git blob hashes:

- src/approach/bicyc.py
- src/main_incremental.py
- src/datasets/data_loader.py
- src/datasets/dataset_config.py
- src/approach/models/resnet18.py
- src/utils.py
- src/approach/__init__.py

The upstream core files were content-compared against the pinned upstream repository during preparation; the algorithm and data-loader files were byte-identical. T05 plugin files are separately pinned by Git blob SHA. Any source mismatch or dirty Git working tree aborts the run. The only runtime data adjustment is setting dataset_config's CIFAR root to CIFAR100_ROOT; no algorithm file is patched.

## Run

From repository root, adjust only Python environment, library path, CIFAR root, and available GPU IDs if needed:

PYTHON_BIN=/home/hxz/miniconda3/envs/jittor_env/bin/python
LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib
CIFAR100_ROOT=/data/hxz/official_repro/BiCyc_btapg_r1s/data/cifar100
GPU_IDS="2 3 4 5"
bash scripts/full_budget/launch_full_budget.sh

The launcher runs OFFICIAL seeds 0–4 first, with at most one process per listed GPU. It validates each run's saved arguments and all 55 test-matrix entries. Only after all five pass does it launch T05 seeds 0–4 using the same GPU pool and data root.

First run a real device/data/source preflight without training:

PREFLIGHT_ONLY=1 bash scripts/full_budget/launch_full_budget.sh

This verifies the pinned source tree, CIFAR hashes, Python/PyTorch/CUDA runtime, GPU IDs, and writes `preflight.json` plus `launch_preview.json`. It launches no training. Fix only device paths/GPU IDs if it fails, then run the complete pipeline. `DRY_RUN=1` is only a shell-variable display and is not a substitute for the real preflight.

Separate phases:
- PHASE=official bash scripts/full_budget/launch_full_budget.sh
- PHASE=t05 bash scripts/full_budget/launch_full_budget.sh

T05-only mode refuses to start unless all five OFFICIAL runs exist and pass validation. It also requires an exact match with the OFFICIAL preflight manifest (repository/source hashes, data hashes and root, Python executable, LD_LIBRARY_PATH, runtime, GPU IDs, seeds, and budget), so changing the dataset or environment between phases is rejected. Use a fresh RESULTS_ROOT for a new full rerun; existing run directories are never overwritten or appended.

## Outputs and acceptance

Default output root: /data/hxz/official_repro/full_budget_repro_v1/

- official/: five official BiCyC runs and metadata.
- t05/: five T05 runs, APG/LEBT diagnostics, and metadata.
- preflight.json: repository commit/branch, code hashes, data hashes, runtime and device information.
- summary.json: all per-seed metrics, method means, and paired T05-minus-OFFICIAL differences.

A run is accepted only if:
1. process exit code is zero;
2. saved arguments match method, seed, 200 epochs, 10 tasks, batch size 256, lambda values, and pair-preservation settings;
3. raw test acc_tag contains exactly 55 unique (task, class-task) points;
4. T05 APG diagnostics report 200 epochs, 17 batches/epoch, 3,400 updates/task, beta 1.0, and top_k 43;
5. T05 LEBT diagnostics exist;
6. no partial or failed run enters the summary.

Primary metrics:
- A_inc: average over tasks of mean accuracy over all classes seen at each task.
- A_last: mean accuracy over all 10 classes after task 9.
- Forget: mean over tasks 0–8 of (maximum accuracy observed after that task minus final accuracy).

Also report cur9, task0, every task-level accuracy, and the complete 55-point matrix. Report means and paired per-seed differences; never select the best seed.

## Interpretation

A positive T05 result supports its full-budget performance under the upstream protocol; it does not isolate APG, LEBT, or the lambda schedule as the sole cause. A negative result means the earlier 30-epoch T05 advantage did not transfer to this full-budget/upstream-augmentation setting; it does not invalidate the earlier result under its own crop+flip protocol. Do not mix these new results with historical crop+flip lambda_bi=1 baselines.

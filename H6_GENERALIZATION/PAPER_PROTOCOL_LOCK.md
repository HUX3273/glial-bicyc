# BiCyc paper protocol lock — executor handoff

This document separates (A) protocols actually reported by the ICLR 2026 paper, (B) details fixed by the public BiCyc repository, and (C) unresolved details that must not be guessed. It is the protocol source of truth for H6-Generalization.

## 1. Main benchmark matrix: all eight reported cells

| ID | Dataset | Classes | Tasks | Classes/task | Backbone initialization | Main backbone training | Batch | Reported runs |
|---|---|---:|---:|---:|---|---|---:|---:|
| C10 | CIFAR-100 | 100 | 10 | 10 | ResNet-18 from scratch | 200 epochs/task | 256 | 5 |
| C20 | CIFAR-100 | 100 | 20 | 5 | ResNet-18 from scratch | 200 epochs/task | 256 | 5 |
| T10 | TinyImageNet | 200 | 10 | 20 | ResNet-18 from scratch | 200 epochs/task | 256 | 5 |
| T20 | TinyImageNet | 200 | 20 | 10 | ResNet-18 from scratch | 200 epochs/task | 256 | 5 |
| I10 | ImageNet-100 | 100 | 10 | 10 | ResNet-18 from scratch | 200 epochs/task | 256 | 5 |
| I20 | ImageNet-100 | 100 | 20 | 5 | ResNet-18 from scratch | 200 epochs/task | 256 | 5 |
| B10 | CUB-200 | 200 | 10 | 20 | ImageNet-pretrained ResNet-18 | Backbone epoch count not separately stated; 200 is AdaGauss-code inherited | 256 per paper footnote | 5 |
| B20 | CUB-200 | 200 | 20 | 10 | ImageNet-pretrained ResNet-18 | Backbone epoch count not separately stated; 200 is AdaGauss-code inherited | 256 per paper footnote | 5 |

All eight cells use exemplar-free class-incremental learning: each class is assigned to exactly one task, no raw samples from prior tasks are replayed, and evaluation has no task identifier. The paper's test batch size is 512 and test-time augmentation is disabled.

## 2. Optimization and BiCyc settings

### From-scratch cells (C10/C20/T10/T20/I10/I20)

- ResNet-18; SGD.
- Initial backbone LR 0.1; weight decay 5e-4.
- Backbone LR decays ×0.1 at epochs 60, 120, 180.
- Batch size 256.
- Main-paper loss weights: lambda_bi=5, lambda_cyc=1.
- Anti-collapse alpha default 1.
- After Stage I: adapter-only fine-tuning for 30 epochs, SGD, LR 0.01, weight decay 5e-4.
- Other inherited settings are from AdaGauss, including prototype storage/sampling; do not silently treat these as fully specified in the paper text.

### CUB cells (B10/B20)

- ImageNet-pretrained ResNet-18.
- Backbone LR 0.01; heads LR 0.1.
- Distiller and adapter LR 0.05; weight decay 1e-4.
- Batch 256 is the paper's explicit footnote; AdaGauss's public CUB scripts use 128 and must not override the BiCyc paper.
- Paper does not explicitly state CUB backbone epochs. AdaGauss scripts use 200 epochs; mark that as inherited reconstruction, not a paper-stated fact.
- Exact five seed IDs and the BiCyc CUB launch commands are not public.

### Public BiCyc CIFAR/Tiny scripts versus paper text

The official BiCyc repo contains exactly these main launch scripts:
- `scripts/cifar-10x10.sh`
- `scripts/cifar-20x5.sh`
- `scripts/tiny-10x20.sh`
- `scripts/tiny-20x10.sh`

All four use seeds 0–4, 200 epochs/task, batch 256, ResNet-18, CE, Bayesian classifier, S=64, lamb=5, LR=0.1, weight decay 5e-4, normalize, rotation, projected_bi, lambda-bi=5, lambda-cycle=2, pair-preserve, lambda-pair=0.05.

**Unresolved but material discrepancy:** the paper's main text states lambda_cyc=1, while all four official BiCyc launch scripts set lambda-cycle=2. The scripts also activate pair-preserve at 0.05, which is not mentioned in the short paper hyperparameter sentence. Preserve both identities. For reproduction of the published repository baseline, use the script value 2 and pair-preserve=0.05; for a paper-text sensitivity replication, separately record lambda_cyc=1. Do not mix the two under one label.

## 3. Dataset identity, transforms and task order from official code

| Dataset | Official split / exact transforms | Task order |
|---|---|---|
| CIFAR-100 | 50,000 train / 10,000 test; train: `RandomCrop(32,padding=4)`, `RandomHorizontalFlip`, `TrivialAugmentWide(BILINEAR)`, tensor, CIFAR mean/std; test: tensor + same normalization | `cifar100_icarl` has a fixed iCaRL order in dataset_config; not shuffled by run seed |
| TinyImageNet | 100,000 train / 10,000 validation; train: `RandomCrop(64,padding=8)`, `RandomHorizontalFlip`, tensor, ImageNet mean/std; test: tensor + same normalization | `class_order=None`, `shuffle_classes=True`; active `memory_dataset.get_data` shuffles 200 class IDs with the run's NumPy RNG; order differs by seed; the official loader hard-codes data root `/data/hx5239` |
| ImageNet-100 | 130,000 train / 5,000 validation; train: `RandomResizedCrop(224)`, `RandomHorizontalFlip`, tensor, ImageNet mean/std; test: `Resize(256)`, `CenterCrop(224)`, tensor, same normalization | Active loader is `imagenet_subset_kaggle`; fixed 100-synset `lbl_order` and `class_order=range(100)`; no official BiCyc launch script |
| CUB-200 | 5,994 train / 5,794 test; train: `RandomResizedCrop(224)`, `RandomHorizontalFlip`, tensor, ImageNet mean/std; test: `Resize(256)`, `CenterCrop(224)`, tensor, same normalization | sequential 0–199; `shuffle_classes=False`; no official BiCyc launch script |

TinyImageNet's public AdaGauss comparison numbers used the first 100 classes of the 200-class dataset. The BiCyc paper explicitly reports corrected results using balanced partitions over all 200 classes. Any reproduction must use all 200 classes.

For ImageNet-100, the public BiCyc code's active loader branch and 100-synset list must be used. Do not substitute the separate `imagenet_subset` dataset-config entry without proving it is the active branch.

## 4. Metrics: match the paper, not a convenient summary field

For K tasks and class count |C_i|:
- A_last = class-count-weighted final task accuracy.
- A_inc = arithmetic mean of A_last evaluated after each incremental step.
- Per-task forgetting f_i = max over all observed steps j≤K of a_i^(j), minus final a_i^(K), clipped at zero.
- F_last = class-count-weighted mean of f_i across all K tasks, including the final task's zero forgetting term.

Therefore:
- For equal-size task splits, F_last = (K−1)/K × mean forgetting over old tasks if the old-task mean excludes the final task.
- A raw F9/F19 old-task-only mean is not numerically identical to paper F_last.
- Always report both the paper-matched class-weighted F_last and an explicitly labeled old-task-only F_old (F9 for T10, F19 for T20) when comparing with the FSCCL-76 historical reports.
- A_inc is not final average accuracy; it is the mean of the cumulative class-weighted A_last values over incremental steps.

The paper additionally reports:
1. Prototype mean drift (mu-L2), class-wise.
2. Covariance drift (Frobenius norm), class-wise.
3. Symmetric KL between stored Gaussian prototypes and test-distribution Gaussian estimates.
4. AD-%: fraction of singular values of the least-squares composed adapter-distiller map AD in [0.9,1.1].
5. CIFAR-100 T10 diagnostics: task-0 prototype/covariance drift over steps; per-task/per-step accuracy heatmaps; t-SNE snapshots after tasks 0,3,6,9.

These are diagnostics, not extra benchmark task protocols.

## 5. Every paper ablation / supplementary experiment

| ID | Scope | Experimental change / output |
|---|---|---|
| Main Tables 1–3 | All eight dataset × task-count cells | Main accuracy and forgetting comparisons |
| Table 4 | CIFAR-100 T10/T20 | Factorial on/off of L_bi and L_cyc (four combinations) |
| Table 5a | CIFAR-100 T10/T20 | Direct projection vs. +30-epoch post-training adapter fine-tuning |
| Table 5b | CIFAR-100 T10/T20 | Linear, default MLP, cross-attention, sparse MoE adapter/distiller |
| Table 6 | CIFAR-100 T10/T20 | Sensitivity: lambda_bi in {0,0.5,1,5,10}; lambda_cyc in {0,0.5,1,2}; alpha in {0,0.5,1,2}; reported rows are a selected grid, not the full Cartesian product |
| Table 7 | CIFAR-100 T10/T20 | Bayesian/Mahalanobis prototype classifier vs. Gaussian-sampling linear classifier |
| Figures 3–6 | CIFAR-100 T10 | Fig.3 per-step/per-task accuracy heatmaps vs AdaGauss/EFC/LDC; Fig.4 SymKL of transported vs test-distribution Gaussians; Fig.5 AD-% near-isometry; Fig.6 oracle prototype drift after task 9 (offline diagnostic only; never an algorithm input) |
| Figures 7–8 | CIFAR-100 T10 | Task-0 prototype/covariance drift; t-SNE after tasks 0,3,6,9 |
| Appendix A.3.3 | Main benchmark cells / class-wise diagnostics | mu-L2, covariance Frobenius, SymKL; mean and population std over class set |
| Appendix A.3.4 | Main benchmark cells / new-task validation split | AD-% in [0.9,1.1] from least-squares surrogate maps |
| Appendix A.5.2 | Fixed subset of CIFAR-100 T10 classes | Gaussianity visualization using t-SNE and Gaussian ellipses |
| Section 4.7 | Shared S=64 configuration | Parameter overhead: 512→64 reduction, two-layer MLP maps with width 32S; second MLP adds 264,256 parameters, about 2.4% over an ~11M ResNet-18 |

### Published numerical anchors — reuse, do not rerun the paper tables

The following are the paper's five-run mean±std values. They are comparison anchors, not new H6 runs.

**Main benchmark results (Tables 1–3):**

| Dataset | Split | A_last | A_inc | F_last |
|---|---|---:|---:|---:|
| CIFAR-100 | T10 | 50.6±0.9 | 63.2±1.3 | 13.5±1.3 |
| CIFAR-100 | T20 | 41.5±1.1 | 56.5±1.3 | 16.6±0.9 |
| TinyImageNet | T10 | 35.4±0.8 | 49.1±1.4 | 12.0±0.9 |
| TinyImageNet | T20 | 30.2±1.1 | 44.2±1.3 | 18.9±1.1 |
| ImageNet-100 | T10 | 52.7±0.9 | 66.8±1.4 | 18.2±1.6 |
| ImageNet-100 | T20 | 43.8±1.4 | 58.2±1.8 | 20.8±1.4 |
| CUB-200 | T10 | 53.7±0.7 | 64.0±0.8 | 11.3±0.9 |
| CUB-200 | T20 | 43.7±1.4 | 55.9±1.2 | 17.5±1.3 |

**Table 4 — BiCyc loss contribution on CIFAR-100:**

| L_bi | L_cyc | T10 A_last | T10 A_inc | T20 A_last | T20 A_inc |
|---|---|---:|---:|---:|---:|
| off | off | 46.8±1.2 | 60.9±1.0 | 37.9±1.0 | 54.4±0.8 |
| on | off | 49.4±1.0 | 62.1±1.1 | 40.2±1.1 | 55.8±1.0 |
| off | on | 47.8±1.1 | 61.8±1.0 | 39.0±1.1 | 54.9±0.9 |
| on | on | 50.6±0.9 | 63.2±1.3 | 41.5±1.1 | 56.5±1.3 |

**Table 5a — adapter fine-tuning:**

| Variant | T10 A_last | T10 F_last | T20 A_last | T20 F_last |
|---|---:|---:|---:|---:|
| Direct projection | 49.9 | 15.2 | 38.9 | 17.6 |
| Fine-tuning delta vs direct | +0.7 | -1.7 | +2.6 | -1.0 |

**Table 5b — adapter/distiller architecture (MLP is absolute; other rows are deltas vs MLP):**

| Variant | T10 ΔA_last | T10 ΔF_last | T20 ΔA_last | T20 ΔF_last |
|---|---:|---:|---:|---:|
| MLP (absolute) | 50.6 | 13.5 | 41.5 | 16.6 |
| Linear | -3.5 | +1.2 | -4.2 | +1.3 |
| CrossAttention | -2.7 | -0.7 | -6.0 | -1.0 |
| MoE | -3.7 | -3.6 | -2.8 | -4.9 |

**Table 6 — reported selected sensitivity rows (not a full Cartesian grid):**

| lambda_bi | lambda_cyc | alpha | T10 A_last | T10 A_inc | T20 A_last | T20 A_inc |
|---:|---:|---:|---:|---:|---:|---:|
| 5 | 1 | 1 | 50.6 | 63.2 | 41.5 | 56.5 |
| 0 | 1 | 1 | 47.8 | 61.8 | 39.0 | 54.9 |
| 5 | 0 | 1 | 49.4 | 62.1 | 40.2 | 55.8 |
| 0 | 0 | 1 | 46.8 | 60.9 | 37.9 | 54.4 |
| 5 | 1 | 0 | 49.7 | 62.3 | 39.2 | 55.2 |
| 5 | 1 | 0.5 | 51.0 | 63.4 | 42.4 | 56.1 |
| 5 | 1 | 2 | 48.7 | 61.9 | 42.6 | 56.5 |
| 0.5 | 1 | 1 | 47.4 | 61.3 | 39.8 | 55.3 |
| 1 | 1 | 1 | 51.3 | 63.7 | 40.0 | 56.4 |
| 10 | 1 | 1 | 47.2 | 59.9 | 38.8 | 53.8 |
| 5 | 0.5 | 1 | 50.4 | 63.1 | 40.8 | 55.7 |
| 5 | 2 | 1 | 51.9 | 63.5 | 42.9 | 57.0 |

**Table 7 — classifier choice:**

| Classifier | T10 A_last | T10 A_inc | T20 A_last | T20 A_inc |
|---|---:|---:|---:|---:|
| Bayesian/Mahalanobis | 50.6 | 63.2 | 41.5 | 56.5 |
| Linear (Gaussian sampling) | 51.1 | 63.7 | 40.8 | 55.7 |

The main comparison baselines are EWC, LwF, SDC, PASS, FeTrIL, FeCAM, EFC, ADC, LDC, AdaGauss, and DPCR. The paper states these use their authors' public codebases and reported defaults; they are comparison methods, not additional BiCyc task-protocol cells. The ablations do not define new task-incremental class orders. They reuse CIFAR-100 T10/T20, with the same data pipeline and training schedule except for the named ablation dimension.

## 6. Operational pre-registration for the four cells without BiCyc launch scripts

To make the eight-cell matrix executable rather than leave missing scripts as blockers, we now pre-register the following choices. These are our reproducibility decisions, not claims that the paper published the missing commands or seed IDs.

### Five-seed policy

| Dataset | Seeds | Status |
|---|---|---|
| CIFAR-100 | 0,1,2,3,4 | Exact official BiCyc script seeds |
| TinyImageNet | 0,1,2,3,4 | Exact official BiCyc script seeds; each seed generates its own shuffled class order |
| ImageNet-100 | 0,1,2,3,4 | Our fixed five-seed pre-registration; BiCyc paper only says five runs |
| CUB-200 | 0,1,2,3,4 | Our fixed five-seed pre-registration; BiCyc paper only says five runs |

Do not substitute seeds after seeing performance. Save the realized class-order array and SHA256 for every seed. For TinyImageNet, save the actual shuffled order generated by the official loader and NumPy seed; do not assume a common order across seeds.

### Common code-faithful BiCyc settings

For the main H6-vs-BiCyc comparison, use the following fixed settings in all eight cells unless a dataset-specific override is stated below:

- ResNet-18; feature dimension S=64 (the paper says this shared 64D setting is used in all experiments).
- CE criterion, Bayesian/Mahalanobis Gaussian prototype classifier.
- Batch size 256 for training; test batch 512; no test-time augmentation.
- Main backbone training 200 epochs/task; SGD.
- lambda_bi=5; lambda_cycle=2; pair-preserve enabled with lambda_pair=0.05.
- normalize and rotation flags enabled.
- After Stage I, adapter fine-tuning for 30 epochs with SGD, LR=0.01 and weight decay=5e-4.

The `lambda_cycle=2` and pair-preserve settings follow the official CIFAR/Tiny launch scripts. The paper main text says lambda_cycle=1 and does not mention pair-preserve in its short hyperparameter sentence. This conflict remains visible: our primary reproduction is **script-faithful**, not a claim that the short paper sentence and scripts are identical. Table 6's lambda_cycle=1 setting remains a separate paper-text ablation.

### Dataset-specific overrides

| Dataset | Backbone / main LR | Weight decay | `lamb` inherited from AdaGauss | Dataset-specific note |
|---|---|---:|---:|---|
| CIFAR-100 | from scratch, LR=0.1 | 5e-4 | 5 | fixed iCaRL class order |
| TinyImageNet | from scratch, LR=0.1 | 5e-4 | 5 | all 200 classes, balanced split |
| ImageNet-100 | from scratch, LR=0.1 | 5e-4 | 10 | active `imagenet_subset_kaggle` branch and fixed 100-synset list |
| CUB-200 | ImageNet-pretrained; backbone LR=0.01, heads LR=0.1, adapter/distiller LR=0.05 | adapter/distiller WD=1e-4 | T10=0.3; T20=1.0 | 200 backbone epochs/task is our inherited-code pre-registration; paper does not state CUB epoch count |

For CUB, the paper's explicit batch size 256 and shared S=64 override AdaGauss's public CUB scripts (batch 128, S=32). The CUB backbone epoch count of 200 is inherited from AdaGauss scripts and is not a BiCyc paper-stated fact. The 30-epoch adapter fine-tune remains as specified above.

For ImageNet-100 and CUB, the BiCyc public repository has no launch script. The common `lambda_bi=5`, `lambda_cycle=2`, pair-preserve=0.05 settings above are our code-faithful extrapolation from the official CIFAR/Tiny scripts. Record this explicitly in every run manifest.

### Data asset manifests required at runtime

The protocol is fixed, but data assets live outside Git. Before the first run on every dataset, the executor must create or reuse a read-only manifest whose hashes match the mounted data. Existing CIFAR-100 data hashes/class-order identities may be reused only after exact hash verification; TinyImageNet requires the realized class order for each seed. ImageNet-100 and CUB require new dataset manifests. Each manifest contains:
- resolved data root;
- relative train/validation/test file list and per-file hashes;
- dataset-config key and active loader branch;
- class/synset order and its SHA256;
- train/validation/test sample counts per class.

Do not start the first run for a dataset until its manifest is present. This is an identity record, not an additional performance gate.

## 7. Upstream source fingerprints

The protocol reconstruction above was checked against these exact upstream revisions, not a moving branch name:

| Repository | Commit | Relevant pinned file blobs |
|---|---|---|
| Official BiCyc | `HXuSz11/BiCyc_ICLR2026@73c9717621cfdb9d47d2a07b74809b1c2156a046` | `src/approach/bicyc.py` = `b6b82e4308066d209fd40670d145b8052a4cec49`; `src/datasets/data_loader.py` = `9e189e571028d0711ded9e7fc6a48e5f109273b1`; `src/datasets/dataset_config.py` = `93982ecf518d202f07b480012c4626b53b213ba7`; `src/datasets/base_dataset.py` = `762c93a5d46971e28a17c5d1c72a5e48ed1458d3` |
| Official BiCyc CIFAR/Tiny scripts | same BiCyc commit | `cifar-10x10.sh` = `38ca5c0e47ee4070c88962e3debf3827ef46485f`; `cifar-20x5.sh` = `bcfb07c1a4f6d3cddc84e00cd7ebb8476d37f121`; `tiny-10x20.sh` = `d94e40219b56d50636854874fab2200da841286f`; `tiny-20x10.sh` = `7c297e23773f21ffdac3c83dabd5bff2abd80b5e` |
| AdaGauss inherited reference | `grypesc/AdaGauss@2487d070e3a6159a0f21109e05d86f64514f4e7e` | `imagenet-10x10.sh` = `19ae16341fc6bd083d3f2fd3ab284cde9e654d69`; `imagenet-20x5.sh` = `9f91a199d490fe9b002639b0ed9c55f440211d4f`; `cub-10x20.sh` = `996c7be11bb114c0674d94a547921e0f71367a2c`; `cub-20x10.sh` = `8c62ed86f985b256296ab7d8855adbfcad47404d` |

For a reproduction, hash the exact local files again. These blob IDs pin the upstream source evidence used to write this lock; they do not imply that missing BiCyc ImageNet/CUB launch scripts exist.

## 8. Source identities

- BiCyc paper: ICLR 2026, “Two-Way Is Better Than One: Bidirectional Alignment with Cycle Consistency for Exemplar-Free Class-Incremental Learning”.
- Paper PDF: https://proceedings.iclr.cc/paper_files/paper/2026/file/c1e16692b361782abafe936bd7ac2d75-Paper-Conference.pdf
- Official BiCyc repository: https://github.com/HXuSz11/BiCyc_ICLR2026 (main branch).
- AdaGauss inherited implementation: https://github.com/grypesc/AdaGauss (master branch).
- H6-Generalization must record exact upstream commit SHA and blob hashes for every file used; branch names alone are not identities.


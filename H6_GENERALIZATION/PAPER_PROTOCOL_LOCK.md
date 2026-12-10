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

| Dataset | Official loader facts | Task order |
|---|---|---|
| CIFAR-100 | 32×32; pad 4, random crop 32, horizontal flip; CIFAR mean/std | `cifar100_icarl` has a fixed iCaRL order in dataset_config; not shuffled by run seed |
| TinyImageNet | 64×64; random crop/flip; ImageNet mean/std; official loader uses the TinyImageNet train/validation split | `class_order=None`, `shuffle_classes=True`; `base_dataset.get_data` shuffles 200 class IDs with run NumPy seed; order differs by seed |
| ImageNet-100 | 130k train / 5k validation; 224×224 ImageNet preprocessing | Active loader is `imagenet_subset_kaggle`; fixed 100-synset `lbl_order` and `class_order=range(100)`; no official BiCyc launch script |
| CUB-200 | 5,994 train / 5,794 test; resize 256 and crop 224; ImageNet mean/std | sequential 0–199; `shuffle_classes=False`; no official BiCyc launch script |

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
| Figures 3–6 | CIFAR-100 T10 | Per-step/per-task accuracy differences; SymKL; AD-%; oracle prototype drift |
| Figures 7–8 | CIFAR-100 T10 | Task-0 prototype/covariance drift; t-SNE after tasks 0,3,6,9 |
| Appendix A.3.3 | Main benchmark cells / class-wise diagnostics | mu-L2, covariance Frobenius, SymKL; mean and population std over class set |
| Appendix A.3.4 | Main benchmark cells / new-task validation split | AD-% in [0.9,1.1] from least-squares surrogate maps |
| Appendix A.5.2 | Fixed subset of classes | Gaussianity visualization using t-SNE and Gaussian ellipses |

The ablations do not define new task-incremental class orders. They reuse CIFAR-100 T10/T20, with the same data pipeline and training schedule except for the named ablation dimension.

## 6. Missing information and how to resolve it without guessing

| Item | Status | Required action before claiming exact reproduction |
|---|---|---|
| ImageNet-100 five seed IDs | Paper says five runs; public BiCyc script absent; AdaGauss script shows seed 0 only | Choose and record a deterministic five-seed set for our reproduction; label it our pre-registration, not official seed IDs |
| ImageNet-100 exact file/synset manifest | Active code has fixed synset list; actual data directory/manifest depends on local data prep | Hash exact file lists and record the resolved data root before running |
| CUB five seed IDs | Paper says five runs; public BiCyc script absent; AdaGauss CUB scripts use only one seed per split | Choose and record a deterministic five-seed set as our pre-registration |
| CUB backbone epoch budget | Not separately stated by BiCyc paper; AdaGauss scripts use 200 | Pre-register 200 as inherited-code reconstruction if used; do not call it paper-stated |
| TinyImageNet seed-specific order | Code shuffles with NumPy RNG | Persist each seed's exact flat class order and SHA256 before training |
| lambda_cyc | Paper=1; official CIFAR/Tiny scripts=2 | Keep two separately named reproduction tracks; never blend |
| Pair-preserve | Official CIFAR/Tiny scripts enable lambda_pair=0.05; short paper setting omits it | Use script-faithful track for official-code comparison; record this extra term |
| CUB transforms / batch / split details | Paper and public AdaGauss code partly disagree | Paper's batch=256 and paper's CUB LR take precedence; use official data split and code transform; record exact resize/crop implementation |

## 7. Source identities

- BiCyc paper: ICLR 2026, “Two-Way Is Better Than One: Bidirectional Alignment with Cycle Consistency for Exemplar-Free Class-Incremental Learning”.
- Paper PDF: https://proceedings.iclr.cc/paper_files/paper/2026/file/c1e16692b361782abafe936bd7ac2d75-Paper-Conference.pdf
- Official BiCyc repository: https://github.com/HXuSz11/BiCyc_ICLR2026 (main branch).
- AdaGauss inherited implementation: https://github.com/grypesc/AdaGauss (master branch).
- H6-Generalization must record exact upstream commit SHA and blob hashes for every file used; branch names alone are not identities.


# BiCyc ICLR 2026 — paper protocol registry

**Status: reconstructed, with explicit unresolved source conflicts.** See [PAPER_PROTOCOL_LOCK.md](PAPER_PROTOCOL_LOCK.md) for the executor-facing consolidated protocol lock, metric definitions, full ablation inventory, and pre-registration requirements. This registry separates paper-stated facts, official BiCyc code, and AdaGauss inherited defaults. Do not silently resolve conflicts by guessing.

## 1. Paper-level benchmark matrix

The paper evaluates four datasets, each with T=10 and T=20 balanced class-incremental task splits. Old raw training examples are not replayed.

| Dataset | Classes | T=10 | T=20 | Feature extractor |
|---|---:|---:|---:|---|
| CIFAR-100 | 100 | 10×10 | 20×5 | ResNet-18 from scratch |
| TinyImageNet | 200 | 10×20 | 20×10 | ResNet-18 from scratch |
| ImageNet-100 | 100 | 10×10 | 20×5 | ResNet-18 from scratch |
| CUB-200 | 200 | 10×20 | 20×10 | ImageNet-pretrained ResNet-18 |

The main tables report mean±std over five runs. ImageNet-1K is not a reported benchmark; the paper excludes it because a full run would require weeks of continuous GPU time.

## 2. Official BiCyc paper targets

These are the paper's reported BiCyc means and the official-method targets to beat. They are not H6 results.

| Dataset | Split | A_last | A_inc | F_last |
|---|---|---:|---:|---:|
| CIFAR-100 | T10 | 50.6 | 63.2 | 13.5 |
| CIFAR-100 | T20 | 41.5 | 56.5 | 16.6 |
| TinyImageNet | T10 | 35.4 | 49.1 | 12.0 |
| TinyImageNet | T20 | 30.2 | 44.2 | 18.9 |
| ImageNet-100 | T10 | 52.7 | 66.8 | 18.2 |
| ImageNet-100 | T20 | 43.8 | 58.2 | 20.8 |
| CUB-200 | T10 | 53.7 | 64.0 | 11.3 |
| CUB-200 | T20 | 43.7 | 55.9 | 17.5 |

The paper reports five-run mean±std. Reproductions must use the same metric definitions and class-count weighting before comparing against these means.

## 3. Paper-stated training and evaluation settings

- From-scratch datasets (CIFAR-100, TinyImageNet, ImageNet-100): ResNet-18, 200 epochs/task, SGD, initial LR 0.1, weight decay 5e-4, LR ×0.1 at epochs 60/120/180.
- Paper Table 3 footnote states batch size 256 images/iteration for the reported datasets.
- CUB-200: ImageNet-pretrained initialization; backbone LR 1e-2, heads LR 1e-1; distiller/adapter LR 5e-2 and weight decay 1e-4.
- The paper does not separately state CUB's backbone epoch budget. AdaGauss's CUB scripts use 200 epochs; treat 200 as inherited-code reconstruction, not a standalone paper-stated fact.
- Main from-scratch paper text: lambda_bi=5 and lambda_cyc=1.
- After Stage I, adapter fine-tuning: 30 epochs, SGD, initial LR 1e-2, weight decay 5e-4.
- Other hyperparameters follow AdaGauss; prototype storage and sampling are retained.
- Test batch size 512; no test-time augmentation.
- Metrics: A_last, A_inc (running mean of A_last across incremental steps), and F_last (class-count-weighted last-task forgetting).

## 4. Official BiCyc launch scripts and code discrepancies

The public BiCyc repository currently publishes launch scripts only for CIFAR-100 and TinyImageNet:

| Script | Dataset | Tasks | Classes/task | Epochs/task | Batch | Seeds |
|---|---|---:|---:|---:|---:|---|
| scripts/cifar-10x10.sh | CIFAR-100 | 10 | 10 | 200 | 256 | 0–4 |
| scripts/cifar-20x5.sh | CIFAR-100 | 20 | 5 | 200 | 256 | 0–4 |
| scripts/tiny-10x20.sh | TinyImageNet | 10 | 20 | 200 | 256 | 0–4 |
| scripts/tiny-20x10.sh | TinyImageNet | 20 | 10 | 200 | 256 | 0–4 |

All four scripts use ResNet-18-compatible settings, CE criterion, Bayesian classifier, S=64, lamb=5, LR=0.1, weight decay 5e-4, normalize, rotation, projected BiC distillation, lambda-bi=5, lambda-cycle=2, pair-preserve, and lambda-pair=0.05.

**Unresolved paper/code conflict:** the paper main text says lambda_cyc=1, while all four official BiCyc launch scripts set lambda-cycle=2. The scripts also enable pair-preserve with lambda-pair=0.05, which is not mentioned in the paper's short hyperparameter sentence. Preserve both records; do not silently choose one.

### AdaGauss inherited launch references (not BiCyc official runs)

The BiCyc paper says other hyperparameters follow AdaGauss. The public AdaGauss scripts provide useful command templates for the datasets missing from BiCyc's scripts:

| AdaGauss script | Task split | Seed in script | Batch | Epochs | Other relevant settings |
|---|---|---:|---:|---:|---|
| scripts/imagenet-10x10.sh | ImageNet-100 T10 | 0 | 256 | 200 | S=64, lamb=10, use-test-as-val, rotation, 224 crop |
| scripts/imagenet-20x5.sh | ImageNet-100 T20 | 0 | 256 | 200 | S=64, lamb=10, use-test-as-val, rotation, 224 crop |
| scripts/cub-10x20.sh | CUB T10 | 0 | 128 | 200 | S=32, lamb=0.3, pretrained, 224 crop |
| scripts/cub-20x10.sh | CUB T20 | 1 | 128 | 200 | S=32, lamb=1, lr-adapter=0.1, pretrained, 224 crop |

These are AdaGauss reference commands, not BiCyc's five-run launch protocol. In particular:
- BiCyc's paper footnote says batch 256, including CUB; AdaGauss's CUB scripts use batch 128.
- BiCyc's CUB paper text overrides the inherited LR settings with backbone 1e-2, heads 1e-1, distiller/adapter 5e-2, weight decay 1e-4.
- AdaGauss CUB scripts use one seed per split (0 and 1); BiCyc reports five runs, but its public CUB seed list is absent.
- AdaGauss ImageNet scripts use seed 0; BiCyc reports five runs, but its public ImageNet-100 seed list and launch script are absent.
- BiCyc's CIFAR/Tiny scripts do not pass use-test-as-val even though the AdaGauss reference scripts for ImageNet/CUB do.

## 5. Dataset preprocessing and effective class order (official BiCyc code)

- **CIFAR-100:** train transform is `RandomCrop(32,padding=4)`, `RandomHorizontalFlip`, `TrivialAugmentWide(BILINEAR)`, tensor and CIFAR mean/std; test is tensor + same normalization. The active `cifar100_icarl` entry pins the iCaRL class order. Official scripts use seeds 0–4, but the class order itself is fixed.
- **TinyImageNet:** 100,000 train / 10,000 validation; train transform is `RandomCrop(64,padding=8)`, `RandomHorizontalFlip`, tensor and ImageNet mean/std; test is tensor + same normalization. The active loader passes `class_order=None` and `shuffle_classes=True`; `memory_dataset.get_data` shuffles the 200 class IDs using the run's NumPy RNG. Thus each seed has its own task order. The loader uses a hard-coded `/data/hx5239` root in `data_loader.py`; record the resolved data path in every run manifest.
- **ImageNet-100:** the active loader branch is `imagenet_subset_kaggle`, not the separate `imagenet_subset` entry. It uses a fixed 100-synset `lbl_order` list and `class_order=range(100)`, so the subset/order is pinned by code. Train transform is `RandomResizedCrop(224)`, `RandomHorizontalFlip`, tensor and ImageNet mean/std; test is `Resize(256)`, `CenterCrop(224)`, tensor and same normalization. Active data root is configured as `/data/imagenet1k`. No BiCyc launch script is published.
- **CUB-200:** 5,994 train / 5,794 test; train transform is `RandomResizedCrop(224)`, `RandomHorizontalFlip`, tensor and ImageNet mean/std; test is `Resize(256)`, `CenterCrop(224)`, tensor and same normalization. Sequential class order 0–199, `shuffle_classes=False`. No BiCyc launch script is published.

The paper does not state the class-order implementation; the effective orders above are code-derived. TinyImageNet is seed-dependent; CIFAR-100, ImageNet-100, and CUB-200 use code-pinned orders.

## 6. Additional paper protocol clarifications

- TinyImageNet: the paper explicitly notes that public AdaGauss numbers used splits formed from the first 100 classes of the 200-class dataset, which is misaligned with balanced partitions. BiCyc reports corrected balanced-partition numbers. Reproduction must use all 200 classes with balanced T10/T20 partitions.
- ImageNet-100: the paper reports a fixed 100-class subset at T10/T20. The official BiCyc dataset config contains the active 100-synset list, but no launch script or five-seed manifest.
- CUB-200: BiCyc's T20 result is 2.4pp/3.4pp below EFC in A_last/A_inc. The paper attributes the smaller gains to low feature drift under ImageNet-pretrained fine-tuning. This is a distinct low-drift regime and must remain in the generalization matrix.
- ImageNet-1K: not part of the paper's reported benchmark matrix.

## 7. Paper experiment inventory (beyond the eight main benchmark cells)

| Paper section/table | Protocol scope | What is varied/reported |
|---|---|---|
| Tables 1–3 | All 4 datasets × T10/T20 | Main accuracy and forgetting comparisons |
| Table 4 | CIFAR-100 T10/T20 | Factorial ablation of bidirectional loss and cycle loss |
| Table 5a | CIFAR-100 T10/T20 | Direct projection vs. post-training adapter fine-tuning |
| Table 5b | CIFAR-100 T10/T20 | Linear / MLP / CrossAttention / MoE adapter-distiller architectures |
| Table 6 | CIFAR-100 T10/T20 | Sensitivity of lambda_bi, lambda_cyc, and anti-collapse scale alpha |
| Table 7 | CIFAR-100 T10/T20 | Bayesian/Mahalanobis classifier vs. Gaussian-sampling linear classifier |
| Figures 7–8 | CIFAR-100 T10 | Task-0 prototype drift and t-SNE after tasks 0, 3, 6, 9 |
| Appendix A.3.3–A.3.4 | Main benchmark feature diagnostics | Prototype mean drift, covariance Frobenius drift, symmetric KL, and AD-% in [0.9,1.1] |

Table 6 varies lambda_bi in {0,0.5,1,5,10}, lambda_cyc in {0,0.5,1,2}, and alpha in {0,0.5,1,2}. Examples:
- Default (5,1,1): CIFAR T10 50.6/63.2; T20 41.5/56.5.
- (5,2,1): T10 51.9/63.5; T20 42.9/57.0.
- (1,1,1): T10 51.3/63.7; T20 40.0/56.4.
- (0.5,1,1): T10 47.4/61.3; T20 39.8/55.3.

This shows that BiCyc's loss-scale sensitivity differs across T10/T20. It motivates protocol-conditioned mappings, but these are BiCyc paper ablations, not H6 values.

## 8. Remaining protocol evidence gaps

1. BiCyc's exact ImageNet-100 and CUB-200 launch commands are absent. The active dataset code and AdaGauss reference commands narrow the settings, but do not establish BiCyc's exact run command.
2. The paper reports five runs on ImageNet-100/CUB-200, but public BiCyc seed lists are absent.
3. CUB's total backbone epoch budget is not separately stated in the paper. AdaGauss's 200-epoch scripts are the best public inherited-code clue; label this as reconstructed.
4. The paper/code lambda-cycle conflict (1 vs 2) and pair-preserve flag discrepancy remain unresolved.
5. TinyImageNet's hard-coded data root must be resolved from the actual executor environment and recorded, not silently assumed.

These gaps do not block the already audited CIFAR P0–P3 H6-TCR validation. They must be closed before claiming full BiCyc-paper protocol coverage or starting broad cross-dataset autoresearch.


### Official BiCyc source fingerprints

- `src/datasets/dataset_config.py`: blob `93982ecf518d202f07b480012c4626b53b213ba7`
- `src/datasets/data_loader.py`: blob `9e189e571028d0711ded9e7fc6a48e5f109273b1`
- `src/datasets/base_dataset.py`: blob `762c93a5d46971e28a17c5d1c72a5e48ed1458d3`
- `scripts/cifar-10x10.sh`: blob `38ca5c0e47ee4070c88962e3debf3827ef46485f`
- `scripts/cifar-20x5.sh`: blob `bcfb07c1a4f6d3cddc84e00cd7ebb8476d37f121`
- `scripts/tiny-10x20.sh`: blob `d94e40219b56d50636854874fab2200da841286f`
- `scripts/tiny-20x10.sh`: blob `7c297e23773f21ffdac3c83dabd5bff2abd80b5e`

## 9. Sources

- BiCyc paper: https://openreview.net/pdf/ff31cda0c5e43e38e707e87a33068aa8446ed550.pdf
- Official BiCyc repository: https://github.com/HXuSz11/BiCyc_ICLR2026 (main commit `73c9717621cfdb9d47d2a07b74809b1c2156a046`)
- Official BiCyc scripts: scripts/cifar-10x10.sh, scripts/cifar-20x5.sh, scripts/tiny-10x20.sh, scripts/tiny-20x10.sh
- Official BiCyc dataset config/loader: src/datasets/dataset_config.py, src/datasets/data_loader.py, src/datasets/base_dataset.py
- AdaGauss reference repository: https://github.com/grypesc/AdaGauss (master commit `2487d070e3a6159a0f21109e05d86f64514f4e7e`)
- AdaGauss reference scripts: scripts/imagenet-10x10.sh, scripts/imagenet-20x5.sh, scripts/cub-10x20.sh, scripts/cub-20x10.sh

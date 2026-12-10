# BiCyc ICLR 2026 — paper protocol registry (initial reconstruction)

Source priority: paper PDF + official repository launch scripts + official dataset configuration. Unknowns are explicitly marked; no value is inferred from a default unless the source states it.

## 1. Paper-level benchmark matrix

The paper reports four datasets, each at T=10 and T=20:

| Dataset | Classes | T=10 classes/task | T=20 classes/task | Backbone regime |
|---|---:|---:|---:|---|
| CIFAR-100 | 100 | 10 | 5 | From scratch |
| TinyImageNet | 200 | 20 | 10 | From scratch |
| ImageNet-100 / ImageNet-Subset | 100 | 10 | 5 | From scratch |
| CUB-200 | 200 | 20 | 10 | ImageNet-pretrained |

The paper describes balanced task partitions: each class is assigned to exactly one task, and past raw samples are not revisited. The main tables report mean±std over five runs.

## 2. Paper-stated training and evaluation settings

- From-scratch datasets (CIFAR-100, TinyImageNet, ImageNet-100): ResNet-18, batch size 256, 200 epochs/task, SGD, initial LR 0.1, weight decay (5\times10^{-4}), LR ×0.1 at epochs 60/120/180.
- CUB-200: ImageNet-pretrained initialization; backbone LR (10^{-2}), heads LR (10^{-1}); distiller/adapter LR (5\times10^{-2}), weight decay (10^{-4}).
- Main from-scratch paper text: (lambda_{bi}=5), (lambda_{cyc}=1).
- Adapter fine-tuning after Stage I: 30 epochs, SGD, initial LR (10^{-2}), weight decay (5\times10^{-4}).
- Other hyperparameters follow AdaGauss.
- Test batch size 512; no test-time augmentation.
- Metrics: (A_{last}), (A_{inc}), and (F_{last}), with class-count weighting. Per-task forgetting is (f_i^{(K)}=[\max_{j\le K}a_i^{(j)}-a_i^{(K)}]_+).

## 5. Official launch-script settings and discrepancies

The official repository currently has launch scripts for only CIFAR-100 and TinyImageNet:

| Script | Dataset | Tasks | Classes/task | Epochs/task | Batch | Seeds |
|---|---|---:|---:|---:|---:|---|
| `scripts/cifar-10x10.sh` | CIFAR-100 | 10 | 10 | 200 | 256 | 0–4 |
| `scripts/cifar-20x5.sh` | CIFAR-100 | 20 | 5 | 200 | 256 | 0–4 |
| `scripts/tiny-10x20.sh` | TinyImageNet | 10 | 20 | 200 | 256 | 0–4 |
| `scripts/tiny-20x10.sh` | TinyImageNet | 20 | 10 | 200 | 256 | 0–4 |

All four scripts set ResNet-18-compatible defaults, `--criterion ce`, `--classifier bayes`, `--S 64`, `--lamb 5`, `--lr 0.1`, `--weight-decay 5e-4`, `--normalize`, `--rotation`, `--distillation projected_bi`, `--lambda-bi 5`, `--lambda-cycle 2`, `--pair-preserve`, and `--lambda-pair 0.05`.

**Conflict to preserve, not silently resolve:** the paper main text says (lambda_{cyc}=1), while all four official launch scripts use (lambda_{cyc}=2). The scripts also enable pair-preservation with (lambda_{pair}=0.05), which is not listed in the paper's short main-text hyperparameter sentence. The exact camera-ready run config must be confirmed from official artifacts/authors before claiming paper-code parity.

## 6. Dataset preprocessing and class order evidence

The official `src/datasets/dataset_config.py` shows:

- CIFAR-100: pad 4, random crop 32, horizontal flip, CIFAR mean/std. The `cifar100_icarl` entry pins the iCaRL class order; official scripts use seeds 0–4, but the class order itself is fixed.
- TinyImageNet: crop 64, horizontal flip, ImageNet mean/std. The actual loader passes `class_order=None` with `shuffle_classes=True`; `base_dataset.get_data` shuffles the 200 class IDs using the run's NumPy seed. Thus the effective task order is seed-dependent. Official scripts use seeds 0–4.
- ImageNet-100: the active loader branch is `imagenet_subset_kaggle`, not the separate `imagenet_subset` config entry. It uses a fixed 100-synset `lbl_order` list and `class_order=list(range(100))`, so the subset/order is code-pinned. The loader uses ImageNet-style 224 crop/normalization. No official BiCyc launch script is published.
- CUB-200: resize 256, crop 224, horizontal flip, ImageNet mean/std, with sequential class order 0–199. The loader sets `shuffle_classes=False`. No official BiCyc launch script is published.

The paper itself does not state class-order seeds. Effective ordering above is code-derived.

**CUB batch-size conflict:** the paper's Table 3 footnote states batch size 256 for the reported datasets, including CUB. The referenced AdaGauss CUB launch scripts use batch size 128. For a BiCyc reproduction, the paper-stated 256 takes priority; record the discrepancy rather than silently using AdaGauss's 128.

**CUB epoch-budget status:** the paper explicitly says 200 epochs for the from-scratch datasets but does not separately state the CUB backbone epoch count. AdaGauss's CUB scripts use 200 epochs; treat 200 as an inherited-code reconstruction, not an independently paper-stated fact.
 For TinyImageNet the seed affects class order; for CIFAR-100, ImageNet-100, and CUB-200 the class order is fixed by code.

## 8. Additional protocol clarifications from the paper

- **TinyImageNet:** the authors explicitly note that public AdaGauss results used splits formed from the first 100 classes of the 200-class dataset, which is misaligned with balanced partitions. The BiCyc tables report corrected balanced-partition numbers. Reproduction must use balanced 200-class partitions, not the first-100-class split.
- **ImageNet-100:** the paper uses a 100-class ImageNet subset and reports T10/T20. The main text specifies from-scratch training for 200 epochs/task. The public BiCyc repository has a dataset-config entry but no launch script or exact subset/seed manifest.
- **CUB-200:** the paper uses ImageNet-pretrained ResNet-18 and a low backbone learning rate. It reports T10/T20; at T20 BiCyc is 2.4pp/3.4pp below EFC in A_last/A_inc. The authors attribute the smaller incremental gain to low feature drift under pretrained fine-tuning. This is a distinct low-drift regime that H6-Generalization must cover.
- **ImageNet-1K:** not part of the reported benchmark matrix; the paper explicitly excludes it because a full run would require several weeks of continuous GPU time.

## 9. Missing/ambiguous protocol evidence

- Official launch scripts for ImageNet-100 and CUB-200 are absent from the public repository's `scripts/` directory.
- ImageNet-100's 200-epoch budget is stated in the paper, but its public launch command, exact subset manifest, and five-seed mapping are absent. CUB-200's total backbone epoch budget and launch commands are not pinned by the paper text or public launch scripts.
- The paper does not spell out the exact class-order seed in the appendix text; code-derived ordering is the best available public evidence.
- CUB adapter fine-tuning and total backbone epoch budget need confirmation from an exact run config.
- The paper says “other hyperparameters follow AdaGauss”; exact values require comparing the AdaGauss implementation/config, not copying generic BiCyc defaults.
- The official scripts' (lambda_{cyc}=2) vs paper text's (lambda_{cyc}=1) conflict must remain explicit.

## 10. Sources

- Paper: https://openreview.net/pdf/ff31cda0c5e43e38e707e87a33068aa8446ed550.pdf
- Official repo: https://github.com/HXuSz11/BiCyc_ICLR2026
- Official launch scripts: `scripts/cifar-10x10.sh`, `scripts/cifar-20x5.sh`, `scripts/tiny-10x20.sh`, `scripts/tiny-20x10.sh`
- Dataset config: `src/datasets/dataset_config.py`


## 11. Paper experiment inventory (beyond the main benchmark table)

The paper's experimental scope is broader than the eight main dataset/split cells:

| Paper section/table | Protocol scope | What is varied/reported |
|---|---|---|
| Tables 1–3 | All 4 datasets × T10/T20 | Main accuracy and forgetting comparisons |
| Table 4 | CIFAR-100 T10/T20 | Factorial ablation of bidirectional loss and cycle loss |
| Table 5a | CIFAR-100 T10/T20 | Direct projection vs. post-training adapter fine-tuning |
| Table 5b | CIFAR-100 T10/T20 | Linear / MLP / cross-attention / MoE adapter-distiller families |
| Table 6 | CIFAR-100 T10/T20 | Sensitivity of λ_bi, λ_cyc, and anti-collapse scale α |
| Table 7 | CIFAR-100 T10/T20 | Bayesian/Mahalanobis classifier vs. Gaussian-sampling linear classifier |
| Fig. 7–8 | CIFAR-100 T10 | Task-0 prototype drift and task-0 t-SNE snapshots after tasks 0, 3, 6, 9 |
| Appendix A.3.3–A.3.4 | Main benchmark feature diagnostics | Prototype mean drift, covariance Frobenius drift, symmetric KL, and AD-% in [0.9,1.1] |

### Sensitivity values explicitly shown in Table 6

The table varies λ_bi ∈ {0, 0.5, 1, 5, 10}, λ_cyc ∈ {0, 0.5, 1, 2}, and α ∈ {0, 0.5, 1, 2}. Examples include:
- Default (5,1,1): CIFAR T10 50.6/63.2; T20 41.5/56.5.
- (5,2,1): T10 51.9/63.5; T20 42.9/57.0.
- (1,1,1): T10 51.3/63.7; T20 40.0/56.4.
- (0.5,1,1): T10 47.4/61.3; T20 39.8/55.3.

This is direct evidence that loss-scale sensitivity differs across T10/T20. It motivates protocol-conditioned mappings, but these are BiCyc paper ablations, not H6 results and must not be copied as H6 parameter values.

## 12. Paper-vs-code details that need explicit resolution

1. The paper's main-text default is λ_bi=5, λ_cyc=1; public CIFAR/Tiny launch scripts use `--lambda-cycle 2`.
2. Public scripts enable `--pair-preserve --lambda-pair 0.05`; the paper's brief main-text default sentence does not mention this term.
3. CIFAR/Tiny scripts specify `--rotation` and `--normalize`; these are code-level flags whose precise relationship to the paper's “follow AdaGauss” statement needs to be read from the implementation.
4. Paper Table 6 default λ_cyc=1 does not match the launch-script value 2. Do not silently choose one when reconstructing an exact paper run.

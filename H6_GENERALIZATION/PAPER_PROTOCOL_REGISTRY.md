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

## 3. Official launch-script settings and discrepancies

The official repository currently has launch scripts for only CIFAR-100 and TinyImageNet:

| Script | Dataset | Tasks | Classes/task | Epochs/task | Batch | Seeds |
|---|---|---:|---:|---:|---:|---|
| `scripts/cifar-10x10.sh` | CIFAR-100 | 10 | 10 | 200 | 256 | 0–4 |
| `scripts/cifar-20x5.sh` | CIFAR-100 | 20 | 5 | 200 | 256 | 0–4 |
| `scripts/tiny-10x20.sh` | TinyImageNet | 10 | 20 | 200 | 256 | 0–4 |
| `scripts/tiny-20x10.sh` | TinyImageNet | 20 | 10 | 200 | 256 | 0–4 |

All four scripts set ResNet-18-compatible defaults, `--criterion ce`, `--classifier bayes`, `--S 64`, `--lamb 5`, `--lr 0.1`, `--weight-decay 5e-4`, `--normalize`, `--rotation`, `--distillation projected_bi`, `--lambda-bi 5`, `--lambda-cycle 2`, `--pair-preserve`, and `--lambda-pair 0.05`.

**Conflict to preserve, not silently resolve:** the paper main text says (lambda_{cyc}=1), while all four official launch scripts use (lambda_{cyc}=2). The scripts also enable pair-preservation with (lambda_{pair}=0.05), which is not listed in the paper's short main-text hyperparameter sentence. The exact camera-ready run config must be confirmed from official artifacts/authors before claiming paper-code parity.

## 4. Dataset preprocessing and class order evidence

The official `src/datasets/dataset_config.py` shows:

- CIFAR-100: pad 4, random crop 32, horizontal flip, CIFAR mean/std. The `cifar100_icarl` entry pins the iCaRL class order (seed-1993 ordering).
- TinyImageNet: crop 64, horizontal flip, ImageNet mean/std. The `tiny` entry does not explicitly pin a `class_order` list; exact effective ordering should be read from the loader/runtime.
- ImageNet-Subset: ImageNet-style 224 crop/normalization and a class-order list is present in `imagenet_subset`; the official launch scripts do not cover this dataset.
- CUB-200: resize 256, crop 224, horizontal flip, ImageNet mean/std, with sequential class order 0–199 in the dataset config. The official launch scripts do not cover this dataset.

The paper itself does not state a random class-order seed in the protocol text. Treat class-order details as code-derived, not paper-stated.

## 5. Missing/ambiguous protocol evidence

- Official launch scripts for ImageNet-100 and CUB-200 are absent from the public repository's `scripts/` directory.
- Exact ImageNet-100 and CUB-200 epoch counts, split launch commands, and five-seed mapping are not pinned by a public launch script.
- The paper does not spell out the exact class-order seed in the appendix text; code-derived ordering is the best available public evidence.
- CUB adapter fine-tuning and total backbone epoch budget need confirmation from an exact run config.
- The paper says “other hyperparameters follow AdaGauss”; exact values require comparing the AdaGauss implementation/config, not copying generic BiCyc defaults.
- The official scripts' (lambda_{cyc}=2) vs paper text's (lambda_{cyc}=1) conflict must remain explicit.

## 6. Sources

- Paper: https://openreview.net/pdf/ff31cda0c5e43e38e707e87a33068aa8446ed550.pdf
- Official repo: https://github.com/HXuSz11/BiCyc_ICLR2026
- Official launch scripts: `scripts/cifar-10x10.sh`, `scripts/cifar-20x5.sh`, `scripts/tiny-10x20.sh`, `scripts/tiny-20x10.sh`
- Dataset config: `src/datasets/dataset_config.py`

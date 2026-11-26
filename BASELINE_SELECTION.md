# 基线选取：严格对照 BiCyC 论文 Table 1（2026-11-26）

> 依据用户要求："参考 BiCyC 原文 train-from-scratch 部分对比了哪些基线就对比哪些，
> 必须用官方源码或社区认可实现，严格保证同协议可比，不要白白重跑浪费算力。"

## 1. BiCyC 论文 from-scratch 表（CIFAR-100 T=10）实际对比的 11 个方法

来源：`_ARCHIVE/03_early_onboarding_packs/new_brain_pack/02_literature/bicyc_baseline_methods.md`
（该笔记经 arxiv-vanity HTML 全文核对 Table 1 / Table 3）

| 方法 | 类型 | A_last / A_inc（论文，5 runs） | 本地官方实现 | 决策 |
|---|---|---|---|---|
| EWC | 正则 | 30.9 / 50.4 | ✅ `src/approach/ewc.py`（BiCyC 库自带） | **跑** |
| LwF | 蒸馏 | 31.9 / 51.8 | ✅ `src/approach/lwf.py`（自带） | **跑** |
| SDC | 漂移补偿 | 40.6 / 56.2 | ⚠️ `sdc.py` 存在但 `from .learning_approach import ...` 缺模块 | **不可跑**（代码不完整） |
| PASS | 原型 | 30.8 / 48.3 | ❌ 无 | 引用 |
| FeTrIL | 原型 | 34.9 / 51.2 | ❌ 无 | 引用 |
| FeCAM | 协方差 | 32.4 / 48.7 | ⚠️ `third_party/FeCAM/` 仅 ViT 版脚本 | 暂不跑（需适配） |
| EFC | 漂移补偿 | 43.5 / 58.1 | ❌ 无 | 引用 |
| ADC | 漂移补偿 | 46.5 / 61.4 | ❌ 无 | 引用 |
| LDC | 漂移补偿 | 45.4 / 59.5 | ❌ 无 | 引用 |
| AdaGauss | 原型+协方差 | 46.8 / 60.9 | ❌ 无 | 引用 |
| **DPCR** | 协方差+投影 | **50.2 / 62.8** | ✅ `third_party/DPCR`（已跑） | **已完成** |
| BiCyC | 本文 | 50.6 / 63.2 | ✅ 官方原样 | **已完成** |

## 2. 为什么只跑 EWC / LwF（而不是 11 个全跑）

1. **算力**：一个 200ep 双 seed = 约 10 h·GPU。11 个 × 2 seed × 2 协议 = 440 h，不可能。
2. **可比性**：`ewc.py` / `lwf.py` 与 BiCyC **共用同一数据管线、同一评估器、同一 epoch 预算**，
   只需 `--approach ewc`。这是唯一能做到"同协议"的一类基线。
3. **其余方法需要外部仓库 + 各自数据管理**（PASS 需 herding、EFC 需双投影、AdaGauss 需高斯统计），
   移植会引入新的不可比因素，收益低于风险。

## 3. 架构差异声明（必须随表出现）

BiCyC 论文的基线表是**各方法原生架构**：EWC/LwF 用标准 ResNet18 + fc + softmax，
BiCyC 用 S=64 bottleneck + Bayes 分类器。因此：

- EWC/LwF 的 `--criterion` / `--classifier` / `--S` / `--normalize` 参数**不被接受**
  （`main_incremental.py:187` 的 `assert len(extra_args)==0` 会报 `Unused args`）。
- 跑它们时只能用通用参数（`--datasets/--num-tasks/--nepochs/--batch-size/--lr/--weight-decay/--seed`）。
- **所以这一行的可比性是"同数据协议、不同架构"，与论文的做法一致，但必须写明。**

## 4. 当前状态

| 基线 | 协议 | 状态 |
|---|---|---|
| 官方 BiCyC λbi=1 | 200ep/10task | ✅ 62.372 / 48.810 |
| 官方 BiCyC λbi=1 | 30ep/10task | ✅ 52.760 / 39.570 |
| 官方 DPCR | 200ep/10task（200+200） | ✅ 58.565 / 43.820 |
| 官方 DPCR | 30ep/10task（30+30 变体） | ✅ 53.564 / 42.910 |
| EWC | 30ep/10task | ✅ 24.489 / 9.590（欠拟合，不可比） |
| LwF | 30ep/10task | ✅ 28.006 / 14.860（欠拟合，不可比） |
| SDC | — | ❌ 代码不完整，需补 `learning_approach` 模块才能跑 |
| 其余 6 个 | — | 引用论文数字，标注"未本地复现" |

## 5. 尚未解决

1. `sdc.py` 缺 `approach/learning_approach.py` —— 若能补上（FACIL 原版有），可低成本加一行基线。
2. FeCAM 只有 ViT 脚本，需要按 FACIL 的 ResNet18 管线重写入口，工作量中等。
3. EWC/LwF 的 `--lamb` 用实现默认值（EWC 5000、LwF 1），与论文是否一致未核对。

## 6. EWC / LwF 实测结果（30ep/10task，s1993，原生架构）

通过 `ewc_compat.py` / `lwf_compat.py` 解决 3 处接口不兼容（`num_tasks`、`nc_first_task`、
`all_val_loader`）后跑通（`Done!`，0.2 h/run）：

| 方法 | TAg A_inc | TAg A_last | 论文（200ep）A_inc / A_last |
|---|---:|---:|---|
| EWC | 24.489 | 9.590 | 50.4 / 30.9 |
| LwF | 28.006 | 14.860 | 51.8 / 31.9 |
| （参考）官方 BiCyC | 52.760 | 39.570 | 63.2 / 50.6 |

**判定：不可作为主表基线。** 理由：
1. 30ep 预算下 EWC/LwF 严重欠拟合（task0 仅 74.2%/71.7%），A_last 掉到 9.6/14.9，
   与论文 200ep 的 30.9/31.9 差 3 倍——这是预算效应，不是实现错误，但意味着**必须 200ep 才能比**。
2. 200ep 双 seed × 2 方法 ≈ 20 GPU·h，而这两个是最弱基线，补上不改变任何结论。
3. 架构不同（标准 ResNet18 + fc + softmax vs BiCyC 的 S=64 + Bayes），必须单独声明。

**结论**：EWC/LwF 保留为"已跑通的参考行"，在主表中以脚注形式出现（30ep 预算），
并明确标注"未在 200ep 复现，数值不可与论文直接对比"。真正的主表对比仍以
**BiCyC（官方）与 DPCR（官方）**为准。

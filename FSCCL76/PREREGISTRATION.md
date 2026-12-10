# FSCCL-76 · 预注册实验设计（v1.1）

**状态：** `APPROVED_FOR_STAGE0R_P3_SMOKE_AND_30EP_VALIDATION`  
**依据：** FSCCL-76 任务书 v1.1 与 Brain 对 Stage 0 三项阻断的正式裁决（2026-12-10）。  
**限制：** Brain 复核 30ep validation 报告前，不得启动 200ep。

## 1. 唯一研究问题

H6 在不同类别顺序、不同任务粒度和不同训练协议下，能否持续超过官方 BiCyC B0？

本轮不开发新胶质机制，不修改 H6 核心算法，不调 lambda，不使用测试集选择，不把 H6-IUSM 当作基线。

## 2. 冻结身份

- Worktree：`/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl76_h6_audit`
- Branch：`fsccl76-h6-generalization-audit`
- H6 唯一 commit：`e7b2946509eefe699e0246096dbd840a49a40476`
- H6 唯一 base config hash：`2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`
- H6 唯一配置来源：FSCCL-74 Stage 3 三个 H6-RESET run 的 `effective_config.env.json`
- P3 profile：`H6-EFF-PHASE20`，base config hash `a6b4d217b6b0ed85f9038054e6f449041b2d71bf5e62680b119a4c8009b577f4`
- 官方 `bicyc.py`：blob `b6b82e4308066d209fd40670d145b8052a4cec49`，SHA256 `55d7744ecf47b6f957d8e7cd9e4fbc6ca83d386ecd92ba5df910d4f4a35235c2`
- 数据：CIFAR-100 train MD5 `16019d7e3df5f24257cddd939b257f8d`，test MD5 `f0ef6b0ae62326f3e7ffdfab6717acfc`
- P0 正式 loader 名：`official_loader_v1`（RandomCrop + RandomHorizontalFlip + TrivialAugmentWide + Normalize）

H6-legacy（commit `545b3d1`、`APG_START=5`、`scales=0.339×5,1.0339×5`、`blend=0.25`、`old_proj=0.75`）已被撤销，不得使用。

## 3. 协议矩阵

| 协议 | 数据/任务 | 类别顺序 | 方法 | 正式 seeds | 阶段 |
|---|---|---|---|---|---|
| P0 | CIFAR-100 T=10 | canonical | Official B0 / `H6_eff` | 0–4 | 复用 official 5 seeds；H6 复用 0–2，补 3/4 |
| P1 | CIFAR-100 T=10 | permutation A（`RandomState(20261210)`） | Official B0 / `H6_eff` | 0–4 | 30ep 3 seeds；200ep 5 seeds |
| P2 | CIFAR-100 T=10 | permutation B（`RandomState(20261211)`） | Official B0 / `H6_eff` | 0–4 | 30ep 3 seeds；200ep 5 seeds |
| P3 | CIFAR-100 T=20，每任务 5 类 | canonical | Official B0 / `H6-EFF-PHASE20` | 0–4 | 10ep smoke 1 seed；30ep 3 seeds；200ep 5 seeds |

P1/P2 的 10 类顺序固定，所有 seed 与两方法共享同一 `class_order`；P3 使用 canonical 类别顺序切分为 20 个 5 类任务。类别顺序与 SHA256 见 `protocol/CLASS_ORDER_MANIFEST.json` 与 `protocol/P*_*.json`，不得重新生成。

## 4. P3 的 `H6-EFF-PHASE20`

仅用于 P3，属于预注册的阶段比例迁移，不是原始 H6：

```text
GLIA_LEBT_START_TASK=10
GLIA_APG_START_TASK=12
GLIA_LEBT_LAMBDA_TASK_SCALES=1.0 × 20
GLIA_APG_BLEND=0.10
GLIA_APG_OLD_PROJ=0.5
```

其余 22 项 H6_eff 参数逐字段沿用 Stage 3 profile。不得截断原 10 项列表、不得只提供 10 个 scale、不得使用旧 H6-legacy 的 0.339/1.0339、不得按 P3 结果回改阶段边界。

## 5. 评估

唯一主读出为官方 `acc_tag`。每个 run 必须输出：

- `A_last`、`A_inc`；
- T=10：`F9`、`F10`；
- T=20：`F19`、`F20`；
- 每个 task 的 final accuracy、历史最佳、forgetting；
- 原始 `acc_tag` 与 SHA256。

`A_inc = mean(diag(acc_tag))`。`F_last` 包含当前任务的零遗忘；`F_old` 排除末端当前任务。不得把 F9 与论文 `F_last` 直接比较。

## 6. Gate

每个协议单独裁决：

- **Gate A：** mean ΔA_last > 0；mean ΔA_inc > 0；mean ΔF_old ≤ +0.10 pp；mean ΔF_last ≤ +0.10 pp。
- **Gate B：** 至少 4/5 配对 seeds 的 A_last 为正、A_inc 为正、F_old 不恶化；F_last 同时报告。
- **Gate C：** task-level mean delta 不低于 −1.0 pp；最差单 seed 单 task delta 单独报告。
- 状态只能是 `PASS_GENERALIZATION`、`MIXED_GENERALIZATION`、`FAIL_GENERALIZATION`、`INVALID_EXPERIMENT`。

30ep validation 只用于协议/生命周期验证，不替代 200ep 的正式 Gate；不得用 30ep 结果提前宣称 H6 泛化成功。

## 7. 执行边界

Stage 0R 通过后，按 Stage 1 → Stage 2 执行；Stage 3 前必须再次核验代码、配置、数据、run root 和 GPU 分配，并取得 Brain 明确授权。

四项强制审计（五阶段 effective config、T=20 类别索引、复用身份、GPU 调度）必须逐 run 留痕。任一失败即 STOP，不得跳过失败 run 直接聚合。

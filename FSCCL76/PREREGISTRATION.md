# FSCCL-76 · 预注册实验设计

**状态：** `BLOCKED_BEFORE_TRAINING`，不是最终可执行版本。  
**依据：** FSCCL-76 任务书 v1.0（Brain 2026-12-10）与 Stage 0 静态审计。

## 1. 唯一研究问题

H6 在不同类别顺序、不同任务粒度和不同训练协议下，能否持续超过官方 BiCyC B0？

本轮不开发新胶质机制，不修改 H6 核心算法，不调 lambda，不使用测试集选择，不把 H6-IUSM 当作基线。

## 2. 冻结身份

- Worktree：`/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl76_h6_audit`
- Branch：`fsccl76-h6-generalization-audit`
- HEAD：`e7b2946509eefe699e0246096dbd840a49a40476`
- 官方 `bicyc.py`：blob `b6b82e4308066d209fd40670d145b8052a4cec49`，SHA256 `55d7744ecf47b6f957d8e7cd9e4fbc6ca83d386ecd92ba5df910d4f4a35235c2`
- 数据：CIFAR-100 train MD5 `16019d7e3df5f24257cddd939b257f8d`，test MD5 `f0ef6b0ae62326f3e7ffdfab6717acfc`

H6 的配置身份尚未冻结：任务书第 2 节的环境值与 Stage 3 H6-RESET 实际 `FROZEN_H6_EFF` 不一致，详见 `FSCCL76_STAGE0_AUDIT.md` 第 2 节。收到 Brain 裁决后，本节补齐唯一 H6 profile 与 config hash。

## 3. 协议矩阵

| 协议 | 数据/任务 | 类别顺序 | 方法 | 正式 seeds | 阶段 |
|---|---|---|---|---|---|
| P0 | CIFAR-100 T=10 | canonical | Official B0 / H6-RESET | 0–4 | 复用 official 5 seeds；H6 复用 0–2，补 3/4 |
| P1 | CIFAR-100 T=10 | permutation A（`RandomState(20261210)`） | Official B0 / H6-RESET | 0–4 | 30ep 3 seeds；200ep 5 seeds |
| P2 | CIFAR-100 T=10 | permutation B（`RandomState(20261211)`） | Official B0 / H6-RESET | 0–4 | 30ep 3 seeds；200ep 5 seeds |
| P3 | CIFAR-100 T=20，每任务 5 类 | canonical | Official B0 / H6-PHASE20 | 0–4 | 10ep smoke 1 seed；30ep 3 seeds；200ep 5 seeds |

P1/P2 的 10 类顺序固定，所有 seed 与两方法共享同一 `class_order`；P3 使用 canonical 类别顺序切分为 20 个 5 类任务。类别顺序与 SHA256 见 `protocol/CLASS_ORDER_MANIFEST.json`。

## 4. H6-PHASE20

仅用于 P3，属于预注册的阶段比例迁移，不是原始 H6：

```text
GLIA_LEBT_START_TASK=10
GLIA_APG_START_TASK=10
GLIA_LEBT_LAMBDA_TASK_SCALES=0.339 × 10, 1.0339 × 10
```

其余 H6 参数沿用 Brain 最终确认的 H6 profile。不得截断原 10 项列表、不得只提供 10 个 scale、不得按 P3 结果回改阶段边界。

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

- **Gate A：** mean ΔA_last > 0；mean ΔA_inc > 0；mean ΔF9 ≤ +0.10 pp；mean ΔF10 ≤ +0.10 pp。
- **Gate B：** 至少 4/5 配对 seeds 的 A_last 为正、A_inc 为正、F9 不恶化；F10 同时报告。
- **Gate C：** task-level mean delta 不低于 −1.0 pp；最差单 seed 单 task delta 单独报告。
- 状态只能是 `PASS_GENERALIZATION`、`MIXED_GENERALIZATION`、`FAIL_GENERALIZATION`、`INVALID_EXPERIMENT`。

## 7. 执行边界

在 Brain 对 H6 身份、P3 的 10 类隐藏路径、P0 增强协议名三项作出裁决前，不启动训练。Stage 0 通过后，才按 Stage 1 → Stage 2 → Stage 3 执行；Stage 3 前必须再次核验代码、配置、数据、run root 和 GPU 分配。

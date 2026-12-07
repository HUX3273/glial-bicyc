# FSCCL-61 Stage 2 — 权威 M01–M20 机制定义（冻结）

- 冻结日期：2026-12-07
- 目标：胶质系统在线学习神经元功能状态及其更新后果，并在历史功能状态重现时，条件化 H6_eff 的后续神经元更新。
- 状态：**生效**。本清单是唯一权威命名与机制边界。
- 作废：R41–R60 → M01–M20 已裁决为 INVALID_STAGE2_MAPPING；旧规则不是这些机制的实现。
- 本轮仅冻结规格、代码映射和实现约束；不训练、不启动 GPU、不修改 H6_eff 或任何筛选阈值。

## 1. 权威机制清单

| ID | 权威定义 |
|---|---|
| M01 | Predictive Functional State Representation |
| M02 | Outcome-Contrastive Functional States |
| M03 | Koopman Functional Dynamics Memory |
| M04 | Hierarchical Functional Context |
| M05 | Functional Transition Graph |
| M06 | Delayed Functional Credit Assignment |
| M07 | Causal Micro-Intervention Learner |
| M08 | Class-wise Functional Hazard Memory |
| M09 | Sparse Functional Collision Repair |
| M10 | Functional Jacobian Damage Predictor |
| M11 | Functional Nullspace Protection |
| M12 | Layer-wise Functional Consequence Map |
| M13 | Acquisition Plateau Predictor |
| M14 | Class-wise Acquisition Elasticity |
| M15 | Functional Gradient Novelty Memory |
| M16 | Retention-Acquisition Pareto Memory |
| M17 | Predictive Functional Model Control |
| M18 | State-conditioned Metaplasticity |
| M19 | LEBT-APG Functional Channel Arbitration |
| M20 | Cross-state Functional Transfer |

## 2. 统一状态、结果与动作契约

- x_t：现有 StateObserver 的 32D 在线状态；允许从当前/历史训练批次构造的无样本摘要。
- a_t：完整 7D 动作，顺序为 [distill_mult, apg_blend, lr_mult, layer1, layer2, layer3, layer4]。
- 中性动作：[1.0, 0.10, 1.0, 1.0, 1.0, 1.0, 1.0]。
- y_(t+1)：动作后观测的 acquisition proxy、retention proxy、update efficiency、功能损伤/关系变化摘要。
- 经验仅在结果出现后写入：(x_t, a_t, y_(t+1), x_(t+1))。当前决策不得读取当前尚未发生的梯度、更新后结果或未来状态。

动作语义：
- distill_mult：缩放现有 LEBT 双向蒸馏系数；
- apg_blend：混合 APG 功能梯度算子；
- lr_mult：缩放当前优化器学习率；
- layer1–layer4：对四个 ResNet stage 的梯度进行裁剪并均值归一的分层缩放。

所有动作以 H6_eff 中性点为中心，通过同一 7D schema 和审计路径；不得暗改 H6_eff 的损失权重、LEBT 参数、APG 参数或 task scales。

## 3. 六规格冻结文件

每个机制的六项可审计规格、核心变量、学习目标、在线检索和最小伪代码冻结于：
- [MECHANISM_COMPUTATIONAL_PATHS.md](MECHANISM_COMPUTATIONAL_PATHS.md)
- [MECHANISM_DIFFERENTIATION.md](MECHANISM_DIFFERENTIATION.md)
- [MECHANISM_CODE_MAPPING.md](MECHANISM_CODE_MAPPING.md)
- [MECHANISM_DEPENDENCY_GRAPH.md](MECHANISM_DEPENDENCY_GRAPH.md)
- [M10_M11_M12_IMPLEMENTATION_REFINEMENT.md](M10_M11_M12_IMPLEMENTATION_REFINEMENT.md)
- [STAGE2A_BRAIN_RELEASE.md](STAGE2A_BRAIN_RELEASE.md)

本文件的机制名称与硬约束优先。若具体计算定义需变更，必须先修订权威文档并保留审计记录，不能由实现代码自行改义。

## 4. 统一硬约束

不依赖 task ID、task index、epoch、固定日程、未来信息、测试标签或旧样本；不存储/重放旧图像；不通过隐藏动作中心偏移制造增益；不允许 fallback、Top-K 或人工挑选；不提前组合机制。

## 5. 实现与晋级前置门

1. 六规格完整且机制间存在可检验的计算差异。
2. 每项独立实现，不得复用 R41–R60 作为机制本体。
3. 机制行为测试证明真实状态记忆、在线学习、检索和神经元更新影响均发生。
4. 使用 fixed-base 与 dose-matched state-shuffled 对照；梯度/关系机制增加相应强度匹配控制。
5. 完整 7D action log、状态—动作时序、hook counts、runtime identity 全部可审计。
6. build_policy61 对未实现的 R61-Mxx 必须 fail-closed；本设计文档不构成训练许可。

# FSCCL-61 Stage 2 — 权威 M01–M20 机制定义（冻结）

- 冻结日期：2026-12-07
- 来源：Brain 在 Stage 1F 独立复核裁决中给出的 20 项机制清单（用户原始定义）。
- 状态：**生效**。任何实现必须以本文件为准。
- 作废旧映射：R41–R60 → M01–M20 的映射已被正式裁决为
  `INVALID_STAGE2_MAPPING`，见 `STAGE2_PAUSE_AUDIT.md`。

## 20 项权威机制

| ID | 权威机制定义 |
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

## 每个机制必须写明的六项可审计规格

在允许任何实现进入 10ep 运行之前，每个机制须在本 registry 的独立条目中
冻结以下字段；缺任一项则不得实现、不得运行：

1. **神经元功能状态的输入表示**：从现有 state observer 的哪些分量构造
   functional state；不允许把 task ID、task index、epoch index 作为输入。
2. **胶质记忆的具体结构**：存储什么（状态、后果、转移、预测误差等），
   以什么数据结构保存，容量与更新规则是什么。
3. **学习的历史关系或更新后果**：记忆训练的是哪一种可验证关系
   （如转移预测、结果对比、损伤预测、Pareto 权衡等），不得只是动作方差。
4. **在线状态识别与记忆检索方式**：当前状态如何触发检索、相似度/核/
   预测器如何定义；不得依赖旧样本或未来信息。
5. **如何影响神经元更新**：通过 7 维动作的哪些分量、以什么规则作用于
   优化器/梯度；必须说明与 H6_eff 冻结构的接口。
6. **与已有机制的关键区别**：与其余 19 项、以及历史 R41–R60 的实质差异。

统一硬约束：不依赖任务 ID、任务索引、epoch、旧样本或未来信息；不修改
H6_eff、20 项定义、10/30/200ep 阈值；不允许 fallback、Top-K 或人工挑选。

## 实现前置门

- Stage 1F 晋级基础设施已通过，不再重建。
- `build_policy61("R61-Mxx")` 在权威实现完成前必须 fail-closed。
- 每个机制需要独立实现 + 独立机制行为测试，证明其计算路径真实存在；
  普通动作控制器不得冒称“学习功能状态的胶质系统”。

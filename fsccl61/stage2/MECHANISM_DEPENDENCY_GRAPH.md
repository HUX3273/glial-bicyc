# FSCCL-61 Stage 2A — M01–M20 实现依赖图与并行计划

## 1. 公共前置基础 F0

F0 Runtime Data Contract 必须先完成一次：
- 7D Transition61（state/action/outcome/next_state）；
- versioned state feature schema；
- per-layer bounded signals；
- per-class current-training-batch summaries；
- gradient sketch 与 functional Jacobian sketch 的可选字段；
- strict action projection、hook counters；
- neutral-action bit-equivalence。

F0是公共数据/审计基础，不是机制，不产生性能筛选结果。机制不依赖的可选 signal 不应阻塞其开发。

## 2. 机制依赖表

| 机制 | 直接依赖 | 并行条件 |
|---|---|---|
| M01 | F0 state/transition | predictive encoder 独立 |
| M02 | F0 + action-matched outcome pairs | 与 M01并行 |
| M03 | F0 + stable state coordinates | 与 M01/M02并行 |
| M04 | F0 + online prototypes | 与 M05/M20并行但算法独立 |
| M05 | F0 + state prototype IDs | 与 M04/M20并行 |
| M06 | F0 + online eligibility traces | 与全部机制并行 |
| M07 | F0 + safe perturbation/propensity logger | 与 M19并行；不可借用 M19结果 |
| M08 | F0 + per-class batch aggregates + prototype signature | G3完成后 |
| M09 | F0 + per-layer sparse conflict sketches | G2完成后 |
| M10 | F0 + 64D feature-functional Jacobian + total-loss feature gradient | 共享采集后独立预测损伤 |
| M11 | F0 + 同坐标Jacobian + KD feature gradient | 与M10共享导数采集，不共享basis/决策 |
| M12 | F0 + per-layer sampled update RMS + four independent dose models | G2更新采样接口完成后 |
| M13 | F0 + acquisition proxy history | 与 M06并行 |
| M14 | F0 + per-class training loss/margin deltas | G3完成后 |
| M15 | F0 + bounded gradient sketches | 与 M09/M10/M11并行 |
| M16 | F0 + two-objective outcome proxy | 与 M17/M19并行 |
| M17 | F0 + state-action transition model API | 与 M03并行但模型类别不同 |
| M18 | F0 + mechanism-local meta-rate | 与 M06/M15并行 |
| M19 | F0 + LEBT/APG channel-specific ledger | 与 M07并行但不依赖其机制结果 |
| M20 | F0 + state prototype/relation map | 与 M04/M05并行 |

## 3. 六个并行工作包

- WP-A Predictive representations/dynamics：M01、M02、M03、M17
- WP-B State/context/memory topology：M04、M05、M20
- WP-C Credit/causal/meta learning：M06、M07、M18
- WP-D Class-conditional function：M08、M14
- WP-E Gradient geometry/consequence：M09、M10、M11、M12、M15
- WP-F Multi-objective/channel arbitration：M13、M16、M19

工作包可以并行设计和单测；代码集成、机制可约化性审查、运行时验证和最终提交由 Brain 负责。Executor 不负责机制定义或重新映射。

## 4. 实施流水线

1. Brain实现 F0 数据契约和审计接口。
2. 六工作包并行完成独立 learner、memory、retrieval、action mapping 与 CPU 行为测试。
3. Brain进行可约化性审查，合并数学等价实现，关闭无真实学习/无真实动作路径的伪机制。
4. Brain将通过审查的机制逐个集成进 build_policy61；未实现 ID 仍 fail-closed。
5. 全部单测、运行时集成、neutral bit-equivalence、7D action audit、source manifest 通过后，才交给 Executor 执行 20×2 seed 的 10ep 候选与配对 SHUF。
6. Keep=0合法；不允许 fallback/Top-K。30ep须 Brain 独立复核后授权。

## 5. 依赖图

~~~mermaid
flowchart TD
  F0[Transition61 + state/action contract]
  F0 --> A[M01 Predictive representation]
  F0 --> B[M02 Outcome contrastive]
  F0 --> C[M03 Koopman memory]
  F0 --> D[M04 Hierarchical context]
  F0 --> E[M05 Transition graph]
  F0 --> F[M06 Delayed credit]
  F0 --> G[M07 Causal micro-intervention]
  F0 --> H[M13 Acquisition plateau]
  F0 --> I[M16 Pareto memory]
  F0 --> J[M17 Predictive model control]
  F0 --> K[M18 Metaplasticity]
  F0 --> L[M19 Channel arbitration]
  F0 --> M[M20 Cross-state transfer]
  G2[Per-layer gradient/outcome sketches]
  F0 --> G2
  G2 --> N[M09 Sparse collision repair]
  G2 --> O[M11 Nullspace protection]
  G2 --> P[M12 Layer consequence map]
  G3[Per-class train-batch summaries]
  F0 --> G3
  G3 --> Q[M08 Class hazard memory]
  G3 --> R[M14 Class acquisition elasticity]
  G4[Feature-functional Jacobian + total/KD feature gradients]
  F0 --> G4
  G4 --> S[M10 Jacobian damage predictor]
  G4 --> O
  G5[Bounded gradient sketches]
  F0 --> G5
  G5 --> T[M15 Gradient novelty memory]
~~~

## 6. 严格边界

- 可并行不代表可提前组合。
- F0只提供数据和审计，不实现任何机制的决策算法。
- 任何机制若要求超出 7D action 的新更新通道，必须暂停并提交接口变更提案；禁止私加第八维或绕过 action audit。
- 本依赖图不改变 10ep/30ep/200ep阈值，也不授权训练。

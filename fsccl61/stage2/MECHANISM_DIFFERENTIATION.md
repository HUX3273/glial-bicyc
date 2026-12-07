# FSCCL-61 Stage 2A — 机制差异、重叠与可约化性审计

## 1. 主学习对象矩阵

| ID | 学习对象 | 记忆组织 | 决策依据 |
|---|---|---|---|
| M01 | 预测充分状态表示 | predictive embedding | 状态/结果预测 |
| M02 | 结果条件状态相似性 | outcome prototypes | 结果等价簇 |
| M03 | 连续状态演化算子 | Koopman operators | 线性动力学 rollout |
| M04 | 多尺度上下文归属 | parent/leaf hierarchy | 层级上下文后果 |
| M05 | 状态转移关系 | directed graph | 已观测出边 |
| M06 | 延迟结果归因 | eligibility traces | TD error |
| M07 | 局部动作因果效应 | paired intervention ledger | 对称剂量导数 |
| M08 | 类别功能损伤风险 | class hazard table | class-conditioned hazard |
| M09 | 稀疏功能冲突原子 | sparse collision dictionary | top-k activations |
| M10 | 更新对功能的预测损伤 | Jacobian sketches | J·Δθ |
| M11 | 历史功能保护几何 | Jacobian row/nullspace bases | gradient leakage |
| M12 | 四层更新后果 | four layer consequence models | per-layer utility |
| M13 | 获取平台概率 | acquisition trajectories | plateau probability |
| M14 | 类别获取弹性 | class-wise action slopes | gain sensitivity |
| M15 | 梯度新颖性 | state-conditioned gradient sketches | projection residual |
| M16 | 获取—保持权衡 | local Pareto fronts | non-dominated actions |
| M17 | 状态—动作预测控制 | nonlinear transition ensemble | short-horizon rollout |
| M18 | 胶质自身可塑性 | state-specific meta-rates | adaptive memory/action gain |
| M19 | LEBT/APG通道边际效用 | two channel ledgers | channel-specific utility |
| M20 | 跨状态关系迁移 | transfer maps | transformed source policy |

## 2. 必须保留的区别

### M01 / M02 / M03 / M17
- M01学习预测充分状态表示，不直接求最优动作。
- M02学习结果条件化的状态相似性。
- M03学习 Koopman 线性演化算子，核心检验是多步状态预测。
- M17学习一般非线性状态—动作模型并显式搜索候选动作 rollout。
- 若 M01只实现一个线性 next-state 回归器且没有独立表示学习，则退化为 M03 的低秩线性版本，必须合并或重写。

### M04 / M05 / M20
- M04是子上下文到父上下文的层级关系。
- M05是时间上真实观测到的有向转移。
- M20是源状态后果规律向目标状态的映射，不要求两状态时间相邻。
- 仅用 kNN 找不同状态不构成 M20；必须学习并验证 transfer map。

### M06 / M07 / M16
- M06回答结果何时出现、如何归因给早先动作。
- M07通过真实成对剂量干预估计局部因果导数。
- M16保存多目标下的非支配历史解，不做探索或延迟信用分配。
- M07若没有实际干预和 propensity 记录，直接 NO-GO。

### M08 / M14
- M08预测类别功能损伤概率（hazard）。
- M14估计类别 acquisition 对动作剂量的边际敏感度（elasticity）。
- 都只能使用当前训练标签，不得使用测试标签或旧样本。

### M09 / M10 / M11 / M12 / M15
- M09检索少量历史冲突原子。
- M10预测一次候选更新造成的功能变化。
- M11利用 Jacobian 几何估计保护子空间，并在四层动作接口内作 blockwise leakage attenuation；不是精确全参数投影。
- M12学习四层各自的状态—动作—结果函数。
- M15比较当前梯度 sketch 与历史条件分布，衡量 novelty。
- M10/M11可共享 Jacobian sketch 采集，但目标和决策不同；若 M11只读 M10 的 damage scalar，则两者等价。
- M12若只有静态层比例，退化为手工先验；M09若无稀疏激活，退化为稠密 M12。

### M13 / M14 / M18
- M13预测 acquisition 曲线平台化。
- M14预测类别对动作剂量的 acquisition 斜率。
- M18调节胶质自身记忆更新率与响应增益。
- M18若只改 neuron lr_mult、内部 meta-rate 不影响记忆学习，则只是普通状态条件 LR controller。

### M16 / M19
- M16优化一般 acquisition/retention Pareto 前沿。
- M19只学习 LEBT KD 与 APG 梯度通道的独立边际效用。
- M19若不能分别追踪真实通道剂量和结果，不成立。

## 3. 与历史 R41–R60 的隔离

R41–R60 是历史控制策略，不是 M01–M20 的定义来源。不得把以下内容重新命名为 M 机制：
- 状态→动作固定规则门控；
- activity EMA 或快慢 EMA 本身；
- 简单 prototype kNN 或 prototype relation graph；
- 固定动作中心平移、clip、DoseBalancer 的输出；
- action variance、gradient norm 或单一 reward scalar；
- 固定 layer1–4 比例；
- 没有真实干预的自然相关性；
- 没有跨状态变换的最近邻动作复制。

## 4. 历史失败约束

既有实验已表明：训练期 spectral damping 无收益；activity EMA/scalar state gate 不足以证明功能记忆；局部 repeat/conflict 信号区分力不足；动作中心/剂量不匹配会制造伪增益；head-only handoff 与 representation takeover oracle 未形成稳定性—可塑性前沿改善；单纯提升 acquisition 常伴随 forgetting。新机制必须学习可复现的历史状态—更新—后果关系，并在严格匹配控制下影响真实 H6 更新。

## 5. 可约化性审计规则

机制行为测试前逐项比较：
1. 输入表示与归一化；
2. 记忆 sufficient statistic；
3. 在线学习目标/损失；
4. 检索和决策函数；
5. 输出 7D action 与因果路径。

若两机制的上述对象相同或存在一一映射使输出相同，必须合并，不能靠命名区分。共享底层工具（例如 Jacobian sketch）不自动构成等价，前提是学习目标、预测量和可检验动作路径不同。

## 6. 最低机制通过证据

- 状态变化使记忆按定义更新；
- 历史结果使预测器/图/原型/前沿/子空间改变；
- 当前状态检索到的记忆对动作产生非零且可解释的影响；
- donor/shuffled memory 替换后预测或动作可审计地改变；
- 固定动作不能复现机制输出；
- 中性动作下 H6_eff bit-equivalence 不被破坏；
- 无 task ID/index/epoch/test labels/old samples/future state；
- 10ep 只筛选是否进入 30ep，不构成机制有效或最终目标达成的证据。

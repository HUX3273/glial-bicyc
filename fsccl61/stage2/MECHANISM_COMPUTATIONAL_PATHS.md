# FSCCL-61 Stage 2A — M01–M20 六规格与最小计算路径

本文件是正式实现前的冻结规格，不是训练结果。每项均包含状态输入、记忆、学习关系、在线检索、神经元更新影响和区别。

## 0. 共用数据对象

x_t ∈ R^32：StateObserver 的在线状态；a_t ∈ R^7：完整执行动作；y_(t+1)：动作后结果代理；经验 (x_t,a_t,y_(t+1),x_(t+1)) 仅在结果出现后入库。

当前结果代理不是 held-out old-task accuracy。它主要由训练 batch 的 loss/accuracy、旧 prototype margin proxy 和 update efficiency 构造；在线模型必须把它标为 proxy，最终由官方离线评估判断真实 CL 效果。

## M01 — Predictive Functional State Representation

1. **状态输入**：标准化 x_t 与最近已执行动作 a_(t-1)，不含 task/epoch 标识。
2. **胶质记忆**：在线编码器 z=f_phi(x)，预测头和有界状态—动作—结果经验缓存。
3. **学习关系**：学习 z 是否足以预测下一功能状态与结果；目标为状态预测误差加结果预测误差。
4. **在线检索**：当前 x 编码成 z，在预测空间检索相似历史状态，并结合预测不确定性加权。
5. **更新影响**：预测 acquisition/retention/damage 映射到 distill_mult、apg_blend、lr_mult 和 layer scales。
6. **区别**：学习预测充分的状态表示；不是 M02 的结果对比、M03 的线性动力算子，也不是 EMA。

最小流程：encode(x_t)；用 z_t 与 a_t 预测 x_(t+1),y_(t+1)；结果观测后更新 encoder/head；用当前预测风险产生 a_t。训练目标只在 next state/outcome 已观察后更新。

## M02 — Outcome-Contrastive Functional States

1. **状态输入**：x_t、完整 a_t，以及动作之后观测到的 y_(t+1)。
2. **胶质记忆**：结果条件化状态原型，保存嵌入均值、结果分布、动作剂量邻域和置信度。
3. **学习关系**：动作剂量匹配的经验若结果相似则拉近状态嵌入，结果相反则推远；采用 action-matched contrastive loss。
4. **在线检索**：当前状态检索结果原型；仅比较动作剂量相近的经验，避免动作差异成为伪状态差异。
5. **更新影响**：按当前状态属于高获取、高保持或高损伤结果簇的概率，调节 7D 动作。
6. **区别**：按结果等价性组织状态；M01按预测充分性，M05按转移拓扑组织记忆。

最小流程：构造 action-matched positives/negatives；在线更新状态嵌入；按结果原型读出当前结果类别与置信度；产生动作。未匹配剂量的结果不能直接作正负对。

## M03 — Koopman Functional Dynamics Memory

1. **状态输入**：低维状态坐标 z_t=P x_t 与动作偏差 a_t-a_0。
2. **胶质记忆**：动作条件 Koopman 算子 K_0...K_7、在线 RLS 统计和残差协方差。
3. **学习关系**：拟合 z_(t+1)=K_0 z_t + Σ_i (a_i-a_0_i)K_i z_t + ε_t。
4. **在线检索**：当前 z_t 输入算子，预测候选动作对下一功能状态的影响；残差大则降低置信度。
5. **更新影响**：根据预测损伤和获取选择候选动作，主要影响 apg_blend、lr_mult、layer scales。
6. **区别**：显式学习线性演化算子；M17做非线性模型预测控制，M05保存离散转移图。

最小流程：RLS 更新 action-conditioned K；对安全动作预测一至数步 z；按保守预测效用选动作。必须报告算子稳定性和多步误差。

## M04 — Hierarchical Functional Context

1. **状态输入**：x_t 与最近在线转移摘要，不加入 task-boundary token。
2. **胶质记忆**：两级上下文树；叶节点表示局部功能微状态，父节点表示共享慢变功能上下文；节点存储结果分布与动作后果。
3. **学习关系**：学习局部状态到上层上下文的软归属，以及不同层级上下文下的 action→outcome 关系。
4. **在线检索**：先检索父上下文，再在父节点内检索叶节点；节点合并/分裂只由支持度与预测残差驱动。
5. **更新影响**：父上下文给出稳定保留偏好，叶节点给出局部获取/损伤修正，合成为 7D 动作。
6. **区别**：层级上下文归属；M05是有向时间转移，M20是跨状态映射。

最小流程：soft-assign parent and leaf；观测转移后更新节点统计；按层级权重组合节点动作策略。不能按任务边界创建节点。

## M05 — Functional Transition Graph

1. **状态输入**：标准化 x_t 与最近动作 a_t。
2. **胶质记忆**：稀疏有向图；节点是功能状态原型，边保存动作条件转移概率、结果分布和置信度。
3. **学习关系**：学习真实在线出现的状态原型间转移及边上的 acquisition/retention 后果。
4. **在线检索**：当前状态软匹配节点并检索已观测出边；不使用未来边。
5. **更新影响**：按当前节点的历史高效动作边输出 7D 动作，低置信度时收缩至中性点。
6. **区别**：显式拓扑；M03是连续线性算子，M04是层级树，M20是关系映射。

最小流程：match node u；观测 x_next 后 match v 并更新 edge(u,a,v,y)；当前决策只读已有出边。

## M06 — Delayed Functional Credit Assignment

1. **状态输入**：x_t、a_t 和历史状态—动作特征。
2. **胶质记忆**：状态—动作 eligibility trace 与价值估计；trace 按在线步数衰减。
3. **学习关系**：将延迟出现的功能结果分配给更早的状态—动作，使用 TD(λ) 误差而非单步 reward。
4. **在线检索**：当前状态激活相似 eligibility traces；只累积已经观测的结果。
5. **更新影响**：延迟 acquisition/retention value 调节 distill_mult、apg_blend、lr_mult、layer scales。
6. **区别**：核心是时间信用分配；M07估计因果动作导数，M16保存多目标前沿。

最小流程：e_t=λγe_(t-1)+φ(x_t,a_t)；δ_t=r_t+γV(x_next)-V(x_t)；观测后用 δ_t e_t 更新。不能因 task boundary 清空 trace。

## M07 — Causal Micro-Intervention Learner

1. **状态输入**：x_t、动作维度、历史干预剂量和已观测结果。
2. **胶质记忆**：状态邻域×动作维度的对称剂量探针 ledger，保存正负剂量、propensity、结果均值和方差。
3. **学习关系**：用真实 +δ/-δ 更新干预估计局部因果导数 ∂E[y|x]/∂a_i。
4. **在线检索**：检索当前状态附近已完成的探针对；覆盖不足时按不确定性选择一个维度探测。
5. **更新影响**：依据因果导数选择安全范围内的 7D 动作；探针本身也必须真实作用于 H6 更新并记录 propensity。
6. **区别**：主动剂量匹配因果探索；M02是被动对比，M19是通道效用仲裁。

最小流程：若局部因果估计不确定则执行安全的对称小探针；结果出现后估计差分斜率；后续动作按斜率选择。只记录自然相关性不算 M07。

## M08 — Class-wise Functional Hazard Memory

1. **状态输入**：x_t、当前训练 batch 的训练标签、每类训练 feature/loss 摘要和已存类别功能原型。
2. **胶质记忆**：按 class label（不是 task ID）索引的 hazard 记录，保存原型、类间 margin proxy、状态触发频率和历史损伤分布。
3. **学习关系**：学习哪些状态/动作会使某类功能原型关系或 margin proxy 恶化，估计 class-specific hazard。
4. **在线检索**：当前训练 batch 的类条件摘要匹配历史类别记忆；未观测类只保留历史估计并衰减置信度。
5. **更新影响**：类别风险聚合为 retention pressure，主要调节 distill_mult、apg_blend 和相关 layer scales。
6. **区别**：预测类别损伤风险；M14估计类别 acquisition 弹性，M09检索稀疏冲突原子。

最小流程：仅对当前训练标签计算 class summaries；更新 hazard 模型；按当前类别权重聚合风险并输出动作。禁止测试标签和旧样本。

## M09 — Sparse Functional Collision Repair

1. **状态输入**：x_t、新旧梯度冲突的分层/稀疏摘要和历史冲突状态。
2. **胶质记忆**：稀疏 collision dictionary；每个 atom 保存少量状态特征、受影响层、冲突符号/强度、后果和置信度。
3. **学习关系**：学习特定局部功能状态下，哪些稀疏冲突模式反复伴随 retention proxy 恶化。
4. **在线检索**：top-k 稀疏激活可靠 collision atoms；无可靠 atom 时不做修复。
5. **更新影响**：只调节被激活层的 layer scales，未触发层保持 1；必要时小幅修正 distill_mult。
6. **区别**：稀疏冲突原子修复；M12是四层 consequence function，M11是 Jacobian 几何保护。

最小流程：sparse_encode(gradient/state sketch)；观测结果后更新 atom consequence；top-k risk 产生稀疏 layer scales。必须报告稀疏激活率，不能把稠密向量称为 sparse。

## M10 — Functional Jacobian Damage Predictor

1. **状态输入**：x_t、当前 total loss 对 feature mean 的梯度 sketch，以及当前旧 prototype-distance proxy 的 feature-space Jacobian sketch。
2. **胶质记忆**：按功能状态保存历史 (J_f, g_total, predicted_damage, observed_margin_change)；J_f/g_total 均为同一确定性 64D CountSketch 坐标，不保存旧图像或 feature rows。
3. **学习关系**：用一阶近似 predicted_damage=max(0,-J_f·g_total) 预测 total-loss 梯度下降对旧 prototype-distance proxy 的损伤，并用后续 old-margin proxy 变化在线校准。
4. **在线检索**：按当前功能状态检索相似历史锚点，读取校准后的损伤预测和置信度。
5. **更新影响**：高预测损伤时提高 distill_mult/APG保护并降低 lr_mult；低风险时保留 H6_eff 可塑性。
6. **区别**：预测功能输出的局部变化；M11构造历史 Jacobian 敏感子空间并计算梯度泄漏。

最小流程：在当前训练 batch 计算 d(old-prototype-distance)/d(feature_mean) 与 d(total_loss)/d(feature_mean)，映射到相同64D sketch；结果出现后校准预测。该量是明确标记的旧 prototype-distance proxy，不是 held-out accuracy，也不是完整参数空间 Jacobian。

## M11 — Functional Nullspace Protection

1. **状态输入**：x_t、当前 KD feature-gradient sketch 和历史 feature-space functional Jacobian sketches。
2. **胶质记忆**：按功能状态保存历史 Jacobian 行向量，在线 SVD 得到敏感子空间 basis。
3. **学习关系**：学习哪些 feature-update 方向会改变历史旧 prototype-distance proxy，估计当前 KD feature gradient 向敏感子空间的泄漏。
4. **在线检索**：按当前状态检索历史 Jacobian，构造低秩 basis，计算 feature-gradient projection ratio。
5. **更新影响**：用 layer4 scale 做显式 blockwise attenuation；feature-space 保护对应最终 ResNet stage，不宣称是全参数精确投影。
6. **区别**：基于 Jacobian 几何正交；M12基于四层独立经验 consequence models。

最小流程：B=svd(J_f历史集合)；leak=||BB^Tg_f||/(||g_f||+ε)；仅降低 layer4 scale 并保持四层 mean-one。basis 必须来自实际 proxy Jacobian，不得随机初始化。

## M12 — Layer-wise Functional Consequence Map

1. **状态输入**：x_t、四个 ResNet stage 的梯度冲突、实际 sampled parameter update RMS，以及四维 layer-scale dose。
2. **胶质记忆**：四个独立 online consequence models F_l(x, a_layer1:4, update_rms_l)→(acquisition_proxy, retention_proxy)。
3. **学习关系**：在四维 layer-scale 正交小扰动下，学习每层自身更新量与全局 acquisition/retention proxy 的条件边际关系，并显式控制其他层剂量。
4. **在线检索**：分别查询四个层模型，对每层在低/高剂量下的预测效用求差，得到 layer-specific marginal utility。
5. **更新影响**：输出四个 layer scales；使用有界 mean-one projection 保持 7D action contract。
6. **区别**：学习四个独立层级 consequence functions；M09只检索稀疏冲突原子，M11从 Jacobian 几何估计敏感子空间。

最小流程：每层在线更新独立 RLS consequence model；观测实际 sampled update 与 proxy outcome 后校准；按各层预测边际效用分配更新预算。模型学习的是层剂量的条件后果，不将全局 outcome 简单复制成四个伪标签。

## M13 — Acquisition Plateau Predictor

1. **状态输入**：x_t 中 acquisition EMA、loss/accuracy 快慢趋势、update efficiency 和近期结果。
2. **胶质记忆**：局部 acquisition trajectory 片段库，保存趋势、动作与后续 acquisition 增量/平台概率。
3. **学习关系**：预测当前状态下继续相似更新的边际 acquisition 是否趋近于零。
4. **在线检索**：检索相似趋势轨迹，输出 acquisition 增量分布和不确定性。
5. **更新影响**：平台风险高且 retention 风险低时调整 lr_mult 或 distill_mult，释放 acquisition 能力。
6. **区别**：预测 acquisition 饱和；M14是 class-wise elasticity，M17是完整动作 rollout。

最小流程：预测 p_plateau=P(未来 acquisition 增量<ε | trajectory)；按 p_plateau 和 retention risk 生成动作。模型只在后续结果出现后更新。

## M14 — Class-wise Acquisition Elasticity

1. **状态输入**：当前训练 batch 按真实 class label 汇总的 CE/KD loss、logit margin、feature summary 和动作剂量。
2. **胶质记忆**：每类 action→acquisition slope/elasticity 估计与置信区间，按 class label 索引。
3. **学习关系**：估计每类训练表现对 distill_mult、apg_blend、lr_mult 或 layer scales 的局部敏感度。
4. **在线检索**：当前 batch 出现的类触发其 elasticity；未出现类沿用历史估计并衰减置信度。
5. **更新影响**：按当前类的获取弹性和 retention hazard 权重调整蒸馏及 layer scales。
6. **区别**：M14估计类别获取收益斜率；M08估计类别功能损伤概率。

最小流程：按当前训练标签计算 per-class loss/margin delta；在线回归 action_delta→acquisition_delta；按当前类权重聚合。没有 per-class 信号不能声称 class-wise。

## M15 — Functional Gradient Novelty Memory

1. **状态输入**：x_t 与当前 g_new/g_old 的低维梯度 sketch。
2. **胶质记忆**：按功能状态存储梯度 sketch 均值/低秩子空间及其后果分布；不保存旧样本或完整旧梯度。
3. **学习关系**：学习当前梯度相对历史功能梯度分布的 novelty/residual 与后续 acquisition/retention 的关系。
4. **在线检索**：当前梯度 sketch 投影到相似状态记忆子空间，计算 novelty 和置信度。
5. **更新影响**：新颖且低损伤时允许更高 lr_mult/层级可塑性；熟悉且高冲突时加强 distill_mult/apg_blend 保护。
6. **区别**：梯度分布 novelty；M11衡量 Jacobian 保护子空间泄漏，M03预测状态动力学。

最小流程：q=sketch(g_new,g_old)；novelty=||q-U_xU_x^Tq||；结果出现后更新状态条件梯度记忆；按 novelty/risk 输出动作。sketch RNG 必须与训练 RNG 隔离。

## M16 — Retention-Acquisition Pareto Memory

1. **状态输入**：x_t、完整 a_t、已观测 acquisition/retention proxy。
2. **胶质记忆**：每个局部状态邻域保存非支配 action-outcome 集合、置信区间和支持数。
3. **学习关系**：学习不同动作下 acquisition 与 retention 的 Pareto 前沿，不提前压成任意加权 reward。
4. **在线检索**：检索当前状态邻域的 Pareto 集；删除被可靠支配的经验。
5. **更新影响**：在前沿上按当前预测风险选一个 7D 动作；平局时选更接近中性点者。
6. **区别**：显式多目标非支配记忆；M17做 rollout，M19只仲裁 LEBT/APG 通道。

最小流程：retrieve local front；加入新观测并更新 non-dominated set；在前沿上做保守选择。acquisition 与 retention 必须保留为两个独立轴。

## M17 — Predictive Functional Model Control

1. **状态输入**：x_t、候选 7D 动作和近期状态—结果转移。
2. **胶质记忆**：非线性 one-step transition ensemble，保存预测均值、方差和模型残差。
3. **学习关系**：学习完整状态—动作到下一状态/结果的函数，并用 ensemble disagreement 估计不确定性。
4. **在线检索**：对安全候选动作做短视野 rollout；只用当前和历史观测。
5. **更新影响**：选择保守预测效用最高的完整 7D 动作，并惩罚不确定性和过大剂量。
6. **区别**：显式模型预测控制；M03是 Koopman 线性动力学，M01是预测充分表示但不搜索动作序列。

最小流程：for safe action candidates, rollout ensemble for bounded horizon；score predicted acquisition-retention-uncertainty-dose；choose argmax。候选集不按任务或 epoch 改变。

## M18 — State-conditioned Metaplasticity

1. **状态输入**：x_t、记忆检索置信度、预测误差和近期结果。
2. **胶质记忆**：每个状态原型保存 glial learning-rate/plasticity-gain 参数及其稳定性统计。
3. **学习关系**：学习不同状态下胶质记忆更新速度和策略响应敏感度应如何变化。
4. **在线检索**：当前状态命中原型后读取局部 meta-rate；新状态从保守全局先验开始。
5. **更新影响**：meta-rate 调节动作偏离中性点的幅度/响应速度，再经 7D 动作影响 H6 更新。
6. **区别**：M18学习胶质自身的可塑性；M15学习梯度 novelty，M06学习延迟信用。

最小流程：eta_g(x)=bounded_state_rate(uncertainty,stability)；用 eta_g 更新局部记忆；action_delta=eta_g×policy_signal。必须同时报告 meta-rate 和实际 neuron action。

## M19 — LEBT-APG Functional Channel Arbitration

1. **状态输入**：x_t 与 LEBT 蒸馏、APG 梯度通道各自的剂量/结果摘要。
2. **胶质记忆**：两个独立 channel ledgers，分别保存状态条件收益、损伤和不确定性。
3. **学习关系**：学习在何种功能状态下增加 LEBT dose 或 APG dose 的边际 acquisition/retention 结果。
4. **在线检索**：当前状态分别查询两个通道模型；若效果共线则降低仲裁置信度。
5. **更新影响**：主要通过 distill_mult 与 apg_blend 仲裁；其他动作默认中性，除非有独立证据。
6. **区别**：只分解仲裁真实 LEBT 与 APG 通道；M16是一般 Pareto，M07是主动因果探针。

最小流程：分别更新 Q_LEBT(x,d) 与 Q_APG(x,b)；在冻结动作范围内分配通道剂量；动作日志必须能对应真实 KD 与 APG 路径。

## M20 — Cross-state Functional Transfer

1. **状态输入**：当前 x_t 与已学习状态原型之间的关系特征。
2. **胶质记忆**：跨状态 transfer maps T_(i→j)，保存源/目标关系变换、动作后果映射和不确定性。
3. **学习关系**：学习源状态中的 action→outcome 规律在目标功能状态何时可迁移、需要怎样变换。
4. **在线检索**：当前状态匹配目标原型，寻找有足够关系证据的源状态映射；无支持时退回中性动作。
5. **更新影响**：将源状态策略经 transfer map 变换为目标状态 7D 动作，并按迁移不确定性收缩至中性点。
6. **区别**：显式跨状态关系迁移；M04是层级归属，M05是时间转移图，M01是预测状态表示。

最小流程：match target state；retrieve supported source→target maps；transform source policy; confidence-weighted combine with neutral action。最近邻复制动作不构成 M20。

## 共用在线时序

1. act：只读取上一已观测状态与历史记忆。
2. forward/loss：只用当前训练 batch 与训练标签。
3. gradient probe：若机制需要，在 optimizer.step 前计算可用梯度/分层 sketch。
4. backward、clip、按 7D action 修改更新、optimizer.step。
5. observe：更新后读取训练 proxy 和 next state，再更新胶质记忆。

若机制必须在梯度可见后决策，需明确把该机制的决策点移到 optimizer.step 前，并重新做 neutral-action bit-equivalence；不得在 act 中读取未来梯度。

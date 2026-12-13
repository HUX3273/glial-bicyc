# B01 — Gong, Pasqualetti, Papouin & Ching (2024). Astrocytes as a mechanism for contextually-guided network dynamics and function

- **期刊/状态**：PLOS Computational Biology 20(5): e1012186（2024-05-31，开放获取，CC-BY）
- **代码**：官方 `github.com/lukegong20/Neuro-astrocyte-networks-and-Multi-armed-bandits`（`192a67f`；
  `NeuAstro_algorithm.py` / `RNN_bandit_algorthims.py` / `Traditional_bandit_algorithms.py` / notebook）。
  本地快照：`literature/biology/repositories/Gong2024_neuro-astrocyte-bandits/`
- **阅读覆盖**：全文逐节读完（Abstract→Introduction→Results→Discussion→Methods→Data Availability；
  参考文献 69 条为书目列表，逐条核对过涉及的核心引用）。无附录正文（S1 Appendix 为 PDF 补充，
  未能本地获取，标注为未读部分——其中主要是数学证明细节与附加消融）。

## 1. 它回答什么研究问题
星形胶质细胞与神经元在**时间尺度分离**下的嵌套反馈闭环，能否、以及为何能让网络在
**上下文相关的非平稳任务**中持续学习——即"慢状态调节"是否构成一种可计算的元可塑性（meta-plasticity）。

## 2. 核心答案（论文事实）
1. 能。含胶质闭环的网络在**非平稳 multi-armed bandit**（flip-flop 切换 / 平滑变化）上保持
   近平稳的渐近 regret；所有对照（vanilla RNN、2 层 LSTM、GRU、DUCB、SWUCB、UCB、TS）regult 持续上升。
2. 时间尺度分离是**必要条件**：τ=1（胶质与神经元同尺度）→ 切换上下文时旧策略被覆写、regret 重新累积
   （论文明确类比 catastrophic forgetting）；τ≤0.01（≥2 个数量级分离）→ 总能适应，且方差更小。
3. **仅"慢"不够**：零假设模型（去掉胶质闭环、给神经元加被动的慢钾门控）只能学平稳任务。
   起作用的是**嵌套反馈闭环结构**，不是慢时间尺度本身。
4. 机制（奇异摄动分析）：慢胶质状态 z 作为**伪分岔参数**，改变神经元-突触子系统的向量场形状
   （鞍结分岔把单不动点系统变为三不动点系统）——即胶质状态把快系统**在不同动力学 regime 之间切换**。

## 3. 方法假设与数学定义
- 率基 CTRNN + Hebbian 突触 + 胶质层的三层 ODE（Eq.1a–d / 离散化 Eq.11–12）：
  - 神经元：`τn ẋ = −a x + W φ(x) + u`（φ = sigmoid）
  - 突触：`τw ẇ = −b w + c·φφ + d·ψ(z)` ——**胶质输出作为加性慢驱动直接进入可塑性规则**（不是乘性门控！）
  - 胶质：`τa ż = −e z + F ψ(z) + h·φφ + v`（ψ = tanh；f = 胶质间 gap-junction 耦合；
    v = 外部上下文信号，如环境切换提示）
- 超网络（hypernetwork）表示：星形-神经元连接全部是"超边"，星形胶质细胞以 1:2 比例覆盖神经元。
- 端到端 REINFORCE + Adam 训练（C/D/F/H/Win/Wout 全可训练）；n=128, m=64, γ=0.1, τ=0.01。
- regret 定义 Eq.3；上下文以标量信号 v ∈ {−1,0,1} 进入胶质层与输入层（对照架构同样拿到该信号
  ——**性能差异来自胶质动力学机制，不是信息不对称**，这是公平性关键设计）。

## 4. 模块/架构与信息流
两个闭环：神经元↔突触（快）；神经元活动→胶质状态→突触可塑性（慢）。
关键不对称：胶质对突触是**加性偏置**（d·ψ(z)），胶质对自身活动接受**二阶神经相关输入**（h·φφ）。

## 5. 关键实验/消融/失败边界
- 平稳任务：与其他方法同阶——胶质结构不伤害平稳性能（先决条件）。
- 非平稳任务：决定性优势，跨 3-臂/更多臂、单 run/10 run 一致。
- 消融：τ 扫描（0.01→1）、钾门控零假设、胶质:神经元比例扫描（非平稳最优 ~7/10，
  过高过低都差）、PC 投影显示不同上下文形成**不同的突触权重轨迹**且互不覆写。
- 局限（作者自述）：sufficiency 而非 necessity；未建模 tiling 与 gap-junction 结构；
  上下文信号是理想化的干净标量。

## 6. 代码 ↔ 论文对应
`NeuAstro_algorithm.py` 实现离散化 Eq.11–12 的隐藏层；`RNN_bandit_algorthims.py` 是对照
LSTM/GRU/vRNN；`Traditional_bandit_algorithms.py` 是 UCB/TS/DUCB/SWUCB；notebook 复现 Fig 3/4。

## 7. 对 H6 跨协议泛化的可迁移经验（我的综合判断，标注为推论/新假设）
- **【直接命中我们 C5/C6 的失败机理】** C5/C6 的 reliability gate 是**乘性 clip 门控**（g=clip(1−a·r,…)
  乘到搬运更新上）——正是本文零假设一类的"被动慢调节"，没有嵌套闭环。Gong 的结果预言：
  这类机制在"上下文（协议）切换"时会覆写旧策略、且在长预算下失效——与我们 200ep 预算反转
  （新类出生精度崩塌）的观测一致。**修正方向不是更强的门，而是把门改成"慢状态 + 加性驱动 + 闭环"**。
- **【可检验的新候选方向 C10】** 把可靠度统计量从"静态每类标量门"升级为**慢状态变量 z_c**：
  `τz ż_c = −e z_c + h·(当前任务的类间漂移证据) + v_c`，然后以**加性项** d·ψ(z_c) 进入搬运/
  蒸馏的更新规则（如对 routed residual 的目标、或对 cov 收缩率的偏置）。τz 取任务边界的数量级
  （跨边界积分，不逐 epoch 重算）——对应"≥2 个数量级时间尺度分离"的必要性结论。
- **【协议无关性论证素材】** 本文的公平性设计（所有对照拿到同样上下文信号）正是 H6 论文需要的
  论证方式：性能差异必须归因于机制结构而非信息。写 related work / discussion 时可直接引用其
  τ=1 反例与钾门控零假设的论证模式。
- **【不可迁移】** bandit 任务无"任务级 accuracy matrix"，Eq.27 协议不适用；其 REINFORCE 端到端
  训练与 H6 的"冻结骨干 + 边界期适配"结构不同；不能把 128/64 的网络比例硬搬到 H6 的类空间。

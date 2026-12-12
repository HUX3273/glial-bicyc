# 02 · MACIL（ICML 2025）— Navigating Semantic Drift in Task-Agnostic Class-Incremental Learning

- 作者：Fangwen Wu, Lechao Cheng, Shengeng Tang, Xiaofeng Zhu, Chaowei Fang, Dingwen Zhang, Meng Wang（浙江实验室 / 合肥工业大学 / 西电 / 西工大）。PMLR 267。代码：官方 `fwu11/MACIL` @ `5bb6bd0bb7`。
- 阅读覆盖：全文 12 页（正文 8 页 + 参考文献；无附录），含 Alg. 1、表 1–4、图 1–3 文字说明。

## 1. 回答了什么问题

预训练 ViT + 参数高效微调（LoRA）能在任务 ID 未知时保持可塑性，但增量更新会同时改变旧类特征的一阶与二阶矩——作者称之为 **Semantic Drift**（均值位移 + 方差形状变化）。问题：**如何在无旧数据时同时校准均值与协方差两阶矩？**

## 2. 给出的答案

L = L_cls（余弦/角度惩罚分类）+ L_cov + λL_distill（λ=0.4），任务特定 LoRA 聚合 W = W₀ + Σ_i B_iA_i。

1. **均值位移补偿 MSC**（SDC 路线）：任务训练后，对每个旧类 c，μ_c^t ≈ μ_c^{t−1} + Σ_i w_i·(φ^t(x_i) − φ^{t−1}(x_i)) / Σ_i w_i，w_i = exp(−‖φ^{t−1}(x_i) − μ_c^{t−1}‖²/2σ²)（x_i 为当前任务样本；越靠近该类旧均值的样本权重越大）。
2. **协方差校准 CC**（隐式）：L_cov = Σ_{c∈C^t} Σ_{i,j} |d_M(φ^t(x_i), φ^t(x_j), Σ_c^{t−1}) − d_M(φ^{t−1}(x_i), φ^{t−1}(x_j), Σ_c^{t−1})|。即"同一批当前样本在旧/新网络下的成对马氏距离（用该类旧协方差作度量）应一致"——不直接约束 Σ，而是约束它在马氏度量下的可观测效应。
3. **分类器对齐**：从 N(μ_c, Σ_c) 采样重训各任务头（CE）。
4. **patch token 自蒸馏**：L_distill = (1/L)Σ_j (1 − sim∠(p_j^t, c_t))·‖p_j^t − p_j^{t−1}‖²，与类 token 相似度低的 patch 被拉向旧网络的 patch（梯度在相似度计算处截断）。

**结果**（ViT-B/16-IN21K，SGD 0.01 + cosine，20/10 epochs，batch 48，3 seeds）：ImageNet-R 10 tasks A_last 81.88 / A_avg 85.95（基线 LoRA+角度损失 79.36/84.58；+MSC 80.81；+CC 80.70；MSC+CC 81.60；+PD 81.88）；ImageNet-A 64.14；CUB-200 90.52；CIFAR-100 91.94；5/20 tasks 同样最优。LoRA 结构（task-specific / shared / Hydra）差异很小。

## 3. 方法设计经验

- 均值与协方差是**互补的两个自由度**：单独 MSC +1.45、单独 CC +1.34、两者 +2.24（ImageNet-R A_last）。
- CC 的巧妙之处：不要求 Σ 不变，而要求"度量结构"不变（成对马氏距离一致）——避免直接对协方差矩阵做正则的困难。
- 采样重训分类器是这一族（SSIAT/SLCA/MACIL/EFC++/FeTrIL）的共同后处理步骤：先校准统计量，再校准判别器。
- 局限：只处理前两阶矩，高阶矩（偏度、峰度）未考虑。

## 4. 架构设计思路

冻结预训练 ViT + 任务 LoRA（推理时聚合全部 LoRA，无需任务 ID 预测）；每任务头独立；类统计量 (μ_c, Σ_c) 持久存储；训练期一个轻量几何正则（CC）+ patch 蒸馏；任务后 MSC + 采样重训头。

## 5. 与 H6 的关系

- "均值 + 协方差两阶矩都要校准"与 H6 的高斯原型搬运目标一致；MACIL 用**当前任务样本的成对马氏距离一致性**作为协方差校准的代理，BiCyc 官方实现里的 `pair_preserve`（批次内成对余弦几何）是其"余弦版"且已在 H6 中启用（λ_pair=0.05）。
- MSC 与 SDC/EFC++/CDS 的 APR 同属"用当前任务可观测位移推断旧类位移"；MACIL 的核权重是欧氏距离（SDC 原式），EFC++ 用 EFM 伪度量，CDS 用原型间余弦相似度——三者给出"该用什么距离加权"的三种答案。
- 预训练 ViT 设定，与 H6（from-scratch ResNet-18）差距大；结论只作设计原则。不能声称新颖。

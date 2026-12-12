# 05 · GACL（NeurIPS 2024）— Exemplar-Free Generalized Analytic Continual Learning

- 作者：Huiping Zhuang, Yizhu Chen, Di Fang, Run He, Kai Tong, Hongxin Wei, Ziqian Zeng, Cen Chen（华南理工 / 南科大）。NeurIPS 2024。代码：官方 `CHEN-YIZHU/GACL` @ `fc21369792`。
- 阅读覆盖：正文 10 页中的 Abstract、Introduction、Related Work、Method（exposed/unexposed 划分、Theorem 3.1、ECLG 分解、与 ACIL 的关系、Alg. 1）；实验章节与附录未逐项核对。

## 1. 回答了什么问题

传统 CIL 假设每任务类别互斥、每类样本数固定；真实场景是 **GCIL**：各任务类别数不固定、旧类可在后续任务重现、类间样本数不平衡。已有 GCIL 方法性能差或需存样例。问题：**解析学习（冻结表征 + 递归最小二乘）的"权重不变性"（增量 ≡ 联合训练）能否推广到 GCIL？**

## 2. 给出的答案

- 冻结预训练 ViT + Buffer 层（随机线性投影 + ReLU）→ 解析分类头（岭回归闭式解）。
- 把每任务的标签矩阵拆成 **exposed（已见过的类）** 与 **unexposed（首次出现的类）**：Y_k = [Ȳ_k | Ỹ_k]。
- **Theorem 3.1**：Ŵ^(k) = [Ŵ^(k−1) − R_kX_kᵀX_kŴ^(k−1) | R_kX_kᵀỸ_k] + R_kX_kᵀ[Ȳ_k | 0]，R_k = R_{k−1} − R_{k−1}X_kᵀ(I + X_kR_{k−1}X_kᵀ)⁻¹X_kR_{k−1}。即"未暴露类贡献的权重"（与 ACIL 相同的递归）+ **ECLG（exposed-class label gain）**（重现类对已见类别的增益）。当没有类重现时退化为 ACIL。权重与联合训练逐位相同。
- 无样例：只存自相关记忆矩阵 R_k（嵌入不可逆）。

## 3. 方法设计经验

1. 协议（类别是否重现、每任务类数、样本数分布）可以被纳入闭式解，从而不影响力学性质——**协议不变性来自"把协议差异写进更新公式"**。
2. 状态只需要一个与特征维度同阶的矩阵。

## 4. 架构设计思路

冻结预训练 ViT → 随机投影 + ReLU → 解析头；每任务一次递归更新（1 epoch 等价）。

## 5. 与 H6 的关系

- 与 ACIL/DS-AL 一起构成"协议不变性的解析路线"参照：**不变性要求表征冻结 + 更新精确**；H6 两者都不满足，因此只能追求"对协议不敏感"，且应把协议差异显式写进更新规则（而不是靠任务序号开关）。
- 直接技术不可移植（需冻结骨干）。
- 不能声称新颖。

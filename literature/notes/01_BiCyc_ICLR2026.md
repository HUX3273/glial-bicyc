# 01 · BiCyc（ICLR 2026）— Two-Way is Better Than One: Bidirectional Alignment with Cycle Consistency for Exemplar-Free Class-Incremental Learning

- 作者：Hongye Xu, Bartosz Krawczyk（Rochester Institute of Technology）。代码：官方 `HXuSz11/BiCyc_ICLR2026` @ `73c9717621`。
- 阅读覆盖：全文 23 页（正文 10 页 + 附录 13 页），含 Theorem 1 / Corollary 2 证明、Alg.1 伪代码、表 1–7、附录 A.1–A.6。
- 本篇是 H6 的算法基座，必须逐式对照官方仓库实现（`src/approach/bicyc.py`）。

## 1. 它回答了什么问题

原型式 EFCIL 的核心困难是表征漂移：骨干 f_{t-1}→f_t 更新后，旧类缓存的统计量失效，决策偏向新类。已有"漂移补偿"主流范式是两阶段、单向的：

- Stage I：CE + 蒸馏正则（D: z_new→z_old，把 f_t 拉向 f_{t-1}）；
- Stage II：骨干冻结后，在当前任务数据 D_t 上事后拟合 old→new 适配器 A，再把旧原型搬过去。

作者指出该范式有系统性偏差：传输只在事后优化、适配器只在新任务支持域上拟合，A 与 D 互为对偶却从未被联合约束，循环不一致随任务累积。问题是：**能否在主训练阶段就联合学习 A、D，并用循环一致性使二者近似互逆，使原型搬运更准确、遗忘更少？**

## 2. 它给出的答案

**方法**（S=64 特征空间，z_old=f_{t-1}(x)，z_new=f_t(x)）：

- 双向对齐 L_bi = ||D(z_new) − z_old||² + ||A(z_old) − stopgrad(z_new)||²。第一项更新 f_t 与 D（特征蒸馏）；第二项目标 detach，只更新 A。
- 循环一致 L_cyc = ||A(D(z_new)) − stopgrad(z_new)||² + ||D(A(z_old)) − stopgrad(z_old)||²。目标 detach，只稳定 (A,D)，不拉 f_t。
- 总损失 L = L_CE + λ_bi L_bi + λ_cyc L_cyc + α·L_ac（鲁棒抗坍缩）。
- Stage II：冻结 f_{t-1}, f_t, D，小学习率微调 A；再对每个旧类从 N(μ,Σ) 采样 M 个样本经 A 做蒙特卡洛 pushforward，重估 (μ̃,Σ̃)；新类统计用 D_t 在 f_t 下直接估计。
- 推理：Gaussian Bayes（实现里只保留二次型 Mahalanobis 项，丢弃 logdet 与先验）。

**理论**：

- Theorem 1（循环收缩）：白化空间 z̃=Σ^{-1/2}z 下 E||M z̃_new||²=||M||²_F，M=ÃD̃−I；σ_k(ÃD̃)→1，即 AD 近等距，防止秩/能量损失。
- Corollary 2（决策稳定）：均值搬运误差 δ_c ≲ √(ε²_old→new)，||Σ̃−Σ||₂ ≲ C₁√(ε²_old→new)+C₂ε_cyc,new；对数几率扰动 ≤ C_μ(δ_i+δ_j)+C_Σ||Σ̃−Σ||₂，小于 Bayes margin 时旧类决策不变。注意：搬运保真界 (25) 是"引用/假设"，未在文中证明。

**实验**（ResNet-18 from scratch，200ep，batch 256，5 runs）：

| 设置 | A_last | A_inc | F_last |
|---|---:|---:|---:|
| CIFAR-100 T10 BiCyc | 50.6±0.9 | 63.2±1.3 | 13.5±1.3 |
| CIFAR-100 T10 AdaGauss | 46.8±1.2 | 60.9±1.0 | 16.7±1.4 |
| CIFAR-100 T20 BiCyc | 41.5±1.1 | 56.5±1.3 | 16.6±0.9 |
| CIFAR-100 T20 AdaGauss | 37.9±1.0 | 54.4±0.8 | 21.0±1.5 |

消融（Alast/Ainc，T10 | T20）：无 L_bi 无 L_cyc 46.8/60.9 | 37.9/54.4；仅 L_bi 49.4/62.1 | 40.2/55.8；仅 L_cyc 47.8/61.8 | 39.0/54.9；两者 50.6/63.2 | 41.5/56.5。逐任务热图显示增益集中在早期任务（保留更强）。

## 3. 方法设计经验

1. **stop-gradient 门控是成败点**：若让 A 的梯度流入 f_t，A 与 D 变成对抗，D 的正则被严重削弱、性能骤降。detach 后 A 只"追"演化中的新空间，不拖拽 f_t 的可塑性。
2. **L_bi 与 L_cyc 职责分离**：前者降低传输误差（对齐），后者防退化（近双射/近等距）；二者单独都有效，合用最好。
3. **适配器架构**：MLP 明显优于单层线性（线性 A_last −3.5~−4.2，F_last +1.2~1.3）→ 漂移是内容相关、各向异性的，单一全局仿射不够；CrossAttn / 稀疏 MoE 进一步降遗忘但降准确率（稳定性-可塑性）。
4. **Stage II 微调随序列变长更重要**：T10 +0.7/−1.7，T20 +2.6/−1.0（Alast/Flast）。
5. **超参敏感性暴露协议依赖**（表 6，CIFAR-100）：T10 最优 λ_bi=10（51.3）>5（50.6）>0.5（48.7）；T20 最优 λ_bi=0.5（42.6）>5（41.5）>10（40.0）；λ_cyc=0.5 在两协议都优于 1；α=2 在两协议都最好（51.9 / 42.9）。即 BiCyc 自身在 T10/T20 的最优超参不同，协议依赖性是这一族方法的内在属性。
6. **读出选择影响小但存在**：Gaussian 采样训练的线性头与 Mahalanobis 相差 <1pp（T10 线性头略高 51.1，T20 略低 40.8）；实现丢弃 logdet/先验。
7. **数值鲁棒性**：mini-batch 协方差常非 SPD/秩亏 → 对称化 + 收缩 + jitter + 特征值下限；512→64 降维对全协方差估计是必要的。

## 4. 架构设计思路

- 每任务：冻结 f_{t-1}（教师）、可训练 f_t、任务线性头 g；A、D 为 S→32S→S 的 GELU MLP（无残差、无 dropout），每任务随机重初始化；A/D 用独立学习率。
- 数据流：Stage I 联合训练（CE + λ_bi·双向 + λ_cyc·循环 + α·抗坍缩）→ Stage II 冻结骨干微调 A → 旧类高斯经 A 做 MC pushforward 重估 → 新类高斯直接估计 → 统一在新空间做原型分类（TAw 仅限制 argmin 范围）。
- 论文训练配方：SGD lr 0.1、wd 5e-4、milestones {60,120,180}、200ep；A/D lr 5e-2 wd 1e-4；λ_bi=5、λ_cyc=1、α=1；Stage II 30ep lr 1e-2。
- 诊断指标：SymKL（搬运后高斯 vs 真高斯）、AD-% in [0.9,1.1]（AD 奇异值落在单位带内的比例）、oracle 原型漂移 ||μ̂−μ*||₂、μ-L2 / Σ-Fro。

## 5. 与 H6 的关系（协议不变 H6 的可借鉴点）

- H6 = 官方 BiCyc 实现 + LEBT 谱路由（A/D 残差经 P_A/P_D 掩码）+ APG 塑形通道梯度路由 + λ_bi=2.95 + LEBT 激活后主读出切换为 raw Mahalanobis。官方仓库实际配置与论文不同（rotation、normalize、pair-preserve、λ_cyc=2、λ_pair=0.05、milestones 0.3/0.6/0.9、adapter 训练 nepochs//2、adapter milestones 固定 (30,60,90)）。
- BiCyc 论文的敏感性表直接支持"λ_bi 在 T20 应更小"的直觉：H6 的 2.95 小于官方 5.0 方向正确；但 H6 在 T20 的 30ep 结果仍是 F_last 更差，说明 λ 不是唯一来源。
- 理论的可移植部分：循环损失收缩奇异谱；"搬运误差 → 对数几率扰动 → 决策保持"链条给出诊断量（δ_c、||Σ̃−Σ||₂），H6 可在离线快照上直接测。
- 不能声称新颖：双向 A/D + 循环一致性、Gaussian pushforward、Cholesky 抗坍缩均来自 BiCyc/AdaGauss。
- 局限（作者自述）：假设中心化特征与 Gaussian 统计；理论只在"小对齐误差、局部"成立；低数据场景对协方差估计与超参敏感。

# 17 MEMO (ICLR 2023) — 全文笔记

> 原文：Da-Wei Zhou, Qi-Wei Wang, Han-Jia Ye, De-Chuan Zhan. *A Model or 603 Exemplars: Towards Memory-Efficient Class-Incremental Learning.* ICLR 2023. (arXiv:2205.13218v2)
> 源文件：`literature/text/17_MEMO_ICLR2023.txt`

## 0. 阅读覆盖

- 全文逐行读完：**行 1–5416（文件末行）**，含正文（1–1099）、References（1105–1312）、Supplementary Material 全部章节（A 性能-内存曲线的实现细节、B 变体、C 额外实验、D 实现与讨论）。无跳读。
- 读懂：正文与补充的**散文部分 100%**；**表格 100%**（Table 1–25 数字完整）。正文 3 处公式（Eq. 1–4）在抽取中有行内拆散，已按上下文复原。
- **重要缺陷：所有图（Fig. 1–31）内嵌的数值与图例文字全部不可读**。原因是这些图使用嵌入式子集字体，抽取后每个字符被编码为 **原字符 −29 的码位**并被空格分隔（例：`0 ( 0 2` → `MEMO`，`6 L ] H` → `Size`，`1 X P E H U R I F O G D V V H V` → `Number of classes`）。**字母可逐字符解码，但数字/小数点的映射是非线性的、无法可靠还原**（`0 H P R U \ 6 L ] H  4 1 1 6` 只能读成 `Memory Size ??.? MB` 而读不出数值）。因此：
  - **Fig. 1（性能-内存曲线）、Fig. 6（6 个设置的逐阶段曲线）、Fig. 2/5/19/20/21/22/23/24/25/26/30 的所有坐标值**本文笔记一律不引用，只引用作者在正文/图注中**用正常字体写出的文字结论**。
  - 图 6 的 "last accuracy" 数值（图例中）不可读；对应数值见附录 Table 13–18。
- 表格完整性：Table 1（主表）的 **ImageNet100 APM-E 列缺失**（抽取只剩 4 个 `5.2e-2…6.1e-2` 的数值，无法判断属于哪个方法/是否标准差）；Table 24 表头 `B 3297MB` 与表体顺序错位（仍可还原）。其余表格结构完整。
- 未读懂/存疑：§D.3 的 exemplar 选择描述与正文"herding"不一致（见 §3.6，已标注推断）。

## 1. 它回答什么问题（精确的问题陈述）

本文有**两个**并列的问题，且第一个是方法论层面的批评：

**Q1（公平性）**：model-based CIL（DER 等）为每个增量任务保存一个历史骨干，这些骨干**没有被计入内存预算**，因此"implicitly results in an unfair comparison to those methods without storing models"（行 133–136）。**"How to fairly measure the performance of these methods remains a long-standing problem since saving exemplars or models will both consume the memory budget."**（行 140–141）→ 需要一种"在同一内存尺度上对齐"的评测范式，以及能同时反映精度与内存的度量。

**具体量化**：CIFAR100 上"if we exchange the model buffer of ResNet32 into exemplars of equal size and append them to iCaRL, the average accuracy drastically improves from **62% to 70%**"（行 137–140）。即：**模型缓存不是免费的，它等价于一大批 exemplar**；不计账就等于给了 model-based 方法额外预算。

**Q2（内存组织）**：给定同一内存预算，**应不应该为每个任务都新建一个骨干？** 作者把问题进一步收窄为："Given the same memory budget, if we share the generalized blocks and only extend specialized blocks for new tasks, can we further improve the performance?"（行 609–611）

**子问题 Q2'**："what is a good performance measure considering memory cost?" 与 "given a specific memory cost, should we use a larger model or more exemplars?"（行 385–428）

**问题设定（§3.1，行 224–241）**：$B$ 个不相交类标签空间的训练任务 $\mathcal D_1..\mathcal D_B$，$\mathcal D_b=\{(x_i^b,y_i^b)\}_{i=1}^{n_b}$，$Y_b\cap Y_{b'}=\varnothing$；exemplar 集 $\mathcal E$ 固定大小 $|\mathcal E|=K$；训练任务 $b$ 时**只能访问** $\mathcal D_b$ 与 $\mathcal E$；每阶段后在整个 $\mathcal Y_b=Y_1\cup\cdots\cup Y_b$ 上评测；**推理时不知道 task id**。模型分解为 $f(x)=W^\top\varphi(x)$，$\varphi:\mathbb R^D\to\mathbb R^d$，$W\in\mathbb R^{d\times|\mathcal Y_b|}$。

## 2. 它给出什么答案（结论逐条，含关键数字）

- **A1（折算公式，本文最可复用的产物）**：把模型参数换算成图像数。
  - CIFAR：ResNet32 = **463,504** 个 float 参数；一张 CIFAR 图 = $3\times32\times32$ 个 int。
    463,504 floats × 4 bytes/float ÷ (3×32×32) bytes/image ≈ **603 instances**（行 373–375）。
  - ImageNet：ResNet18 = **11,176,512** 个 float 参数；一张 ImageNet 图 = $3\times224\times224$。
    11,176,512 × 4 ÷ (3×224×224) ≈ **297 images**（行 1774–1776）。
  - → 标题的 "A Model or 603 Exemplars" 就是这个换算。
- **A2（对齐内存后，结论反转）**："there is an **intersection** between these methods — **saving models is less effective when the total budget is limited while more effective when the total budget is ample**"（行 152–155）。即：小预算 → exemplar 派赢；大预算 → model 派赢；**交叉点通常出现在曲线起点附近**（行 1058–1059）。
- **A3（DER 的优势被高估）**："the improvement of DER over other methods is **not so much** as reported in the original paper, which outperforms others substantially by **10% or more**. In our observation, the improvement of DER than others under the fair comparison is much less"（行 1028–1032）。→ 原有的 10+ 点领先里有相当比例来自"没被计入的模型缓存"。
- **A4（逐层不对称，三条独立证据）**：在 CIFAR100 + ResNet32 上：
  1. **梯度范数**：浅层残差块梯度远小于深层 → "deeper layers shall face stronger adjustment within new tasks, while shallow layers tend to stay unchanged"（行 555–559，Fig. 3(a)）。
  2. **块级漂移（shift）**：以**第一 epoch 与最后 epoch 之间的逐块 MSE** 度量 → "the shift of deeper layers is much higher than shallow layers"（行 560–565，Fig. 3(b)）。注意 D1 的 MSE 是相对**随机初始化**网络算的，趋势与后续任务不同。
  3. **表征相似度（CKA, centered kernel alignment）**：用 Eq. 2 训 10 个阶段得到 10 个骨干，喂同一批样本取 feature map 算 CKA；深层取 **residual block 15**、浅层取 **residual block 5** → "features of shallow layers among all backbones are **highly similar**, while **diverse** for deeper layers"（行 566–576，Fig. 3(c)）。
  - 结论陈述："**not all layers are equal in CIL**"；解释："shallow layers tend to provide **general-purpose** representations, whereas later layers **specialize**"。
  - 推广验证：ResNet 之外还测了 **ViT（6 层，CIFAR100 Base0 Inc10，追踪 MHA 的 $W_Q,W_K,W_V$ 与 MLP）** 与 **BERT（ASC 数据集，19 个产品）**，逐层 shift 趋势相同（§C.10，Fig. 31）。ResNet 上"**after residual block 5 and block 10 高度相似，block 15 多样**"（§C.7）。
- **A5（MEMO 的结构）**：共享 generalized（浅层）块，**只把最后一组残差块当 specialized 块**并为每个新任务新建一个 → 省下的内存按 A1 的汇率换成 exemplar。
- **A6（冻结策略的两条规则，含一个数字阈值）**：
  - **specialized 块必须冻结**（"specialized blocks of former tasks should be frozen to obtain diverse feature representations"），在 CIFAR100 与 ImageNet100、Base10 与 Base50 两种设置下都成立（行 1007–1009、3660–3662）。
  - **generalized 块是否冻结取决于 base 类数**：base 类少（如 10 类）→ **不冻结**更好（"generalized blocks are not generalizable and transferable enough"）；base 类多（如 50 类）→ **冻结**更好。
  - **定量阈值**：在 base ∈ {5,10,20,25,30,35,40,50} 上扫，"When the base class number reaches **20**, the intersection among them emerges"，故"**we can treat 20 as an empirical threshold**"（行 4034–4038）。
- **A7（主表结果，8 项度量里 7 项最好）**：Table 1（行 933–1005）：
  | 数据集 | 度量 | Replay | iCaRL | WA | DER | MEMO |
  |---|---|---|---|---|---|---|
  | CIFAR100 | AUC-A | 10.49 | 10.81 | 10.80 | 10.74 | **10.85** |
  | CIFAR100 | AUC-L | 8.02 | 8.64 | 8.92 | 8.95 | **9.03** |
  | CIFAR100 | APM-S | 7.68 | 8.32 | **8.57** | 7.05 | 7.18 |
  | CIFAR100 | APM-E | 2.97 | 3.00 | 2.95 | 2.97 | **3.06** |
  | ImageNet100 | AUC-A | 553.6 | 607.1 | 666.0 | 699.0 | **713.0** |
  | ImageNet100 | AUC-L | 470.1 | 527.5 | 581.7 | 639.1 | **654.6** |
  | ImageNet100 | APM-S | 0.137 | 0.164 | 0.195 | 0.192 | **0.196** |
  | ImageNet100 | APM-E | — | — | — | — | —（抽取缺失） |
  作者声明"**MEMO obtains the best performance in most cases (7 out of 8)**"（行 1063）。**唯一明确不是最好的是 CIFAR100 的 APM-S**（WA 8.57 > MEMO 7.18）→ 在小预算起点上 MEMO 不如 WA。这与 A2 的"小预算 exemplar 派更优"完全自洽，作者没有回避。
- **A8（逐设置的平均精度，附录 Table 13–18；配置 Table 19–24）**：
  | 设置 | 总预算 | Replay | iCaRL | WA | DER | MEMO |
  |---|---|---|---|---|---|---|
  | CIFAR100 Base0 Inc5 | 41.22 MB | 70.61 | 71.85 | 71.39 | 69.52 | **73.16** |
  | CIFAR100 Base0 Inc10 | 23.5 MB | 69.98 | 70.94 | 69.55 | 71.47 | **72.37** |
  | CIFAR100 Base50 Inc5 | 25.3 MB | 63.55 | 65.28 | 65.95 | 67.57 | **69.08** |
  | CIFAR100 Base50 Inc10 | 16.45 MB | 61.19 | 65.48 | 67.44 | 69.16 | **70.09** |
  | ImageNet100 Base50 Inc5 | 756.1 MB | 61.04 | 65.90 | 65.15 | 76.37 | **77.27** |
  | ImageNet1000 Base0 Inc100 | 3297 MB | 55.78 | 57.94 | 59.86 | **68.36** | 68.09 |
  **反例必须记录**：在 ImageNet1000 Base0 Inc100 上 **DER (68.36) > MEMO (68.09)**。作者没有在正文单独承认这一点，但表格如实给出；正文说的是"MEMO outperforms DER by a substantial margin in **most** cases"（行 1032）。
- **A9（预算中省下的是参数，不是质量）**：同一总预算下 **MEMO 的 exemplar 数远少于 exemplar 派**。以 CIFAR100 Base0 Inc10（23.5 MB）为例：iCaRL/WA/Replay 用 **7,431** 张 exemplar + 0.46M 参数（模型 1.75 MB，exemplar 21.76 MB）；**MEMO 只用 3,312 张** exemplar，但模型 **3.62M 参数 / 13.83 MB**（Table 6/20）。→ MEMO 用"约一半的 exemplar"换"约 8 倍的参数"，仍赢 1.43 点。
- **A10（最后一层当 specialized 最省内存）**：把最后**一组**残差块当 specialized（MEMO）优于最后两组（MEMO-2）：MEMO-2 在同 exemplar 数下略好，但"not fairly compared since MEMO-2 uses more model size"；**对齐到 MEMO-2 的内存后 MEMO（3,033 张 exemplar）更好** → "saving the generalized blocks per task is less efficient than saving exemplars of equal size"（行 3436–3446）。ResNet18（4 层，切在第 1/2/3 层 → MEMO-3/MEMO-2/MEMO）与 VGG8（5 层）结论相同（行 3446–3524）。
- **A11（不能在组中间切）**：在 residual block 11、12… 处切（MEMO-Bn）"decoupling from the middle of the group is **not** a good choice"，原因"harms the inner characteristics of the residual groups"（行 3525–3532）。→ **残差组是解耦的最小单位**。
- **A12（反向兼容性）**：VGG8 上把 DER 多出的模型内存换给 MEMO = **412** 张 exemplar；Inception-V3 上 = **2,512** 张；两者 MEMO 均优于 DER（§B.2）。
- **A13（与 SPM 的对比）**：SPM 也在最后卷积块前解耦，模型大小与 MEMO 几乎相同（仅 FC 层差异可忽略）；MEMO 在 Base0 Inc5/Inc10/Inc20/Base50 Inc10/Base80 Inc10/Base80 Inc5 全部优于 SPM（§C.9，Fig. 30；图内 gap 数值如 `3.02`、`4.98`、`3.48` 可读但不确定对应设置，不引用）。
- **A14（生成式方法不划算）**：GR 用 ResNet32+WGAN（3.35M 参数，12.78 MB，3658 张 exemplar 10.71 MB）；ESGR 用 ResNet32+**100×WGAN**（166.39M 参数，**634.75 MB**，3300 张 exemplar 9.66 MB）；MEMO（3300 张，9.66 MB，ResNet32 3.62M，13.83 MB）大幅胜出 → "training a GAN costs a large number of parameters, which is also hard to optimize for complex image inputs"（Table 25，行 4777–4780）。
- **A15（运行时间同量级）**：纯 exemplar replay 最省时但最差；加蒸馏"substantially increasing the running time"；扩模型/存旧骨干也增加时间（一个样本要被多个骨干前向）→ "exemplar-based and model-based methods have the same scale running time"，MEMO 在同等时间量级下最好（§C.5，Fig. 26；数值不可读）。

## 3. 方法全部组件

### 3.1 两个 baseline 的精确形式（§3.2）

**(a) Knowledge Distillation baseline（Eq. 1，行 248–291）**

$$\mathcal L(x,y)=(1-\lambda)\sum_{k=1}^{|\mathcal Y_b|}-I(y=k)\log S_k(W^\top\varphi(x))\;+\;\lambda\sum_{k=1}^{|\mathcal Y_{b-1}|}-S_k(\bar W^\top\bar\varphi(x))\log S_k(W^\top\varphi(x))$$

- $S_k(\cdot)$ 是**softmax 后的第 k 类概率**；$\bar W,\bar\varphi$ 是"学 $\mathcal D_b$ 之前"冻结的分类器与 embedding；$\lambda$ 是权衡系数。
- **只在旧类索引范围 $|\mathcal Y_{b-1}|$ 上做蒸馏**（与 iCaRL 在整个旧类集合上逐类 BCE 不同：这里是对旧类子向量做 softmax-KL）。
- 优化集合同样是 $\mathcal D_b\cup\mathcal E$。

**(b) Feature Aggregation baseline（DER 式，Eq. 2，行 292–325）**

$$\mathcal L(x,y)=\sum_{k=1}^{|\mathcal Y_b|}-I(y=k)\log S_k\big(W_{\text{new}}^\top[\bar\varphi_{\text{old}}(x),\varphi_{\text{new}}(x)]\big)$$

- 第二阶段：新建 $\varphi_{\text{new}}:\mathbb R^D\to\mathbb R^d$，**冻结** $\varphi_{\text{old}}$；$W_{\text{new}}\in\mathbb R^{2d\times|\mathcal Y_b|}$ 从上一阶段 $W_{\text{old}}$ 继承初始化。
- 直观（作者的 tiger/bird 例子）：第一个任务把特征调去抓"胡须/条纹"，第二个任务调去抓"喙/羽毛"；单一骨干特征容量有限，覆盖新特征就必然覆盖旧特征 → 所以加骨干。Eq. 2 可读为"**拟合残差项以获得多样性表征**"。
- 代价：每个新任务一个骨干，**推理时要保存/前向所有 embedding**，内存远大于 exemplar 派。
- 另有辅助损失（见 §3.4），主文说"will be discussed in the supplementary"。

### 3.2 逐层分析的方法（§4.3，三种度量）

| 度量 | 具体做法 | 读出 |
|---|---|---|
| **Block-Wise Gradient** | 在优化 Eq. 1 的单个任务中，记录**各残差块的梯度范数**（log scale） | 浅层远小于深层 → 深层被强调整，浅层倾向不变 |
| **Block-Wise Shift** | 每个增量阶段，**逐块**计算"第一 epoch vs 最后 epoch"的 **MSE** | 深层 shift 远高于浅层 |
| **Feature Similarity** | 用 Eq. 2 训 **10 个阶段 → 10 个骨干**；同一批样本前向得 feature map；用 **CKA** 算两两相似度；深层取 **block 15**、浅层取 **block 5** | 浅层跨骨干**高度相似**，深层**多样** |

- 呈现方式（Fig. 3(c)）：**下三角 = 深层相似度矩阵，上三角 = 浅层相似度矩阵**，一张图里同时看两组。
- 这是"用三个正交量（梯度幅度 / 参数漂移 / 表征相似度）共同支撑同一结论"的写法，可作为 H6 的**论证结构模板**。

### 3.3 MEMO 的结构（§4.4，Eq. 3）

$$\varphi(x)=\varphi_s(\varphi_g(x)),\qquad
\mathcal L(x,y)=\sum_{k=1}^{|\mathcal Y_b|}-I(y=k)\log S_k\Big(W_{\text{new}}^\top\big[\varphi_{s}^{\text{old}}(\varphi_g(x)),\ \varphi_s^{\text{new}}(\varphi_g(x))\big]\Big)$$

- $\varphi_s$ = **specialized block = 网络的最后一组 basic layer**（原文脚注："the last basic layer in our setting"，详见 §B.1）；$\varphi_g$ = 其余浅层。**先验假设**："the features of shallow layers can be shared across different incremental stages, i.e., there is no need to create an extra $\varphi_g$ for every new task"。
- 【推断】Eq. 3 只写出两分支，是多阶段情形的第 2 阶段写法；到第 $b$ 阶段拼接的是 $[\varphi_s^1(\varphi_g(x)),\dots,\varphi_s^b(\varphi_g(x))]$，维度随任务数线性增长（与 DER 的 $2d$ 同理，只是"每任务加一个 $d$"而不是"每任务加一个 $d$ 但浅层也复制"）。$W_{\text{new}}$ 每阶段重建、覆盖全类。
- 两点收益（作者列举）：(1) 持续加 specialized 块 → "get a holistic view of the instances from various perspectives"；(2) **共享 generalized 块省下内存 → 按等大小换成 exemplar**，"these extra exemplars will facilitate model training more than creating those generalized blocks"。
- **实现细节：ResNet32 有 3 组残差块**（block 1–5 / 6–10 / 11–15），"we treat these groups as the **minimal unit** when decoupling"；因此只有两种切法（切在 group 1 或 2 之后），MEMO 取"最后一组为 specialized"，MEMO-2 取"最后两组"。**ResNet18 有 4 个 layer** → 切在 1/2/3 之后对应 MEMO-3/MEMO-2/MEMO；**VGG8 有 5 个 layer**。可推广到 VGGNet/Inception（§B.2 实测）。

### 3.4 辅助损失与分类器去偏（§D.2，Eq. 4）

- 第 $b$ 阶段另建分类器 $W_A\in\mathbb R^{d\times(|\mathcal Y_b|+1)}$：

$$\mathcal L_A(x,\hat y)=\sum_{k=1}^{|\mathcal Y_b|+1}-I(\hat y=k)\log S_k(W_A^\top\varphi_b(x))$$

  $\varphi_b$ 是**本题新造的 embedding**；$\hat y$ 把真标签重映射到 $|\mathcal Y_b|+1$ 类，**凡 $y\notin\mathcal Y_b$ 一律记为类 $|\mathcal Y_b|+1$**（一个 "not-in-my-task" 吸收类）。
- 作用："helps to acquire diverse feature representations for each embedding backbone"；**$W_A$ 在每个任务训练完后丢弃**。
- 最终目标 = Eq. 3 的交叉熵 + Eq. 4 的 $\mathcal L_A$。**MEMO 没有知识蒸馏项**（§D.2 明确"there are two loss terms"），因为旧分支被冻结，不需要 KD 锚定。
- **"We also use weight normalization to eliminate the bias in the classifier layer"**（行 5360）——即新老类 logit 尺度对齐。注意它在正文从未出现，只在附录一行，容易被漏掉。

### 3.5 内存-性能曲线的构造方法（§4.2 + §A，本文的核心工程贡献）

**X 轴（总内存 MB）的 5 个点（CIFAR100）**：**7.6 / 12.4 / 16.0 / 19.8 / 23.5 MB**（行 1363）。
**ImageNet100 的 6 个点**：**329 / 493 / 755 / 872 / 1180 / 1273 MB**（行 1778）。

**构造规则**：
- 起点 = exemplar 派用 benchmark 骨干（CIFAR：ResNet32；ImageNet：ResNet18）时的内存。
  - CIFAR 起点：2000 张 exemplar（5.85 MB 的 $S(\mathcal E)$）+ ResNet32（0.46M 参数 / 1.76 MB）= 7.6 MB。
  - ImageNet 起点：2000 张（287 MB）+ ResNet18（11.17M / 42.6 MB）= 329 MB。
- 终点 = model 派的模型大小（= DER 的预算）。CIFAR Base0 Inc10 是"10 个增量任务"→ 存 10 个 ResNet32 的量。
- **中间点两种对齐手段**：
  1. exemplar 派：**加等大小的 exemplar**（$|\mathcal E|=2000+E$）；
  2. model 派：**换更小的骨干**——"we divide the model parameters into **ten equal parts** (since there are ten incremental tasks in this setting) and look for a backbone with similar parameter numbers"，于是分别用 **ConvNet（2 层）、ResNet14、ResNet20、ResNet26** 匹配不同内存尺度（行 376–380）。
- **各点的具体配置（Table 2–6，行 1369–1725）**：

  | 总 | 方法 | \|E\| | S(E) | 骨干 | #Params | Model MB |
  |---|---|---|---|---|---|---|
  | 7.6 MB | Replay/iCaRL/WA | 2000 | 5.85 | ResNet32 | 0.46M | 1.76 |
  | | DER | 2096 | 6.14 | ConvNet2 | 0.38M | 1.48 |
  | | **MEMO** | **2118** | 6.20 | ConvNet2 | 0.37M | 1.42 |
  | 12.4 MB | Replay/iCaRL/WA | 3634 | 10.64 | ResNet32 | 0.46M | 1.76 |
  | | DER | 2000 | 5.85 | ResNet14 | 1.70M | 6.55 |
  | | **MEMO** | **2495** | 7.32 | ResNet14 | 1.33M | 5.10 |
  | 16.0 MB | Replay/iCaRL/WA | 4900 | 14.3 | ResNet32 | 0.46M | 1.76 |
  | | DER | 2000 | 5.85 | ResNet20 | 2.69M | 10.2 |
  | | **MEMO** | **2768** | 8.10 | ResNet20 | 2.1M | 8.01 |
  | 19.8 MB | Replay/iCaRL/WA | 6165 | 18.06 | ResNet32 | 0.46M | 1.76 |
  | | DER | 2000 | 5.85 | ResNet26 | 3.60M | 13.9 |
  | | **MEMO** | **3040** | 8.91 | ResNet26 | 2.86M | 10.92 |
  | 23.5 MB | Replay/iCaRL/WA | 7431 | 21.76 | ResNet32 | 0.46M | 1.75 |
  | | DER | 2000 | 5.86 | ResNet32 | 4.63M | 17.68 |
  | | **MEMO** | **3312** | 9.7 | ResNet32 | 3.62M | 13.83 |

  **规律（可直接引用）**：同一总预算下，MEMO 的参数量总是 DER 的 **0.73–0.78 倍**（1.33/1.70、2.1/2.69、2.86/3.60、3.62/4.63），差的正好是"被省掉的重复 generalized 块"；而这部分内存换成了 exemplar，MEMO 的 $|\mathcal E|$ 比 DER 多 **118–1312** 张。
- **关键观察（§A.1，行 1434–1441）**：7.6 MB 点 model 派只能上 **2 层 ConvNet**（0.38M 参数），"restricted by the learning ability of the inferior backbones, which perform poorly in the base session" → 小预算下"换小骨干"这条路本身不成立，这是 A2 交叉点的成因。ImageNet 上 4 层 ConvNet（9.96M 参数）已足够，"performance of the 4-layer ConvNet with a million parameters is enough to obtain diverse feature representations" → 所以 ImageNet100 的 last-accuracy 曲线**看不到交叉点**，作者解释"the intersection will be observed given a smaller memory size"（§C.1，行 3612–3619）。
- **ρ 实验（Fig. 2）**：固定总预算，令 $\rho=\text{Size(Model)}/\text{Size(Total)}$ 变化（把 ResNet32 换成 ResNet44/56/110 来增大 ρ），在 **12.4 MB** 与 **23.5 MB** 两个尺度上测。结论：**大预算时 α（exemplar 的边际收益）会饱和，"switching to a larger model is more memory-efficient"；小预算时"there is no consistent rule"**；因此 Fig. 1 统一用同一 benchmark 骨干以保证一致性（行 540–544）。

### 3.6 Exemplar 选择（正文 §4.1 vs 附录 §D.3 —— 两者不一致，必须注意）

- 正文（行 358）："We use the **herding** (Welling, 2009) algorithm to select exemplars from each class."
- 附录 D.3（行 5371–5381）给出的却是**另一个算法**："calculate and rank the distance of each instance to the class center $\|\mu-\varphi(x_i)\|$ in **ascending order**. The exemplar set $\mathcal E$ is the collection of the **top-m** instances with the least distance."
- 【推断】附录描述的是"**取离类均值最近的 m 个样本**"，这**不是** iCaRL 的贪心 herding（iCaRL 是逐步最小化 $\|\mu-\frac1k[\varphi(x)+{\sum_{j<k}\varphi(p_j)}]\|$，选出的"最近"样本在集合意义上未必最靠前，且顺序有意义）。两者只有当 m 很小、类内分布很集中时接近。**结论：MEMO 论文自述与附录不一致，实际实现（PyCIL 生态）很可能就是"按到均值距离排序取前 m"，而不是真 herding。** 引用 MEMO 的 exemplar 质量时不能假定它等于 iCaRL 的 herding。
- MEMO 也**没有** iCaRL 的"优先级列表 → 前缀可截断"论证（iCaRL 的 Algorithm 5），因为它的 exemplar 数在不同阶段是**上升**的（2000 → 7431），不存在"预算收缩"需求。这是它省掉该论证的原因【推断】。

### 3.7 训练超参（§4.1，行 341–358）

| 项 | 值 |
|---|---|
| 框架/环境 | PyTorch + **PyCIL**，NVIDIA 3090 |
| 骨干 | CIFAR100 → **ResNet32**；ImageNet → **ResNet18**（benchmark 主干） |
| batch size | **128** |
| epochs | **170** |
| 优化器 | **SGD + momentum** |
| lr | **0.1**，在 epoch **80** 与 **150** 各 ×0.1 |
| 类序 | shuffle，**random seed 1993**（多 seed 检验用 {10,20,30,40,50}，5 次） |
| exemplar 选择 | herding（正文口径；见 §3.6 的附录矛盾） |
| 数据集 | CIFAR100（50k train / 10k test，100 类，32×32）；ImageNet100（按 Wu et al. 2019 采样的 100 类子集）；ImageNet1000（1000 类，~1.28M train / 50k val） |
| split 记号 | **Base-x, Inc-y** = 首阶段 x 个 base 类，之后每任务 y 类；**x=0 即 iCaRL 式等分** |

## 4. 关键实验

### 4.1 主实验：对齐内存后的 benchmark 对比（§5.1）

- **协议**：把所有方法的内存**对齐到 DER 的终点预算**，在 6 个典型设置上（CIFAR100 Base0 Inc10、Base0 Inc5、Base50 Inc5、Base50 Inc10；ImageNet100 Base50 Inc5；ImageNet1000 Base0 Inc100）比较**逐阶段 top-1**。
- **配置**（Table 19–24）：CIFAR 上 exemplar 派被塞到 **13,466 / 7,431 / 8,035 / 5,017** 张（对应总预算 41.22 / 23.5 / 25.3 / 16.45 MB），而 DER 始终只用 **2000** 张 + 一个大骨干；ImageNet100 上 exemplar 派 **4,970** 张（756.1 MB）；ImageNet1000 上 **22,672** 张（3297 MB）。
- **结论**：(i) DER 的领先幅度"not so much as reported"；(ii) MEMO 在大多数设置大幅领先。数值见 A8。
- **注意一个反直觉数字**：ImageNet1000（3297 MB、22,672 张 exemplar）上 exemplar 派反而**最弱**（Replay 55.78 / iCaRL 57.94 / WA 59.86），而 DER 68.36 / MEMO 68.09 —— **大预算下 22k 张 exemplar 仍不如 11 个骨干**。这是 A2"大预算偏向 model"的最强证据。

### 4.2 度量（§5.2）

- **AUC-A**：average-accuracy–memory 曲线下的面积；**AUC-L**：last-accuracy–memory 曲线的面积。含义"dynamic ability with the change of memory size"。
- **APM-S / APM-E**：start point / endpoint 上的 **accuracy per model size**（"the capacity at some specific memory cost"）。
- 明确免责："these measures are **not normalized into the centesimal scale**, and the **ranking** among different methods is more important than the relative values"。
- 交叉点在起点附近 ⇒ 起点/终点两个点就有代表性（行 1058–1059），这是 APM 的定义依据。

### 4.3 specialized 块学到了什么（§5.3）

- 设置：CIFAR100 两个增量阶段，各 5 类；t-SNE，第一批类用**圆点**、第二批用**三角**。
- 结果：$\varphi_{s1}(\varphi_g(x))$ 能清楚区分类 1–5，$\varphi_{s2}(\varphi_g(x))$ 能处理类 6–10；拼接 $[\varphi_{s1}(\varphi_g(x)),\varphi_{s2}(\varphi_g(x))]$ "able to capture all the classes seen before"。
- 结论句："specialized blocks, which are **fixed after learning the corresponding task**, act as '**unforgettable checkpoints**'. They will not lose discrimination as data evolves."

### 4.4 消融清单（按证据强度排序）

| # | 消融 | 设置 | 结论 | 位置 |
|---|---|---|---|---|
| 1 | 切几组做 specialized（MEMO vs MEMO-2） | CIFAR100 B0 Inc10；ResNet18（MEMO/MEMO-2/MEMO-3）；VGG8 | 最后**一组**最省内存；MEMO-2 同 exemplar 下略好但对齐内存后更差 | §B.1, Fig. 19 |
| 2 | 切在组中间（MEMO-Bn, n=11,12…） | CIFAR100 | 差；残差组是最小解耦单位 | §B.1, Fig. 19(d) |
| 3 | 冻结组合 φ̄s(φg) / φ̄s(φ̄g) / φs(φg) / φs(φ̄g) | CIFAR100 Base0/Base50；ImageNet100 Base0/Base50 | specialized **必冻**；generalized 冻结与否取决于 base 类数 | §4.4 Fig. 5；§C.2 Fig. 22 |
| 4 | base 类数扫描 5/10/20/25/30/35/40/50 | CIFAR100 Inc5 | 交叉点 ≈ **20** 类 | §C.2, Fig. 23 |
| 5 | Base/New 类精度分解 | CIFAR100 B50 Inc5、B0 Inc10 | 冻 generalized → base 准（抗遗忘）；不冻 → new 准（可塑） | §C.3, Fig. 24 |
| 6 | ρ（模型占比）扫描 | CIFAR100 12.4/23.5 MB | 大预算：更大模型更划算；小预算：无一致规律 | §4.2, Fig. 2 |
| 7 | 骨干替换 VGG8 / Inception-V3 | ImageNet100 | MEMO 稳定优于 DER | §B.2, Fig. 20 |
| 8 | 对比 SPM | 6 个 CIFAR100 设置 | MEMO 全胜 | §C.9, Fig. 30 |
| 9 | 对比 GAN（GR / ESGR） | CIFAR100 B0 Inc10 | 生成式内存代价高且难训 | §C.8, Table 25 |
| 10 | 多 seed（5 次） | CIFAR100 B50 Inc5 | 排序不变 | §C.4, Fig. 25 |
| 11 | 运行时间 | CIFAR100 B0 Inc10 | 同量级 | §C.5, Fig. 26 |
| 12 | 全任务梯度范数 / CKA 全层 / ViT+BERT | — | 趋势在 ResNet 外仍成立 | §C.6, C.7, C.10 |

## 5. 作者指出的局限与失败边界

1. **只覆盖"有额外内存"的方法**（原文 Limitations）："CIL methods can also be divided by whether using extra memory. Apart from the methods discussed in this paper, there are other methods that do not save exemplars or models. We only concentrate on the methods with extra memory and **select several typical methods** for evaluation."（行 1093–1095）→ 只比了 Replay / iCaRL / WA / DER（+SPM/GAN）四个代表。
2. **不做模型压缩**（§D.4）："We do not aim to design extra model compression algorithms or post tuning methods... we concentrate on **which part of the model should be saved/dropped**." 压缩/剪枝/量化被列为可正交组合的未来工作。
3. **20 类阈值只是经验值，且只在 CIFAR100**："these figures only correspond to a specific case of the CIFAR100 dataset, which may be different in other learning scenarios. **Designing proper metrics to measure the generalizability of the shallow layers is interesting future work**"（行 4159–4164）。→ 作者自己承认**没有**一个可计算的"浅层泛化度"指标。
4. **小预算下不占优**：CIFAR100 APM-S 输给 WA（7.18 vs 8.57）；7.6 MB 点被 ConvNet2 的表征能力卡住（§A.1）。
5. **ImageNet1000 大预算下输给 DER**（68.09 vs 68.36，Table 18）。
6. **DER 的实现被简化**（§D.1）：原作者用 modified ResNet18（与本 benchmark 骨干不同）、且 pruning"has little effect on the total parameters and harms the final performance"，代码未开源 → 本文**去掉 pruning loss 重实现**。因此 DER 的数字不是官方数字，比较是"本文重实现 vs 本文 MEMO"。
7. **依赖 exemplar 的存在**（隐私边界）：MEMO 仍然要存原始图像。

## 6. 可复用设计规则

- **R1｜任何"存模型"的方法都必须把模型字节计入预算后再比。** 报告时给出"参数量 ×4 bytes"和"折算 exemplar 数"两个数，并把对手的预算也拉到同一点。依据：A1 的 603/297 换算 + A2 的交叉点 + A3（DER 的 10 点领先缩水）。
- **R2｜用"性能-内存曲线 + AUC/APM"替代单点报告。** 单点比较在预算不同时无意义；且 AUC 能显式表达"该方法是否在任意预算下都可用"。依据：§5.2 与"a good CIL method with extendability should work for any memory cost"。
- **R3｜把网络切成"可共享的浅层 + 必须新建的深层"，且只新建最后一组。** 依据：A4 三条证据 + A10/A11（切在组内有害，切最后两组不划算）。
- **R4｜新建的深层分支必须冻结，绝不能微调。** 冻结是"unforgettable checkpoint"成立的前提；不冻则多样性消失、退化成单骨干。依据：A6 第一条 + §5.3 的 t-SNE。
- **R5｜浅层是否冻结由"base 阶段的类数"决定，阈值约 20 类。** 少 base 类 → 浅层还没学出可迁移表征，冻结即锁死；多 base 类 → 冻结换抗遗忘。依据：A6 第二条 + Fig. 23。**可操作形式**：base 类数 <20 时给浅层设较小 lr（而非硬冻结）【推断：作者只给二值结论，未试中间态】。
- **R6｜扩分支时要加"本任务 vs 非本任务"的辅助分类头（$|\mathcal Y_b|+1$ 类），训完丢弃。** 作用是强制各分支学到互不相同的表征，且几乎零额外推理成本。依据：Eq. 4 + "helps to acquire diverse feature representations"。
- **R7｜分类层要做 weight normalization 去偏。** 依据：§D.2 末句（正文未提，极易漏）。
- **R8｜有冻结的旧分支时，可以完全去掉知识蒸馏。** MEMO 的损失只有 CE + 辅助损失；冻结本身替代了 KD 的抗遗忘作用，省掉 $\lambda$ 这个超参。依据：§D.2 明示两个损失项 + §D.1 对 SPM"不需要调 loss 权衡超参"的对比。
- **R9｜省下来的内存要按汇率换回 exemplar，而不是省掉了事。** "saving the generalized blocks per task is less efficient than saving exemplars of equal size" 是在**对齐预算**下证明的，不是"省内存更好"。依据：A10。
- **R10｜存 embedding 的路线要慎用**：会受 **embedding drift** 影响且需额外 finetune，偏差随阶段累积；作者重实现 (Iscen et al., 2020) 后"shows inferior performance than saving exemplars"。依据：§D.1。
- **R11｜小预算时不要用"换小骨干"来做对齐**（会撞上表征能力下限）。依据：7.6 MB 点 ConvNet2 在 base session 就很差。

## 7. 对本项目（H6）的含义

H6 = **可塑骨干 + 高斯原型读出 + 旧→新映射搬运 + 不同任务长度协议**。MEMO 对 H6 的约束比 iCaRL 更硬，因为它直接定义了"怎样才算公平"。

- **H6 必须先自证内存账**。MEMO 的 R1 意味着：只要 H6 保留任何形式的"旧状态"，就必须报 **(参数字节 + 原型字节 + exemplar 字节) / 总预算**，并把 baseline（iCaRL/WA/Replay）的 exemplar 数**按同一总预算反算**。可直接用：
  - CIFAR：1 张图 = **3072 B**；ResNet32 全模型 = **1.85 MB ≈ 603 张**。**H6 若"可塑"的那部分等于一个 ResNet32 的 40%，就等于花了 241 张 exemplar 的钱**——这是可以直接写进论文的换算句式。
  - ImageNet：1 张图 = **150,528 B**；ResNet18 = **44.7 MB ≈ 297 张**。
- **MEMO 给出了 H6 的直接对手与必须打败的格子**：CIFAR100 Base0 Inc10（23.5 MB）MEMO 72.37、DER 71.47、iCaRL 70.94；ImageNet100 Base50 Inc5（756.1 MB）MEMO 77.27、DER 76.37。**H6 的可塑骨干如果不在这两个格子下、在同一预算下超过 MEMO，就没有说服力**。注意 MEMO 在这些格子里 exemplar 只有 3312 / 2739 张——比 iCaRL 少一半以上，所以"H6 用更少 exemplar + 更聪明的读出"是对得上的叙事。
- **"可塑骨干"必须回答"哪里可塑"**。MEMO 的三条证据（梯度/漂移/CKA）给了一个可复用的**判别流程**：先测逐层梯度范数 → 再测逐 epoch 漂移（MSE）→ 再用 CKA 验证"多分支之间的相似度"。H6 若要主张"骨干可塑但可控"，最省力的做法是**复用这套三量诊断**，并额外给出 H6 自己那套"可塑层"的 CKA 多样性——如果 H6 的可塑层跨阶段 CKA 相似度很低（像 MEMO 的 block 15），说明它确实在专门化；如果很高，说明"可塑"是假的。
- **高斯原型读出与 MEMO 的组合是天然的、且 MEMO 没做**：MEMO 的读出是 $W^\top[\varphi_s^1(\varphi_g(x)),\dots]$，是一个**随任务数线性增长的全连接层**，每阶段重建 $W_{\text{new}}$ → 这正是 iCaRL 批评的"decoupled weight vectors"；MEMO 用"冻结分支"缓解，但**新任务的 $W$ 仍可能偏置**（它靠 weight normalization 压）。H6 若把读出换成**在拼接特征上的高斯原型**（$\mu_y,\Sigma_y$ 由 exemplar 在该阶段重算），则同时得到：(a) 与表征耦合（iCaRL 的 R1/R2）；(b) 不需要每阶段重建大 FC；(c) 可对新类做 Mahalanobis 判定，天然处理"新类样本离所有原型都远"的情形。**这是一个 MEMO 明确留空的位置。**
- **"旧→新映射搬运"与 MEMO 的"冻结旧分支"是同一问题的两种解法**：
  - MEMO：**不改旧的，只加新的**（代价：内存线性增长，拼接维度线性增长）。
  - H6：**改动的骨干 + 解析搬运旧原型**（代价：搬运误差，且误差跨阶段累积——见 iCaRL 笔记 §7 对 embedding drift 的引用，MEMO §D.1 也明确说这条会累积偏差）。
  - **可直接写的对比实验**：三种策略在同一预算下比 —— (i) MEMO 式冻结加分支；(ii) H6 式可塑骨干 + 高斯原型搬运；(iii) MEMO + 高斯原型（不改骨干只换读出）。第三种是关键对照，能分离"读出的贡献"与"骨干塑性的贡献"。
- **"不同任务长度协议"是 MEMO 的空白，也是它最有用的工具**：MEMO 已经把协议参数化成 **Base-x, Inc-y**，并扫了 **base ∈ {5..50}、Inc ∈ {5,10,20,100}**，还给出了"阈值 20"这种**协议依赖的结论**。这给 H6 一个现成的模板：**H6 的"不同任务长度"应该扫成 (Base, Inc) 网格，并显式报告结论随 Inc 的变化**。
  - 重要警示：MEMO 的 R5（浅层冻结阈值 = base 20 类）说明**协议一变，最优结构就变**。H6 若声称某个固定配置普适，很可能被一条 (Base=5, Inc=1) 或 (Base=80, Inc=20) 的曲线推翻。→ H6 应主张**自适应**（用可测量的量决定冻结/塑性/搬运强度），而不是固定超参。
  - MEMO 的 20 类阈值本身是"经验值、只在 CIFAR100"，作者承认缺指标。**H6 若能给出"浅层可迁移度"的可计算代理量（例如：用 exemplar 在候选新任务上的线性探针精度 / 用 held-out 数据的原型分离度），就把这个空白补上了**——这也符合 MEMO 自己提的方向（"utilize the hold-out or wild data for evaluation"）。
- **两条负面清单（别做）**：
  1. 别存 embedding（R10）——H6 的"旧→新映射"如果是"存旧特征再对齐"，会撞上同样的 drift 累积问题；必须存**原型/映射的参数**，不存逐样本特征。
  2. 别用"换小骨干"来对齐预算（R11），小骨干会在 base session 就崩，导致结论混淆。

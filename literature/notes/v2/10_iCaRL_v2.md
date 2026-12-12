# 10 iCaRL (CVPR 2017) — 全文笔记

> 原文：Rebuffi, Kolesnikov, Sperl, Lampert. *iCaRL: Incremental Classifier and Representation Learning.* CVPR 2017, pp. 2001–2010.
> 源文件：`literature/text/10_iCaRL_CVPR2017.txt`

## 0. 阅读覆盖

- 全文逐行读完：**行 1–1113（文件末行）**，无跳读。覆盖 Abstract / §1 Introduction / §2 Method（2.1–2.4）/ §3 Related work / §4 Experiments（4.1–4.2）/ §5 Conclusion / References / 图注。
- 读懂：正文 100%。四个 Algorithm（1 CLASSIFY、2 INCREMENTAL TRAIN、3 UPDATE REPRESENTATION、4 CONSTRUCT EXEMPLAR SET、5 REDUCE EXEMPLAR SET）的公式在 PDF 抽取中被行内拆散（如行 94–101、207–272 的求和/求平均符号错位），已按上下文与 LaTeX 结构复原，复原结果在 §3 中给出并标注【复原】。
- 表格：Table 1(a)(b) 数字完整可读（行 844–915）。**图 2/图 3/图 4 内嵌数字不可读**——这些图用嵌入式字体，抽取后只剩轴刻度文本（`10%…100%`）与类名，曲线数值全部丢失。凡涉及图 2/3/4 的具体精度，本笔记只引用作者在正文中明确写出的文字结论，不填数。
- 本文将 1112 行之后为空白页脚（"2009/2010"页码），无附录。**本论文无补充材料章节**（作者称混淆矩阵大图在 supplemental，但抽取文件不含）。
- 未读懂/存疑：图 2 中 LwF.MC 在 iILSVRC-full 上优于 fixed repr. 的幅度无法量化（图不可读）。

## 1. 它回答什么问题（精确的问题陈述）

**任务**：class-incremental learning（CIL）。数据以**按类的集合流**形式到达 $X^1, X^2, \dots$，其中 $X^y=\{x^y_1,\dots,x^y_{n_y}\}$ 全部属于类 $y$。学习器在任意时刻只见到**少数几类**的训练数据，且必须持续可用。

**作者给出的三判据（CIL 定义，行 34–62，原文逐条）**：

1. **i)** 能从"不同类的样本出现在不同时刻"的数据流中训练（stream-trainable）；
2. **ii)** 在任意时刻对**迄今为止观测到的所有类**提供有竞争力的 multi-class classifier；
3. **iii)** 计算需求与内存占用相对已见类数**有界，或至少增长极慢**（bounded / grow very slowly）。

作者明确说明判据 iii) 的作用是**排除平凡解**：" storing all training examples and retraining an ordinary multi-class classifier whenever new data becomes available"（行 62）。这一点很关键：iCaRL 的整个设计是对"iii) 不能被平凡重训绕过"的直接回应。

**被点名的两个失败模式**：
- 直接用 SGD 在类增量流上训练 → accuracy "quickly deteriorate"，即 catastrophic forgetting / catastrophic interference（引 McCloskey & Cohen 1989）。
- 已有的满足 i)–iii) 的方法（NCM 系列）**被锁死在固定表征**上，无法与 deep learning 的自学习表征竞争（行 72–76）。

**因此真正的科学问题**：能否**同时**学习分类器与特征表征，且满足 i) ii) iii)？作者指出这是"a major open problem"，并说明现存方法"not a single satisfactory class-incremental learning algorithm"（行 63）。

## 2. 它给出什么答案（结论逐条，含关键数字）

- **C1（主结论）**：iCaRL 由三个组件组合而成，同时满足三条判据（行 164–174）：
  1. classification by a **nearest-mean-of-exemplars** rule；
  2. **prioritized exemplar selection based on herding**；
  3. representation learning using **knowledge distillation + prototype rehearsal**。
- **C2（性能）**：在 iCIFAR-100 上，随类批变小（越"增量"），iCaRL 相对其他方法的优势越大。平均增量精度（Table 1a，行 856–891；batch = 2/5/10/20/50 类）：

  | 方法 | 2 | 5 | 10 | 20 | 50 |
  |---|---|---|---|---|---|
  | iCaRL | **57.0** | **61.2** | **64.1** | **67.2** | **68.6** |
  | hybrid1 | 36.6 | 50.9 | 59.3 | 65.6 | 68.2 |
  | hybrid2 | 57.6 | 57.9 | 59.9 | 63.2 | 65.3 |
  | hybrid3 | 57.0 | 56.7 | 58.1 | 60.5 | 61.5 |
  | LwF.MC | 11.7 | 32.6 | 44.4 | 54.4 | 64.5 |

- **C3（上界参照）**：同一网络、**全部数据同时可用**的 batch 训练在 CIFAR-100 上得 **68.6%**（图 2 注文，行 632）。也就是说 iCaRL 在 50 类/批时**恰好等于 batch 上界**（68.6 = 68.6），而在 2 类/批时仍有 **11.6 个点**的差距。
- **C4（表征学习与分类器解耦是偏置的根源）**：`argmax_y g_y(x) = argmax_y w_y^⊤φ(x)`，即网络预测等价于"非线性特征 + 线性分类器"。问题在于 $w_y$ 与 $\phi$ **decoupled**：一旦 φ 变化，所有 $w_1..w_t$ 必须同步更新，否则输出"change uncontrollably"，表现为 catastrophic forgetting（行 246–257）。NME 的原型 $\mu_y$ 随 φ **自动**改变，因此"robust against changes of the feature representation"。
- **C5（herding 选样有效）**：用 NCM（需存全部数据、不算 CIL）替换 NME，只带来**微小**提升（Table 1b，行 902–914）：iCaRL 57.0/61.2/64.1/67.2/68.6 vs NCM 59.3/62.1/64.5/67.5/68.7。→ 说明 herding 选出的 exemplar 可靠地代表类均值。
- **C6（内存预算单调收益但饱和）**：所有方法都从更大 K 受益（图 4，K ∈ {100, 500, 1000, 2000, 3000, 4000, 5000}）；**"Given enough prototypes (here at least 1000), iCaRL's mean-of-exemplars classifier performs similarly to the NCM classifier"**（行 969）。少于 1000 时 NME 明显落后于 NCM，而 hybrid1（用网络输出分类）"is not competitive"。
- **C7（蒸馏的收益依赖 batch 大小）**：hybrid2（有 exemplar 分类但**无蒸馏**）在 2 类/批时 **57.6 > iCaRL 57.0**，即"for very small class batch sizes, distillation can even hurt classification accuracy compared to just using prototypes"；batch ≥5 后蒸馏明显有利（行 955–958）。这是本文最反直觉、也最常被忽略的结论。
- **C8（exemplar 是主因）**：hybrid3（无蒸馏、不用 exemplar 分类，但**表征学习时用 exemplar**）57.0/56.7/58.1/60.5/61.5，全面优于 LwF.MC → "clearly shows the effectiveness of exemplars in preventing catastrophic forgetting"。作者在结论中进一步断言：iCaRL 强的主要原因是**使用 exemplar 图像**本身，并 hypothesize 其它架构也能受益，因为"many thousands of images can be stored (in compressed form) with memory requirements comparable to the sizes of current deep networks"（行 979–987）。
- **C9（混淆矩阵的诊断）**：10 类/批的 100 类分类器混淆矩阵（图 3，数值不可读，只读结论）：iCaRL 在对角与非对角都**均匀**，"no intrinsic bias towards or against classes that it encounters early or late"；LwF.MC 大量非零落在**右侧（近期类）**；fixed representation 偏向**第一批类**；finetuning **只预测最后一批的类**（"simply forgot that earlier classes even exist"）。

## 3. 方法全部组件

### 3.1 架构（§2.1，行 117–137）

- CNN 解释为可训练特征提取器 $\phi:\mathcal X\to\mathbb R^d$，后接**单层分类层，节点数 = 已观测类数**，每个节点 **sigmoid**（不是 softmax）。
- 输出：$g_y(x)=\dfrac{1}{1+\exp(-a_y(x))}$，$a_y(x)=w_y^\top\phi(x)$，$w_1,\dots,w_t\in\mathbb R^d$（式 (1)，行 128–130）。
- **所有特征向量 L2 归一化；对特征向量的任何运算（含求平均）的结果也重新归一化**——原文明确"we do not write explicitly to avoid a cluttered notation"（行 119–121）。这条对复现极重要：herding 中的"平均"与 NME 中的 $\mu_y$ 都在归一化球面上做，且每步重投影。
- **关键定位**："even though one can interpret these outputs as probabilities, iCaRL uses the network only for **representation learning**, not for the actual classification step"（行 131–132）。分类层只是训练用的"脚手架"。
- 资源账（行 133–198）：内存 = 特征提取参数 + **K 张 exemplar 图像** + t 个 $w_y$。若已知类数上界 → 预留 t 个权重向量，其余全部内存给 exemplar；若无上界 → 权重向量数随时间增长、**exemplar 集相应缩小**；"at least one exemplar image and weight vector is required for each class"，故最终只能学有限类。**iCaRL 支持在线扩容且无需重训**——"it will simply not discard any exemplars unless it is forced to do so by memory limitations"。

### 3.2 NME 分类器（§2.2，Algorithm 1，行 83–101、229–279）

精确形式：

$$\mu_y=\frac{1}{|P_y|}\sum_{p\in P_y}\phi(p),\qquad y^\*=\arg\min_{y=1,\dots,t}\|\phi(x)-\mu_y\|_2$$

- 归一化后等价写法 $y^\*=\arg\max_y \mu_y^\top\phi(x)$（行 274–279）：**因此 NME 也可以读成"线性分类器，但权重与表征同步而非解耦"**。这句话是理解"为何能缓解偏置"的核心。
- $\mu_y$ **每次推理时**用当前 φ 对 $P_y$ 中的 exemplar 重算——这正是"表征更新→原型自动迁移"。注意：原型**不是**真实类均值，因为"all training data would have to be stored in order to recompute this quantity after a representation change"（行 260–261），所以用"a flexible number of exemplars"近似。
- 来源：fixed-representation 下的 NCM（Mensink et al. 2012/2013）；iCaRL 的差异是原型只对"specifically chosen subset"平均，从而内存小、更新代价常数级。
- **判别式 vs 生成式补偿的对比**（作者隐含的论证）：weight vectors 需要与 φ 一起更新（耦合缺失）；原型从数据派生（耦合存在）。→ 这不是"更好分类器"，而是"**误差不随表征漂移累积**"。

### 3.3 Herding exemplar 选择（§2.4，Algorithm 4，行 302–317）

精确算法（**【复原】**，行 310–314 的被拆散公式）：

```
输入: 类 y 的图像集 X={x_1..x_n}, 目标数 m, 当前特征 φ
µ ← (1/n) Σ_{x∈X} φ(x)                     # 当前类均值（用当前 φ）
for k = 1..m:
    p_k ← argmin_{x∈X} || µ − (1/k)[ φ(x) + Σ_{j=1}^{k−1} φ(p_j) ] ||
P ← (p_1, ..., p_m)                        # 有序列表，不是集合
```

- **注意 k 的分母**：第 k 步是让"含新样本在内的 k 个已选样本的平均"逼近 µ，即每一步都对前缀均值做贪心匹配。这正是 herding（Welling 2009）的贪心构造。
- **"集合"其实是优先列表**："The order of its elements matters, with exemplars earlier in the list being more important."（行 355–357）
- **缩小（Algorithm 5, REDUCE）**：从 $m'$ 减到 $m$ **只保留 $p_1..p_m$**，即"keep only first m"（行 318–325）。这是**数据无关**的删除策略（"data-independent removal strategy, removing elements in fixed order starting at the end"），因为删除时真实类均值已不可得（旧类数据已丢弃，且 φ 已变）。
- **为什么要优先列表**：herding 保证"任意从第一个开始的前缀子集，其均值都逼近类均值"。这是"预算随时间收缩"（$m=K/t$ 递减）时唯一可行的性质。
- 作者对替代方案的排除：sparse subspace clustering、data-driven exemplar selection 是"designed with other objectives"，**不保证对任意原型数都有好的逼近**（行 376–379）。
- 选样只需做一次（类首次出现、原始数据在手时）；之后只调用 REDUCE，**不需要访问任何早期原始数据**（行 380–382）。

### 3.4 表征学习：蒸馏 + 原型重放（§2.3，Algorithm 3，行 200–272、281–339）

**构造增广训练集**（行 207–217）：

$$\mathcal D=\bigcup_{y=s}^{t}\{(x,y):x\in X^y\}\ \cup\ \bigcup_{y=1}^{s-1}\{(x,y):x\in P^y\}$$

**存旧输出**（行 219–222）：对 $y=1..s-1$，对**所有** $(x_i,\cdot)\in\mathcal D$ 计算并冻结 $q^y_i=g_y(x_i)$（用**更新前**的参数）。新类的输出**不存**，因为"the network has not been trained for these, yet"。

**损失**（**【复原】**，行 223–272）：

$$\ell(\Theta)=-\sum_{(x_i,y_i)\in\mathcal D}\Big[\underbrace{\sum_{y=s}^{t}\big[\delta_{y=y_i}\log g_y(x_i)+\delta_{y\neq y_i}\log(1-g_y(x_i))\big]}_{\text{classification (仅新类)}}+\underbrace{\sum_{y=1}^{s-1}\big[q^y_i\log g_y(x_i)+(1-q^y_i)\log(1-g_y(x_i))\big]}_{\text{distillation (仅旧类)}}\Big]$$

必须注意的实现细节（这些是从公式本身读出、正文未强调的）：

- **逐类独立 sigmoid + binary cross-entropy**，不是 softmax 交叉熵；因此每个旧类都有一个独立的软目标 $q^y_i\in(0,1)$，蒸馏是**逐类 BCE 形式的软标签回归**。
- **蒸馏项作用在整个 $\mathcal D$ 上**（新类样本 + 旧类 exemplar），不只作用在旧类样本上。含义：新类样本对旧类输出的响应也被锚定→抑制"新类 logit 抬高、旧类 logit 被压低"的偏置。这是 iCaRL 抗偏置的第二条机制（第一条是 NME）。
- **没有 temperature**、没有 KL 散度、没有 softmax 归一化（与后来的 LwF/BiC 等不同）。原文只说"reproduce the scores stored in the previous step"。
- 分类项只覆盖 $y=s..t$（新类），旧类的判别信息**完全靠蒸馏项**维持。
- **exemplar 必须以图像形式存储，不能存特征**："it is important that the exemplars are stored as images, not in a feature representation that would become outdated over time"（行 332–334）。这是一句可直接复用的设计规则。
- 训练器可复用常规手段：minibatch backprop、dropout、自适应步长（Adam）、batch normalization（行 296–299）。

### 3.5 Exemplar 预算分配（§2.4，Algorithm 2，行 143–160、340–346）

- 总预算 $K$，当前 $t$ 类 → **每类 $m=\lfloor K/t \rfloor$**（"up to rounding"），"all classes are treated equally"。
- 顺序：**先 UPDATE REPRESENTATION（用旧 m 的 exemplar 训练）→ 再算新 m → 先 REDUCE 旧类、再 CONSTRUCT 新类**。这个顺序很重要：训练时旧类的 exemplar 数还是上一轮的 $m_{old}$，因此每轮实际用的 exemplar 总数会略超 $K$，训练完才收缩。
- 保证："the available memory budget of K exemplars is always used to full extent, but never exceeded"。

### 3.6 超参与实现细节（§4.1，行 661–672）

| 项 | iCIFAR-100 | iILSVRC |
|---|---|---|
| 框架 | theano | tensorflow |
| 骨干 | **32 层 ResNet** | **18 层 ResNet** |
| K | **2000** | **20000** |
| epochs / 增量步 | **70** | **60** |
| lr 初值 | **2.0** | **2.0** |
| lr 衰减 | ÷5 @ epoch 49 与 63（7/10、9/10 处） | ÷5 @ epoch 20/30/40/50（1/3、1/2、2/3、5/6 处） |
| minibatch | 128 | 128 |
| weight decay | 0.00001 | 0.00001 |

- 代码：`http://www.github.com/srebuffi/iCaRL`。
- 注意 lr=2.0 是相当大的初值（配合 sigmoid + BCE 的输出尺度），且衰减点按 epoch 比例而非固定步数。

## 4. 关键实验

### 4.1 评测协议（作者自称是本文的第二个贡献，行 642–659）

- **Benchmark protocol**："for a given multi-class classification dataset, the classes are arranged in a **fixed random order**"；每个方法按类增量训练；**每批类训练后**在测试集上评测，**只考虑已训练过的类**。
- 理由（防泄漏论证）："even though the test data is used more than once, no overfitting can occur, as the testing results are not revealed to the algorithms"。
- 输出：精度曲线；若需单值 → 曲线均值，命名 **average incremental accuracy**。
- 两个实例化：
  - **iCIFAR-100**：100 类分 2/5/10/20/50 类一批；指标 = 测试集 multi-class accuracy；**跑 10 次不同类序**，报均值±标准差。
  - **iILSVRC**：ImageNet ILSVRC 2012；**iILSVRC-small** = 100 类子集、每批 10 类；**iILSVRC-full** = 1000 类、每批 100 类；指标 = **top-5 accuracy**（val）。
- 【推断】这篇的协议就是后续 CIL 文献通用的 "Base0 + 等分增量 + 固定类序 + 每阶段评全类" 的源头；"fixed random order" 但**未给 seed**（MEMO 用的 1993 是后续工作补的约定）。

### 4.2 对照方法（行 675–795）

- **finetuning**：无任何抗遗忘措施，普通 multi-class 网络微调。
- **fixed representation**：第一批类后**冻结特征**，并且已处理类的分类层权重也冻结；后续批次只训练新类的 $w_y$。→ 满足 iii) 但严重牺牲 ii)。
- **LwF.MC**：用蒸馏损失、**无 exemplar**，分类时**直接用网络输出**（"essentially the Learning without Forgetting approach, but applied to multi-class classification"）。与 iCaRL 的差别只剩 exemplar 与 NME。
- **hybrid1/2/3**（消融，行 820–825）：
  - hybrid1：表征学习同 iCaRL，但**用网络输出**分类（不用 NME）。
  - hybrid2：用 exemplar 分类，但**不要蒸馏损失**。
  - hybrid3：**既无蒸馏也无 exemplar 分类**，但表征学习仍用 exemplar。
- **NCM**（Table 1b）：用未改动的 iCaRL 学表征，分类时用 NCM 且**每次表征更新后用当前 φ 重算类均值**——需要存全部训练数据，故"would not qualify as a class-incremental method"（行 959–963）。这是"上界探针"，不是 competitor。

### 4.3 结果解读（正文明确写出的因果判断）

- **hybrid1 vs iCaRL**：NME 的优势"particularly advantageous for smaller batch sizes, i.e., when more updates of the representation are performed"（行 952–955）。→ **表征更新次数越多，耦合式原型的价值越大**。这条直接对应 "小任务/多阶段" 场景。
- **iCaRL vs hybrid2**：见 C7（2 类时蒸馏有害）。
- **hybrid3 vs LwF.MC**：见 C8（exemplar 是抗遗忘主力）。
- **固定表征的失效**：iILSVRC-full（1000 类、100 类/批）上 fixed representation **优于 LwF.MC**（行 811）——即当第一批就给了 100 类时，"冻结"是合理的，因为首批表征已足够通用。这与 MEMO 后来的"base 类多则冻结浅层"结论方向一致。
- **finetuning 永远最差**，且在 2 类/批时只有 11.7%（≈5 类随机，实际是 100 类最终任务上几乎全崩）。

## 5. 作者指出的局限与失败边界

1. **仍低于 batch 上界**："iCaRL's performance is still lower than what systems achieve when trained in a batch setting"，2 类/批时 57.0 vs 68.6（差 11.6 点）。作者把"分析并缩小该差距"列为未来工作（行 988–992）。
2. **容量有限**：每类至少 1 张 exemplar + 1 个权重向量 ⇒ 类数有硬上界，除非允许运行时扩资源（行 192–195）。
3. **必须存原始图像**：本文的假设是 exemplar 以图像形式保存；作者计划研究"cannot store any of the training data in raw form, e.g. for privacy reasons"的场景（行 992–994）。→ 这直接是后续 data-free / generative-replay 的动机。
4. **蒸馏在极小批次下有害**（C7）——作者如实报告，未掩饰。
5. **NME 精度依赖 K**：K<1000 时明显劣于 NCM，即"原型质量"是硬约束。
6. **未讨论任务长度不均**：$m=K/t$ 假设所有类同等重要，且每批类数固定。协议里 batch 大小是全局常量，**没有"不同任务长度"的设定**。

## 6. 可复用设计规则

- **R1｜把分类器做成表征的函数，而不是表征的邻居。** 分类参数必须能由「当前 φ + 缓存样本」重算；任何独立的 $w_y$ 都会在 φ 漂移时变成系统性偏置源。依据：C4（decoupled weight vectors）与 hybrid1 崩塌（2 类：36.6 vs 57.0）。
- **R2｜读出层在每次骨干更新后必须整体重算，且重算要作用在同一归一化几何上。** 特征与特征的一切聚合量（均值、原型）都 L2 归一化后再归一化。依据：行 119–121 + $\arg\min\|\phi(x)-\mu_y\|=\arg\max\mu_y^\top\phi(x)$。
- **R3｜exemplar 用「贪心前缀均值匹配」选，并保持列表有序、截断只砍尾部。** 这样预算收缩（K/t 递减）无需再访问旧数据也能保证逼近质量。依据：Algorithm 4/5 + 行 361–379。
- **R4｜把一个样本的「旧类软输出」当作它的属性一起缓存（$q_i^y$），并在整个增广集上回归它。** 不是只在旧样本上做蒸馏——新样本上的旧类响应同样要被锚定。依据：Algorithm 3 的求和范围覆盖全部 $\mathcal D$。
- **R5｜用逐类 sigmoid + BCE 做蒸馏（每类一个软目标），不要强行 softmax。** 这样旧类的负证据（对当前样本"不属于我"的响应）也能被保留。依据：式 (1)/(3) 的输出定义与损失结构。
- **R6｜exemplar 必须存原始输入，绝不存特征。** 特征会随 φ 过期，等于把漂移写死。依据：行 332–334。
- **R7｜蒸馏强度应随「表征更新次数 / 每批类数」自适应；每批只有 1–2 类时把蒸馏权重降下来。** 依据：C7 的 57.6 > 57.0。
- **R8｜预算给到 K/t 前先想清楚训练时用旧预算、评测时用新预算。** 顺序是「先训练（旧 m）→ 再收缩（新 m）」，否则会低报内存或高报精度。依据：Algorithm 2 的调用次序。
- **R9｜报告单值时用 average incremental accuracy，并至少跑 10 个类序。** 依据：§4.1 协议；2 类/批的方差在图 2 中明显可见（图注称"averages and standard deviations over 10 repeats"）。
- **R10｜把「存全部数据的 NCM」当上界探针，用它校准自己的原型读出损失了多少。** 依据：Table 1b 的 0.3–2.3 点差距。

## 7. 对本项目（H6）的含义

H6 = **可塑骨干 + 高斯原型读出 + 旧→新映射搬运 + 不同任务长度协议**。逐条对应：

- **高斯原型读出 ≈ NME 的一阶推广，方向正确但要拿到 iCaRL 的两个"隐性必要条件"**：
  (a) 读出必须是**当前骨干的函数**（R1/R2），即每阶段重算 $\mu_y,\Sigma_y$，而不是学一个独立 classifier head；
  (b) iCaRL 只用**均值**就够（与 NCM 差 0.3–2.3 点），说明二阶统计量的增量收益需要被证明。→ H6 的实验必须包含"只用 $\mu_y$ 的 NME"作为**必须打败的强基线**，否则无法声称高斯原型有贡献。这正是 Table 1b 的作用。
- **"旧→新映射搬运"在 iCaRL 里有天然对照**：iCaRL 的搬运方式是"**用旧 exemplar 在新 φ 下重算原型**"（重放式重算），代价是必须保留原始图像；H6 的映射搬运若能**从旧原型直接解析地推到新原型**（不碰图像），则等价于把 R3/R6 的内存换成参数化的映射。**判据**：搬运后的 $\mu_y^{new}$ 应逼近"用 exemplar 在新 φ 下重算"的值——iCaRL 的 NCM 探针（R10）就是这个上界。建议 H6 直接报 $\|\mu_y^{\text{transported}}-\mu_y^{\text{recomputed}}\|$ 作为搬运误差。
- **"可塑骨干"必须回答 iCaRL 提出的"耦合"问题**：iCaRL 的论证是"φ 变动 ⇒ 分类器必须同步动"，它用"原型重算"实现了同步。若 H6 让骨干继续塑性更新而读出只做一次性搬运，则**每个阶段都会引入新的搬运误差**，误差会像 MEMO 批评的 embedding drift 那样**跨阶段累积**（MEMO §D.1 明确说 saving embeddings "will suffer the embedding drift phenomenon" 且"bias ... will accumulate"）。→ H6 必须给出**误差累积的界或诊断曲线**（每阶段搬运误差 vs 阶段数），否则这不是一个可信的机制。
- **"不同任务长度的协议"是 iCaRL 的盲区，也是 H6 的机会**：
  - iCaRL 的 $m=K/t$ 是"按类数均分"，隐含"每类等价值"；它**从未评测不等长任务**（K=2000 固定，类数等分）。
  - iCaRL 的两条结论**直接预示任务长度会改变最优配方**：(i) 蒸馏在 2 类/批时**有害**（C7）；(ii) NME 相对网络输出的优势**随批变小而增大**（hybrid1 在 2 类时 36.6 vs 57.0，在 50 类时 68.2 vs 68.6，几乎消失）。→ 在"长任务"里，耦合式原型与蒸馏都变得**不必要**；在"短任务"里两者都变**关键**。**H6 应该把"任务长度"作为显式调节变量，让蒸馏权重/读出重算频率随每任务类数自适应**，并把这个自适应本身当成贡献点（iCaRL/MEMO 都没做）。
  - 由此可设计一个干净的消融：任务长度 ∈ {1, 2, 5, 10, 20, 50} 类 × {有/无蒸馏} × {NME/高斯原型}，复现 iCaRL 的交叉点（他给的交叉点在 2 类与 5 类之间），再看高斯原型能否把交叉点推左。
- **与 MEMO 的联合含义**：iCaRL 的 R6（存图不存特征）+ MEMO 的内存折算（1 张 CIFAR 图 = 3072 B，一个 ResNet32 = 1.85 MB ≈ 603 张图）意味着 **H6 若引入任何"每任务一个骨干副本"，就必须在性能-内存曲线上报告**，否则与 iCaRL 的比较不公平（MEMO 已证明：把 ResNet32 的模型缓存折算成 exemplar 加给 iCaRL，CIFAR-100 平均精度 62% → 70%）。H6 的"可塑骨干"必须交代**塑性部分到底占多少参数**，并把节省下来的参数按 603 张/模型 的比例换回 exemplar 做对照。
- **一个可直接借的负结果**：iCaRL 的 C8 说 exemplar 比蒸馏更重要，MEMO 的 §C.5 说"simply replaying with exemplars 最省时但最差、加蒸馏显著提升耗时"。两条合起来给出 H6 的**成本-收益表**基线：H6 的高斯原型读出应当**几乎零训练成本**（只算均值/协方差），若它的增益能接近"再加 2000 张 exemplar"的增益，那就是一个强卖点。

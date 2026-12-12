# 09 CIL Survey (TPAMI 2024) — 全文笔记

> Zhou, Wang, Qi, Ye, Zhan, Liu. *Class-Incremental Learning: A Survey*. arXiv:2302.03648v2 (TPAMI). 正文 22 页 + Supplementary A–J（表 5–29）。

## 0. 阅读覆盖

- 文件 `literature/text/09_CIL_Survey_TPAMI2024.txt`，**10,510 行 / 246,959 字节**，用 Read 分块连续读到第 10510 行（最后一行为空行），**无跳章**。
  - 正文：L1–3084（§1 引言、§2 Preliminaries、§3 七类分类法、§4 实验、§5 未来方向、§6 结论）。
  - 参考文献：L3085–4118（289 条，逐条扫读用于核对被引方法归属，未做内容笔记）。
  - Supplementary：L4119–10510（A 基准补充结果、B 混淆矩阵与权重范数可视化、C 内存对齐补充、D AUC 逐点实现、E 逐阶段精度、F forgetting/intransigence、G 三类 replay 对比、H 17 个被比方法简介、I 分类准则与范围、J exemplar 数量与运行时间）。
- **确实读懂**：CIL 形式化（Def.1、Eq.1–3）、exemplar 管理与 herding（Def.2、Eq.4）、七类方法的机制与本文评价、Base-m/Inc-n 协议与 TFS/TFH、指标 Ā/A_B、forgetting F（Eq.19–20）与 intransigence I（Eq.21–22）、内存折算规则（Eq.18 + 603/297 两个换算常数）、AUC-A/AUC-L、表 2/5/6/19–26/27/28/29 的数值、未来方向。
- **表格损坏、无法可靠读取（如实标注）**：
  1. **Table 4（AUC）的 AUC-L 列**：每列只抽出 **9 个**数值（应有 10），且两个数值块（553.6–713.0 与 470.1–654.6）哪块属于 CIFAR100、哪块属于 ImageNet100 无法从抽取中唯一确定；**只有 AUC-A 列可逐行对齐**。全文也未给出 AUC-L 的归一化方式。
  2. **Table 3（内存对齐主表）**：`#P/#E/MS/Ā/A_B` 五列被抽取器交织，Ā 与 A_B 的**列归属不可唯一确定**；我无法用抽取值复现正文的 "9.07% → 1.74%" 中的 1.74（最接近的组合给 0.53/1.5/1.6/1.9）。故本节只引用正文的两个差值，不列逐行对齐数。
  3. **Table 7（附录 C）**：行/列严重错位（10 个方法的 #E、MS、Ā、A_B 交错），仅 `#E=13466 (CIFAR100 Base0 Inc5) / 7431 (Base0 Inc10) / 4671 (ImageNet100 Base0 Inc10)` 与 "MS 每块一致" 可确认，逐方法精度不可用。
  4. **Table 5**：正文称覆盖 6 个切分（含 Base50 Inc50、Base50 Inc25），抽取中只有 **4 个数值块**（Base0 Inc5 / Base0 Inc10 / Base0 Inc20 / Base50 Inc10）；后两个切分的数字未见（可能在图中）。
  5. **Table 2** 的 `#P` 列抽出 **13 个值对应 12 行**（多一个 0.46）；我已用附录 Table 5 的同位数值交叉验证并确定映射（见 §5 的一致性检验）。
  6. 所有图（Fig.6–16、29、30）的坐标轴刻度是 PDF 字体编码乱码（`$ F F X U D F \`），**图中数值一律未采用**；Fig.30 运行时间、Fig.29 exemplar 曲线的具体数字无法读出。
  7. Table 21/22、25/26 的标题与表体被合并错位（Base50 Inc10 的 6 个 session 与 Base50 Inc25 的 3 个 session 首尾相连），我已按 session 数（6 / 3）与 A1 值切分开，见 §5。

---

## 1. 它回答什么问题（问题陈述的精确版本）

**Def.1（原文形式化，Eq.1）**：给定 B 个训练任务序列 D₁,…,D_B，D_b = {(x_i^b, y_i^b)}_{i=1}^{n_b}，x ∈ R^D，y ∈ Y_b，且 **Y_b ∩ Y_{b'} = ∅（b≠b'）**；训练任务 b 时**只能访问 D_b**；每学完一个任务，在**所有已见类 Ŷ_b = Y_1∪…∪Y_b** 上评测。目标是

  f* = argmin_{f∈H} E_{(x,y)∼D₁ᵗ∪…∪D_bᵗ} I(y ≠ f(x))   (1)

（注意 Eq.1 把"联合分布"写成了各任务分布的并集，是个不严谨的记号；原文未讨论这一点。）

**模型分解**：f(x) = Wᵀφ(x)，W = [w₁,…,w_{|Ŷ_b|}] ∈ R^{d×|Ŷ_b|}，φ: R^D→R^d；读出为温度 softmax

  S_k(f(x)) = exp(w_kᵀφ(x)/τ) / Σ_j exp(w_jᵀφ(x)/τ)   (2)

**基线**：Finetune = 只在 D_b 上最小化 Σℓ(f(x),y)（Eq.3），"no attention to former ones" → 严重遗忘。

**问题陈述的三个精确化（本文的贡献之一就是把这些边界讲清）**：
- **CIL vs TIL vs DIL**（Fig.2，引自 van de Ven et al. [8]）：TIL 与 CIL **训练协议相同**，差别只在推断——TIL 只在对应任务的类空间内分类（不需要跨任务判别），因此 **TIL ⊂ CIL（更容易）**；DIL 是**标签空间不变、域变化**（concept drift），不是"新类"。
- **类重叠**：Y_b ∩ Y_{b'} ≠ ∅ 时为 **Blurry CIL** [26]，旧类在新任务复现 → "weakens the learning difficulty"。
- **样本数**：每类 5-shot → FSCIL [27]；长尾不平衡 → LTCIL [28]。
- **在线性**：任务内可多 epoch 离线训练是默认设定；one-pass（每 batch 只用一次）是**特例**，本文不讨论。
- **Exemplar 的两种预算策略（Def.2 后的关键区分）**：每类固定 R 个 → 总量 R|Ŷ_b| **线性增长**，"inapplicable in real-world learning systems"；总量固定 M 个 → 每类 ⌊M/|Ŷ_b|⌋，**本文采用后者**。这是全文"内存公平"论证的前提。
- **herding 选样（Eq.4）**：先算类中心 μ_y = (1/n)Σφ(x_i)，再迭代 p_k ← argmin_x ‖μ_y − (1/k)[φ(x) + Σ_{j<k}φ(p_j)]‖，直到 k = ⌊M/|Ŷ_b|⌋。

---

## 2. 它给出什么答案（结论层，逐条）

作者自己的 §4.6 六条结论 + 全篇可核查的断言：

1. **Exemplar 是最简单有效的抗遗忘手段**：CIFAR100 Base0 Inc10 上 Finetune A_B=9.09 → Replay 41.01（+31.9）。
2. **同成本下 KD 优于参数正则**：LwF 23.25 vs EWC 12.44（CIFAR100 Base0 Inc10，A_B）；参数正则在 CIL（无 task-id）下"perform poorly" [8]，EWC 相对 Finetune 只有"negligible improvement"（18.42 vs 17.59 in Base0 Inc5 Ā）。
3. **模型校正（model rectify）可 plug-and-play 提升别的 CIL 方法**：WA 48.46 / BiC 43.08 vs iCaRL 45.12（Base0 Inc5 A_B，WA +3.3），且混淆矩阵显示对角线更亮。
4. **预训练模型极强但不公平**：L2P A_B=83.39（Base0 Inc10）远超所有 from-scratch 方法；但 L2P 用 ImageNet-21K 预训练 ViT-B/16（85.7M 参数）而其余用 0.46M 的 ResNet32 从零训练；ImageNet 上 L2P 干脆不报（预训练集与评测集重叠）。
5. **动态网络在"给定充足预算"下最强，但那是买来的**：DER/MEMO/DER-style 扩张参数量随会话数线性增长（见 §5 一致性检验）；把省下的模型预算换成等量 exemplar 后差距大幅缩小（正文：CIFAR100 Base0 Inc10 最终精度 DER 领先 iCaRL **9.07% → 1.74%**）。
6. **存在交叉点，无 free lunch**：小预算下 exemplar/KD 方法更好，大预算下扩张方法更好；因此提出 **AUC-A / AUC-L**（性能–内存曲线下面积）作为"扩展性"指标；AUC-A 上 FOSTER 11.12 与 MEMO 10.85 最优（CIFAR100 Base0 Inc10）。
7. **"任意基类数/任意预算"是开放问题**：原文明确 "most CIL methods rely on the number of base classes to define hyper-parameters… more base classes require larger stability and fewer base classes require larger plasticity"，把"designing the algorithm to handle CIL problems given any base classes [226]" 列为未来方向。
8. **Replay 策略的结论**（附录 G，表 29 + Fig.28）：生成式 replay（WGAN, 3.35M 参数）在同预算下**失败**——"the generative model also suffers catastrophic forgetting"；纯 feature replay "cannot achieve competitive performance"；image+feature 混合可接近 image replay；预算受限时 **image replay 最好**。
9. **Exemplar 数量收益饱和**：{100…10000} 扫描，斜率随数量下降，**>4000 后增益基本饱和**（附录 J.1，仅定性，图中数字不可读）。
10. **指标层面的两个发现**（附录 F）：Ā 高的方法 F 也低（因两者共享 a_{B,j}）；**正则越少 I 越好**——Finetune 的 I 最好（甚至为负，如 −0.1380），因为正则损害可塑性。

---

## 3. 问题形式化与评测协议（本项目最需要的一节）

### 3.1 数据与切分
- **数据集**（§4.1.1）：CIFAR100（100 类，60k，50k 训练 / 10k 测试，100 图/类，32×32）；ImageNet1000（1000 类，~1.28M 训练，50k 验证）；ImageNet100 = ImageNet1000 的 **random shuffle 后前 100 类**子集 [82]。
- **类顺序**：**Numpy random seed 1993 打乱全部类**，再切分（这是可复现的关键细节）。
- **TFS（Train From Scratch）**：所有类均分到 B 个阶段，每任务 C/B 类。
- **TFH（Train From Half）**：第一阶段 C/2 类，其余 C/(2(B−1)) 类/任务。
- **统一记法 Base-m, Inc-n**：m = 首阶段类数，n = 每个增量任务类数；**m = 0 即 TFS**。
  - 例：CIFAR100 **Base0 Inc5** = 20 个任务（每任务 5 类）；**Base0 Inc10** = 10 任务；**Base0 Inc20** = 5 任务；**Base50 Inc10** = 1 + 5 任务（共 6 个 session）；**Base50 Inc25** = 1 + 2 任务（共 3 session）。
  - 注意：`Base-m` 的 m 在 TFS 下写作 0，而 TFH 的等价 m = C/2，本文两种写法混用（"Base50 Inc10"=TFH）。

### 3.2 指标定义（**本文没有定义 BWT / FWT / A_inc**）
我全篇检索确认：文中**只**定义以下四个量，BWT/FWT 不在其中（引用本文时不可说"survey 采用 BWT"）。

- **逐阶段精度** A_b：第 b 个任务训练完后，在**所有已见类**上的 Top-1（%）。
- **最终精度** A_B（文中符号 A_B；表格列名 `AB`）。
- **平均精度** Ā = (1/B) Σ_{b=1}^{B} A_b（§4.1.2）。
- **Forgetting（附录 F, Eq.19–20）**：a_{k,j} = 学完任务 k 后在任务 j 测试集上的性能；
  f_{j,k} = max_{l∈{1..k−1}} a_{l,j} − a_{k,j}（∀j<k）；**F = (1/(B−1)) Σ_{j=1}^{B−1} f_{j,B}**。
  （最后一个任务不会遗忘，故 B−1 项。）
- **Intransigence（Eq.21–22）**：I_k = a*_k − a_{k,k}，a*_k 是**联合训练**（随机初始化、用 D₁∪…∪D_k 训）在该任务上的性能；**I = (1/(B−1)) Σ_{j=2}^{B} I_j**（首任务无 gap）。
- **Oracle**（§3.6 定义）：一次性拿到全部数据、shuffle、多 epoch 训练 → "upper bound of CIL"；即 I 的参照物。
- **缺陷（本项目可引用）**：F/I 会出**负值**（表 27 Finetune I=−0.1380；表 28 BiC F=−0.0454、DER F=−0.0894），因为"增量模型的某阶段精度可以高于联合训练"或"末阶段精度高于历史最好"；且 **Ā 与 A_B 排序可以不规则**（见 §5 PODNet 反例）。→ 只报 A_B 的单指标结论不可靠。

### 3.3 内存预算折算规则（本文最硬的贡献，可直接复用到我们的实验）
**Eq.18：Memory Size = Model Size + Exemplar Size**，要求所有方法对齐到同一 MS。

- **模型折算成图像**：ResNet32 = **463,504 参数（float, 4 B）** → 463504×4 ÷ (3×32×32) ≈ **603 张 CIFAR 图**（原文："saving a backbone is equal to saving 463,504 floats × 4 bytes/float ÷ (3×32×32) bytes/image ≈ 603 instances"）。ResNet18 = **11,176,512 参数** → ÷(3×224×224) ≈ **297 张 ImageNet 图**。
- **精确的字节口径（可核查，本文数值全对得上）**：exemplar 按 **1 B/像素**计（1 张 CIFAR 图 = 3×32×32 = **3072 B**；1 张 ImageNet 图 = 3×224×224 = 150,528 B），参数按 **4 B/float**，MB 用 **MiB（1024²）**。验证：Table 12（23.5 MB 点）SingleNet #E=7431 → S(E)=**21.76MB** = 7431×3072/1024² ✓；ResNet32 模型 1.75MB = 1,854,016 B ✓；ImageNet 2000 图 = **287MB** = 2000×150,528/1024² ✓；ResNet18 = **42.6MB** ✓。
- **特征折算**（附录 G）：ResNet32 特征 64 floats ×4 B = 256 B ÷ 3072 B = **1/12 张 CIFAR 图**；Table 29 中 FR 的 45,108 特征与 IR 的 3,759 图同为 12.78 MB ✓。
- **对齐操作**（§4.4 + 附录 D.2）：两类方法——**SingleNet**（GEM/Replay/iCaRL/PODNet/Coil/WA/BiC/FOSTER，单骨干）与**双模型**（DER/MEMO）。给定预算时：(a) 给 SingleNet **加 exemplar**；(b) 给 DER/MEMO **换更小的骨干**（预算小时）或更大骨干（预算大时）。例（CIFAR100 Base0 Inc10，Table 8–12）：
  | 总预算 | SingleNet（ResNet32） | DER | MEMO |
  |---|---|---|---|
  | 7.6 MB | 2000 图 (5.85MB) | ConvNet2 0.38M，2096 图 | ConvNet2 0.37M，2118 图 |
  | 12.4 MB | 3634 图 (10.64MB) | ResNet14 1.70M，2000 图 | ResNet14 1.33M，2495 图 |
  | 16.0 MB | 4900 图 (14.3MB) | ResNet20 2.69M | ResNet20 2.1M，2768 图 |
  | 19.8 MB | 6165 图 (18.06MB) | ResNet26 3.60M | ResNet26 2.86M，3040 图 |
  | 23.5 MB | 7431 图 (21.76MB) | ResNet32 4.63M，2000 图 | ResNet32 3.62M，3312 图 |
  ImageNet100（Base50 Inc5）预算点与骨干（Table 13–18）：329MB→ConvNet4；493MB→ResNet10（53.96M）；755MB→ResNet18（122.9M）；872MB→ResNet26（153.4M）；1180MB→ResNet34（234.1M）；1273MB→ResNet50（258.6M）。SingleNet 的 exemplar 数依次 2000/3136/4970/5779/7924/8574。
- **AUC 定义**（§4.5 + 附录 D.1）：预算表 = {7.6, 12.4, 16.0, 19.8, 23.5} MB（CIFAR100）、{329, 493, 755, 872, 1180, 1273} MB（ImageNet100）；起点 = 单骨干+2000 图的 SingleNet 预算，终点 = DER 的预算；**AUC-A = Ā–内存曲线下面积，AUC-L = A_B–内存曲线下面积**。动机例子（附录 D.1）：7.4MB 时 iCaRL 更好、23.5MB 时 DER 更好 → 单点精度无法回答"同等预算该选谁"，AUC 才能。

### 3.4 公平比较的硬性要求（本文的规范清单）
1. 同一骨干：CIFAR100 用 **ResNet32**，ImageNet 用 **ResNet18**（CNN 类方法）；ViT 类：DyTox 用 ConViT、L2P 用 ViT-B/16。
2. 同一训练配方：SGD，lr 0.1，momentum 0.9，**170 epoch**，batch 128，**80/120 epoch 处 ×0.1**；CIFAR/ImageNet 都用 random crop + hflip + color jitter；算法特有超参按原文（BiC 从 exemplar 里分 10% 作验证、DER τ=5 + 10 epoch warm-up、WA 对 FC 做 ℓ2 归一化、EWC λ 在 {1,10⁻¹,…,10⁻⁴} 网格搜得 10⁻³）。
3. **首阶段必须对齐**："the performance gap of the first stage should be eliminated so as not to affect the forgetting evaluation… to make the methods share the same starting point, we utilize the same training strategy, data augmentation, and hyperparameters"（§4.1.3）。核查（Table 19，CIFAR100 Base0 Inc5 第 1 列 A₁）：**97.00** 对 10 个方法（Finetune/EWC/LwF/GEM/Replay/RMM/iCaRL/Coil/DER/MEMO；PODNet 97.20、WA 97.60、BiC 97.40、FOSTER 96.40、AANets 96.40、DyTox 94.60、L2P 97.80）。→ 是"配方对齐"而非"事后 logit 校准"，**并非精确相等**。
4. Exemplar 预算：CIFAR100 与 ImageNet100 = **2000**，ImageNet1000 = **20,000**，按 **herding** 每类均分；**Finetune/EWC/LwF/L2P 为 exemplar-free，不给 exemplar**。
5. 明确排除：GEM 因需解 QP 并存大矩阵，**ImageNet 上不跑**；L2P 因 ImageNet-21K 预训练与 ImageNet 评测重叠，**ImageNet 上不报**；RMM 自带另一套内存协议，**不进 AUC 对比**；DyTox/L2P 骨干尺度不同，**不进内存对齐表**。

---

## 4. 方法分类法（Table 1 七类；逐类：代表方法、机制、缺点、本文评价）

### §3.1 Data Replay（直接 / 生成式）
- **机制**：L = Σ_{(x,y)∈(D_b∪E)} ℓ(f(x),y)（Eq.5）；核心是"把 E 拼进训练集"。
- **选样**：熵高/近决策边界 [33]；数据增广估不确定性 RM [26]；在线贪心多样化（等价于以参数梯度为特征的多样性最大化）GBSS [34]；无任务边界时用 reservoir sampling 保 i.i.d. [35]；bilevel 优化 + 锚点预测不变 [36]；CoPE [37] 把 exemplar 当伪原型；Mnemonics [40] 用 meta-learning 参数化并优化 exemplar。
- **省内存**：存特征 [38]（维数低）、存低保真图 [39]——但分布偏移需额外适配。
- **生成式**：GR [41] 首个 GAN replay；ESGR [42] 每任务单独 GAN + 额外 exemplar；[45][46][47] cGAN；[48] VAE；PASS [49]/[50] 把每类建模成**高斯并直接采样**；SDDR [51]/DDGR [52] 用扩散模型。
- **本文评价**：直接 replay "简单有效"，已在定位/分割/视频/动作识别中应用，且"帮助学习器停留在旧任务低损失区"；缺点是**小池过拟合 → 决策边界紧且不稳**、**数据不平衡偏差**、隐私/资源；生成式在简单数据集好、**复杂大规模输入上失败**，且**生成器本身也会灾难遗忘**，还要"两方面同时设计"。

### §3.2 Data Regularization（用 exemplar 的损失作遗忘指示器）
- GEM（Eq.6）：min Σ_{D_b}ℓ s.t. Σ_E ℓ(f(x_j),y_j) ≤ Σ_E ℓ(f^{b−1}(x_j),y_j)；等价梯度约束 ⟨g, g_old⟩ ≥ 0（Eq.7），违反则投影到最近可行梯度 → QP，**每步解 QP，极慢**；A-GEM 把约束松弛到随机 batch。
- Adam-NSCL [55]（投影到旧任务近似零空间）、OWM [56]（与旧输入张成子空间正交）、LOGD [57]（梯度分解为共享/任务特化）、MER [58]（meta 学习更新规则）、iTAML [173]。
- **本文评价**：假设"exemplar 上的损失与旧任务一致"**在某些情况下不成立**（[54]），故性能差；同样有过拟合/隐私问题。

### §3.3 Dynamic Networks（neuron / backbone / prompt）
- **Neuron**：DEN [59]（select/expand/duplicate/eliminate + group sparsity）、RCL [60]（RL 搜结构）、NAS [61]。
- **Backbone**：PNN [62]（每任务新骨干+冻结旧骨干+层间连接）、Expert Gate [63]（额外 gate 选路径）、P&C [64]（progressive-compression）、AANets [66]（stable/plastic 块部分扩张+聚合）、MgSvF [65]/DualNet [67]（快/慢双分支）、**DER [15]**：f(x)=W_newᵀ[φ_old(x), φ_new(x)]（Eq.8），冻结旧骨干，L 用 Eq.9；**FOSTER [16]**：把 Eq.9 视为 feature boosting，加压缩步 min KL(S(f_t)‖S(f_s))（Eq.10），把多骨干蒸回单骨干；**MEMO [17]**：φ(x)=φ_s(φ_g(x))，只扩张深层 φ_s，共享浅层 φ_g，L 变为 Σ −I(y=k)log S_k(W_newᵀ[φ_s^old(φ_g(x)), φ_s^new(φ_g(x))])。
- **Prompt**：DyTox [18]（只扩 task token，ViT 上扩张比 CNN 容易）、L2P [69]（冻结 ViT，prompt pool P={P₁..P_M}，P_i∈R^{L_p×d}，按 KNN 选 prompt，x_p=[P_{s1};…;P_{sN};φ(x)]）、CODA-Prompt [71]、S-Prompt [72]（CLIP 语言+视觉 prompt）、[152][186] adapter。
- **本文评价（三条硬批评，本项目可直接引用）**：① 需可扩张内存 → 不适合端侧；DER"每任务一个骨干"**隐含不公平**；② 扩张骨干**忽略跨任务语义**（tiger/zebra 的 stripes 被多个骨干重复提取 → 特征冗余）；③ **prompt 方法依赖预训练**（无预训练时"often fails" [185]），且**推理时需要一批实例来检索 prompt**，"the context among instances becomes available, which is against the common sense of i.i.d. testing" —— 这是对 L2P 类方法少见的、明确的**评测协议批评**。

### §3.4 Parameter Regularization
- EWC（Eq.11）：L = ℓ(f(x),y) + (λ/2)Σ_k Ω_k(θ_k^{b−1} − θ_k)²，Ω 用 Fisher 信息；SI [74]（在线估 Ω，按 loss 衰减贡献加权）、RWalk [33]、MAS [75]、IMM [77]（Fisher 的高斯混合后验极大）、IADM [78]/CE-IDM [79]（分层：浅层收敛快但表达弱、深层收敛慢但判别强，逐层 Ω）、K-FAC [80]（Kronecker 分解）。
- **本文评价**：Ω 与骨干同尺度 → 内存随任务**线性增长**；**不同阶段的 importance 会冲突**，难优化 → **在 CIL（无 task-id）下表现差**；缓解办法是先学新骨干再合并（[64][77]），让正则只作用于 consolidation。
- 与 §3.2 的本质区别（原文明确）：数据正则用 exemplar 指向更新方向，参数正则用参数重要性构造正则项。

### §3.5 Knowledge Distillation
- **Logit**：LwF（Eq.12）L = Σℓ(f(x),y) + Σ_{k=1}^{|Y_{b−1}|} −S_k(f^{b−1}(x)) log S_k(f(x))，旧模型冻结；iCaRL 加 exemplar + 丢掉 FC 用 NME；**BiC（Eq. 后）L = (1−λ)ℓ + λΣ−S_k(f^{b−1})log S_k(f)，λ = |Y_{b−1}|/|Y_b|**；D+R [84]（额外 expert）、GD [85]（wild data）、DMC [86]（每阶段新模型再压缩）、ABD [87]（合成数据蒸馏）、COIL [88]（双向 co-transport）。
- **Feature**：UCIR（Eq.13）L = ℓ + (1 − ⟨φ(x)/‖φ(x)‖, φ^{b−1}(x)/‖φ^{b−1}(x)‖⟩)，比 logit 更强；LwM [92]（注意力图）、AFC [93]（按特征图重要性）、PODNet [94]（height/width 方向池化特征差，非逐元素）、DDE [95]（因果效应）、GeoDL [96]（测地路径投影）。
- **Relational**：R-DFCIL（Eq.14）Σ_{triplet} ‖cos∠t_it_jt_k − cos∠s_is_js_k‖；ERL [100]、TPCIL [101]（Hebbian 图拓扑）、TOPIC [27]（neural gas 类间关系）、MBP [102]（邻域距离排序）。
- **本文评价**：灵活、被广泛移植；但**stability/plasticity 的 trade-off 项难以精确控制**；**"lack the ability to learn more informative features as data evolves"**；**只正则特征/关系，无法处理分类器偏置**（"feature/relational distillation only regularizes the extracted features… the classifier layer also gets biased and forgets"）；并且给出**预算依赖结论**：小预算下 KD 强、大预算下 dynamic networks 才竞争得过（引 [17]）。

### §3.6 Model Rectify（对齐 oracle）
- **权重**：UCIR 余弦分类器 f = Wᵀφ/(‖W‖‖φ‖)（权重范数不再影响预测）、WA [112] 每步后归一化+weight clipping、SS-IL [113] separated softmax + task-wise KD（把漂移归因于新旧样本数失衡）、RPC [114] 预分配固定分类器。
- **Logit**：E2E [110] 每阶段用平衡集微调 FC；**BiC（Eq.15）**：f̂(x)_k = α w_kᵀφ(x)+β if k∈Y_b else w_kᵀφ(x)，只有 2 个参数，只在**新类 logit** 上加，用从 exemplar 分出的 E_val 调；IL2M [111] 用历史统计量重标定。
- **特征**：SDC [105]（用新类漂移校准旧类中心）、CwD [106]（让特征协方差特征值接近 oracle，"scatter more uniformly"）、ConFiT [107]、MRFA [195]、CCLL [108]（激活图）、RKR [109]（卷积权重）、FACT [104]（forward compatible：预分配/预留新类嵌入空间 + virtual prototype + manifold mixup）。
- **本文评价**：有助于理解遗忘的**内在因子**；批评 oracle 只是"全数据监督训练"，**不含 task-agnostic 特征（如对比学习）**，因此 oracle 未必是真上界；并指出其它成因：BN 层偏置 [196]、ViT 逐层丢失 locality [198]、对比损失的嵌入遗忘更少 [184]、平坦极小 [199][200]。

### §3.7 Template-Based Classification（与我们最相关）
- 原型 p_i = (1/N)Σ_j I(y_j=i)φ(x_j)（Eq.16），推断 y* = argmin_y ‖φ(x) − p_y‖（Eq.17）= NCM [190]；iCaRL 用它规避 FC 偏置。
- **有 exemplar 时**：每阶段**重算**所有原型（[37][82]）→ 保证与新嵌入兼容。
- **无 exemplar 时**（两条路）：① **冻结首阶段嵌入**（[104][116]），靠 D₁ 足够大；配合对比/前置任务（[49][120]）、CEC [115]（meta 图传播）、LIMIT [121]（transformer 校准 logit）、TEEN [119]（把新类原型推向旧类）、FACT（预留空间）；② **补偿 semantic drift**：SDC [105]、ZSTCI [122]（跨阶段映射到同一空间 + 对齐损失）。
- **预训练嵌入**：ADAM [116]（"adapt and merge"，拼 pre-trained + adapted 特征做原型 → "easily beats the state-of-the-art prompt-based methods"）、RanPAC [117]（随机投影到高维 + **Mahalanobis 距离分类器**，优于余弦）、FeCAM [118]（**贝叶斯分类器**）、[123]（生成式模板，用似然，但推断成本高）。
- **本文评价**：优点 = 规避分类器归纳偏置；冻结骨干时"不会因骨干而遗忘"。缺点 = 无 exemplar 时需复杂漂移补偿；**冻结牺牲下游自适应性**，域差距大时（[203][204]）会失败；可选用 energy-based [205][206] 替代生成式似然以降成本。

---

## 5. 关键实验与统一评测结论（数字 + 出处）

### 5.0 一个可核查的一致性检验（我用它确认表格映射）
**DER 的参数 = 0.46M × session 数**（CIFAR100）：Base0 Inc5（20 session）9.27 / Base0 Inc10（10）4.60 / Base0 Inc20（5）2.30 / Base50 Inc10（6）2.76（Table 2、Table 5）。ImageNet100：**11.17M × session 数** → 223.4（20）/ 111.7（10）/ 55.85（5）/ 67.02（6）（Table 6）。MEMO ≈ 0.36–0.37M × session 数（7.14/3.62/1.87/2.22）。→ 这直接支持"扩张类方法的成本随**协议长度**线性增长"。

### 5.1 Table 2（CIFAR100，2000 exemplar，from scratch）：Ā / A_B
| Method | #P(M) | Base0 Inc5 Ā / A_B | #P(M) | Base0 Inc10 Ā / A_B |
|---|---|---|---|---|
| Finetune | 0.46 | 17.59 / 4.83 | 0.46 | 26.25 / 9.09 |
| EWC | 0.46 | 18.42 / 5.58 | 0.46 | 29.73 / 12.44 |
| LwF | 0.46 | 30.93 / 12.60 | 0.46 | 43.56 / 23.25 |
| GEM | 0.46 | 31.73 / 19.48 | 0.46 | 40.18 / 23.03 |
| Replay | 0.46 | 58.20 / 38.69 | 0.46 | 59.31 / 41.01 |
| RMM | 0.46 | 65.72 / 51.10 | 0.46 | 68.54 / 56.64 |
| iCaRL | 0.46 | 63.51 / 45.12 | 0.46 | 64.42 / 49.52 |
| PODNet | 0.46 | 47.88 / 27.99 | 0.46 | 55.22 / 36.78 |
| Coil | 0.46 | 57.68 / 34.33 | 0.46 | 60.27 / 39.85 |
| WA | 0.46 | 64.65 / 48.46 | 0.46 | 67.09 / 52.30 |
| BiC | 0.46 | 62.38 / 43.08 | 0.46 | 65.08 / 50.79 |
| FOSTER | 0.46 | 63.38 / 49.42 | 0.46 | 66.49 / 53.21 |
| AANets | 0.99 | 59.34 / 42.42 | 0.99 | 61.73 / 45.53 |
| DER | 9.27 | 67.99 / 53.95 | 4.60 | 69.74 / 58.59 |
| MEMO | 7.14 | 68.10 / 54.23 | 3.62 | 70.20 / 58.49 |
| DyTox | 10.7 | 68.06 / 52.23 | 10.7 | 71.07 / 58.72 |
| L2P（21K 预训练） | 85.7 | 84.00 / 78.96 | 85.7 | 89.35 / 83.39 |

### 5.2 Table 5（CIFAR100，另 4 个切分）：Base0 Inc20 / Base50 Inc10
- **Base0 Inc20（5 session）**：GEM 50.33/34.09、Replay 60.03/43.08、RMM 70.64/61.81、iCaRL 67.00/54.23、**PODNet 62.96/49.08**、Coil 63.33/45.54、WA 68.51/57.97、BiC 67.03/56.22、FOSTER 68.60/58.67、DER 70.82/62.40、MEMO 70.43/61.39；DER #P 2.30。
- **Base50 Inc10（6 session）**：GEM 33.28/21.33、Replay 52.37/41.26、RMM 67.53/59.75、iCaRL 61.29/52.04、**PODNet 64.45/55.21**、Coil 55.71/41.24、WA 64.32/55.85、BiC 61.01/49.19、FOSTER 65.73/57.82、DER 68.24/61.94、MEMO 69.39/62.83；DER #P 2.76。
- **重要反例**：TFH（Base50 Inc10）下 **PODNet 的 Ā=64.45 > iCaRL 61.29**，而在 TFS 下 PODNet 远差于 iCaRL（47.88 vs 63.51）→ **Ā/A_B 的排序依赖切分**，不能跨协议搬结论。这也与正文"TFH 需要更强的 stability"一致。

### 5.3 Table 6（ImageNet100，from scratch）：Base0 Inc5 / Base0 Inc10 / Base50 Inc10
| Method | #P(M) 20s | B0 Inc5 Ā/A_B | #P(M) 10s | B0 Inc10 Ā/A_B | #P(M) 6s | B50 Inc10 Ā/A_B |
|---|---|---|---|---|---|---|
| Finetune | 11.17 | 17.06 / 4.70 | 11.17 | 26.19 / 9.30 | 11.17 | 24.12 / 9.26 |
| EWC | 11.17 | 18.78 / 6.14 | 11.17 | 27.78 / 11.10 | 11.17 | 26.21 / 11.54 |
| LwF | 11.17 | 41.76 / 17.74 | 11.17 | 55.50 / 33.10 | 11.17 | 46.24 / 31.42 |
| Replay | 11.17 | 56.37 / 37.32 | 11.17 | 59.21 / 41.00 | 11.17 | 64.53 / 48.76 |
| RMM | 11.17 | 69.70 / 57.16 | 11.17 | 74.07 / 65.66 | 11.17 | 80.08 / 73.96 |
| iCaRL | 11.17 | 62.36 / 44.10 | 11.17 | 67.11 / 50.98 | 11.17 | 73.57 / 61.50 |
| PODNet | 11.17 | 53.70 / 33.34 | 11.17 | 64.03 / 45.40 | 11.17 | 71.99 / 58.04 |
| Coil | 11.17 | 56.21 / 34.00 | 11.17 | 61.91 / 41.50 | 11.17 | 69.49 / 53.54 |
| WA | 11.17 | 62.96 / 46.06 | 11.17 | 68.60 / 55.04 | 11.17 | 74.44 / 64.84 |
| BiC | 11.17 | 58.03 / 34.56 | 11.17 | 65.13 / 42.40 | 11.17 | 76.29 / 66.92 |
| FOSTER | 11.17 | 64.45 / 53.18 | 11.17 | 69.36 / 60.58 | 11.17 | 75.27 / 68.88 |
| DER | 223.4 | 73.79 / 63.66 | 111.7 | 77.08 / 66.84 | 67.02 | 78.56 / 72.10 |
| MEMO | 170.6 | 68.19 / 56.10 | 86.72 | 71.00 / 60.96 | 53.14 | 76.59 / 68.64 |
| DyTox | 11.00 | 69.57 / 53.82 | 11.00 | 73.40 / 61.78 | 11.00 | 76.81 / 68.78 |
（GEM 与 L2P 不出现在 ImageNet 表：GEM 无法部署、L2P 预训练集重叠。第 3 块（5 session，#P 55.85）为 Base0 Inc20，其 Ā/A_B 因交织错位未列入；Table 21/22、25/26 中 Base50 Inc10 的 A_B 序列与上表最后一列一致，可交叉验证。）

### 5.4 内存对齐后的结论（Table 3 + §4.4）
- CIFAR100 Base0 Inc10，对齐预算 **23.5 MB**：SingleNet #E=**7431**（原 2000 换到 7431），DER #E=2000 / #P=4.60，MEMO #E=3312 / #P=3.62。
- **关键差值（正文）**：基准下 DER 的最终精度领先 iCaRL **9.07%**；对齐后降到 **1.74%**。（我无法从抽取的 Table 3 逐行复现 1.74，见 §0 说明。）
- 附录 C 另一条：CIFAR100 Base0 Inc5 对齐到 7.99MB 级别时，"typical baseline method iCaRL shows the best average accuracy"，即**"存 exemplar 比存骨干更省内存"**。
- 对齐后 AUC 交叉点仍在起点附近（附录 D.2.1）：7.6MB 时 DER/MEMO 只能用小 ConvNet2 → **base session 就学不好**，输给 SingleNet；12.4MB 起换 ResNet14/20/26/32 → 反超。

### 5.5 Table 4（AUC-A 完整；AUC-L 残缺）
| Method | CIFAR100 B0 Inc10 AUC-A | ImageNet100 B50 Inc5 AUC-A |
|---|---|---|
| GEM | 4.31 | 1.70 |
| Replay | 10.49 | 8.02 |
| iCaRL | 10.81 | 8.64 |
| PODNet | 9.42 | 6.80 |
| Coil | 10.60 | 7.82 |
| WA | 10.80 | 8.92 |
| BiC | 10.73 | 8.30 |
| FOSTER | **11.12** | **9.03** |
| DER | 10.74 | 8.95 |
| MEMO | 10.85 | **9.03** |
→ AUC-A 上 **FOSTER/MEMO 最好**（"stronger extendability"），而单点最好的是 DER；GEM 在两个数据集都最差（4.31/1.70）。

### 5.6 Forgetting / Intransigence（Table 27 CIFAR100；Table 28 ImageNet100）
- CIFAR100 Base0 Inc5 的 **F**：Finetune 0.9114、EWC 0.7483、LwF 0.6998、GEM 0.4892、Replay 0.5174、**RMM 0.1719**、iCaRL 0.3539、PODNet 0.4271、Coil 0.5482、WA 0.2791、BiC 0.1823、FOSTER 0.3325、**DER 0.1894**、MEMO 0.2627、AANets 0.3257。
- CIFAR100 Base0 Inc10 的 F：0.8834 / 0.7287 / 0.5978 / 0.4990 / 0.5040 / **0.1459** / 0.3348 / 0.3400 / 0.4748 / 0.2790 / 0.1748 / 0.2879 / 0.1840 / 0.2081 / 0.2904（同序）。
- CIFAR100 Base50 Inc10 的 F：0.8653 / 0.7998 / 0.4443 / 0.4992 / 0.4645 / **0.0981** / 0.2243 / **0.1218** / 0.3880 / 0.1854 / 0.0980 / 0.1478 / **0.1098** / 0.1226 / 0.1848。Base50 Inc25 的 F：0.7921 / 0.7038 / 0.4349 / 0.4407 / 0.4564 / **0.0673** / 0.1907 / 0.1284 / 0.3534 / 0.1197 / 0.1006 / 0.1085 / 0.1065 / 0.0804 / 0.1494。
- ImageNet100 Base0 Inc5 的 F（无 GEM）：0.9404 / 0.8971 / 0.6524 / 0.5800 / 0.2535 / 0.4589 / 0.5131 / 0.5956 / 0.4139 / 0.1400 / 0.3733 / **DER 0.0299** / MEMO 0.2785 / AANets 0.3817。
- ImageNet100 Base50 Inc10 出现**负 F**：BiC **−0.0454**、DER **−0.0894**（末阶段精度高于历史最好）。
- **I（intransigence）**：CIFAR100 Base0 Inc5 上 Finetune **−0.1380**、GEM 0.1166、WA 0.0264、BiC **0.2388**（CIFAR100 Base0 Inc5 最差）；ImageNet100 Base0 Inc5 上 BiC **0.4522**、Base50 Inc10 上 BiC **0.5754**、DER 0.2112。→ **偏置校正类方法（BiC）换取低 F 的代价是极高的 I**，即新类学不动。
- 趋势：**同一方法在 base 类更多时 F 更小**（Finetune 0.9114 → 0.7921；EWC 0.7483 → 0.7038），说明 F 的绝对水平依赖切分。

### 5.7 Replay 策略（附录 G，Table 29 + Fig.28）
对齐到 **12.78 MB**：GR（0 图 / 0 特征 / ResNet32+WGAN / **3.35M** 参数）、IR（**3759 图**）、FR（**45,108 特征**）、FR-hybrid（2000 图 + 21,108 特征）。结论：GR 崩溃、纯 FR 不竞争、hybrid 接近 IR、限定预算下 IR 最优。

### 5.8 运行时间（Fig.30）
只给定性结论：把 SingleNet 的 exemplar 从 2000 加到与 DER 对齐后，**运行时间"drastic increase"**；"when the computational budget is strictly bounded… we need to design more computationally-efficient algorithms"。**图内秒数不可读**。

---

## 6. 作者明确指出的开放问题与失败边界

**§5 未来方向（原文逐条）**
1. **CIL with Complex Inputs**：few-shot [27]、长尾 [28]、弱监督 [184][214]、多模态 [180][183]、concept drift [10]、开放集/新类发现 [215][218]、层级/由粗到细标签 [220]。
2. **CIL with General Data Stream**：全在线 [221]、**无任务边界** [222]、**exemplar-free** [50][150][223][224][225]、以及 **"given any base classes"**——原文把"算法超参依赖 base 类数"明确列为待解决问题（[226]）。这是**"协议长度/基类数不变性"在综述里的唯一落点，且是开放问题而非已解决问题**。
3. **CIL with Any Memory/Computational Budgets**：端侧部署；AUC-A/L 作为预算无关指标；**计算预算** [228]（高吞吐流下只能有限迭代，无法充分回放）。
4. **CIL with Pre-trained Models**：公平性争议（"some will argue that pre-trained models weaken the difficulty"）；from-scratch 更难；VLM 集成。
5. **CIL with Bidirectional Compatibility**：现有方法几乎只做 backward（新模型理解旧特征），FACT [104] 做 forward（预留接口），**双向** [88] 未解。
6. **Analyzing the Reason Behind Catastrophic Forgetting**：BN 偏置 [196]、大特征值表征迁移更好 [223]、互信息可放大特征值 [221]、**把 CIL 理论分解为 within-task 与 task-id 预测并证明二者是充分必要** [235]、**replay 会让新类表征与旧类显著重叠 → 破坏性参数更新** [236]、遗忘量与收敛点几何相关 [200]。

**散落的失败边界（可直接引用为 limitation）**
- 参数正则在 CIL（无 task-id）下基本无效（[8]，EWC 仅 +0.8 Ā）。
- 生成式 replay：复杂输入失败 + 生成器自身遗忘 + 成本高于存 exemplar。
- feature replay 单独使用不竞争；需额外对齐/映射阶段。
- prompt 方法无预训练即失败；且需要 batch 级检索（违反 i.i.d. 测试）。
- 冻结骨干 + 模板读出的方法在**域差距大**时失败（无法提取可泛化特征）。
- 模板方法无 exemplar 时需 drift 补偿，否则语义漂移使原型失效。
- 存骨干/存 exemplar 都有线性或二次增长；DER 的"每任务一骨干"本质不公平。
- I 指标可负、F 可负，单点精度排序可被切分翻转。

---

## 7. 可复用的设计规则

- **R1**：任何 CIL 结果必须同时报告 (Ā, A_B, #P, #E, MS)，缺一不可比。依据：Table 2/3 的列结构，以及 §4.4"参数成本在基准比较中常被忽略"。
- **R2**：内存按字节折算再比较——1 个 ResNet32 = **603 张 CIFAR 图**（463,504×4 B ÷ 3072 B）；1 个 ResNet18 = **297 张 ImageNet 图**；1 个 64 维特征 = **1/12 张 CIFAR 图**；exemplar 按 1 B/像素、参数按 4 B、MB 用 MiB。依据：Eq.18 + 附录 D.2/G（数值可精确复核）。
- **R3**：首阶段精度必须显式对齐后再谈遗忘（本文用"同配方"实现 A₁≈97.00）。依据：§4.1.3 + Table 19 第 1 列。
- **R4**：至少报告 TFS 与 TFH 两种切分；TFH 要求更强的 stability。依据：§4.2 + Table 5 的 PODNet/iCaRL 排序反转。
- **R5**：选方法要看预算：小预算 → exemplar/KD；大预算 → 扩张。依据：§4.5 的交叉点 + 附录 D.1（7.4MB iCaRL 胜、23.5MB DER 胜）。
- **R6**：用 AUC-A/AUC-L（性能–内存曲线下面积）作为"预算无关"的扩展性指标，而不是单点精度。依据：§4.5、Table 4。
- **R7**：不要只报 A_B：A_B<Ā 是常态（Table 2 全部如此），且 A_B 排序与 Ā 排序不一定一致（Base50 Inc10 PODNet 例）。依据：Table 2/5/19–26。
- **R8**：分类器偏置校正是 plug-and-play 的"第一步"，应在引入新机制前先加上并作为基线。依据：WA +3.34 / BiC +(−2.04) A_B over iCaRL（Base0 Inc5），§4.6 结论 3，Fig.14 混淆矩阵。
- **R9**：超参不应写死为任务序号；应按"已见类占比/类数"的连续函数缩放。依据：BiC 的 λ=|Y_{b−1}|/|Y_b|；§5 明确把"任意 base 类数"列为开放问题。
- **R10**：预训练与 from-scratch 两条线必须分开报告，不可同表排名。依据：L2P 85.7M/21K 预训练 vs 0.46M from scratch；ImageNet 上 L2P 因重叠被排除。
- **R11**：内存扫描点应覆盖饱和区之前（exemplar >4000 后增益饱和）。依据：附录 J.1。
- **R12**：报告逐阶段精度表（本文 Table 19–26 皆逐阶段），因为轨迹非单调且 F/Ā 都由轨迹决定。依据：附录 E、F。
- **R13**：如果方法依赖"每任务一份状态"（如 per-task 骨干、per-task 校准），必须把它计入 #P 并出示随会话数增长的成本。依据：DER #P = 0.46M × #session（Table 2/5/6 可验算）。

---

## 8. 对"读出校准 / 高斯统计搬运 / 协议长度不变性"的含义（本项目核心关切）

1. **我们的读出在本文的分类法里是 §3.7（template-based），不是新范式。** 本文已经把"原型/模板读出"作为独立一类，并给出三条已知变体：NCM/余弦（iCaRL）、**Mahalanobis**（RanPAC [117]）、**贝叶斯分类器**（FeCAM [118]）。⇒ 论文里不能说"首次把高斯/贝叶斯读出用于 CIL"，只能说"在可塑骨干 + 跨阶段统计量搬运下的具体机制与不变性"。**§3.7 的讨论也给了我们现成的反驳点**：模板读出的两个已知弱点（无 exemplar 时要么冻结骨干、要么补偿 semantic drift；冻结牺牲自适应性），正是 H6 要打的位置。

2. **"语义漂移补偿"是本文承认的、未解决的必需组件。** 原文：无 exemplar 时"re-calculating the prototypes is impossible, and it requires a complex adjusting process to overcome the semantic drift [105],[122]"。⇒ 我们的"高斯统计搬运"必须与 SDC [105]（用新类漂移校准旧类中心）、ZSTCI [122]（跨阶段映射 + 对齐损失）明确划界；否则新颖性直接落在 [105][122] 的射程内。

3. **"读出校准"在本文有四个已被命名的偏置源，我们的消融必须逐一排除。** (a) **权重范数偏置**（UCIR/WA/SS-IL：新类 w 范数显著更大）；(b) **logit 偏置**（BiC/IL2M/E2E：只在新类 logit 上加 α,β）；(c) **原型漂移**（SDC/CwD）；(d) **BN 统计偏置**（[196]）。⇒ H6 的 raw vs 归一化 Mahalanobis 切换若被审稿人归因于 (a)/(b)，说服力会大幅下降；因此离线读出实验室必须报告**权重范数、逐类 logit 均值、原型–真实均值距离**三条诊断，证明差异来自 (c)（统计量漂移），而不是 (a)(b)(d)。这是本文给出的、成本最低的"防审稿人"清单。

4. **内存口径让我们在"同等预算"下天然占优，应主动使用本文的换算。** 每类高斯 (μ, Σ) 若存满协方差：64 + 64×65/2 = **2144 floats × 4 B = 8576 B ≈ 2.8 张 CIFAR 图/类**（diagonal 则 64+64=128 floats = 512 B ≈ 1/6 张图/类）。⇒ 100 类的全部高斯 ≈ 280 张图，远小于 2000 exemplar 的预算，也远小于 1 个 ResNet32（603 张图）。**这是 R2 的直接应用，可作为"我们在更低内存预算下比较"的硬论据**；同时要诚实声明我们没有存任何原始样本（exemplar-free），而对比方法用了 2000 图。

5. **"协议长度不变性"在本文是空白，但本文提供了唯一可用的度量语言。** 本文从未问"固定预算下 B 增大时 A_B 是否不变"；它只做了**跨切分的横截面比较**（Base0 Inc5/10/20、Base50 Inc10/25），且其自身数据显示 **F 随 base 类增多而下降**（§5.6）。⇒ ① 我们的"T10 vs T20 在固定预算下精度不变"是**真空白**，可主张；② 但必须用本文的 (Ā, A_B, MS, F) 四元组 + 逐阶段曲线来陈述，否则与本文的评测语言脱节；③ 同时要控制**类顺序/切分**：本文用 seed 1993 打乱后顺序切分，若我们改变 B 而改变了类到阶段的分配，F 的变化会被切分效应污染（Table 5 的 PODNet 反例就是证据）。
   - 另外：本文的证据说明"扩张类方法在长协议下成本线性增长"（R13），这正好是我们论证"我们的方法在 T20 不涨成本"的对照组。

6. **反向警示：本文的 F/I 会出负值，且 Ā 与 A_B 排序可翻转。** ⇒ H6 论文里若只报 A_B 的"T20≈T10"，很可能被质疑是切分或指标伪影；应同时给出 Ā、F、逐阶段轨迹，以及"T10 与 T20 的首阶段逐位相同"这一前提（我们已满足，正好对应 R3）。

---

## 9. 不能声称的新颖性（这篇已经覆盖的内容）

以下都已被本文（或其引用的方法）明确写出，不可作为我们的贡献：

1. **"内存预算不公平"这一观察**，以及 **"把模型缓存折算成 exemplar 张数"的对齐协议**（603/297、Eq.18、AUC-A/AUC-L）。本文是提出者之一（与 MEMO [17] 并列）。
2. **原型/NCM/模板读出来规避 FC 偏置**（§3.7，iCaRL [82]、[190]）；**Mahalanobis 读出 + 随机投影**（RanPAC [117]）；**贝叶斯读出**（FeCAM [118]）。
3. **语义漂移/原型漂移的补偿**（SDC [105]、ZSTCI [122]）、**每阶段重算原型**（[37][82]）、**冻结嵌入以保原型兼容**（[104][116]）。
4. **偏置校正层/权重归一化/分离 softmax/预分配分类器**（BiC [83]、WA [112]、SS-IL [113]、RPC [114]、IL2M [111]）。
5. **特征协方差/特征值层面的对齐**（CwD [106] 让特征值与 oracle 接近；[223] 大特征值表征迁移更好）。
6. **首阶段对齐作为比较卫生要求**（§4.1.3）。
7. **herding 选样、exemplar 总量固定策略、Base-m/Inc-n 与 TFS/TFH 记法、seed 1993 切分**。
8. **"先用更少正则换更低 intransigence"、"KD 在小预算优于扩张"、"无 free lunch/交叉点"** 这些结论性判断。
9. **"设计能处理任意 base 类数的算法"这一开放问题本身**（§5 已明写）——我们只能主张**具体机制 + 可测的不变性证据**，不能主张"首次提出该问题"。
10. **把 CIL 分解为 within-task 与 task-id 预测的理论框架**（[235]，本文引述并称其为充分必要）。

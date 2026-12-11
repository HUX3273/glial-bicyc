# H6 文献综合与下一步诊断（2026-12-12）

**状态：** 仅完成第一批 4 篇全文阅读；无训练授权；H6 代码未修改。  
**研究主线：** H6 内部更新/映射规则的跨任务协议泛化。TEMA1B 已关闭，不再扩展。

## 1. 第一批全文阅读结论

### LDC (ECCV 2024)
问题：相邻任务 backbone feature drift 使旧类 prototype 坐标失效。方法：冻结相邻两个 backbone，在当前任务数据上拟合 forward projector p_F^t，以 MSE 对齐旧/新特征，再将旧 prototype 映射到新空间。线性层效果最好。  
与 H6 的关系：核心思想与 H6 的 A_t 映射相同；H6 已经比 LDC 多了双向/循环约束、APG 和完整 Gaussian sample/covariance transport。LDC 不解决 current-task support 到 old-class support 的外推问题。不能把“再加一个线性 projector”作为创新。

### ADC (CVPR 2024)
问题：当前 task 的全局平均漂移不能准确估计每个旧类的语义漂移。方法：从当前 task 中选择与某旧类 prototype 最近的图像，针对该旧类做 targeted input perturbation，生成 pseudo-exemplars，再用新旧 backbone 的 feature 差估计该类 mean shift。  
与 H6 的关系：最有价值的是“旧类条件支持域”的思想，而不是攻击本身。ADC 只校正 means，不处理 full Gaussian covariance；H6 不应直接替换成 ADC。它提示我们应测量 H6 的 A_t 对不同旧类条件支持域的误差。

### EFC (ICLR 2024)
问题：feature distillation 过于各向同性、损害 plasticity；只训练新类分类器则导致 inter-task confusion。方法：用分类器对 feature 的局部敏感度构造 Empirical Feature Matrix (EFM)，以 delta^T(lambda E+eta I)delta 选择性惩罚 classifier-sensitive drift，并配合 Gaussian prototype rehearsal / PR-ACE。prototype mean 用 EFM 距离核加权 current-task drift 更新。  
与 H6 的关系：可迁移的是“按当前分类读出敏感度衡量 feature drift”；但原论文推导基于线性 softmax classifier，H6 使用 Gaussian generative readout，不能照搬 EFM。必须从 H6 的 Gaussian log-posterior 推导其对应敏感度，且先证明它比几何距离更能预测真实旧类读出损伤。

### EFC++ (IJCV 2025)
问题：EFC 的 PR-ACE 在 backbone 仍变化时反复使用旧 prototypes，导致 prototypes 在 epoch 内过时；prototype CE 反向梯度又进一步推动 backbone 漂移，早期任务受影响更大。方法：分离 backbone learning 与 classifier rebalancing；先用 EFM 学 backbone，再用 EFM 加权 drift 更新 old means，最后冻结 backbone，以旧 Gaussian prototypes + 当前 task features 训练全局 classifier。  
关键结果：Cold Start 多个设置较 EFC 提升约 3–4 pp；真实 old means 的收益明显大于真实 covariances 的收益。作者将更准确地估计 old means 视为主要开放问题。  
与 H6 的关系：H6 的 adapt_distributions 已在 task training 之后独立训练 A_t，再 transport Gaussian samples；所以 EFC++ 的 post-training head phase 不能直接等同于 H6 的 Bayes readout。最有价值的是按 class age 诊断 mean transport error，并分离 backbone update 与 prototype transport 两个阶段。

## 2. H6 当前实现的代码事实

在冻结 H6 源码分支 fsccl76-h6-generalization-audit 中，src/approach/bicyc.py::adapt_distributions 的核心流程是：

1. 保存 old_means、old_covs。
2. 当前 task 图片分别经过 old_model 与当前 model，得到 z_old、z_new。
3. 训练 adapter A_t，最小化 MSE(A_t(z_old), z_new)，可选加 loss_ac。
4. adaptation_strategy=full 时，对每个旧类从 N(mu_c,Sigma_c) 采样 N 个 feature，全部经过 A_t，再重新估计 mean/covariance。
5. 每个任务边界重复；旧类会经历多个连续 A_t 映射，而每个 A_t 的监督支持主要是新任务数据。

这确认了一个清晰的统计问题：A_t 的训练支持域是当前 task 的图像特征，但部署支持域是所有历史类的 Gaussian 样本。低训练 MSE 不保证对老类条件分布的正确外推。不能仅凭这个结构事实就认定它是遗忘根因，必须测量。

## 3. 不能重复的旧路线

- LDC 式未加诊断的额外 projector：概念已存在，且没有解决支持域外推。
- ADC 式 mean-only update：不覆盖 H6 的 covariance transport，且不应在没有类条件诊断前直接替换。
- EFM 直接移植：分类器假设不一致，必须先从 Gaussian readout 推导。
- ECAF-R2：D∘A 的 W2/后验目标下降，但实际 A 输出读出与旧类可分性恶化。
- ECAF-R3：直接 pairwise Mahalanobis 几何保持也未改善真实 readout。
- TEMA1B：结构分离正确，但 P0/P1 的 A_last、A_inc、F_last 均输给同 commit H6，关闭。

## 4. 当前可证伪假设

**H-TC2：H6 的协议敏感性部分来自 task-conditioned adapter 的支持域外推误差及其跨边界复合；但该误差与 class age、class order、LEBT/APG 激活阶段、任务预算存在交互，不应预设为单调年龄规律。**

需要回答：
1. 每个 A_t 在 current-task fit support 上误差多大？
2. 同一 A_t 在 old-class held-out images / old Gaussian support 上误差多大？
3. 误差是否按 class/task age、task order、T10/T20 增长？
4. 旧类决策函数的损伤发生在 backbone update 后、prototype transport 后，还是两者都有？
5. mean displacement 与 covariance distortion 哪一个真正解释 H6 的 task-wise F_last？

**候选研究方向（尚未批准实现）：** 直接从 H6 Gaussian log-posterior 推导 readout-sensitive local metric / signed class-conditional functional damage，再将其用于 H6 现有 A_t 的目标或更新规则。它必须与 EFC 的 softmax EFM、ADC 的 class-conditioned drift、LDC 的 forward map、DPCR 的 classifier reconstruction 区分清楚。不能先命名为新机制或宣称创新。

## 5. 现在需要 Executor 的唯一任务

先做只读归档盘点，确认 Stage 2R 既有 run 是否保留了逐任务 means/covs、adapter 参数、LEBT/APG traces。此步骤不是训练实验，也不修改 H6。任务书见 H6_INTERNAL_GENERALIZATION_TASKBOOK.md。

若档案有足够状态，先做纯离线计算；若不足，才由 Brain 决定是否安排一次 instrumentation-only H6 诊断 run。没有进一步授权不得训练。

## 6. 阅读状态与证据标准

已完整读取：LDC 主文（其独立 supplementary 不在主 PDF 中）；ADC 主文+supplementary；EFC 主文+Appendices A–K；EFC++ Springer HTML 主文（独立 supplementary PDF 当前不可访问）。  
剩余 16 篇尚未全文阅读。不得声称核心 20 篇已经全部精读；每篇需记录主文、附录、图表、公式、代码、协议和失败边界。  
核心文献清单与筛选标准在 Undermind workspace 的 20 Core Papers Reading Protocol.md。该文件中 iCaRL 与 LwF 已列入 20 篇计划，但因 Undermind 检索配额限制，尚未作为 reference objects 添加到 curated folder。


## 7. AdaGauss (NeurIPS 2024) — direct Gaussian covariance comparator

AdaGauss must be part of the core 20 because it directly studies the same class-conditional Gaussian representation used by H6. Official code: https://github.com/grypesc/AdaGauss. Paper: https://arxiv.org/abs/2409.18265; NeurIPS 2024 proceedings PDF: https://www.proceedings.com/content/079/079017-2021open.pdf.

Its central claim is that EFCIL methods which update the feature extractor but keep old class covariances fixed misrepresent old distributions; it also identifies task-recency bias caused by dimensionality collapse. It proposes (i) an auxiliary neural projector to transport Gaussian distributions between consecutive feature spaces, including covariance adaptation, and (ii) an anti-collapse loss during backbone training. This is much closer to H6 than EASE/InfLoRA because it explicitly models Gaussian covariance transport.

**Novelty boundary:** H6 already has a learned old-to-new adapter and Monte Carlo re-estimation of old means/covariances. Therefore “learn a projector and update old Gaussian covariance” is not novel. The comparison must focus on the exact transport operator, how the adapter is fitted, how it generalizes beyond current-task support, how covariance rank/conditioning is controlled, and whether H6's signed task-wise functional damage can be predicted from these quantities. AdaGauss also adds anti-collapse training; that is not automatically transferable because H6's architecture, losses, and class-order protocol differ.

This paper's full text is not yet included in the completed-read set; it is queued for the next reading batch.


## 8. H6 ↔ AdaGauss author-code comparison: exact novelty boundary

Pinned public AdaGauss source: grypesc/AdaGauss, commit 2487d070e3a6159a0f21109e05d86f64514f4e7e, file src/approach/ada_gauss.py.

The core Gaussian transport implementation is nearly identical:
- both use S=64, N=10000, MLP S→32S→S, adapter LR 0.01;
- both use alpha=1, beta=1 Cholesky anti-collapse loss;
- both use shrink=0 by default;
- both train the adapter for nepochs//2;
- both fit MSE on current-task old/new backbone feature pairs;
- both map samples from every old Gaussian and re-estimate full mean/covariance.

Thus “fit a current-task old→new MLP and use it to transport all old Gaussian samples” is already present in AdaGauss (NeurIPS 2024). H6 must not claim this pattern alone as novel.

The meaningful H6 differences are:
1. **Warm-start coupling:** AdaGauss initializes the transport adapter from scratch after backbone training. H6 jointly trains A and D during backbone learning under bidirectional/cycle losses, copies the learned A into self.adapter_module, then warm-starts the separate prototype-transport adapter from that copy.
2. **Spectral routing:** During LEBT-active tasks H6 wraps A as y = x + (A(x)-x)P_A, with task-conditioned P_A. The same routed mapping is used in bidirectional training and prototype transport. AdaGauss uses the full unmasked adapter.
3. **Backbone objective and phase transitions:** AdaGauss uses current-task CE + projected current→old feature distillation + anti-collapse. H6 uses bidirectional old↔new alignment and two cycle terms, with LEBT/APG activation phases.

This yields a narrower falsifiable question: **does reusing the jointly trained A initialization and/or applying P_A to the Gaussian-transport path create a class-conditional support-domain error under particular task protocols?** This is not established. It requires saved A_joint, A_transport, P_A, old means/covariances and preferably per-task backbone snapshots.

The next step remains the read-only artifact inventory taskbook. If these artifacts are absent, Brain must decide whether to authorize an instrumentation-only H6 run. Do not implement a new adapter, teacher, controller or anti-collapse term; H6 already shares AdaGauss's core transport and L_AC.


## 9. DPCR (ICML 2025): class-conditioned row-space calibration

DPCR separates task-wise semantic shift from class-conditioned structure. It first fits a closed-form task projection P from paired old/new features, then projects P into each old class's stored covariance row-space using that class's SVD basis. It transports class means/covariances and reconstructs a global ridge classifier from stored second-order/cross-correlation sufficient statistics, followed by category-wise normalization.

Relevance: H6's P_A is a single task-conditioned mask in U_new, not a separate class-conditioned transport basis. DPCR suggests that class-conditioned subspaces can matter even when a shared task-level map is available. However, DPCR's inference is a linear ridge classifier, it reports A_f/A_avg rather than H6's F_last, and its 3 runs are 3 class orders (non-shuffled + two shuffled), not repeated seeds for the same order. Its T10/T20 experiments use 200/100 epochs, not H6's 30ep protocol. Do not add CIP to H6 before testing whether the current P_A actually suppresses old-class-required transport directions; ECAF-R3's pairwise geometry failure remains a hard constraint.

## 10. GACL (NeurIPS 2024): exact weight invariance under frozen representation

GACL addresses generalized CIL with variable class count, class reappearance, and class imbalance. It freezes a pretrained DeiT-S/16, applies a fixed random expansion layer, and analytically updates a ridge classifier by maintaining autocorrelation inverse R and an exposed-class label gain term. Theorem 3.1 proves its recursive classifier equals the joint ridge-regression solution under its frozen-feature setup. Official code methods/GACL.py implements the Woodbury update with no backbone backpropagation.

Relevance: it is a strong theoretical example of protocol invariance when representation is fixed. It is not directly transferable to H6: H6 is from-scratch, updates its backbone, uses nonlinear BiCyc/LEBT/APG mappings, and uses Gaussian Bayes readout. Its result cannot be used to claim H6's feature updates should be weight-invariant. It helps separate classifier-update invariance from representation-update invariance.

## 11. Revised research hypothesis after BiCyc + AdaGauss + DPCR + DPR + GACL

The generic Gaussian transport chain is not novel: H6 shares its S=64, N=10000, S→32S→S MLP, alpha=beta=1 Cholesky anti-collapse, shrink=0, nepochs//2 adapter schedule, MSE fit and full Gaussian sample transport with AdaGauss. BiCyc's distinctive contribution is the bidirectional/cycle-trained A,D; H6 further adds task-conditioned LEBT/APG routing. DPR (2026 preprint, excluded from the peer-reviewed core 20) also introduces pairwise old-class decision preservation for a linear head, so generic pairwise-margin preservation cannot be claimed as novel. DPCR adds class-conditioned covariance row-space projection but uses a different linear classifier.

The strongest current H6-specific question is now narrower:
**Does the reuse of the jointly trained A initialization and the application of task-global P_A to every old Gaussian produce protocol-dependent, class-conditional transport/readout error?**

This is a hypothesis, not a conclusion. The archive inventory is the next required step. If it reveals no saved A_joint/A_transport/P_A and no old/new model snapshots, a minimal instrumentation-only H6 run may be necessary. No algorithm change or training is authorized yet.


## 12. InfLoRA (CVPR 2024): old/new gradient-space intersection

InfLoRA designs each new LoRA update subspace as the intersection of the current-task input/gradient subspace N_t and the residual complement of old-task gradient subspace M_t^perp. DualGPM maintains the old basis with a task-dependent threshold; SVD extracts the low-rank basis B_t. It shows that tuning A_t is equivalent to updating the original weight only within span(rows(B_t)). Its key ablation shows that preserving only old directions harms plasticity, while using only new directions harms stability.

Relevance: this is a pretrained, frozen-ViT PEFT method and is not directly transferable to H6's from-scratch backbone or feature-output P_A. The useful design principle is to inspect whether H6's task-conditioned projection preserves both old-required and new-useful directions, and to monitor subspace rank/energy as task count grows. Do not add LoRA branches or copy DualGPM into H6.


## 13. GPM (ICLR 2021): distinguish parameter-gradient subspace from H6 feature-output routing

GPM derives that fully connected weight gradients lie in the span of layer inputs and convolutional gradients lie in the span of input patches. It uses SVD of layer activations to store Core Gradient Space bases M^l, then projects future parameter gradients onto the orthogonal complement. Its task-dependent energy threshold controls the stability/plasticity trade-off and basis capacity; the official CIFAR-100 code explicitly raises epsilon_th from 0.97 by 0.003 per task.

Critical protocol caveat: GPM's near-zero forgetting on split CIFAR-100 and miniImageNet is primarily reported in multi-head/task-incremental settings. Its appendix's separate class-incremental, no-task-hint test is much weaker (ACC 70.67, BWT −0.26), and the authors state replay may be inevitable for strong class-incremental performance. Do not treat its multi-head forgetting result as a direct H6 precedent.

For H6, GPM is a mathematical ancestor of gradient projection, not the same operator: GPM projects parameter gradients; H6's P_A is a feature-output residual spectral route. The next diagnosis must keep these spaces distinct and test whether P_A preserves actual old-class decision-relevant feature directions.


## 14. SGP (AAAI 2023): importance-scaled gradient projection

SGP generalizes GPM by retaining a per-basis importance vector λ. The new gradient is g' = g − MΛMᵀg, so basis i is updated with scale 1−λ_i while the orthogonal component remains unchanged. Basis importance is derived from singular values and accumulated across tasks, capped at 1. Its task-incremental multi-head CIFAR-100 T10 result is ACC 76.05/BWT −0.01 versus GPM 72.48/−0.00; miniImageNet T20 is 62.83/−0.01 versus GPM 60.41/−0.00. The gain in forward transfer comes with slightly more forgetting.

For H6, this is a conceptual ancestor of scaled protection, but it operates in parameter-gradient space, whereas H6 P_A routes adapter output residuals in feature space. Its multi-head results are not direct evidence for strict class-incremental H6. The relevant question is whether H6's spectral weights encode old-class Gaussian decision sensitivity, not whether a scaled projection exists.

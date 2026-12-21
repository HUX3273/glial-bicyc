# FSCCL Research Memory — 2026-12-09

> 本文件是后续 Brain / Executor 的长期研究约束与证据索引。它记录已确认事实、失败边界和下一步研究问题；不是新的机制实现，也不授权训练。

## 0. 不可变研究总纲

- 唯一主线仍是 **FSCCL — Functional-State-Conditioned Continual Learning**：胶质系统学习神经元历史功能状态及其更新后果，并在有可靠证据时条件化神经元更新。
- H6_eff 是固定性能底座；官方 BiCyC 是基准。H6、官方 BiCyC、optimizer、训练入口、指标和 selector 不得因探索性失败而被随意修改。
- 性能优先于机制解释。最低验收必须使用官方 CIFAR-100 B0-Inc10 / exemplar-free / official acc_tag 与 A_inc、A_last、Forget、逐任务结果；不得以代理指标代替性能。
- 研究推进必须先证明信息来源可观测、可辨识、跨任务/预算稳定，再设计 controller；controller 单测通过不等于科学假设通过。
- 不得反复以新名字重启已经失败的机制族；不调阈值挽救已失败的预注册 Gate，不做事后挑选预算/任务/seed。
- 任何训练实验前必须有独立授权、精确代码 SHA、配置、seed、预算、对照和 STOP 条件。当前无训练授权。

## 1. 已确认的关键事实

### 1.1 H6 的历史功能损伤是任务特异且预算依赖的

GitHub 证据：`STAGE_A2_2026-12-05.md`、`STATUS_2026-12-05.md`。

- 200ep、3 seeds 的 Stage A-2 signed old-margin matrix：每 seed 41–44/45 个旧任务×新任务格子为负；三 seed 平均损伤约 -0.0495；跨 seed 单元相关 0.879–0.938，符号一致率 0.933–0.978。
- 新任务 8/9 是主要损伤来源；200ep 新8/新9 的平均累计损伤约 -0.665/-0.722。
- old0←new7 在三 seed 中均为正例，说明不能把所有任务关系压成一个无差别标量；但正例是少数，不应夸大成“旧知识普遍会被改善”。
- 30ep 与 200ep 的最终 signed matrix 相关仅 0.362，符号一致率 0.733；new9 从 30ep 的轻微正值翻转为 200ep 的强负值。短预算信号不能直接外推长预算。
- 200ep 损伤主要在 epoch 5–50 累积并随后趋于平台；“绝大多数不可逆损伤都发生在最早几步”的强 H1 不成立。
- 训练可见的 update norm / gradient norm 等变量尚未证明是在线预测器；有效独立样本约为 9 个新任务，而不是把 45 个旧×新配对当作独立样本。

### 1.2 H6 已有压缩历史功能记忆，不是“完全没有旧知识信息”

GitHub 代码：`src/approach/bicyc.py`。

- `self.means` / `self.covs` / `self.covs_inverted` 保存所有已见类别的 64-D Gaussian feature distributions。
- `train_loop()` 在新任务开始时冻结 `old_model`。
- `adapt_distributions()` 用当前任务图像构造配对特征 `z_old=old_model(x)`、`z_new=model(x)`，训练 adapter 使旧模型特征映射到当前模型特征。
- 随后将旧类别 Gaussian 中采样的 feature vectors 输入 adapter，重新估计旧类别的均值与协方差。
- `create_distributions()` 再用当前任务训练样本创建新类别 Gaussian；`eval()` 使用所有类别分布进行 Mahalanobis 分类。

因此，H6 已经保存了**类别条件化、压缩后的旧特征分布**，并有明确的旧→新特征空间迁移路径。真正未解决的问题之一是：adapter 只在当前任务输入诱导的旧特征支持域上训练，却被应用到旧类别 Gaussian 支持域。这个映射在旧类支持域上是否可辨识、是否可信，尚未被直接检验。

### 1.3 过去的失败共同否定了“低维代理量直接预测长期旧损伤”的捷径

- FSCCL-61 global release：短预算可过而长预算侵蚀早期任务；不能用全局释放强度代表长期稳定性。
- FSCCL-68/69 M07：训练批次 acquisition / prototype-retention proxy 不是 held-out old-task retention；最终 selector Keep=[]。
- FSCCL-70：当前 margin / classifier state 主要反映当前状态，不能可靠预测未来旧功能损伤。
- FSCCL-68327：H6 在线 update observables 缺少旧输入条件下的真实功能后果。
- FSCCL-68328：类条件生成器未通过历史支持分布保真 Gate；不能把生成样本称为旧功能支持。
- FSCCL-68329：功能切线在 task-level 的相关性和幅度校准均不达标；BN 变化不可忽略。
- FSCCL-71 LCCFM：十种机制均未通过 Gate 0；排序/部分相关不等于幅度校准，BN-only 贡献尤其无法正确预测。
- FSCCL-72 FSPB：历史 BN + classifier packet 与当前共享参数不兼容，full packet 严重损害旧功能；禁止把历史 BN/分类器状态直接移植到当前模型。
- FSCCL-73 PDFEM：Gate 0 FAIL，held-out seed dominated balanced accuracy=0.500，coverage=0，增益=0pp，bootstrap CI=[0,0]；三 seed 的 state cosine 最大值仅约 0.008–0.292，均未达到预注册 0.5；算子全部严格恒等。19 个 dominated 事件虽然存在，但没有有效检索。不得调阈值、改 top-k、加 adapter 或启动 Gate 1。

注：FSCCL-71/72/73 的详细执行报告和原始表由 Executor 提交在本次对话/本地归档；在本文件写入时尚未全部镜像进 GitHub。上述数字按 Executor 报告记录，不冒充 GitHub 原始文件复核结果。

## 2. 从失败中固化的研究规则

1. **先问信息是否存在，再问控制器如何实现。** 若某变量不能从允许的信息源中可靠观测，不得通过复杂控制器补救。
2. **必须区分状态、动作、响应和结果。** 参数梯度、参数更新、feature delta、旧任务 margin change 不是同一个对象；除非明确推导并验证映射，不得直接比较余弦或投影。
3. **必须保留输入/类别条件。** 旧功能变化可能只发生在部分旧类/输入区域；全局平均值会掩盖异质性。
4. **必须分开预算验证。** 30ep 是独立预算，不是 200ep 的廉价替代；不能用短预算通过为长预算背书。
5. **必须处理表示坐标系。** 不同 seed 的 64-D 单向量余弦不天然具有跨模型语义。跨 seed 低 cosine 可能反映坐标系不对齐，而不是语义完全不同；但这也不自动证明存在可迁移信息。跨模型比较应使用相同输入上的表征几何诊断（例如 CKA），仅作诊断，不事后替换 PDFEM Gate。
6. **不得把历史状态快照当作可移植记忆。** 参数、BN、分类器与输入分布耦合；历史 BN/分类器直接拼接已被 FSCCL-72 否定。
7. **不得把 current-batch teacher consistency 当作 old-task retention。** 只有真实旧功能效用的有效因果读数才能作为旧损伤标签。
8. **性能门槛不可被机制新颖性替代。** 正确实现、数学 PSD、有界算子、单元测试和局部相关性都不能替代官方持续学习指标。

## 3. PDFEM 的额外实现一致性警告

GitHub PR #21 分支代码 `src/approach/functional_event_memory.py`：

- `route()` 将当前 feature gradient reshape 后取均值，作为 `candidate_action`。
- FSCCL-73 Gate-0 事件构造协议使用的 action 描述是区间前后 feature delta（当前任务验证特征均值变化）。
- `feature delta` 与 `feature gradient` 不是同一个量；二者关系取决于网络 Jacobian、optimizer、学习率、momentum、weight decay、BN 和区间长度。未经显式映射验证，不应直接用同一 cosine/action kernel 匹配。
- 这是代码接口语义与离线事件定义之间的独立一致性风险。它不改变 Gate 0 的预注册 FAIL 裁决，也不授权修补或重跑 PDFEM。

PR #21 保持 Draft / 不合并；PDFEM 家族按 Gate 0 NO-GO 处理。

## 4. 当前最值得检验、但尚未证实的研究问题

### Old-to-new feature transport 的支持域可辨识性

BiCyc 的 adapter 在当前任务样本上学习映射：
`A_t: f_{old}(x_t) \mapsto f_{new}(x_t)`，
随后将其应用于旧类别 Gaussian `G_{c,t-1}`。如果旧类别 Gaussian 大量位于当前任务配对特征支持域之外，那么 adapter 在其训练数据之外的输出由函数归纳偏置决定，而不是由观测数据充分确定。

这是目前从真实代码结构推导出的**可检验假设**，不是已确认根因，也不是新 controller：

> H-TSI：旧类别 Gaussian 支持域相对当前任务配对旧特征支持域的外推程度，能够解释或预测 adapter 对旧类别分布迁移的误差，并与真实旧任务功能损伤相关。

它比“再找一个 H6 状态向量预测损伤”更贴近现有 BiCyc 的真实信息通路，也不需要宣称 H6 没有旧记忆。它必须先通过离线测量验证；若无增量预测力则关闭，不进入 controller。

## 5. 下一阶段：只做离线可辨识性审计，不做训练

目标：检验 H-TSI，不实现 FSCCL controller，不改 H6，不改官方 BiCyC，不启动新的 continual-learning training。

候选数据：
- Stage A-2 200ep checkpoints：`/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/adaptive50/runs_autoresearch/stageA2_ckpt200/s{0,1,2}`。
- 以 task-start checkpoint 中的旧类别 `means/covs` 作为旧分布支持；以同一 task 的 current train images 分别通过 task-start old model 与 interval current model，得到配对特征。
- Stage A-2 的 offline signed old-margin matrix / per-interval readout 作为结果变量。旧图像仅用于既有离线结果，不进入训练或新控制器。

预注册分析：
1. 对每个 seed、new task、checkpoint interval，构造 current-task paired feature cloud `X_old(x_t)` 和 `X_new(x_t)`。
2. 对每个旧类 Gaussian `G_c=N(mu_c,Sigma_c)`，计算其相对当前任务 old-model feature cloud 的支持域距离/外推分数，例如正则化 Mahalanobis mean-distance + covariance-spread term；按旧类报告分布，不只报全局均值。
3. 另算 current-task paired mapping 的 held-out residual（按当前 task 数据分层交叉验证），避免训练内拟合误差冒充泛化误差。
4. 将支持域外推分数与真实 old-margin damage 对齐；主要统计单位为 seed×new-task×interval，不能把 old-task cells 当独立样本。控制 task index、update norm、old-margin baseline。
5. 30ep 与 200ep 分开报告；200ep 是主分析，30ep 仅用于预算差异诊断。
6. 对跨 seed 64-D feature key 的低 cosine，仅额外计算同一输入上的 linear CKA / class-conditional geometry similarity，以判断 raw cosine 是否主要受坐标不对齐影响。CKA 仅是表征诊断，不用于重写 PDFEM 结果或恢复 PDFEM。
7. 报告每个 seed、task、旧类的原始分布、缺失项、置信区间、有效样本数和完整脚本/hash。

通过条件（分析门，不是性能 Gate）：
- 支持域外推指标在三个 seed 的方向一致；
- 对旧功能损伤具有超越 task-index-only / update-norm-only baseline 的 held-out 增量预测力；
- 不是单一 new task、单一旧类或单一 seed 驱动；
- 30ep/200ep 差异如存在，必须明确报告，不能混池。
若不满足，H-TSI 记为 unsupported/NO-GO；不再增加复杂模型挽救。

若 H-TSI 通过，也只授权下一轮独立的机制可行性讨论；仍不自动授权 controller 或训练。

## 6. Executor / Brain 边界

Executor 需要提供：checkpoint/data identity、配对特征导出、旧类 Gaussian 支持域统计、交叉验证残差、与 Stage A-2 signed-margin 对齐的统计表、跨 seed CKA 诊断、复现脚本与 SHA256 清单。

Brain 负责：研究假设、预注册分析、统计独立性审查、解释边界与后续裁决。

禁止：H6 源码修改、官方 BiCyC 修改、训练、额外 seed、预算扩张、超参数扫描、旧样本回放、controller 实现、PDFEM 修复/重跑、PR #21 合并。

## 7. Literature context (not project evidence)

- Projected Functional Regularization for rehearsal-free continual self-supervised learning: current-task data can constrain old representations under a specifically shared projection architecture; it does not establish that arbitrary current-task feature pairs identify a changing backbone's mapping over old-class support. [CVPR CLVision Workshop 2022](https://openaccess.thecvf.com/content/CVPR2022W/CLVision/papers/Gomez-Villa_Continually_Learning_Self-Supervised_Representations_With_Projected_Functional_Regularization_CVPRW_2022_paper.pdf).
- Kornblith et al., *Similarity of Neural Network Representations Revisited*, ICML 2019: CKA compares activation geometry on matched inputs and can identify representation correspondences across initializations; raw coordinate-wise cosine of individual hidden vectors is not an adequate cross-seed representation comparison. [PMLR](https://proceedings.mlr.press/v97/kornblith19a.html).
- *A Closer Look at Rehearsal-Free Continual Learning*, CVPR CLVision Workshop 2023: distinguishes output/feature distillation and highlights the plasticity cost of restrictive feature matching. [CVPR paper](https://openaccess.thecvf.com/content/CVPR2023W/CLVision/papers/Smith_A_Closer_Look_at_Rehearsal-Free_Continual_Learning_CVPRW_2023_paper.pdf).

Literature is context only; it does not validate H-TSI or any FSCCL mechanism.


## 8. H-TSI final result — 2026-12-09 (supersedes Sections 4–6 as an active proposal)

GitHub evidence: Draft PR #23, branch `htsi-transport-support-20261209`, artifacts `htsi/20261209/`.

**H-TSI is closed NO-GO. Do not open FSCCL-74 from this result.**

### Identity and scope
- 189/189 200ep checkpoint rows matched the FSCCL-72 reference manifest on SHA256 and bytes.
- 54 task-start/task-end pairs were used; Stage A-2 readout reproduced for all 3 seeds within (10^{-6}), maximum start difference (7.26\times10^{-8}), maximum delta difference (6.92\times10^{-8}).
- 135 seed×new-task×old-task cells were analyzed at 200ep.
- Actual `adapter_module` weights were absent from all 54 used checkpoints. No adapter was rebuilt. Therefore the measured quantity is **support-separation geometry**, not actual adapter error or adapter transport fidelity.
- The taskbook's declared checkpoint root had an extra `autoresearch/adaptive50/` prefix and did not exist. Executor resolved the sibling `runs_autoresearch/stageA2_ckpt200` root; all artifacts matched the reference manifest. This path correction is documented and does not invalidate identity.

### Result
- Per-seed Pearson support-distance vs signed old-margin damage: (+0.277,+0.325,+0.357); Spearman (+0.401,+0.489,+0.475). The sign is opposite the preregistered hypothesis in all seeds.
- Adding support to controls (new-task index, old-task index, start old margin, update norm) worsened LONTO RMSE by (+0.001727), with mean fold ΔR² (-192.257); LOSO improved only slightly (ΔRMSE (-0.000597), ΔR² (+0.023633)), insufficient under the joint criterion.
- LONTO improved in 5/9 folds; 6/21 per-new-task and 2/9 per-old-task correlations were negative.
- Cluster bootstrap support coefficient CI ([-0.007469,+0.078699]); LONTO ΔRMSE CI ([-0.001363,+0.000901]), both include zero.
- 30ep is seed-0-only and separate: Pearson (-0.257), Spearman (-0.009); it cannot rescue the 200ep result.
- The clean eval-transform sensitivity preserves the positive 200ep association; it does not change the decision.

### Interpretation boundary
1. H-TSI's support-separation proxy does not predict the true old-task margin damage with the hypothesized direction or reliable held-out incremental value.
2. This does **not** prove that the actual H6 adapter extrapolates correctly or incorrectly; its weights were not saved, so actual map error was not measured.
3. This does **not** prove that H6's Gaussian memory is useless. It only closes this particular support-distance proxy as a damage predictor.
4. Do not implement support loss, W2 transport regularizer, adapter controller, or another renamed H-TSI variant. ECAF-R/ECAF-R2 are already closed too.
5. H6 and official BiCyC remain unchanged; PDFEM remains Gate-0 FAIL and PR #21 unmerged.

### Statistical caution
LONTO fold R² is extremely unstable because each held-out new-task fold contains only 3–27 cells and some held-out targets have very small within-fold variance. Treat the LONTO RMSE and the pre-registered joint criterion as primary; do not over-interpret the very large negative mean fold ΔR² as a calibrated effect size. The negative decision does not depend on that single number: direction, RMSE, fold stability, and clustered intervals also fail.

### Research-state update
Sections 4–6 above described H-TSI as a pending analysis; that status is superseded. **There is currently no validated next controller hypothesis and no authorized Executor experiment.** The next Brain task is a cross-experiment synthesis of what information is and is not identifiable under the existing exemplar-free constraints, not another support metric or controller. Executor intervention is paused until that synthesis yields a distinct, falsifiable hypothesis and a reason the required signal can be observed without perturbing H6.
